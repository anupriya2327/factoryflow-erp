import { useState } from "react";
import { Plus, Trash2 } from "lucide-react";
import { api, session } from "../api";
import { Button, Card, ErrorBox, Field, Loading, Modal, PageHeader, Table, useApi, useToast } from "../components/ui";
import { dt, inr, num, today, unitLabel } from "../format";

const UNITS: Record<string, string[]> = { kg: ["kg", "g"], l: ["l", "ml"], pcs: ["pcs"], pkt: ["pkt"] };

export default function Purchases() {
  const toast = useToast();
  const list = useApi<any[]>("/purchases");
  const sups = useApi<any[]>("/suppliers");
  const items = useApi<any[]>("/items");
  const [form, setForm] = useState<any | null>(null);
  const [busy, setBusy] = useState(false);
  const canAct = ["owner", "admin", "production"].includes(session.user!.role);
  const materials = (items.data ?? []).filter((i) => i.item_type !== "FINISHED");
  const open = () => setForm({ supplier_id: sups.data?.[0]?.id, date: today(), supplier_invoice: "", lines: [{ item_id: materials[0]?.id, qty: "", uom: materials[0]?.uom, rate: "" }] });
  const setLine = (i: number, patch: any) => setForm({ ...form, lines: form.lines.map((l: any, k: number) => (k === i ? { ...l, ...patch } : l)) });
  const total = form ? form.lines.reduce((s: number, l: any) => s + Number(l.qty || 0) * Number(l.rate || 0), 0) : 0;
  const save = async () => {
    setBusy(true);
    try { const p = await api("/purchases", { body: { ...form, supplier_id: Number(form.supplier_id) } }); toast("success", `Purchase ${p.number} received into stock: ${inr(p.total)}`); setForm(null); list.reload(); items.reload(); }
    catch (e: any) { toast("error", e.message); } finally { setBusy(false); }
  };
  return (
    <div>
      <PageHeader title="Purchases & goods receipt" subtitle="Receiving material posts a PURCHASE line to the stock ledger and updates its weighted-average rate."
        actions={canAct && <Button onClick={open} data-testid="new-purchase"><Plus size={15} />New purchase</Button>} />
      <Card bodyClass="p-0">
        {list.loading && !list.data ? <Loading /> : list.error ? <div className="p-4"><ErrorBox error={list.error} /></div> : (
          <Table testid="purchases" rows={list.data!} empty="No purchases yet" cols={[
            { key: "number", label: "Purchase", render: (r) => <b>{r.number}</b> }, { key: "date", label: "Date", render: (r) => dt(r.date) },
            { key: "supplier", label: "Supplier" }, { key: "supplier_invoice", label: "Supplier bill" },
            { key: "lines", label: "Items", render: (r) => r.lines.map((l: any) => `${num(l.qty)} ${unitLabel[l.uom]} ${l.item} @ ${inr(l.rate)}`).join(", ") },
            { key: "total", label: "Total", align: "right", render: (r) => <b>{inr(r.total)}</b> },
          ]} />
        )}
      </Card>
      <Modal wide open={!!form} title="New purchase (goods receipt)" onClose={() => setForm(null)}
        footer={<><span className="mr-auto self-center text-sm">Total <b className="num">{inr(total)}</b> before GST</span><Button variant="secondary" onClick={() => setForm(null)}>Cancel</Button><Button busy={busy} onClick={save} data-testid="save-purchase">Receive into stock</Button></>}>
        {form && <>
          <div className="grid gap-3 sm:grid-cols-3">
            <Field label="Supplier"><select className="input" value={form.supplier_id} onChange={(e) => setForm({ ...form, supplier_id: e.target.value })}>{sups.data?.map((s) => <option key={s.id} value={s.id}>{s.name}</option>)}</select></Field>
            <Field label="Date"><input type="date" className="input" value={form.date} onChange={(e) => setForm({ ...form, date: e.target.value })} /></Field>
            <Field label="Supplier bill no."><input className="input" value={form.supplier_invoice} onChange={(e) => setForm({ ...form, supplier_invoice: e.target.value })} /></Field>
          </div>
          <div className="mt-4 space-y-2">
            {form.lines.map((l: any, i: number) => {
              const it = materials.find((m) => m.id === Number(l.item_id));
              return (
                <div key={i} className="grid grid-cols-12 items-end gap-2">
                  <div className="col-span-5"><Field label="Material"><select className="input" data-testid={`pl-item-${i}`} value={l.item_id} onChange={(e) => { const m = materials.find((x) => x.id === Number(e.target.value)); setLine(i, { item_id: Number(e.target.value), uom: m?.uom }); }}>
                    {materials.map((m) => <option key={m.id} value={m.id}>{m.name}</option>)}</select></Field></div>
                  <div className="col-span-2"><Field label="Qty"><input className="input" data-testid={`pl-qty-${i}`} value={l.qty} onChange={(e) => setLine(i, { qty: e.target.value })} /></Field></div>
                  <div className="col-span-2"><Field label="Unit"><select className="input" value={l.uom} onChange={(e) => setLine(i, { uom: e.target.value })}>{(UNITS[it?.uom] ?? [it?.uom]).map((u: string) => <option key={u}>{u}</option>)}</select></Field></div>
                  <div className="col-span-2"><Field label="Rate ₹ / unit"><input className="input" data-testid={`pl-rate-${i}`} value={l.rate} onChange={(e) => setLine(i, { rate: e.target.value })} /></Field></div>
                  <div className="col-span-1 pb-1">{form.lines.length > 1 && <Button variant="ghost" onClick={() => setForm({ ...form, lines: form.lines.filter((_: any, k: number) => k !== i) })}><Trash2 size={15} /></Button>}</div>
                </div>
              );
            })}
            <Button variant="ghost" size="sm" onClick={() => setForm({ ...form, lines: [...form.lines, { item_id: materials[0]?.id, qty: "", uom: materials[0]?.uom, rate: "" }] })}><Plus size={14} />Add line</Button>
          </div>
        </>}
      </Modal>
    </div>
  );
}
