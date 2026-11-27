import { useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { Ban, Download, Eye, Mail, MessageCircle, Truck } from "lucide-react";
import { api, download, session } from "../api";
import { Badge, Button, Card, ErrorBox, Field, Loading, Modal, PageHeader, StatusBadge, Table, useApi, useToast } from "../components/ui";
import { dt, inr, num } from "../format";

export function Invoices() {
  const { data, error, loading } = useApi<any[]>("/invoices");
  const nav = useNavigate();
  return (
    <div>
      <PageHeader title="GST invoices" subtitle="Numbered per financial year. Posted invoices are never deleted: cancellation issues a credit note." />
      <Card bodyClass="p-0">
        {loading && !data ? <Loading /> : error ? <div className="p-4"><ErrorBox error={error} /></div> : (
          <Table rows={data!} onRow={(r) => nav(`/invoices/${r.id}`)} empty="No invoices yet" cols={[
            { key: "number", label: "Invoice", render: (r) => <span className="font-semibold text-brand-600">{r.number}</span> },
            { key: "date", label: "Date", render: (r) => dt(r.date) },
            { key: "customer_name", label: "Customer" },
            { key: "supply_type", label: "Supply", render: (r) => <Badge tone={r.supply_type === "INTRA" ? "blue" : "navy"}>{r.supply_type === "INTRA" ? "CGST+SGST" : "IGST"}</Badge> },
            { key: "taxable", label: "Taxable", align: "right", render: (r) => inr(r.taxable) },
            { key: "tax", label: "GST", align: "right", render: (r) => inr(Number(r.cgst) + Number(r.sgst) + Number(r.igst)) },
            { key: "total", label: "Total", align: "right", render: (r) => <b>{inr(r.total)}</b> },
            { key: "balance", label: "Balance due", align: "right", render: (r) => inr(r.balance) },
            { key: "status", label: "Status", render: (r) => <span className="flex gap-1"><StatusBadge s={r.status} /><StatusBadge s={r.dispatch_status} /></span> },
          ]} />
        )}
      </Card>
    </div>
  );
}

export function InvoiceDetail() {
  const { id } = useParams();
  const toast = useToast();
  const { data: inv, error, loading, reload } = useApi<any>(`/invoices/${id}`, [id]);
  const [vehicle, setVehicle] = useState<string | null>(null);
  const [cancel, setCancel] = useState<string | null>(null);
  const [busy, setBusy] = useState<string | null>(null);
  const canAct = ["admin", "owner"].includes(session.user!.role);
  if (loading && !inv) return <Loading />;
  if (error) return <ErrorBox error={error} retry={reload} />;
  const fname = `${inv.number.replaceAll("/", "-")}.pdf`;
  const intra = inv.supply_type === "INTRA";
  const rate = Number(inv.lines[0]?.gst_rate ?? 0);
  const run = async (name: string, fn: () => Promise<any>) => { setBusy(name); try { await fn(); } catch (e: any) { toast("error", e.message); } finally { setBusy(null); } };
  const dispatch = () => run("dispatch", async () => {
    await api(`/invoices/${inv.id}/dispatch`, { body: { vehicle_no: vehicle || null } });
    setVehicle(null); toast("success", "Dispatched. Finished-goods stock reduced (first-expiry-first-out)."); reload();
  });
  const share = (kind: "whatsapp" | "email") => run(kind, async () => { const s = await api(`/invoices/${inv.id}/share`); window.open(s[kind], "_blank"); });
  const doCancel = () => run("cancel", async () => { await api(`/invoices/${inv.id}/cancel`, { body: { reason: cancel } }); setCancel(null); toast("info", "Invoice cancelled by credit note"); reload(); });

  return (
    <div>
      <PageHeader title={`Tax invoice ${inv.number}`} subtitle={<>FY {inv.fy} · {dt(inv.date)} · due {dt(inv.due_date)} {inv.order_id && <Link className="text-brand-600" to={`/orders/${inv.order_id}`}>· from order</Link>}</>}
        actions={<>
          <Button variant="secondary" onClick={() => download(`/invoices/${inv.id}/pdf`, fname, true)} data-testid="preview-pdf"><Eye size={15} />Preview PDF</Button>
          <Button variant="secondary" onClick={() => download(`/invoices/${inv.id}/pdf`, fname)}><Download size={15} />Download</Button>
          {canAct && <Button variant="secondary" busy={busy === "whatsapp"} onClick={() => share("whatsapp")}><MessageCircle size={15} />WhatsApp</Button>}
          {canAct && <Button variant="secondary" busy={busy === "email"} onClick={() => share("email")}><Mail size={15} />Email</Button>}
        </>} />
      <div className="grid gap-5 xl:grid-cols-[1.6fr_1fr]">
        <Card bodyClass="p-0">
          <div className="flex flex-wrap justify-between gap-4 border-b border-slate-100 p-5">
            <div><p className="label">Bill to</p><p className="font-semibold text-navy-900">{inv.customer_name}</p><p className="text-sm text-slate-500">GSTIN {inv.customer_gstin ?? "unregistered"}</p></div>
            <div className="text-right"><p className="label">Place of supply</p><p className="font-semibold">State code {inv.place_of_supply}</p>
              <Badge tone={intra ? "blue" : "navy"}>{intra ? "Intra-state: CGST + SGST" : "Inter-state: IGST"}</Badge></div>
          </div>
          <Table rows={inv.lines} cols={[
            { key: "description", label: "Item" }, { key: "hsn_code", label: "HSN" },
            { key: "qty", label: "Qty", align: "right", render: (l) => num(l.qty) },
            { key: "rate", label: "Rate", align: "right", render: (l) => inr(l.rate) },
            { key: "taxable", label: "Taxable", align: "right", render: (l) => inr(l.taxable) },
            { key: "gst_rate", label: "GST %", align: "right", render: (l) => num(l.gst_rate, 2) },
            ...(intra ? [{ key: "cgst", label: "CGST", align: "right" as const, render: (l: any) => inr(l.cgst) }, { key: "sgst", label: "SGST", align: "right" as const, render: (l: any) => inr(l.sgst) }]
              : [{ key: "igst", label: "IGST", align: "right" as const, render: (l: any) => inr(l.igst) }]),
            { key: "total", label: "Amount", align: "right", render: (l) => inr(l.total) },
          ]} />
          <div className="ml-auto max-w-xs space-y-1 p-5 text-sm" data-testid="invoice-totals">
            <Line k="Taxable value" v={inr(inv.taxable)} />
            {intra ? <><Line k={`CGST @ ${rate / 2}%`} v={inr(inv.cgst)} /><Line k={`SGST @ ${rate / 2}%`} v={inr(inv.sgst)} /></> : <Line k={`IGST @ ${rate}%`} v={inr(inv.igst)} />}
            <Line k="Round off" v={inr(inv.round_off)} />
            <div className="flex justify-between border-t border-navy-900 pt-2 text-base font-bold text-navy-900"><span>Invoice total</span><span className="num" data-testid="invoice-total">{inr(inv.total)}</span></div>
          </div>
        </Card>
        <div className="space-y-5">
          <Card title="Status">
            <div className="space-y-2 text-sm">
              <Line k="Invoice" v={<StatusBadge s={inv.status} />} />
              <Line k="Dispatch" v={<StatusBadge s={inv.dispatch_status} />} />
              <Line k="Paid" v={inr(inv.paid)} /><Line k="Credit notes" v={inr(inv.credited)} />
              <Line k="Balance due" v={<b data-testid="invoice-balance">{inr(inv.balance)}</b>} />
              {inv.credit_note && <Line k="Credit note" v={inv.credit_note} />}
            </div>
            {canAct && inv.status === "POSTED" && (
              <div className="mt-4 flex flex-wrap gap-2">
                {inv.dispatch_status === "PENDING" && <Button variant="teal" onClick={() => setVehicle("")} data-testid="dispatch"><Truck size={15} />Record dispatch</Button>}
                <Button variant="ghost" onClick={() => setCancel("")}><Ban size={15} />Cancel (credit note)</Button>
              </div>
            )}
          </Card>
          {inv.dispatch && (
            <Card title={`Dispatch ${inv.dispatch.number}`}>
              <p className="text-sm text-slate-600">{dt(inv.dispatch.date)} · vehicle {inv.dispatch.vehicle_no ?? "–"}</p>
              <p className="label mt-3">Batches picked (first expiry first out)</p>
              {inv.dispatch.batches.map((b: any, i: number) => (
                <div key={i} className="flex justify-between text-sm"><Link className="text-brand-600" to={`/batches/${b.batch_id}`}>{b.batch}</Link><span className="num">{num(b.qty)} pkts</span></div>
              ))}
            </Card>
          )}
        </div>
      </div>
      <Modal open={vehicle !== null} title="Record dispatch" onClose={() => setVehicle(null)} footer={<><Button variant="secondary" onClick={() => setVehicle(null)}>Cancel</Button><Button variant="teal" busy={busy === "dispatch"} onClick={dispatch} data-testid="confirm-dispatch">Confirm dispatch</Button></>}>
        <p className="mb-3 text-sm text-slate-600">Finished goods leave the factory now. Stock is issued from the batches that expire first.</p>
        <Field label="Vehicle number (optional)"><input className="input" value={vehicle ?? ""} data-testid="vehicle" onChange={(e) => setVehicle(e.target.value)} placeholder="TN45 AB 1234" /></Field>
      </Modal>
      <Modal open={cancel !== null} title="Cancel invoice with a credit note" onClose={() => setCancel(null)} footer={<><Button variant="secondary" onClick={() => setCancel(null)}>Keep invoice</Button><Button variant="danger" disabled={!cancel} busy={busy === "cancel"} onClick={doCancel}>Issue credit note</Button></>}>
        <p className="mb-3 text-sm text-slate-600">The invoice stays on record. A credit note for the full value is issued, and dispatched goods are returned to their batches.</p>
        <Field label="Reason"><input className="input" value={cancel ?? ""} onChange={(e) => setCancel(e.target.value)} /></Field>
      </Modal>
    </div>
  );
}

const Line = ({ k, v }: { k: string; v: any }) => <div className="flex justify-between gap-2"><span className="text-slate-500">{k}</span><span className="num">{v}</span></div>;
