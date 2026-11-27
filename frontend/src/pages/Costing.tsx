import ReportView, { ExportButtons } from "../components/ReportView";
import { Card, ErrorBox, Loading, PageHeader, useApi } from "../components/ui";

export default function Costing() {
  const rep = useApi<any>("/reports/costing");
  const settings = useApi<any>("/settings");
  return (
    <div>
      <PageHeader title="Cost per packet" subtitle="Materials at moving weighted-average purchase cost, plus labour, gas and power. Margin is against the selling price before GST."
        actions={<ExportButtons path="/reports/costing" name="FactoryFlow-cost-per-packet" />} />
      <Card className="mb-5">
        <div className="grid gap-4 text-sm md:grid-cols-3">
          <div><p className="label">Valuation method</p><p className="text-slate-700"><b>{settings.data?.valuation_method ?? "Moving weighted average"}</b>. Each issue is valued at stock value ÷ stock quantity at that moment. Example: flour (100 kg × ₹42 + 60 kg × ₹45) ÷ 160 kg = ₹43.125/kg.</p></div>
          <div><p className="label">Overhead rule</p><p className="text-slate-700">Labour, gas and power entered against a run are charged 100% to that run. Overheads entered for a month without a run are shared across that month's runs by good packets produced.</p></div>
          <div><p className="label">Formula</p><p className="text-slate-700">Cost per packet = (materials + overheads) ÷ good packets. Damaged packaging and excess usage stay in the cost, because they were really consumed.</p></div>
        </div>
      </Card>
      {rep.loading && !rep.data ? <Loading /> : rep.error ? <ErrorBox error={rep.error} /> : <ReportView report={rep.data} />}
    </div>
  );
}
