import { useState } from "react";
import { Plus, Trash2 } from "lucide-react";
import { api, session } from "../api";
import { Badge, Button, Card, ErrorBox, Field, Loading, Modal, PageHeader, Table, useApi, useToast } from "../components/ui";
import { inr, num, unitLabel } from "../format";

const UNITS: Record<string, string[]> = { kg: ["kg", "g"], l: ["l", "ml"], pcs: ["pcs"], pkt: ["pkt"] };

export default function Boms() {
  const toast = useToast();
  const boms = useApi<any[]>("/boms");
  const items = useApi<any[]>("/items");
  const [form, setForm] = useState<any | null>(null);
  const canEdit = ["owner", "admin", "production"].includes(session.user!.role);
  if (boms.loading && !boms.data) return <Loading />;
  if (boms.error) return <ErrorBox error={boms.error} />;
  const materials = (items.data ?? []).filter((i) => i.item_type !== "FINISHED");
  const edit = (b: any) => setForm({ product_id: b.product_id, output_qty: String(Number(b.output_qty)), notes: "", lines: b.lines.map((l: any) => ({ item_id: l.item_id, qty: String(Number(l.qty)), uom: l.uom })) });
  const save = async () => {
    try { const b = await api("/boms", { body: form }); toast("success", `BOM v${b.version} saved for ${b.product}. Earlier versions are kept for history.`); setForm(null); boms.reload(); }
    catch (e: any) { toast("error", e.message); }
  };
  const setLine = (i: number, p: any) => setForm({ ...form, lines: form.lines.map((l: any, k: number) => (k === i ? { ...l, ...p } : l)) });
  return (
    <div>
      <PageHeader title="Bill of materials" subtitle="Standard quantity of each raw and packaging material per batch, and the expected packets per batch. Editing creates a new version." />
      <div className="grid gap-5">
        {boms.data!.map((b) => (
          <Card key={b.id} title={<span className="flex items-center gap-2">{b.product} <Badge tone={b.is_active ? "green" : "gray"}>v{b.version} {b.is_active ? "active" : "superseded"}</Badge></span>}
            actions={canEdit && b.is_active && <Button size="sm" variant="secondary" onClick={() => edit(b)}>New version</Button>} bodyClass="p-0">
            <div className="grid gap-4 border-b border-slate-100 p-4 text-sm sm:grid-cols-3">
              <div><p className="label">One batch yields</p><p className="text-lg font-bold text-navy-900" data-testid="bom-output">{num(b.output_qty)} packets</p></div>
              <div><p className="label">Standard material cost / batch</p><p className="text-lg font-bold text-navy-900">{inr(b.standard_material_cost)}</p><p className="text-xs text-slate-500">at current weighted-average rates</p></div>
              <div><p className="label">Standard material cost / packet</p><p className="text-lg font-bold text-navy-900">{inr(b.standard_material_cost_per_packet)}</p></div>
            </div>
            <Table testid={`bom-${b.product}`} rows={b.lines} cols={[
              { key: "item", label: "Material", render: (l) => <span className="font-medium">{l.item}</span> },
              { key: "item_type", label: "Type", render: (l) => <Badge tone={l.item_type === "RAW" ? "blue" : "gray"}>{l.item_type}</Badge> },
              { key: "qty", label: "Qty per batch", align: "right", render: (l) => `${num(l.qty)} ${unitLabel[l.uom]}` },
              { key: "per", label: "Per packet", align: "right", render: (l) => `${num(Number(l.stock_qty) / Number(b.output_qty), 4)} ${unitLabel[l.stock_uom]}` },
              { key: "current_rate", label: "Current rate", align: "right", render: (l) => `${inr(l.current_rate)} / ${unitLabel[l.stock_uom]}` },
              { key: "standard_cost", label: "Standard cost", align: "right", render: (l) => inr(l.standard_cost) },
            ]} />
            {b.notes && <p className="px-4 py-2 text-xs text-slate-500">{b.notes}</p>}
          </Card>
        ))}
      </div>
      <Modal wide open={!!form} title="New BOM version" onClose={() => setForm(null)} footer={<><Button variant="secondary" onClick={() => setForm(null)}>Cancel</Button><Button onClick={save}>Save as new version</Button></>}>
        {form && <>
          <div className="grid gap-3 sm:grid-cols-2">
            <Field label="Expected packets per batch"><input className="input" value={form.output_qty} onChange={(e) => setForm({ ...form, output_qty: e.target.value })} /></Field>
            <Field label="Change note"><input className="input" value={form.notes} onChange={(e) => setForm({ ...form, notes: e.target.value })} /></Field>
          </div>
          <div className="mt-4 space-y-2">
            {form.lines.map((l: any, i: number) => {
              const it = materials.find((m) => m.id === Number(l.item_id));
              return <div key={i} className="grid grid-cols-12 items-end gap-2">
                <div className="col-span-6"><Field label="Material"><select className="input" value={l.item_id} onChange={(e) => { const m = materials.find((x) => x.id === Number(e.target.value)); setLine(i, { item_id: Number(e.target.value), uom: m?.uom }); }}>{materials.map((m) => <option key={m.id} value={m.id}>{m.name}</option>)}</select></Field></div>
                <div className="col-span-3"><Field label="Qty"><input className="input" value={l.qty} onChange={(e) => setLine(i, { qty: e.target.value })} /></Field></div>
                <div className="col-span-2"><Field label="Unit"><select className="input" value={l.uom} onChange={(e) => setLine(i, { uom: e.target.value })}>{(UNITS[it?.uom] ?? [l.uom]).map((u: string) => <option key={u}>{u}</option>)}</select></Field></div>
                <div className="col-span-1 pb-1"><Button variant="ghost" onClick={() => setForm({ ...form, lines: form.lines.filter((_: any, k: number) => k !== i) })}><Trash2 size={15} /></Button></div>
              </div>;
            })}
            <Button size="sm" variant="ghost" onClick={() => setForm({ ...form, lines: [...form.lines, { item_id: materials[0]?.id, qty: "", uom: materials[0]?.uom }] })}><Plus size={14} />Add material</Button>
          </div>
        </>}
      </Modal>
    </div>
  );
}
