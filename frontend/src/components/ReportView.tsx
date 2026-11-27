import { FileDown, FileSpreadsheet, FileText } from "lucide-react";
import { download } from "../api";
import { dt, inr, num } from "../format";
import { Button, Card } from "./ui";

export function fmtCell(v: any, type: string) {
  if (v === null || v === undefined || v === "") return "–";
  if (type === "money") return inr(v);
  if (type === "qty") return num(v);
  if (type === "pct") return `${Number(v).toFixed(2)}%`;
  if (type === "date") return dt(v);
  return String(v);
}

export function ExportButtons({ path, name }: { path: string; name: string }) {
  const sep = path.includes("?") ? "&" : "?";
  return (
    <div className="flex gap-2">
      <Button size="sm" variant="secondary" onClick={() => download(`${path}${sep}format=xlsx`, `${name}.xlsx`)} data-testid="export-xlsx"><FileSpreadsheet size={14} />Excel</Button>
      <Button size="sm" variant="secondary" onClick={() => download(`${path}${sep}format=csv`, `${name}.csv`)} data-testid="export-csv"><FileDown size={14} />CSV</Button>
      <Button size="sm" variant="secondary" onClick={() => download(`${path}${sep}format=pdf`, `${name}.pdf`, true)} data-testid="export-pdf"><FileText size={14} />PDF</Button>
    </div>
  );
}

export default function ReportView({ report }: { report: any }) {
  return (
    <div className="space-y-5" data-testid="report">
      {report.note && <p className="rounded-lg bg-brand-50 px-3 py-2 text-sm text-brand-700">{report.note}</p>}
      {report.sections.map((s: any) => (
        <Card key={s.title} title={s.title} bodyClass="p-0">
          {s.rows.length === 0 ? <p className="px-4 py-4 text-sm text-slate-500">No records in this period.</p> : (
            <div className="overflow-x-auto">
              <table className="min-w-full">
                <thead><tr>{s.columns.map((c: any) => <th key={c.key} className={`th ${["money", "qty", "pct"].includes(c.type) ? "text-right" : ""}`}>{c.label}</th>)}</tr></thead>
                <tbody>
                  {s.rows.map((r: any, i: number) => (
                    <tr key={i} className="hover:bg-slate-50/60">
                      {s.columns.map((c: any) => {
                        const v = r[c.key];
                        const flag = v === "FLAGGED" || v === "EXCESS" || v === "LOW" || v === "CANCELLED";
                        return <td key={c.key} className={`td ${["money", "qty", "pct"].includes(c.type) ? "num text-right" : ""} ${flag ? "font-semibold text-red-600" : ""} ${c.key === "summary" || c.key === "changes" || c.key === "remarks" ? "max-w-md whitespace-normal" : ""}`}>{fmtCell(v, c.type)}</td>;
                      })}
                    </tr>
                  ))}
                  {Object.keys(s.totals ?? {}).length > 0 && (
                    <tr className="bg-slate-50 font-semibold">
                      {s.columns.map((c: any, i: number) => <td key={c.key} className={`td ${["money", "qty", "pct"].includes(c.type) ? "num text-right" : ""}`}>{i === 0 ? "Total" : c.key in s.totals ? fmtCell(s.totals[c.key], c.type) : ""}</td>)}
                    </tr>
                  )}
                </tbody>
              </table>
            </div>
          )}
        </Card>
      ))}
    </div>
  );
}
