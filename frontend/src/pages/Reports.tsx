import { useState } from "react";
import { useSearchParams } from "react-router-dom";
import ReportView, { ExportButtons } from "../components/ReportView";
import { Card, ErrorBox, Field, Loading, PageHeader, useApi } from "../components/ui";
import { monthStart, today } from "../format";

export default function Reports() {
  const cat = useApi<any[]>("/reports");
  const [params, setParams] = useSearchParams();
  const key = params.get("r") || "sales-register";
  const [from, setFrom] = useState(params.get("from") || monthStart());
  const [to, setTo] = useState(params.get("to") || today());
  const path = `/reports/${key}?date_from=${from}&date_to=${to}`;
  const rep = useApi<any>(path, [path]);
  const groups = Array.from(new Set((cat.data ?? []).map((r) => r.group)));
  return (
    <div>
      <PageHeader title="Reports for accounts & audit" subtitle="Every report is computed from posted documents for the chosen dates and exports to Excel, CSV and PDF."
        actions={<ExportButtons path={path} name={`FactoryFlow-${key}-${from}-to-${to}`} />} />
      <div className="grid gap-5 lg:grid-cols-[240px_1fr]">
        <Card bodyClass="p-2" className="self-start">
          {groups.map((g) => (
            <div key={g} className="mb-2">
              <p className="px-2 pb-1 pt-2 text-[10px] font-semibold uppercase tracking-widest text-slate-400">{g}</p>
              {cat.data!.filter((r) => r.group === g).map((r) => (
                <button key={r.key} onClick={() => setParams({ r: r.key, from, to })} data-testid={`report-${r.key}`}
                  className={`block w-full rounded-md px-2 py-1.5 text-left text-sm ${key === r.key ? "bg-navy-900 font-semibold text-white" : "text-slate-700 hover:bg-slate-100"}`}>{r.title}</button>
              ))}
            </div>
          ))}
        </Card>
        <div className="min-w-0">
          <Card className="mb-4">
            <div className="flex flex-wrap items-end gap-3">
              <Field label="From"><input type="date" className="input" value={from} onChange={(e) => setFrom(e.target.value)} /></Field>
              <Field label="To"><input type="date" className="input" value={to} onChange={(e) => setTo(e.target.value)} /></Field>
              {rep.data && <p className="pb-2 text-sm text-slate-500"><b className="text-navy-900">{rep.data.title}</b> · {rep.data.company}</p>}
            </div>
          </Card>
          {rep.loading && !rep.data ? <Loading /> : rep.error ? <ErrorBox error={rep.error} /> : rep.data && <ReportView report={rep.data} />}
        </div>
      </div>
    </div>
  );
}
