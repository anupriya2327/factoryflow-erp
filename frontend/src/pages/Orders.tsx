import { useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { AlertTriangle, CheckCircle2, Factory, FileCheck2, Pencil, XCircle } from "lucide-react";
import { api, session } from "../api";
import { Badge, Button, Card, ErrorBox, Field, Loading, Modal, PageHeader, StatusBadge, Table, useApi, useToast } from "../components/ui";
import { dt, dtt, inr, num } from "../format";

const TABS = ["SUBMITTED", "APPROVED", "INVOICED", "DISPATCHED", "REJECTED", ""];

export function Orders() {
  const [tab, setTab] = useState("SUBMITTED");
  const { data, error, loading, reload } = useApi<any[]>(`/orders${tab ? `?status=${tab}` : ""}`, [tab]);
  const nav = useNavigate();
  return (
    <div>
      <PageHeader title="Sales orders" subtitle="Orders arrive straight from salesmen's phones. Verify stock and price, then approve and invoice." actions={<Button variant="secondary" onClick={reload}>Refresh</Button>} />
      <div className="mb-3 flex flex-wrap gap-1 rounded-lg bg-white p-1 ring-1 ring-slate-200">
        {TABS.map((t) => <button key={t} onClick={() => setTab(t)} data-testid={`tab-${t || "ALL"}`} className={`rounded-md px-3 py-1.5 text-sm font-medium ${tab === t ? "bg-navy-900 text-white" : "text-slate-600 hover:bg-slate-100"}`}>{t ? t[0] + t.slice(1).toLowerCase() : "All"}</button>)}
      </div>
      <Card bodyClass="p-0">
        {loading && !data ? <Loading /> : error ? <div className="p-4"><ErrorBox error={error} /></div> : (
          <Table testid="orders-table" rows={data!} onRow={(r) => nav(`/orders/${r.id}`)} empty="No orders in this status" cols={[
            { key: "number", label: "Order", render: (r) => <span className="font-semibold text-brand-600">{r.number}</span> },
            { key: "order_date", label: "Date", render: (r) => dt(r.order_date) },
            { key: "customer", label: "Customer", render: (r) => <>{r.customer} <span className="text-xs text-slate-400">({r.customer_state})</span></> },
            { key: "salesman", label: "Salesman" },
            { key: "lines", label: "Items", render: (r) => r.lines.map((l: any) => `${num(l.qty)} × ${l.item}`).join(", ") },
            { key: "value", label: "Value (pre-GST)", align: "right", render: (r) => inr(r.value) },
            { key: "status", label: "Status", render: (r) => <span className="flex items-center gap-1"><StatusBadge s={r.status} />{r.captured_offline && <Badge tone="gray">offline</Badge>}</span> },
            { key: "invoice", label: "Invoice", render: (r) => r.invoice?.number ?? "–" },
          ]} />
        )}
      </Card>
    </div>
  );
}

export function OrderDetail() {
  const { id } = useParams();
  const nav = useNavigate();
  const toast = useToast();
  const { data: o, error, loading, reload } = useApi<any>(`/orders/${id}`, [id]);
  const [busy, setBusy] = useState<string | null>(null);
  const [edit, setEdit] = useState<Record<number, { qty: string; rate: string }> | null>(null);
  const [reject, setReject] = useState<string | null>(null);
  const canAct = ["admin", "owner"].includes(session.user!.role);
  if (loading && !o) return <Loading />;
  if (error) return <ErrorBox error={error} retry={reload} />;
  const chk = o.stock_check;
  const act = async (name: string, fn: () => Promise<any>) => {
    setBusy(name);
    try { await fn(); } catch (e: any) { toast("error", e.message); reload(); } finally { setBusy(null); }
  };
  const approveInvoice = () => act("inv", async () => {
    const inv = await api(`/orders/${o.id}/approve-and-invoice`, { method: "POST" });
    toast("success", `Approved. GST invoice ${inv.number} raised for ${inr(inv.total)}`);
    nav(`/invoices/${inv.id}`);
  });
  const approve = () => act("approve", async () => { await api(`/orders/${o.id}/approve`, { method: "POST" }); toast("success", "Order approved"); reload(); });
  const invoice = () => act("inv", async () => { const inv = await api(`/orders/${o.id}/invoice`, { method: "POST" }); nav(`/invoices/${inv.id}`); });
  const saveEdit = () => act("edit", async () => {
    await api(`/orders/${o.id}`, { method: "PUT", body: { lines: Object.entries(edit!).map(([line_id, v]) => ({ line_id: Number(line_id), qty: v.qty, rate: v.rate })) } });
    toast("success", "Order updated (logged in the audit trail)"); setEdit(null); reload();
  });
  const doReject = () => act("reject", async () => { await api(`/orders/${o.id}/reject`, { body: { reason: reject } }); setReject(null); toast("info", "Order rejected"); reload(); });

  return (
    <div>
      <PageHeader title={`Order ${o.number}`} subtitle={<>From <b>{o.salesman}</b> for <b>{o.customer}</b> ({o.customer_state}) · {dtt(o.created_at)} {o.captured_offline && <Badge tone="gray">captured offline</Badge>}</>}
        actions={<><StatusBadge s={o.status} />{o.invoice && <Link to={`/invoices/${o.invoice.id}`}><Button variant="secondary"><FileCheck2 size={15} />Invoice {o.invoice.number}</Button></Link>}</>} />
      <div className="grid gap-5 xl:grid-cols-[1.4fr_1fr]">
        <Card title="Order lines" actions={canAct && o.status === "SUBMITTED" && !edit && <Button size="sm" variant="secondary" onClick={() => setEdit(Object.fromEntries(o.lines.map((l: any) => [l.id, { qty: String(Number(l.qty)), rate: String(Number(l.rate)) }])))}><Pencil size={13} />Edit qty / price</Button>} bodyClass="p-0">
          <Table rows={o.lines} cols={[
            { key: "item", label: "Product" },
            { key: "entered", label: "Ordered as", render: (l) => `${num(l.entered_qty)} ${l.entered_uom}` },
            { key: "qty", label: "Packets", align: "right", render: (l) => edit ? <input className="input w-24 text-right" data-testid="edit-qty" value={edit[l.id].qty} onChange={(e) => setEdit({ ...edit, [l.id]: { ...edit[l.id], qty: e.target.value } })} /> : num(l.qty) },
            { key: "rate", label: "Rate", align: "right", render: (l) => edit ? <input className="input w-24 text-right" value={edit[l.id].rate} onChange={(e) => setEdit({ ...edit, [l.id]: { ...edit[l.id], rate: e.target.value } })} /> : inr(l.rate) },
            { key: "amount", label: "Amount", align: "right", render: (l) => inr(l.amount) },
          ]} />
          {edit && <div className="flex justify-end gap-2 p-3"><Button variant="secondary" onClick={() => setEdit(null)}>Cancel</Button><Button busy={busy === "edit"} onClick={saveEdit}>Save changes</Button></div>}
          {chk && (
            <div className="border-t border-slate-100 p-4">
              <p className="label">GST preview: {chk.tax_note}</p>
              <div className="grid grid-cols-2 gap-2 text-sm sm:grid-cols-5" data-testid="tax-preview">
                <div><p className="text-xs text-slate-500">Taxable</p><p className="num font-semibold">{inr(chk.tax_preview.taxable)}</p></div>
                <div><p className="text-xs text-slate-500">CGST</p><p className="num font-semibold">{inr(chk.tax_preview.cgst)}</p></div>
                <div><p className="text-xs text-slate-500">SGST</p><p className="num font-semibold">{inr(chk.tax_preview.sgst)}</p></div>
                <div><p className="text-xs text-slate-500">IGST</p><p className="num font-semibold">{inr(chk.tax_preview.igst)}</p></div>
                <div><p className="text-xs text-slate-500">Total</p><p className="num text-lg font-bold text-navy-900">{inr(chk.tax_preview.total)}</p></div>
              </div>
            </div>
          )}
        </Card>
        {chk && (
          <Card title="Finished-goods stock check" bodyClass="p-4">
            {chk.sufficient ? (
              <div className="mb-3 flex items-center gap-2 rounded-lg bg-teal-50 px-3 py-2 text-sm font-semibold text-teal-700" data-testid="stock-ok"><CheckCircle2 size={18} />Stock covers this order</div>
            ) : (
              <div className="mb-3 flex items-start gap-2 rounded-lg bg-red-50 px-3 py-2 text-sm text-red-700" data-testid="stock-short"><AlertTriangle size={18} className="mt-0.5 shrink-0" /><span><b>Insufficient stock.</b> Approval is blocked until the shortage is produced or the quantity is reduced.</span></div>
            )}
            {chk.lines.map((l: any) => (
              <div key={l.line_id} className="space-y-1.5 text-sm">
                <p className="font-semibold text-navy-900">{l.item}</p>
                <Row k="Required" v={`${num(l.required)} pkts`} />
                <Row k="On hand (ledger)" v={`${num(l.on_hand)} pkts`} />
                <Row k="Reserved by other approved orders" v={`${num(l.reserved_other_orders)} pkts`} />
                <Row k="Available" v={`${num(l.available)} pkts`} />
                {Number(l.shortage) > 0 && <>
                  <Row k="Shortage" v={<span className="font-bold text-red-600" data-testid="shortage">{num(l.shortage)} packets</span>} />
                  <p className="mt-2 flex items-center gap-2 rounded-md bg-amber-50 px-2 py-1.5 text-xs text-amber-800"><Factory size={14} />Production plan: make {l.batches_to_produce} batch(es) to fulfil this order.</p>
                </>}
              </div>
            ))}
            {canAct && o.status === "SUBMITTED" && (
              <div className="mt-4 flex flex-wrap gap-2">
                <Button variant="teal" busy={busy === "inv"} disabled={!chk.sufficient || !!edit} onClick={approveInvoice} data-testid="approve-invoice"><FileCheck2 size={15} />Approve & raise GST invoice</Button>
                <Button variant="secondary" busy={busy === "approve"} disabled={!chk.sufficient || !!edit} onClick={approve}>Approve only</Button>
                <Button variant="ghost" onClick={() => setReject("")}><XCircle size={15} />Reject</Button>
              </div>
            )}
            {canAct && o.status === "APPROVED" && <Button className="mt-4" variant="teal" busy={busy === "inv"} onClick={invoice}>Raise GST invoice</Button>}
          </Card>
        )}
      </div>
      <Modal open={reject !== null} title="Reject order" onClose={() => setReject(null)} footer={<><Button variant="secondary" onClick={() => setReject(null)}>Cancel</Button><Button variant="danger" disabled={!reject} busy={busy === "reject"} onClick={doReject}>Reject</Button></>}>
        <Field label="Reason (sent to the salesman)"><input className="input" value={reject ?? ""} onChange={(e) => setReject(e.target.value)} /></Field>
      </Modal>
    </div>
  );
}

const Row = ({ k, v }: { k: string; v: any }) => <div className="flex justify-between gap-2"><span className="text-slate-500">{k}</span><span className="num font-medium">{v}</span></div>;
