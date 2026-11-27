import { useCallback, useEffect, useMemo, useState } from "react";
import { Link } from "react-router-dom";
import { CheckCircle2, CloudOff, Minus, Plus, RefreshCw, Send, Store, Wifi } from "lucide-react";
import { api, ApiError } from "../api";
import { Badge, Button, Card, Empty, ErrorBox, Loading, PageHeader, StatusBadge, useApi, useToast } from "../components/ui";
import { dt, inr, num } from "../format";

// ------------------------------------------------------------------ offline outbox
type Outbox = { client_uuid: string; payload: any; customer: string; summary: string; created: string };
const OUTBOX = "ff_outbox";
const readOutbox = (): Outbox[] => JSON.parse(localStorage.getItem(OUTBOX) || "[]");
const writeOutbox = (x: Outbox[]) => localStorage.setItem(OUTBOX, JSON.stringify(x));
const uuid = () => (crypto.randomUUID ? crypto.randomUUID() : `${Date.now()}-${Math.random().toString(16).slice(2)}`);

/** Sends queued orders. The server de-duplicates on client_uuid, so a retry can never double-book. */
export async function syncOutbox(): Promise<number> {
  let sent = 0;
  for (const o of readOutbox()) {
    try {
      await api("/orders", { body: { ...o.payload, client_uuid: o.client_uuid, captured_offline: true } });
      writeOutbox(readOutbox().filter((x) => x.client_uuid !== o.client_uuid));
      sent++;
    } catch (e) {
      if (e instanceof ApiError && e.status === 0) break; // still offline
      writeOutbox(readOutbox().filter((x) => x.client_uuid !== o.client_uuid)); // rejected by server: drop
    }
  }
  return sent;
}

function useOnline() {
  const [online, setOnline] = useState(navigator.onLine);
  useEffect(() => {
    const on = () => setOnline(true), off = () => setOnline(false);
    window.addEventListener("online", on); window.addEventListener("offline", off);
    return () => { window.removeEventListener("online", on); window.removeEventListener("offline", off); };
  }, []);
  return online;
}

function cached<T>(key: string, path: string) {
  const [data, setData] = useState<T | null>(() => { const r = localStorage.getItem(key); return r ? JSON.parse(r) : null; });
  const [error, setError] = useState<string | null>(null);
  const load = useCallback(() => api<T>(path).then((d) => { setData(d); localStorage.setItem(key, JSON.stringify(d)); }).catch((e) => setError(e.message)), [key, path]);
  useEffect(() => { load(); }, [load]);
  return { data, error, reload: load };
}

