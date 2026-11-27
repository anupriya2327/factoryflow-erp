import { useState } from "react";
import { Link } from "react-router-dom";
import { AlertTriangle, Factory, IndianRupee, Package } from "lucide-react";
import { Badge, Card, Empty, ErrorBox, Loading, PageHeader, StatusBadge, useApi } from "../components/ui";
import { dt } from "../format";

const ICON: Record<string, any> = { Inventory: <Package size={16} />, Production: <Factory size={16} />, Finance: <IndianRupee size={16} /> };

export default function Alerts() {
  const { data, error, loading, reload } = useApi<any[]>("/alerts");
  const [cat, setCat] = useState("All");
  if (loading && !data) return <Loading />;
  if (error) return <ErrorBox error={error} retry={reload} />;
  const cats = ["All", "Inventory", "Production", "Finance"];
  const rows = data!.filter((a) => cat === "All" || a.category === cat);
  return (
    <div>
      <PageHeader title="Alert centre" subtitle="Deterministic rules evaluated live against the ledger and documents: no stored or guessed alerts." />
      <div className="mb-4 flex flex-wrap gap-2">
        {cats.map((c) => (
          <button key={c} onClick={() => setCat(c)} className={`rounded-full px-3 py-1.5 text-sm font-medium ${cat === c ? "bg-navy-900 text-white" : "bg-white text-slate-600 ring-1 ring-slate-200 hover:bg-slate-50"}`}>
            {c} <span className="ml-1 opacity-70">{c === "All" ? data!.length : data!.filter((a) => a.category === c).length}</span>
          </button>
        ))}
      </div>
      {rows.length === 0 ? <Card><Empty title="No alerts" hint="All monitored values are within their limits." /></Card> : (
        <div className="grid gap-3" data-testid="alerts">
          {rows.map((a, i) => (
            <div key={i} className={`card flex animate-fadein gap-4 border-l-4 p-4 ${a.severity === "high" ? "border-l-red-500" : a.severity === "medium" ? "border-l-amber-500" : "border-l-brand-500"}`}>
              <span className="mt-0.5 rounded-lg bg-slate-100 p-2 text-slate-600">{ICON[a.category] ?? <AlertTriangle size={16} />}</span>
              <div className="min-w-0 flex-1">
                <div className="flex flex-wrap items-center gap-2">
                  <p className="font-semibold text-navy-900">{a.title}</p><StatusBadge s={a.severity} /><Badge>{a.category}</Badge><Badge tone="gray">{a.rule}</Badge>
                </div>
                <p className="mt-1 text-sm text-slate-600">{a.description}</p>
                <p className="mt-1.5 text-sm"><span className="font-semibold text-teal-700">Suggested action:</span> {a.suggested_action}</p>
              </div>
              <div className="shrink-0 text-right text-xs text-slate-500">
                <p>{dt(a.date)}</p>
                <Link to={a.link} className="mt-1 inline-block font-semibold text-brand-600">{a.related_ref} →</Link>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
