import { useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { IndianRupee, Plus } from "lucide-react";
import { api, session } from "../api";
import { Button, Card, ErrorBox, Field, Loading, Modal, PageHeader, Stat, StatusBadge, Table, useApi, useToast } from "../components/ui";
import { dt, inr } from "../format";

export default function Receivables() {
  const toast = useToast();
  const [params, setParams] = useSearchParams();
  const selected = params.get("customer");
  const ageing = useApi<any[]>("/receivables");
  const payments = useApi<any[]>("/payments");
  const statement = useApi<any>(selected ? `/receivables/${selected}` : null, [selected]);
  const customers = useApi<any[]>("/customers");
  const [form, setForm] = useState<any | null>(null);
  const [busy, setBusy] = useState(false);
  const canAct = ["admin", "owner"].includes(session.user!.role);
  if (ageing.loading && !ageing.data) return <Loading />;
  if (ageing.error) return <ErrorBox error={ageing.error} />;
  const total = ageing.data!.reduce((s, r) => s + Number(r.outstanding), 0);
  const overdue = ageing.data!.reduce((s, r) => s + Number(r.overdue), 0);
  const save = async () => {
    setBusy(true);
    try {
      const p = await api("/payments", { body: { ...form, customer_id: Number(form.customer_id), invoice_id: form.invoice_id ? Number(form.invoice_id) : null } });
      toast("success", `Receipt ${p.number} for ${inr(p.amount)} recorded. ${p.customer} now owes ${inr(p.customer_outstanding)}.`);
      setForm(null); ageing.reload(); payments.reload(); statement.reload();
    } catch (e: any) { toast("error", e.message); } finally { setBusy(false); }
  };
  return (
    <div>
      <PageHeader title="Payments & receivables" subtitle="Outstanding = invoices − credit notes − receipts. Receipts are matched to the named invoice, otherwise oldest first."
        actions={canAct && <Button onClick={() => setForm({ customer_id: selected ?? "", amount: "", mode: "UPI", reference: "", invoice_id: "" })} data-testid="record-payment"><Plus size={15} />Record payment</Button>} />
      <div className="mb-5 grid grid-cols-2 gap-4 lg:grid-cols-4">
        <Stat label="Total outstanding" value={inr(total)} icon={<IndianRupee size={16} />} tone="red" />
        <Stat label="Past due date" value={inr(overdue)} tone="amber" />
        <Stat label="Receipts recorded" value={payments.data?.length ?? "–"} tone="teal" />
        <Stat label="Customers with dues" value={ageing.data!.filter((r) => Number(r.outstanding) > 0).length} />
      </div>
      <Card title="Outstanding by customer with ageing" bodyClass="p-0">
        <Table testid="ageing" rows={ageing.data!.map((r) => ({ ...r, id: r.customer_id }))} onRow={(r) => setParams({ customer: String(r.customer_id) })} cols={[
          { key: "customer", label: "Customer", render: (r) => <span className="font-semibold text-brand-600">{r.customer}</span> },
          { key: "invoiced", label: "Invoiced", align: "right", render: (r) => inr(r.invoiced) },
          { key: "received", label: "Received", align: "right", render: (r) => inr(r.received) },
          { key: "credited", label: "Credit notes", align: "right", render: (r) => inr(r.credited) },
          { key: "outstanding", label: "Outstanding", align: "right", render: (r) => <b>{inr(r.outstanding)}</b> },
          { key: "a0", label: "0–30 d", align: "right", render: (r) => inr(r["age_0-30"]) },
          { key: "a1", label: "31–60 d", align: "right", render: (r) => inr(r["age_31-60"]) },
          { key: "a2", label: "61–90 d", align: "right", render: (r) => inr(r["age_61-90"]) },
          { key: "a3", label: "90+ d", align: "right", render: (r) => inr(r["age_90+"]) },
          { key: "overdue", label: "Past due", align: "right", render: (r) => <span className={Number(r.overdue) > 0 ? "font-semibold text-red-600" : ""}>{inr(r.overdue)}</span> },
        ]} />
      </Card>
      {selected && statement.data && (
        <Card title={`Statement: ${statement.data.customer.name}`} className="mt-5" actions={<Button size="sm" variant="ghost" onClick={() => setParams({})}>Close</Button>} bodyClass="p-0">
          <Table rows={statement.data.invoices} cols={[
            { key: "number", label: "Invoice", render: (r) => <Link className="text-brand-600" to={`/invoices/${r.id}`}>{r.number}</Link> },
            { key: "date", label: "Date", render: (r) => dt(r.date) }, { key: "due_date", label: "Due", render: (r) => dt(r.due_date) },
            { key: "total", label: "Total", align: "right", render: (r) => inr(r.total) }, { key: "paid", label: "Paid", align: "right", render: (r) => inr(r.paid) },
            { key: "balance", label: "Balance", align: "right", render: (r) => <b>{inr(r.balance)}</b> }, { key: "status", label: "", render: (r) => <StatusBadge s={r.status} /> },
          ]} />
        </Card>
      )}
      <Card title="Receipts" className="mt-5" bodyClass="p-0">
        <Table rows={payments.data ?? []} empty="No payments recorded" cols={[
          { key: "number", label: "Receipt" }, { key: "date", label: "Date", render: (r) => dt(r.date) }, { key: "customer", label: "Customer" },
          { key: "mode", label: "Mode" }, { key: "reference", label: "Reference" },
          { key: "amount", label: "Amount", align: "right", render: (r) => <b>{inr(r.amount)}</b> },
          { key: "allocations", label: "Applied to", render: (r) => r.allocations.map((a: any) => `${a.invoice}: ${inr(a.amount)}`).join(", ") || "On account" },
        ]} />
      </Card>
      <Modal open={!!form} title="Record payment received" onClose={() => setForm(null)} footer={<><Button variant="secondary" onClick={() => setForm(null)}>Cancel</Button><Button busy={busy} disabled={!form?.customer_id || !form?.amount} onClick={save} data-testid="save-payment">Save receipt</Button></>}>
        {form && <div className="grid gap-3 sm:grid-cols-2">
          <Field label="Customer"><select className="input" data-testid="pay-customer" value={form.customer_id} onChange={(e) => setForm({ ...form, customer_id: e.target.value })}>
            <option value="">Select…</option>{customers.data?.map((c) => <option key={c.id} value={c.id}>{c.name} (due {inr(c.outstanding)})</option>)}</select></Field>
          <Field label="Amount (₹)"><input className="input" inputMode="decimal" data-testid="pay-amount" value={form.amount} onChange={(e) => setForm({ ...form, amount: e.target.value })} /></Field>
          <Field label="Mode"><select className="input" value={form.mode} onChange={(e) => setForm({ ...form, mode: e.target.value })}>{["UPI", "NEFT", "CASH", "CHEQUE"].map((m) => <option key={m}>{m}</option>)}</select></Field>
          <Field label="Reference"><input className="input" value={form.reference} onChange={(e) => setForm({ ...form, reference: e.target.value })} placeholder="UTR / cheque no." /></Field>
        </div>}
      </Modal>
    </div>
  );
}