// ------------------------------------------------------------------ new order (mobile-first)
export function MobileOrder() {
  const toast = useToast();
  const online = useOnline();
  const customers = cached<any[]>("ff_customers", "/customers");
  const [customerId, setCustomerId] = useState<number | null>(null);
  const products = cached<any[]>(`ff_prices_${customerId ?? 0}`, customerId ? `/pricelist?customer_id=${customerId}` : "/pricelist");
  const [qty, setQty] = useState<Record<number, number>>({});
  const [unit, setUnit] = useState<Record<number, "pkt" | "ctn">>({});
  const [busy, setBusy] = useState(false);
  const [done, setDone] = useState<any | null>(null);
  const [queued, setQueued] = useState(readOutbox().length);

  useEffect(() => {
    const sync = () => syncOutbox().then((n) => { setQueued(readOutbox().length); if (n) toast("success", `${n} offline order(s) synced to the factory`); });
    if (online) sync();
  }, [online, toast]);

  const lines = useMemo(() => (products.data ?? []).filter((p) => (qty[p.id] ?? 0) > 0).map((p) => {
    const packets = (qty[p.id] ?? 0) * ((unit[p.id] ?? "pkt") === "ctn" ? p.units_per_carton : 1);
    return { p, packets, amount: packets * Number(p.price) };
  }), [products.data, qty, unit]);
  const total = lines.reduce((s, l) => s + l.amount, 0);
  const customer = customers.data?.find((c) => c.id === customerId);

  const submit = async () => {
    if (!customerId || !lines.length) return;
    const payload = { customer_id: customerId, lines: lines.map((l) => ({ item_id: l.p.id, qty: String(qty[l.p.id]), uom: unit[l.p.id] ?? "pkt" })) };
    const client_uuid = uuid();
    const summary = lines.map((l) => `${num(l.packets)} × ${l.p.name}`).join(", ");
    setBusy(true);
    const queue = () => {
      writeOutbox([...readOutbox(), { client_uuid, payload, customer: customer?.name ?? "", summary, created: new Date().toISOString() }]);
      setQueued(readOutbox().length);
      setDone({ offline: true, customer: customer?.name, summary });
    };
    try {
      if (!navigator.onLine) queue();
      else {
        const o = await api("/orders", { body: { ...payload, client_uuid } });
        setDone({ offline: false, number: o.number, customer: o.customer, summary, value: o.value, status: o.status });
        toast("success", `Order ${o.number} sent to the factory`);
      }
      setQty({});
    } catch (e: any) {
      if (e instanceof ApiError && e.status === 0) queue(); else toast("error", e.message);
    } finally { setBusy(false); }
  };

  if (done) return (
    <div className="card animate-fadein p-6 text-center" data-testid="order-confirmation">
      {done.offline ? <CloudOff className="mx-auto text-amber-500" size={44} /> : <CheckCircle2 className="mx-auto text-teal-500" size={44} />}
      <h2 className="mt-3 text-xl font-bold text-navy-900">{done.offline ? "Saved on this phone" : "Order submitted"}</h2>
      {!done.offline && <p className="mt-1 text-2xl font-bold text-brand-600" data-testid="order-number">{done.number}</p>}
      <p className="mt-2 text-sm text-slate-600">{done.customer}: {done.summary}</p>
      {!done.offline && <p className="mt-1 text-sm text-slate-600">Value {inr(done.value)} before GST · status <StatusBadge s={done.status} /></p>}
      {done.offline && <p className="mt-2 text-sm text-amber-700">No network. It will be sent automatically when the connection returns.</p>}
      <div className="mt-5 flex justify-center gap-2"><Button onClick={() => setDone(null)}>New order</Button><Link to="/m/orders"><Button variant="secondary">My orders</Button></Link></div>
    </div>
  );

  return (
    <div className="pb-28">
      <div className="mb-3 flex items-center justify-between">
        <h1 className="text-lg font-bold text-navy-900">New order</h1>
        <span className={`flex items-center gap-1 rounded-full px-2 py-1 text-[11px] font-semibold ${online ? "bg-teal-50 text-teal-700" : "bg-amber-50 text-amber-800"}`} data-testid="network">
          {online ? <Wifi size={12} /> : <CloudOff size={12} />}{online ? "Online" : "Offline: orders will queue"}</span>
      </div>
      {queued > 0 && <div className="mb-3 flex items-center justify-between rounded-lg bg-amber-50 px-3 py-2 text-sm text-amber-800">{queued} order(s) waiting to sync<Button size="sm" variant="secondary" onClick={() => syncOutbox().then(() => setQueued(readOutbox().length))}><RefreshCw size={13} />Sync</Button></div>}
      {customers.error && !customers.data && <ErrorBox error={customers.error} />}
      <p className="label">1. Customer</p>
      <div className="grid gap-2" data-testid="customers">
        {(customers.data ?? []).map((c) => (
          <button key={c.id} onClick={() => setCustomerId(c.id)} data-testid={`customer-${c.code}`}
            className={`flex items-center gap-3 rounded-xl border bg-white p-3 text-left shadow-sm transition ${customerId === c.id ? "border-brand-500 ring-2 ring-brand-100" : "border-slate-200"}`}>
            <span className="rounded-lg bg-brand-50 p-2 text-brand-600"><Store size={18} /></span>
            <span className="min-w-0 flex-1"><span className="block font-semibold text-navy-900">{c.name}</span><span className="text-xs text-slate-500">{c.customer_type.toLowerCase()} · {c.state_name} · due {inr(c.outstanding)}</span></span>
            {customerId === c.id && <CheckCircle2 className="text-brand-500" size={20} />}
          </button>
        ))}
      </div>
      {customerId && (
        <>
          <p className="label mt-5">2. Products</p>
          {!products.data ? <Loading /> : (
            <div className="grid gap-2">
              {products.data.map((p) => (
                <div key={p.id} className="rounded-xl border border-slate-200 bg-white p-3 shadow-sm" data-testid={`product-${p.code}`}>
                  <div className="flex items-start justify-between gap-2">
                    <div><p className="font-semibold text-navy-900">{p.name}</p><p className="text-xs text-slate-500">{inr(p.price)} / packet · GST {num(p.gst_rate)}% · {num(p.available)} available</p></div>
                    <div className="flex overflow-hidden rounded-lg border border-slate-200 text-xs font-semibold">
                      {(["pkt", "ctn"] as const).map((u) => <button key={u} onClick={() => setUnit({ ...unit, [p.id]: u })} className={`px-2 py-1 ${(unit[p.id] ?? "pkt") === u ? "bg-navy-900 text-white" : "bg-white text-slate-600"}`}>{u === "pkt" ? "Packets" : `Cartons (${p.units_per_carton})`}</button>)}
                    </div>
                  </div>
                  <div className="mt-2 flex items-center gap-2">
                    <button className="rounded-lg border border-slate-300 p-2" onClick={() => setQty({ ...qty, [p.id]: Math.max(0, (qty[p.id] ?? 0) - 1) })} aria-label="less"><Minus size={16} /></button>
                    <input inputMode="numeric" className="input text-center text-lg font-bold" value={qty[p.id] ?? ""} placeholder="0" data-testid={`qty-${p.code}`}
                      onChange={(e) => setQty({ ...qty, [p.id]: Math.max(0, parseInt(e.target.value || "0", 10) || 0) })} />
                    <button className="rounded-lg border border-slate-300 p-2" onClick={() => setQty({ ...qty, [p.id]: (qty[p.id] ?? 0) + 1 })} aria-label="more"><Plus size={16} /></button>
                  </div>
                </div>
              ))}
            </div>
          )}
        </>
      )}
      <div className="fixed inset-x-0 bottom-0 z-30 border-t border-slate-200 bg-white/95 p-3 backdrop-blur">
        <div className="mx-auto flex max-w-xl items-center gap-3">
          <div className="flex-1"><p className="text-xs text-slate-500">{lines.length} product(s) · before GST</p><p className="num text-xl font-bold text-navy-900" data-testid="order-total">{inr(total)}</p></div>
          <Button size="lg" onClick={submit} busy={busy} disabled={!customerId || !lines.length} data-testid="submit-order"><Send size={16} />Submit order</Button>
        </div>
      </div>
    </div>
  );
}

