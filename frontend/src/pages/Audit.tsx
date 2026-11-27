import { useState } from "react";
import { Badge, Card, ErrorBox, Loading, PageHeader, Table, useApi } from "../components/ui";
import { ExportButtons } from "../components/ReportView";
import { dtt } from "../format";

const TYPES = ["", "sales_order", "invoice", "production_run", "payment", "purchase", "overhead", "bom", "item", "customer", "stock_adjustment", "user"];

export default function Audit() {
  const [type, setType] = useState("");
  const { data, error, loading } = useApi<any[]>(`/audit${type ? `?entity_type=${type}` : ""}`, [type]);
  return (
    <div>
      <PageHeader title="Audit trail" subtitle="Every create, edit, approval, cancellation and sign-in, with user and time. Edits keep the before and after values."
        actions={<ExportButtons path="/reports/audit" name="FactoryFlow-audit-trail" />} />
      <div className="mb-3 flex flex-wrap gap-1">
        {TYPES.map((t) => <button key={t} onClick={() => setType(t)} className={`rounded-full px-3 py-1 text-xs font-medium ${type === t ? "bg-navy-900 text-white" : "bg-white text-slate-600 ring-1 ring-slate-200"}`}>{t ? t.replace("_", " ") : "all"}</button>)}
      </div>
      <Card bodyClass="p-0">
        {loading && !data ? <Loading /> : error ? <div className="p-4"><ErrorBox error={error} /></div> : (
          <Table testid="audit" rows={data!} cols={[
            { key: "ts", label: "When", render: (a) => dtt(a.ts) },
            { key: "user", label: "User", render: (a) => <b>{a.user}</b> },
            { key: "action", label: "Action", render: (a) => <Badge tone={a.action === "EDIT" ? "amber" : a.action === "CANCEL" || a.action === "REVERSE" ? "red" : a.action === "LOGIN" ? "gray" : "blue"}>{a.action}</Badge> },
            { key: "entity_type", label: "Record", render: (a) => `${a.entity_type.replace("_", " ")} ${a.entity_ref ?? ""}` },
            { key: "summary", label: "Summary", className: "whitespace-normal max-w-lg" },
            { key: "change", label: "Before → after", className: "whitespace-normal max-w-sm text-xs text-slate-500", render: (a) => (a.before ? `${a.before} → ${a.after ?? ""}`.slice(0, 220) : "") },
          ]} />
        )}
      </Card>
    </div>
  );
}
