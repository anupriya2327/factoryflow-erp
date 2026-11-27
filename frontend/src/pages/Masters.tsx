import { useState } from "react";
import { Plus } from "lucide-react";
import { api } from "../api";
import { Badge, Button, Card, Field, Loading, Modal, PageHeader, Table, useApi, useToast } from "../components/ui";
import { inr, num, unitLabel } from "../format";

const STATES: Record<string, string> = { "33": "Tamil Nadu", "29": "Karnataka", "32": "Kerala", "36": "Telangana", "37": "Andhra Pradesh", "34": "Puducherry" };

export default function Masters() {
  const toast = useToast();
  const [tab, setTab] = useState<"items" | "customers" | "suppliers">("items");
  const items = useApi<any[]>("/items");
  const customers = useApi<any[]>("/customers");
  const suppliers = useApi<any[]>("/suppliers");
  const salesmen = useApi<any[]>("/salesmen");
  const [form, setForm] = useState<any | null>(null);
  const save = async () => {
    try {
      if (tab === "items") await api("/items", { body: form });
      if (tab === "customers") await api("/customers", { body: { ...form, state_name: STATES[form.state_code], salesman_id: form.salesman_id ? Number(form.salesman_id) : null } });
      if (tab === "suppliers") await api("/suppliers", { body: form });
      toast("success", "Saved"); setForm(null); items.reload(); customers.reload(); suppliers.reload();
    } catch (e: any) { toast("error", e.message); }
  };
  const blank = { items: { code: "", name: "", item_type: "RAW", uom: "kg", reorder_level: "0", gst_rate: "0" },
    customers: { code: "", name: "", customer_type: "RETAILER", gstin: "", state_code: "33", phone: "", credit_days: 30, credit_limit: "0", salesman_id: "" },
    suppliers: { code: "", name: "", gstin: "", state_code: "33", phone: "" } }[tab];
  return (
    <div>
      <PageHeader title="Masters" subtitle="Products, materials, customers and suppliers. Changes are recorded in the audit trail."
        actions={<Button onClick={() => setForm({ ...blank })}><Plus size={15} />Add {tab.slice(0, -1)}</Button>} />
      <div className="mb-3 flex gap-1 rounded-lg bg-white p-1 ring-1 ring-slate-200">
        {(["items", "customers", "suppliers"] as const).map((t) => <button key={t} onClick={() => setTab(t)} className={`rounded-md px-3 py-1.5 text-sm font-medium capitalize ${tab === t ? "bg-navy-900 text-white" : "text-slate-600"}`}>{t === "items" ? "Products & materials" : t}</button>)}
      </div>
      <Card bodyClass="p-0">
        {tab === "items" && (items.data ? <Table rows={items.data} cols={[
          { key: "code", label: "Code" }, { key: "name", label: "Name", render: (r) => <b>{r.name}</b> }, { key: "item_type", label: "Type", render: (r) => <Badge tone={r.item_type === "FINISHED" ? "navy" : r.item_type === "RAW" ? "blue" : "gray"}>{r.item_type}</Badge> },
          { key: "uom", label: "Stock unit", render: (r) => unitLabel[r.uom] }, { key: "reorder_level", label: "Reorder at", align: "right", render: (r) => num(r.reorder_level) },
          { key: "selling_price", label: "Price", align: "right", render: (r) => (r.selling_price ? inr(r.selling_price) : "–") }, { key: "hsn_code", label: "HSN" },
          { key: "gst_rate", label: "GST", align: "right", render: (r) => `${num(r.gst_rate)}%` }, { key: "units_per_carton", label: "Pkts/carton", align: "right" },
          { key: "shelf_life_days", label: "Shelf life", align: "right", render: (r) => (r.shelf_life_days ? `${r.shelf_life_days} d` : "–") },
        ]} /> : <Loading />)}
        {tab === "customers" && (customers.data ? <Table rows={customers.data} cols={[
          { key: "code", label: "Code" }, { key: "name", label: "Name", render: (r) => <b>{r.name}</b> }, { key: "customer_type", label: "Type" }, { key: "gstin", label: "GSTIN" },
          { key: "state_name", label: "State", render: (r) => `${r.state_name} (${r.state_code})` }, { key: "credit_days", label: "Credit days", align: "right" },
          { key: "credit_limit", label: "Credit limit", align: "right", render: (r) => inr(r.credit_limit) }, { key: "outstanding", label: "Outstanding", align: "right", render: (r) => inr(r.outstanding) },
          { key: "salesman_id", label: "Salesman", render: (r) => salesmen.data?.find((s) => s.id === r.salesman_id)?.full_name ?? "–" },
        ]} /> : <Loading />)}
        {tab === "suppliers" && (suppliers.data ? <Table rows={suppliers.data} cols={[
          { key: "code", label: "Code" }, { key: "name", label: "Name", render: (r) => <b>{r.name}</b> }, { key: "gstin", label: "GSTIN" }, { key: "state_code", label: "State" }, { key: "phone", label: "Phone" },
        ]} /> : <Loading />)}
      </Card>
      <Modal open={!!form} title={`Add ${tab.slice(0, -1)}`} onClose={() => setForm(null)} footer={<><Button variant="secondary" onClick={() => setForm(null)}>Cancel</Button><Button onClick={save}>Save</Button></>}>
        {form && <div className="grid gap-3 sm:grid-cols-2">
          <Field label="Code"><input className="input" value={form.code} onChange={(e) => setForm({ ...form, code: e.target.value })} /></Field>
          <Field label="Name"><input className="input" value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} /></Field>
          {tab === "items" && <>
            <Field label="Type"><select className="input" value={form.item_type} onChange={(e) => setForm({ ...form, item_type: e.target.value, uom: e.target.value === "FINISHED" ? "pkt" : form.uom })}><option>RAW</option><option>PACKAGING</option><option>FINISHED</option></select></Field>
            <Field label="Stock unit"><select className="input" value={form.uom} onChange={(e) => setForm({ ...form, uom: e.target.value })}>{["kg", "l", "pcs", "pkt"].map((u) => <option key={u}>{u}</option>)}</select></Field>
            <Field label="Reorder level"><input className="input" value={form.reorder_level} onChange={(e) => setForm({ ...form, reorder_level: e.target.value })} /></Field>
            {form.item_type === "FINISHED" && <>
              <Field label="Selling price (₹, before GST)"><input className="input" value={form.selling_price ?? ""} onChange={(e) => setForm({ ...form, selling_price: e.target.value })} /></Field>
              <Field label="GST %"><input className="input" value={form.gst_rate} onChange={(e) => setForm({ ...form, gst_rate: e.target.value })} /></Field>
              <Field label="HSN"><input className="input" value={form.hsn_code ?? ""} onChange={(e) => setForm({ ...form, hsn_code: e.target.value })} /></Field>
              <Field label="Packets per carton"><input className="input" value={form.units_per_carton ?? ""} onChange={(e) => setForm({ ...form, units_per_carton: Number(e.target.value) || null })} /></Field>
              <Field label="Shelf life (days)"><input className="input" value={form.shelf_life_days ?? ""} onChange={(e) => setForm({ ...form, shelf_life_days: Number(e.target.value) || null })} /></Field>
            </>}
          </>}
          {tab !== "items" && <>
            <Field label="GSTIN"><input className="input" value={form.gstin} onChange={(e) => setForm({ ...form, gstin: e.target.value })} /></Field>
            <Field label="State"><select className="input" value={form.state_code} onChange={(e) => setForm({ ...form, state_code: e.target.value })}>{Object.entries(STATES).map(([k, v]) => <option key={k} value={k}>{v} ({k})</option>)}</select></Field>
            <Field label="Phone"><input className="input" value={form.phone} onChange={(e) => setForm({ ...form, phone: e.target.value })} /></Field>
          </>}
          {tab === "customers" && <>
            <Field label="Type"><select className="input" value={form.customer_type} onChange={(e) => setForm({ ...form, customer_type: e.target.value })}><option>RETAILER</option><option>DISTRIBUTOR</option></select></Field>
            <Field label="Credit days"><input className="input" value={form.credit_days} onChange={(e) => setForm({ ...form, credit_days: Number(e.target.value) || 0 })} /></Field>
            <Field label="Credit limit (₹)"><input className="input" value={form.credit_limit} onChange={(e) => setForm({ ...form, credit_limit: e.target.value })} /></Field>
            <Field label="Salesman"><select className="input" value={form.salesman_id} onChange={(e) => setForm({ ...form, salesman_id: e.target.value })}><option value="">Unassigned</option>{salesmen.data?.map((s) => <option key={s.id} value={s.id}>{s.full_name}</option>)}</select></Field>
          </>}
        </div>}
      </Modal>
    </div>
  );
}