// ------------------------------------------------------------------ my orders
export function MyOrders() {
  const { data, error, loading, reload } = useApi<any[]>("/orders");
  const outbox = readOutbox();
  return (
    <div>
      <PageHeader title="My orders" actions={<Button variant="secondary" size="sm" onClick={reload}><RefreshCw size={14} />Refresh</Button>} />
      {outbox.length > 0 && <Card title="Waiting to sync (saved offline)" className="mb-3">{outbox.map((o) => <p key={o.client_uuid} className="text-sm">{o.customer}: {o.summary} <Badge tone="gray">QUEUED</Badge></p>)}</Card>}
      {loading && !data ? <Loading /> : error ? <ErrorBox error={error} /> : !data!.length ? <Card><Empty title="No orders yet" action={<Link to="/m/order"><Button>Take an order</Button></Link>} /></Card> : (
        <div className="grid gap-2" data-testid="my-orders">
          {data!.map((o) => (
            <div key={o.id} className="card p-3">
              <div className="flex items-center justify-between"><p className="font-semibold text-navy-900">{o.number}</p><StatusBadge s={o.status} /></div>
              <p className="text-sm text-slate-600">{o.customer} · {dt(o.order_date)}</p>
              <p className="text-sm text-slate-600">{o.lines.map((l: any) => `${num(l.qty)} × ${l.item}`).join(", ")} · <b>{inr(o.value)}</b></p>
              <div className="mt-2 flex gap-1 text-[10px] font-semibold uppercase text-slate-400">
                {["SUBMITTED", "APPROVED", "INVOICED", "DISPATCHED"].map((s, i, arr) => {
                  const reached = arr.indexOf(o.status) >= i;
                  return <span key={s} className={`flex-1 rounded px-1 py-0.5 text-center ${reached ? "bg-teal-50 text-teal-700" : "bg-slate-100"}`}>{s}</span>;
                })}
              </div>
              {o.reject_reason && <p className="mt-1 text-xs text-red-600">Rejected: {o.reject_reason}</p>}
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

export function MySales() {
  const { data, error, loading } = useApi<any>("/salesman/summary");
  if (loading && !data) return <Loading />;
  if (error) return <ErrorBox error={error} />;
  return (
    <div>
      <PageHeader title="My customers" subtitle={`${data.orders} order(s) placed`} />
      <div className="grid gap-2">
        {data.customers.length === 0 && <Card><Empty title="No sales yet" /></Card>}
        {data.customers.map((c: any) => (
          <div key={c.customer} className="card flex items-center justify-between p-3">
            <div><p className="font-semibold text-navy-900">{c.customer}</p><p className="text-xs text-slate-500">{c.orders} order(s) · {num(c.packets)} packets</p></div>
            <p className="num font-bold text-navy-900">{inr(c.value)}</p>
          </div>
        ))}
      </div>
    </div>
  );
}
