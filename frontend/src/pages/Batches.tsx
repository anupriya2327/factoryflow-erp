import { Link, useNavigate, useParams } from "react-router-dom";
import { ArrowRight, Factory, Package, Truck } from "lucide-react";
import { Badge, Card, ErrorBox, Loading, PageHeader, Stat, StatusBadge, Table, useApi } from "../components/ui";
import { dt, inr, num, pct, unitLabel } from "../format";

export function Batches() {
  const { data, error, loading } = useApi<any[]>("/batches");
  const nav = useNavigate();
  return (
    <div>
      <PageHeader title="Batch traceability" subtitle="Every finished-goods batch with its expiry, the run that made it and where it was dispatched. Dispatch picks the earliest expiry first." />
      <Card bodyClass="p-0">
        {loading && !data ? <Loading /> : error ? <div className="p-4"><ErrorBox error={error} /></div> : (
          <Table testid="batches" rows={data!} onRow={(r) => nav(`/batches/${r.id}`)} cols={[
            { key: "batch_no", label: "Batch", render: (r) => <span className="font-semibold text-brand-600">{r.batch_no}</span> },
            { key: "product", label: "Product" }, { key: "mfg_date", label: "Made", render: (r) => dt(r.mfg_date) },
            { key: "expiry_date", label: "Expiry", render: (r) => dt(r.expiry_date) },
            { key: "qty_produced", label: "Produced", align: "right", render: (r) => num(r.qty_produced) },
            { key: "balance", label: "In stock", align: "right", render: (r) => <b>{num(r.balance)}</b> },
            { key: "days_to_expiry", label: "Shelf life left", render: (r) => <Badge tone={r.days_to_expiry <= 15 ? "red" : r.days_to_expiry <= 30 ? "amber" : "green"}>{r.days_to_expiry} days</Badge> },
            { key: "src", label: "Source", render: (r) => (r.run_id ? "Production run" : "Opening stock") },
          ]} />
        )}
      </Card>
    </div>
  );
}

export function BatchDetail() {
  const { id } = useParams();
  const { data: b, error, loading } = useApi<any>(`/batches/${id}`, [id]);
  if (loading && !b) return <Loading />;
  if (error) return <ErrorBox error={error} />;
  const r = b.run;
  return (
    <div>
      <PageHeader title={`Batch ${b.batch_no}`} subtitle={<>{b.product} · made {dt(b.mfg_date)} · expires {dt(b.expiry_date)}</>} />
      <div className="mb-5 flex flex-wrap items-center gap-2 text-sm" data-testid="trace-chain">
        <span className="flex items-center gap-1.5 rounded-lg bg-white px-3 py-2 shadow-card"><Package size={15} className="text-brand-500" />Raw & packaging issued</span><ArrowRight size={16} className="text-slate-400" />
        <span className="flex items-center gap-1.5 rounded-lg bg-white px-3 py-2 shadow-card"><Factory size={15} className="text-teal-500" />{r ? `Run ${r.batch_no}` : "Opening stock"}</span><ArrowRight size={16} className="text-slate-400" />
        <span className="flex items-center gap-1.5 rounded-lg bg-white px-3 py-2 shadow-card"><Package size={15} className="text-navy-700" />{num(b.qty_produced)} packets</span><ArrowRight size={16} className="text-slate-400" />
        <span className="flex items-center gap-1.5 rounded-lg bg-white px-3 py-2 shadow-card"><Truck size={15} className="text-amber-500" />{b.dispatches.length} dispatch(es) · {num(b.balance)} in stock</span>
      </div>
      {r && (
        <div className="mb-5 grid grid-cols-2 gap-4 xl:grid-cols-5">
          <Stat label="BOM version" value={`v${r.bom_version}`} /><Stat label="Operator" value={<span className="text-base">{r.operator}</span>} />
          <Stat label="Output vs expected" value={`${num(r.actual_output)} / ${num(r.expected_output)}`} sub={<span className={r.yield_flagged ? "text-red-600" : ""}>{pct(r.yield_variance_pct)} yield variance</span>} />
          <Stat label="Production cost" value={inr(r.cost?.total_cost)} sub={`${inr(r.cost?.cost_per_packet_rounded)} per packet`} tone="navy" />
          <Stat label="Wastage" value={`${num(r.consumptions.reduce((s: number, c: any) => s + Number(c.damaged_qty), 0))} items`} sub="damaged packaging" tone="amber" />
        </div>
      )}
      <div className="grid gap-5 xl:grid-cols-2">
        {r && <Card title={<Link to={`/production/runs/${r.id}`} className="text-brand-600">Materials consumed by run {r.batch_no} →</Link>} bodyClass="p-0">
          <Table rows={r.consumptions.map((c: any) => ({ ...c, id: c.item_id }))} cols={[
            { key: "item", label: "Material" }, { key: "actual_qty", label: "Issued", align: "right", render: (c) => `${num(c.actual_qty)} ${unitLabel[c.uom]}` },
            { key: "damaged_qty", label: "Damaged", align: "right", render: (c) => num(c.damaged_qty) }, { key: "value", label: "Value", align: "right", render: (c) => inr(c.value) },
            { key: "flag", label: "", render: (c) => <StatusBadge s={c.flag} /> },
          ]} />
        </Card>}
        <Card title="Dispatched to" bodyClass="p-0">
          <Table testid="batch-dispatches" rows={b.dispatches.map((d: any, i: number) => ({ ...d, id: i }))} empty="Not dispatched yet" cols={[
            { key: "dispatch", label: "Dispatch" }, { key: "date", label: "Date", render: (d) => dt(d.date) },
            { key: "invoice", label: "Invoice", render: (d) => <Link className="text-brand-600" to={`/invoices/${d.invoice_id}`}>{d.invoice}</Link> },
            { key: "customer", label: "Customer" }, { key: "qty", label: "Packets", align: "right", render: (d) => num(d.qty) },
          ]} />
        </Card>
        <Card title="Batch stock movements" className="xl:col-span-2" bodyClass="p-0">
          <Table rows={b.movements} cols={[
            { key: "date", label: "Date", render: (m) => dt(m.date) }, { key: "movement_type", label: "Type" }, { key: "source_ref", label: "Source document" },
            { key: "qty", label: "Qty", align: "right", render: (m) => `${Number(m.qty) > 0 ? "+" : ""}${num(m.qty)}` }, { key: "value", label: "Value", align: "right", render: (m) => inr(m.value) }, { key: "remarks", label: "Remarks" },
          ]} />
        </Card>
      </div>
    </div>
  );
}
