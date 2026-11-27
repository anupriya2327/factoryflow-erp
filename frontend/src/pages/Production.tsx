import { useEffect, useMemo, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { AlertTriangle, CheckCircle2, Factory, Layers, Play, Plus, Timer } from "lucide-react";
import { api, session } from "../api";
import { Badge, Button, Card, ErrorBox, Field, Loading, PageHeader, Stat, StatusBadge, Table, useApi, useToast } from "../components/ui";
import { dt, inr, num, pct, today, unitLabel } from "../format";

const canWrite = () => ["owner", "admin", "production"].includes(session.user!.role);

export function ProductionRuns() {
  const { data, error, loading } = useApi<any[]>("/production/runs");
  const plan = useApi<any[]>("/production/planning");
  const nav = useNavigate();
  return (
    <div>
      <PageHeader title="Production runs" subtitle="Materials are issued against the BOM; output and variances are recorded when the batch is packed."
        actions={canWrite() && <Link to="/production/new"><Button data-testid="new-run"><Plus size={15} />Start production run</Button></Link>} />
      {plan.data && plan.data.some((p) => p.batches_to_make > 0) && (
        <div className="mb-4 flex items-center gap-3 rounded-xl border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-900">
          <Factory size={18} />{plan.data.filter((p) => p.batches_to_make > 0).map((p) => <span key={p.item_id}>To fulfil pending orders, make <b>{p.batches_to_make} batch(es) of {p.product}</b> (short {num(p.shortage)} packets).</span>)}
        </div>
      )}
      <Card bodyClass="p-0">
        {loading && !data ? <Loading /> : error ? <div className="p-4"><ErrorBox error={error} /></div> : (
          <Table rows={data!} onRow={(r) => nav(`/production/runs/${r.id}`)} empty="No production runs yet" cols={[
            { key: "batch_no", label: "Batch", render: (r) => <span className="font-semibold text-brand-600">{r.batch_no}</span> },
            { key: "date", label: "Date", render: (r) => dt(r.date) },
            { key: "product", label: "Product" },
            { key: "bom_version", label: "BOM", render: (r) => `v${r.bom_version}` },
            { key: "expected_output", label: "Expected", align: "right", render: (r) => num(r.expected_output) },
            { key: "actual_output", label: "Actual", align: "right", render: (r) => (r.status === "IN_PROGRESS" ? "–" : num(r.actual_output)) },
            { key: "yield", label: "Yield var.", align: "right", render: (r) => r.status === "IN_PROGRESS" ? "–" : <span className={r.yield_flagged ? "font-semibold text-red-600" : ""}>{pct(r.yield_variance_pct)}</span> },
            { key: "material_cost", label: "Material", align: "right", render: (r) => inr(r.material_cost) },
            { key: "cpp", label: "Cost / pkt", align: "right", render: (r) => r.cost ? inr(r.cost.cost_per_packet_rounded) : "–" },
            { key: "flags", label: "Flags", render: (r) => (r.flags ? <Badge tone="red">{r.flags} flagged</Badge> : r.status === "COMPLETED" ? <Badge tone="green">OK</Badge> : "–") },
            { key: "status", label: "Status", render: (r) => <StatusBadge s={r.status} /> },
          ]} />
        )}
      </Card>
    </div>
  );
}

// ------------------------------------------------------------------ start a run (issue raw materials)
export function NewRun() {
  const nav = useNavigate();
  const toast = useToast();
  const products = useApi<any[]>("/items?type=FINISHED");
  const [productId, setProductId] = useState<number | null>(null);
  const [batches, setBatches] = useState("1");
  const plan = useApi<any>(productId && Number(batches) > 0 ? `/production/plan?product_id=${productId}&batches=${batches}` : null, [productId, batches]);
  const [issue, setIssue] = useState<Record<number, string>>({});
  const [busy, setBusy] = useState(false);
  useEffect(() => { if (products.data?.length && !productId) setProductId(products.data[0].id); }, [products.data, productId]);
  useEffect(() => {
    if (plan.data) setIssue(Object.fromEntries(plan.data.lines.filter((l: any) => l.item_type === "RAW").map((l: any) => [l.item_id, String(Number(l.planned_qty))])));
  }, [plan.data]);
  const save = async () => {
    setBusy(true);
    try {
      const r = await api("/production/runs/start", { body: { product_id: productId, batches, date: today(),
        issues: Object.entries(issue).map(([item_id, q]) => ({ item_id: Number(item_id), used_qty: q || "0" })) } });
      toast("success", `Run ${r.batch_no} started: raw materials issued from stock`);
      nav(`/production/runs/${r.id}`);
    } catch (e: any) { toast("error", e.message); } finally { setBusy(false); }
  };
  return (
    <div>
      <PageHeader title="Start production run" subtitle="Step 1 of 2: issue raw materials to the floor. Planned quantities come from the active BOM; enter what was actually issued." />
      <Card>
        <div className="grid gap-4 sm:grid-cols-3">
          <Field label="Product"><select className="input" data-testid="run-product" value={productId ?? ""} onChange={(e) => setProductId(Number(e.target.value))}>
            {products.data?.map((p) => <option key={p.id} value={p.id}>{p.name}</option>)}</select></Field>
          <Field label="Number of batches"><input className="input" inputMode="decimal" value={batches} onChange={(e) => setBatches(e.target.value)} /></Field>
          <Field label="Expected output (from BOM)"><div className="input bg-slate-50 font-semibold" data-testid="expected-output">{plan.data ? `${num(plan.data.expected_output)} packets` : "–"}</div></Field>
        </div>
      </Card>
      {plan.data && (
        <Card title={`Materials per BOM v${plan.data.bom_version}`} className="mt-5" bodyClass="p-0">
          <table className="min-w-full">
            <thead><tr>{["Material", "Type", "On hand", "Planned (BOM × batches)", "Actually issued now", "Variance"].map((h) => <th key={h} className="th">{h}</th>)}</tr></thead>
            <tbody>
              {plan.data.lines.map((l: any) => {
                const raw = l.item_type === "RAW";
                const v = raw && issue[l.item_id] !== undefined ? (Number(issue[l.item_id]) - Number(l.planned_qty)) / Number(l.planned_qty) * 100 : null;
                return (
                  <tr key={l.item_id}>
                    <td className="td font-medium">{l.item}</td>
                    <td className="td"><Badge tone={raw ? "blue" : "gray"}>{l.item_type}</Badge></td>
                    <td className="td num">{num(l.on_hand)} {unitLabel[l.uom]}</td>
                    <td className="td num">{num(l.planned_qty)} {unitLabel[l.uom]}</td>
                    <td className="td">{raw ? <div className="flex items-center gap-2"><input className="input w-28 text-right" data-testid={`issue-${l.item}`} value={issue[l.item_id] ?? ""} onChange={(e) => setIssue({ ...issue, [l.item_id]: e.target.value })} /><span className="text-xs text-slate-500">{unitLabel[l.uom]}</span></div>
                      : <span className="text-xs text-slate-500">issued at packing (step 2)</span>}</td>
                    <td className="td num">{v === null ? "–" : <span className={Math.abs(v) > 3 ? "font-semibold text-red-600" : "text-teal-700"}>{pct(v)}</span>}</td>
                  </tr>
                );
              })}
            </tbody>
          </table>
          <div className="flex justify-end gap-2 border-t border-slate-100 p-4"><Button busy={busy} onClick={save} data-testid="start-run"><Play size={15} />Issue materials & start run</Button></div>
        </Card>
      )}
    </div>
  );
}

// ------------------------------------------------------------------ run detail: complete + variance + cost
export function RunDetail() {
  const { id } = useParams();
  const toast = useToast();
  const { data: r, error, loading, reload } = useApi<any>(`/production/runs/${id}`, [id]);
  const [output, setOutput] = useState("");
  const [pack, setPack] = useState<Record<number, { used: string; damaged: string }>>({});
  const [oh, setOh] = useState({ category: "LABOUR", amount: "" });
  const [busy, setBusy] = useState<string | null>(null);
  const packaging = useMemo(() => (r?.consumptions ?? []).filter((c: any) => c.item_type === "PACKAGING"), [r]);
  useEffect(() => {
    if (r?.status === "IN_PROGRESS") {
      setOutput(String(Number(r.expected_output)));
      setPack(Object.fromEntries(packaging.map((c: any) => [c.item_id, { used: String(Number(c.planned_qty)), damaged: "0" }])));
    }
  }, [r, packaging]);
  if (loading && !r) return <Loading />;
  if (error) return <ErrorBox error={error} retry={reload} />;
  const complete = async () => {
    setBusy("complete");
    try {
      const res = await api(`/production/runs/${r.id}/complete`, { body: { actual_output: output, issues: Object.entries(pack).map(([item_id, v]) => ({ item_id: Number(item_id), used_qty: v.used || "0", damaged_qty: v.damaged || "0" })) } });
      toast(res.flags ? "info" : "success", `Run completed: ${num(res.actual_output)} packets added to finished goods${res.flags ? `, ${res.flags} variance(s) flagged` : ""}`);
      reload();
    } catch (e: any) { toast("error", e.message); } finally { setBusy(null); }
  };
  const addOverhead = async () => {
    setBusy("oh");
    try { await api("/production/overheads", { body: { ...oh, run_id: r.id } }); toast("success", `${oh.category === "LABOUR" ? "Labour" : oh.category === "GAS_POWER" ? "Gas/power" : "Overhead"} of ${inr(oh.amount)} charged to ${r.batch_no}`); setOh({ ...oh, amount: "" }); reload(); }
    catch (e: any) { toast("error", e.message); } finally { setBusy(null); }
  };
  const c = r.cost;
  return (
    <div>
      <PageHeader title={`Production run ${r.batch_no}`} subtitle={<>{r.product} · BOM v{r.bom_version} · {num(r.batches)} batch(es) · {dt(r.date)} · operator {r.operator}</>}
        actions={<><StatusBadge s={r.status} />{r.batch_id && <Link to={`/batches/${r.batch_id}`}><Button variant="secondary"><Layers size={15} />Batch traceability</Button></Link>}</>} />
      {r.status === "COMPLETED" && (
        <div className="mb-5 grid grid-cols-2 gap-4 xl:grid-cols-4">
          <Stat label="Expected → actual output" value={`${num(r.expected_output)} → ${num(r.actual_output)}`} sub="good packets" icon={<Factory size={16} />} tone="teal" />
          <Stat label="Yield variance" value={<span className={r.yield_flagged ? "text-red-600" : "text-teal-600"} data-testid="yield-variance">{pct(r.yield_variance_pct)}</span>}
            sub={r.yield_flagged ? <span className="flex items-center gap-1 font-semibold text-red-600"><AlertTriangle size={12} />Flagged: beyond ±3% tolerance</span> : "Within tolerance"} icon={<AlertTriangle size={16} />} tone={r.yield_flagged ? "red" : "teal"} />
          <Stat label="Material cost" value={inr(r.material_cost)} sub="issues at weighted-average cost" tone="navy" />
          <Stat label="Cost per packet" value={<span data-testid="cost-per-packet">{inr(c?.cost_per_packet_rounded)}</span>} sub={c && <>Total {inr(c.total_cost)} ÷ {num(c.good_output)} · margin {inr(c.margin_per_packet)} ({num(c.margin_pct, 2)}%)</>} tone="brand" />
        </div>
      )}
      <Card title="Planned vs actual consumption" bodyClass="p-0">
        <Table testid="consumption" rows={r.consumptions.map((x: any) => ({ ...x, id: x.item_id }))} cols={[
          { key: "item", label: "Material", render: (x) => <span className="font-medium">{x.item}</span> },
          { key: "planned_qty", label: "Planned", align: "right", render: (x) => `${num(x.planned_qty)} ${unitLabel[x.uom]}` },
          { key: "actual_qty", label: "Actual issued", align: "right", render: (x) => `${num(x.actual_qty)} ${unitLabel[x.uom]}` },
          { key: "damaged_qty", label: "of which damaged", align: "right", render: (x) => (Number(x.damaged_qty) ? <span className="text-amber-700">{num(x.damaged_qty)}</span> : "–") },
          { key: "variance_qty", label: "Variance", align: "right", render: (x) => (r.status === "COMPLETED" ? num(x.variance_qty) : "–") },
          { key: "variance_pct", label: "Variance %", align: "right", render: (x) => (r.status === "COMPLETED" ? <span className={x.flag !== "OK" ? "font-semibold " + (x.flag === "EXCESS" ? "text-red-600" : "text-amber-700") : ""}>{pct(x.variance_pct)}</span> : "–") },
          { key: "flag", label: "Flag", render: (x) => (r.status === "COMPLETED" ? <StatusBadge s={x.flag} /> : "–") },
          { key: "rate", label: "WAC rate", align: "right", render: (x) => inr(x.rate) },
          { key: "value", label: "Value", align: "right", render: (x) => inr(x.value) },
        ]} />
        <p className="px-4 py-2 text-xs text-slate-500">Variance % = (actual − planned) ÷ planned × 100. EXCESS above +3% and UNDER below −3% are flagged. UNDER on cartons follows from the lower output.</p>
      </Card>

      {r.status === "IN_PROGRESS" && canWrite() && (
        <Card title={<span className="flex items-center gap-2"><Timer size={16} className="text-amber-500" />Step 2: record packing and output</span>} className="mt-5">
          <div className="grid gap-4 md:grid-cols-3">
            <Field label="Good packets produced" hint={`Expected ${num(r.expected_output)} from the BOM`}><input className="input text-lg font-bold" data-testid="actual-output" value={output} onChange={(e) => setOutput(e.target.value)} /></Field>
            {packaging.map((p: any) => (
              <div key={p.item_id} className="grid grid-cols-2 gap-2">
                <Field label={`${p.item}: used`}><input className="input" data-testid={`used-${p.item}`} value={pack[p.item_id]?.used ?? ""} onChange={(e) => setPack({ ...pack, [p.item_id]: { ...pack[p.item_id], used: e.target.value } })} /></Field>
                <Field label="damaged"><input className="input" data-testid={`damaged-${p.item}`} value={pack[p.item_id]?.damaged ?? ""} onChange={(e) => setPack({ ...pack, [p.item_id]: { ...pack[p.item_id], damaged: e.target.value } })} /></Field>
              </div>
            ))}
          </div>
          <div className="mt-4 flex justify-end"><Button variant="teal" busy={busy === "complete"} onClick={complete} data-testid="complete-run"><CheckCircle2 size={15} />Complete run & add to finished goods</Button></div>
        </Card>
      )}

      {r.status === "COMPLETED" && (
        <div className="mt-5 grid gap-5 xl:grid-cols-2">
          <Card title="Run cost build-up">
            {c && <div className="space-y-1.5 text-sm" data-testid="cost-buildup">
              <L k="Materials (weighted average)" v={inr(c.material_cost)} /><L k="Labour" v={inr(c.labour)} /><L k="Gas / power" v={inr(c.gas_power)} />
              <L k="Other" v={inr(c.other)} /><L k="Allocated monthly overheads" v={inr(c.allocated_monthly_overhead)} />
              <div className="flex justify-between border-t border-slate-200 pt-2 font-semibold"><span>Total production cost</span><span className="num">{inr(c.total_cost)}</span></div>
              <L k="Good packets" v={num(c.good_output)} />
              <div className="flex justify-between text-base font-bold text-navy-900"><span>Cost per packet</span><span className="num">{inr(c.cost_per_packet_rounded)}</span></div>
              <L k="Selling price (before GST)" v={inr(c.selling_price)} /><L k="Margin per packet" v={`${inr(c.margin_per_packet)} (${num(c.margin_pct, 2)}%)`} />
            </div>}
            {canWrite() && <div className="mt-4 flex flex-wrap items-end gap-2 border-t border-slate-100 pt-4">
              <Field label="Overhead"><select className="input" data-testid="oh-category" value={oh.category} onChange={(e) => setOh({ ...oh, category: e.target.value })}><option value="LABOUR">Labour</option><option value="GAS_POWER">Gas / power</option><option value="OTHER">Other</option></select></Field>
              <Field label="Amount (₹)"><input className="input w-32" data-testid="oh-amount" value={oh.amount} onChange={(e) => setOh({ ...oh, amount: e.target.value })} /></Field>
              <Button busy={busy === "oh"} disabled={!oh.amount} onClick={addOverhead} data-testid="add-overhead"><Plus size={15} />Charge to this run</Button>
            </div>}
          </Card>
          <Card title="Stock movements posted by this run" bodyClass="p-0">
            <Table rows={r.movements} cols={[
              { key: "item", label: "Item" }, { key: "movement_type", label: "Type", render: (m) => <Badge tone={Number(m.qty) > 0 ? "green" : "blue"}>{m.movement_type}</Badge> },
              { key: "qty", label: "Qty", align: "right", render: (m) => `${Number(m.qty) > 0 ? "+" : ""}${num(m.qty)} ${unitLabel[m.uom]}` },
              { key: "value", label: "Value", align: "right", render: (m) => inr(m.value) },
            ]} />
          </Card>
        </div>
      )}
    </div>
  );
}

const L = ({ k, v }: { k: string; v: any }) => <div className="flex justify-between"><span className="text-slate-500">{k}</span><span className="num">{v}</span></div>;
