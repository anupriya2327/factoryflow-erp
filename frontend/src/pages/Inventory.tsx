import { useState } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import { Plus } from "lucide-react";
import { api, session } from "../api";
import ReportView, { ExportButtons } from "../components/ReportView";
import { Badge, Button, Card, ErrorBox, Field, Loading, Modal, PageHeader, Stat, StatusBadge, Table, useApi, useToast } from "../components/ui";
import { inr, num, unitLabel } from "../format";

const LABEL: Record<string, string> = { RAW: "Raw materials", PACKAGING: "Packaging materials", FINISHED: "Finished goods" };

export function Inventory() {
  const { data, error, loading, reload } = useApi<any>("/stock");
  const nav = useNavigate();
  const toast = useToast();
  const [adj, setAdj] = useState<any | null>(null);
  const canAdj = ["owner", "admin", "production"].includes(session.user!.role);
  if (loading && !data) return <Loading />;
  if (error) return <ErrorBox error={error} retry={reload} />;
  const value = (t: string) => data.items.filter((i: any) => i.item_type === t).reduce((s: number, i: any) => s + Number(i.value), 0);
  const saveAdj = async () => {
    try { const r = await api("/stock/adjustments", { body: adj }); toast("success", `Adjustment ${r.number} posted to the ledger`); setAdj(null); reload(); }
    catch (e: any) { toast("error", e.message); }
  };
  return (
    <div>
      <PageHeader title="Stock summary" subtitle="Balances are summed from the stock ledger, never typed in. Click an item to see every movement and its source document."
        actions={<>{canAdj && <Button variant="secondary" onClick={() => setAdj({ item_id: data.items[0].item_id, qty: "", reason: "" })}><Plus size={15} />Stock adjustment</Button>}<ExportButtons path="/reports/stock-summary" name="FactoryFlow-stock-summary" /></>} />
      <div className="mb-5 grid grid-cols-2 gap-4 lg:grid-cols-4">
        <Stat label="Raw materials" value={inr(value("RAW"))} tone="brand" /><Stat label="Packaging" value={inr(value("PACKAGING"))} tone="teal" />
        <Stat label="Work in progress" value={inr(data.work_in_progress.reduce((s: number, w: any) => s + Number(w.value), 0))} sub={`${data.work_in_progress.length} run(s) on the floor`} tone="amber" />
        <Stat label="Finished goods" value={inr(value("FINISHED"))} tone="navy" />
      </div>
      {["RAW", "PACKAGING", "FINISHED"].map((t) => (
        <Card key={t} title={LABEL[t]} className="mb-5" bodyClass="p-0">
          <Table testid={`stock-${t}`} rows={data.items.filter((i: any) => i.item_type === t).map((i: any) => ({ ...i, id: i.item_id }))} onRow={(r) => nav(`/ledger?item=${r.item_id}`)} cols={[
            { key: "code", label: "Code" }, { key: "name", label: "Item", render: (r) => <span className="font-medium">{r.name}</span> },
            { key: "balance", label: "Closing balance", align: "right", render: (r) => <b data-testid={`bal-${r.code}`}>{num(r.balance)} {unitLabel[r.uom]}</b> },
            ...(t === "FINISHED" ? [{ key: "reserved", label: "Reserved", align: "right" as const, render: (r: any) => num(r.reserved) }] : []),
            { key: "reorder_level", label: "Reorder at", align: "right", render: (r) => num(r.reorder_level) },
            { key: "avg_rate", label: "Avg rate (WAC)", align: "right", render: (r) => inr(r.avg_rate) },
            { key: "value", label: "Value", align: "right", render: (r) => inr(r.value) },
            { key: "low", label: "Status", render: (r) => <StatusBadge s={r.low ? "LOW" : "OK"} /> },
          ]} />
        </Card>
      ))}
      <Modal open={!!adj} title="Stock adjustment" onClose={() => setAdj(null)} footer={<><Button variant="secondary" onClick={() => setAdj(null)}>Cancel</Button><Button disabled={!adj?.qty || !adj?.reason} onClick={saveAdj}>Post adjustment</Button></>}>
        {adj && <div className="grid gap-3">
          <Field label="Item"><select className="input" value={adj.item_id} onChange={(e) => setAdj({ ...adj, item_id: Number(e.target.value) })}>{data.items.map((i: any) => <option key={i.item_id} value={i.item_id}>{i.name} ({num(i.balance)} {i.uom})</option>)}</select></Field>
          <Field label="Quantity (+ found / − lost), in stock unit"><input className="input" value={adj.qty} onChange={(e) => setAdj({ ...adj, qty: e.target.value })} placeholder="-2" /></Field>
          <Field label="Reason (required for audit)"><input className="input" value={adj.reason} onChange={(e) => setAdj({ ...adj, reason: e.target.value })} placeholder="Physical count on 30 Nov" /></Field>
        </div>}
      </Modal>
    </div>
  );
}

export function Ledger() {
  const [params, setParams] = useSearchParams();
  const items = useApi<any[]>("/items");
  const item = params.get("item") ?? "";
  const path = `/reports/stock-ledger${item ? `?item_id=${item}` : ""}`;
  const rep = useApi<any>(path, [path]);
  return (
    <div>
      <PageHeader title="Stock ledger" subtitle="Every movement with its source document: purchase, production run, dispatch, credit note or adjustment. Running balance and value per line."
        actions={<ExportButtons path={path} name="FactoryFlow-stock-ledger" />} />
      <Card className="mb-4">
        <Field label="Item"><select className="input max-w-sm" data-testid="ledger-item" value={item} onChange={(e) => setParams(e.target.value ? { item: e.target.value } : {})}>
          <option value="">All items</option>{items.data?.map((i) => <option key={i.id} value={i.id}>{i.name}</option>)}</select></Field>
        <p className="mt-2 flex flex-wrap gap-1 text-xs text-slate-500">Movement types: {["OPENING", "PURCHASE", "PRODUCTION_ISSUE", "PRODUCTION_OUTPUT", "SALE_DISPATCH", "SALES_RETURN", "ADJUSTMENT", "REVERSAL"].map((t) => <Badge key={t}>{t}</Badge>)}</p>
      </Card>
      {rep.loading && !rep.data ? <Loading /> : rep.error ? <ErrorBox error={rep.error} /> : <ReportView report={rep.data} />}
    </div>
  );
}
