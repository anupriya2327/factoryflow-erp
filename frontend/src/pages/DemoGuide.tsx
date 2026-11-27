import { useState } from "react";
import { Link } from "react-router-dom";
import { CheckCircle2, Circle, PlayCircle, RotateCcw, XCircle } from "lucide-react";
import { api, session } from "../api";
import { Badge, Button, Card, ErrorBox, Field, Loading, Modal, PageHeader, useApi, useToast } from "../components/ui";

const WHERE: Record<number, [string, string]> = {
  1: ["/purchases", "Purchases → New purchase (production)"], 2: ["/production/new", "Production → Start run (production)"],
  3: ["/production", "Run detail → Record output (production)"], 4: ["/m/order", "Mobile → New order (salesman.a)"],
  5: ["/orders", "Orders → Approve & invoice → Dispatch (admin)"], 6: ["/orders", "Mobile order (salesman.b), then Orders (admin)"],
  7: ["/receivables", "Payments & dues → Record payment (admin)"], 8: ["/costing", "Run detail → Add overheads; Cost per packet"],
  9: ["/reports", "Reports & exports (auditor)"],
};

export default function DemoGuide() {
  const toast = useToast();
  const status = useApi<any>("/demo/status");
  const checks = useApi<any>("/demo/benchmark/checks");
  const [busy, setBusy] = useState<number | null>(null);
  const [reset, setReset] = useState(false);
  const [confirm, setConfirm] = useState("");
  const [history, setHistory] = useState(true);
  const canRun = ["owner", "admin"].includes(session.user!.role);
  if (status.loading && !status.data) return <Loading />;
  if (status.error) return <ErrorBox error={status.error} />;
  const reload = () => { status.reload(); checks.reload(); };
  const runStep = async (n: number) => {
    setBusy(n);
    try { const r = await api(`/demo/benchmark/step/${n}`, { method: "POST" }); toast("success", `Step ${n} posted: ${r.document ?? "done"}`); reload(); }
    catch (e: any) { toast("error", e.message); } finally { setBusy(null); }
  };
  const doReset = async () => {
    try { await api("/demo/reset", { body: { confirm, with_history: history } }); toast("success", "Demo data reset. Please sign in again."); session.clear(); window.location.href = "/login"; }
    catch (e: any) { toast("error", e.message); }
  };
  const steps = status.data.steps;
  const next = steps.find((s: any) => !s.done)?.n;
  return (
    <div>
      <PageHeader title="Guided demo: section 5 benchmark" subtitle="Each step is a real database transaction through the same services as the screens. Do it on the screen shown, or let the guide post it."
        actions={canRun && status.data.demo_mode && <Button variant="secondary" onClick={() => setReset(true)}><RotateCcw size={15} />Reset demo data</Button>} />
      <div className="grid gap-5 xl:grid-cols-[1fr_1.15fr]">
        <Card title="The nine steps" bodyClass="p-0">
          <ol className="divide-y divide-slate-100">
            {steps.map((s: any) => (
              <li key={s.n} className="flex items-center gap-3 px-4 py-3" data-testid={`step-${s.n}`}>
                {s.done ? <CheckCircle2 className="shrink-0 text-teal-500" size={20} /> : <Circle className="shrink-0 text-slate-300" size={20} />}
                <div className="min-w-0 flex-1">
                  <p className="text-sm font-medium text-navy-900">{s.n}. {s.title}</p>
                  <Link to={WHERE[s.n][0]} className="text-xs text-brand-600">{WHERE[s.n][1]}</Link>
                </div>
                {canRun && !s.done && <Button size="sm" variant={s.n === next ? "primary" : "secondary"} disabled={s.n !== next} busy={busy === s.n} onClick={() => runStep(s.n)}><PlayCircle size={14} />Post</Button>}
              </li>
            ))}
          </ol>
        </Card>
        <Card title={checks.data ? <span className="flex items-center gap-2">Live benchmark checks <Badge tone={checks.data.passed === checks.data.total ? "green" : "amber"}>{checks.data.passed}/{checks.data.total} pass</Badge></span> : "Live benchmark checks"}
          actions={<Button size="sm" variant="ghost" onClick={checks.reload}>Refresh</Button>} bodyClass="p-0">
          {checks.loading && !checks.data ? <Loading /> : (
            <ul className="divide-y divide-slate-100" data-testid="checks">
              {checks.data?.checks.map((c: any) => (
                <li key={c.check} className="flex gap-3 px-4 py-2.5">
                  {c.pass ? <CheckCircle2 size={18} className="mt-0.5 shrink-0 text-teal-500" /> : <XCircle size={18} className="mt-0.5 shrink-0 text-slate-300" />}
                  <div className="min-w-0 text-sm">
                    <p className="font-medium text-navy-900">{c.check}</p>
                    <p className="text-xs text-slate-500">Expected: {c.expected}</p>
                    <p className={`text-xs ${c.pass ? "text-teal-700" : "text-slate-500"}`}>Actual (from database): {c.actual}</p>
                  </div>
                </li>
              ))}
            </ul>
          )}
        </Card>
      </div>
      <Modal open={reset} title="Reset demonstration data" onClose={() => setReset(false)}
        footer={<><Button variant="secondary" onClick={() => setReset(false)}>Cancel</Button><Button variant="danger" disabled={confirm !== "RESET"} onClick={doReset}>Reset</Button></>}>
        <p className="text-sm text-slate-600">This rebuilds the <b>demo database only</b> with the section 5 master data. It is refused when the server is not in demo mode, so real data cannot be wiped.</p>
        <label className="mt-3 flex items-center gap-2 text-sm"><input type="checkbox" checked={history} onChange={(e) => setHistory(e.target.checked)} />Include last month's sample activity (Mixture 200 g) for month-on-month charts</label>
        <div className="mt-3"><Field label="Type RESET to confirm"><input className="input" value={confirm} onChange={(e) => setConfirm(e.target.value)} /></Field></div>
      </Modal>
    </div>
  );
}
