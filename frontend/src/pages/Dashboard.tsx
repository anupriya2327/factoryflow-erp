import { Link } from "react-router-dom";
import { Area, AreaChart, Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { AlertTriangle, ArrowDownRight, ArrowUpRight, Boxes, Factory, IndianRupee, Percent, Wallet } from "lucide-react";
import { Badge, Card, ErrorBox, Loading, PageHeader, Stat, StatusBadge, Table, useApi } from "../components/ui";
import { dt, inr, num, pct } from "../format";

function Delta({ m, invert = false, money = false, unit = "" }: { m: any; invert?: boolean; money?: boolean; unit?: string }) {
  if (!m) return null;
  const prev = money ? inr(m.previous) : `${num(m.previous, 2)}${unit}`;
  if (m.change_pct === null) return <span>Last month: {prev}</span>;
  const up = Number(m.change_pct) >= 0;
  const good = invert ? !up : up;
  return (
    <span className="flex items-center gap-1">
      <span className={`flex items-center font-semibold ${good ? "text-teal-600" : "text-red-600"}`}>{up ? <ArrowUpRight size={13} /> : <ArrowDownRight size={13} />}{pct(m.change_pct)}</span>
      vs last month ({prev})
    </span>
  );
}

export default function Dashboard() {
  const { data: d, error, loading, reload } = useApi<any>("/dashboard");
  if (loading && !d) return <Loading />;
  if (error) return <ErrorBox error={error} retry={reload} />;
  const k = d.kpis, mom = d.month_on_month;
  const chart = d.daily.map((x: any) => ({ day: dt(x.date).slice(0, 6), sales: Number(x.sales), production: Number(x.production) }));
  const stockChart = d.stock.filter((s: any) => s.type !== "FINISHED" && Number(s.reorder_level) > 0)
    .map((s: any) => ({ name: s.name.replace(" (holds 20 packets)", ""), level: Math.round((Number(s.balance) / Number(s.reorder_level)) * 100) }));
  return (
    <div>
      <PageHeader title="Owner dashboard" subtitle={<>Live figures for <b>{d.month}</b> from posted transactions, as of {dt(d.as_of)}. Compared with {d.previous_month}.</>} />
      <div className="grid grid-cols-2 gap-4 xl:grid-cols-4" data-testid="kpis">
        <Stat label="Sales revenue (taxable)" value={inr(k.revenue)} icon={<IndianRupee size={16} />} sub={<Delta m={mom.revenue} money />} testid="kpi-revenue" />
        <Stat label="Production volume" value={`${num(k.production_volume)} pkts`} icon={<Factory size={16} />} tone="teal" sub={<Delta m={mom.production_volume} unit=" pkts" />} />
        <Stat label="Production yield" value={`${num(k.yield_pct, 2)}%`} icon={<Percent size={16} />} tone={Number(k.yield_pct) && Number(k.yield_pct) < 97 ? "amber" : "teal"} sub={<Delta m={mom.yield_pct} unit="%" />} />
        <Stat label="Cost per packet" value={inr(k.cost_per_packet)} icon={<Boxes size={16} />} tone="navy" sub={<Delta m={mom.cost_per_packet} money invert />} />
        <Stat label="Gross margin" value={`${num(k.gross_margin_pct, 2)}%`} icon={<Percent size={16} />} tone="teal" sub={<>{inr(k.gross_margin)} on COGS {inr(k.cogs)}</>} />
        <Stat label="Material wastage" value={inr(k.material_wastage)} icon={<AlertTriangle size={16} />} tone="amber" sub={<Delta m={mom.material_wastage} money invert />} />
        <Stat label="Inventory value" value={inr(k.inventory_value_total)} icon={<Boxes size={16} />} sub={<>Raw {inr(k.inventory_value.RAW)} · Pack {inr(k.inventory_value.PACKAGING)} · FG {inr(k.inventory_value.FINISHED)}</>} />
        <Stat label="Outstanding receivables" value={inr(k.receivables)} icon={<Wallet size={16} />} tone="red" sub={<>{k.orders_today} order(s) today · {k.pending_orders} awaiting approval</>} testid="kpi-receivables" />
      </div>

      <div className="mt-5 grid gap-5 xl:grid-cols-3">
        <Card title={`Sales and production, ${d.previous_month} to date`} className="xl:col-span-2">
          <div className="h-64">
            <ResponsiveContainer>
              <AreaChart data={chart} margin={{ left: 0, right: 8, top: 8 }}>
                <defs>
                  <linearGradient id="gs" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stopColor="#2563EB" stopOpacity={0.25} /><stop offset="100%" stopColor="#2563EB" stopOpacity={0} /></linearGradient>
                  <linearGradient id="gp" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stopColor="#0E9F9A" stopOpacity={0.25} /><stop offset="100%" stopColor="#0E9F9A" stopOpacity={0} /></linearGradient>
                </defs>
                <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" vertical={false} />
                <XAxis dataKey="day" tick={{ fontSize: 11, fill: "#64748B" }} interval={6} />
                <YAxis yAxisId="s" tick={{ fontSize: 11, fill: "#64748B" }} width={54} />
                <YAxis yAxisId="p" orientation="right" tick={{ fontSize: 11, fill: "#64748B" }} width={40} />
                <Tooltip formatter={(v: any, n: any) => (n === "sales" ? inr(v) : `${v} pkts`)} />
                <Area yAxisId="s" type="monotone" dataKey="sales" stroke="#2563EB" fill="url(#gs)" strokeWidth={2} name="sales" />
                <Area yAxisId="p" type="monotone" dataKey="production" stroke="#0E9F9A" fill="url(#gp)" strokeWidth={2} name="production" />
              </AreaChart>
            </ResponsiveContainer>
          </div>
          <p className="mt-1 flex gap-4 text-xs text-slate-500"><span><span className="mr-1 inline-block h-2 w-2 rounded-full bg-brand-500" />Taxable sales (₹)</span><span><span className="mr-1 inline-block h-2 w-2 rounded-full bg-teal-500" />Good packets produced</span></p>
        </Card>
        <Card title={<span className="flex items-center gap-2">Alerts <Badge tone="red">{d.alerts.high} high</Badge></span>} actions={<Link to="/alerts" className="text-xs font-semibold text-brand-600">All {d.alerts.total} →</Link>} bodyClass="p-0">
          <ul className="divide-y divide-slate-100" data-testid="dashboard-alerts">
            {d.alerts.top.length === 0 && <li className="p-4 text-sm text-slate-500">No alerts. Everything is within limits.</li>}
            {d.alerts.top.map((a: any, i: number) => (
              <li key={i} className="flex gap-3 px-4 py-2.5">
                <span className={`mt-1.5 h-2 w-2 shrink-0 rounded-full ${a.severity === "high" ? "bg-red-500" : a.severity === "medium" ? "bg-amber-500" : "bg-brand-500"}`} />
                <div className="min-w-0"><p className="truncate text-sm font-medium text-navy-900">{a.title}</p><p className="truncate text-xs text-slate-500">{a.description}</p></div>
              </li>
            ))}
          </ul>
        </Card>
      </div>

      <div className="mt-5 grid gap-5 xl:grid-cols-3">
        <Card title="Raw & packaging stock vs reorder level (100% = reorder point)">
          <div className="h-72">
            <ResponsiveContainer>
              <BarChart data={stockChart} layout="vertical" margin={{ left: 10, right: 16 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" horizontal={false} />
                <XAxis type="number" tick={{ fontSize: 11 }} unit="%" />
                <YAxis type="category" dataKey="name" width={130} tick={{ fontSize: 10.5 }} interval={0} />
                <Tooltip formatter={(v: any) => `${v}% of reorder level`} />
                <Bar dataKey="level" radius={[0, 4, 4, 0]} fill="#0E9F9A" />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Card>
        <Card title="Cost per packet this month" bodyClass="p-0">
          <Table rows={d.product_costs} empty="No production this month" cols={[
            { key: "product", label: "Product" },
            { key: "cost_per_packet", label: "Cost", align: "right", render: (r) => inr(r.cost_per_packet) },
            { key: "selling_price", label: "Price", align: "right", render: (r) => inr(r.selling_price) },
            { key: "margin_pct", label: "Margin", align: "right", render: (r) => `${num(r.margin_pct, 2)}%` },
          ]} />
        </Card>
        <Card title="Finished goods" bodyClass="p-0">
          <Table rows={d.stock.filter((s: any) => s.type === "FINISHED")} cols={[
            { key: "name", label: "Product" },
            { key: "balance", label: "In stock", align: "right", render: (r) => `${num(r.balance)} pkts` },
            { key: "value", label: "Value", align: "right", render: (r) => inr(r.value) },
            { key: "low", label: "", render: (r) => r.low ? <StatusBadge s="LOW" /> : <StatusBadge s="OK" /> },
          ]} />
        </Card>
      </div>
      <Card title="Month-on-month" className="mt-5" bodyClass="p-0">
        <Table rows={Object.entries(mom).map(([key, v]: any) => ({ id: key, key, ...v }))} cols={[
          { key: "key", label: "Metric", render: (r) => r.key.replaceAll("_", " ") },
          { key: "previous", label: d.previous_month, align: "right", render: (r) => num(r.previous, 2) },
          { key: "current", label: d.month, align: "right", render: (r) => num(r.current, 2) },
          { key: "change_pct", label: "Change", align: "right", render: (r) => (r.change_pct === null ? "–" : pct(r.change_pct)) },
        ]} />
        <p className="px-4 py-2 text-xs text-slate-500">Formulas: revenue = taxable value of invoices less credit notes; yield = good ÷ expected packets; wastage = damaged + excess consumption valued at weighted-average cost; gross margin = (revenue − packets sold × latest cost per packet) ÷ revenue.</p>
      </Card>
    </div>
  );
}
