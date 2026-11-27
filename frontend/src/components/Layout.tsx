import { ReactNode, useEffect, useState } from "react";
import { NavLink, useLocation, useNavigate } from "react-router-dom";
import {
  BarChart3, Bell, Boxes, ClipboardCheck, ClipboardList, Factory, FileSpreadsheet, FileText, FlaskConical, Gauge,
  History, IndianRupee, Layers, LogOut, Menu, PackageSearch, PlayCircle, Receipt, ShoppingCart, Smartphone, Truck, Users, Wallet, X,
} from "lucide-react";
import { Role, session, api } from "../api";

export function Logo({ light = true, size = 34 }: { light?: boolean; size?: number }) {
  return (
    <div className="flex items-center gap-2.5">
      <svg width={size} height={size} viewBox="0 0 64 64" aria-hidden>
        <rect width="64" height="64" rx="14" fill={light ? "#13294B" : "#0B1F3A"} />
        <path d="M14 44V24l10-6v8l10-6v8l10-6v22z" fill="#0E9F9A" />
        <path d="M14 44h36" stroke="#fff" strokeWidth="3" strokeLinecap="round" />
        <path d="M40 16c6 2 9 6 10 12" stroke="#60A5FA" strokeWidth="3" fill="none" strokeLinecap="round" />
        <path d="M47 25l3 3 3-4" stroke="#60A5FA" strokeWidth="3" fill="none" strokeLinecap="round" strokeLinejoin="round" />
      </svg>
      <div className="leading-tight">
        <div className={`text-[17px] font-bold tracking-tight ${light ? "text-white" : "text-navy-900"}`}>Factory<span className="text-teal-500">Flow</span></div>
        <div className={`text-[10px] font-medium uppercase tracking-[0.12em] ${light ? "text-slate-400" : "text-slate-500"}`}>Order-to-Audit</div>
      </div>
    </div>
  );
}

type NavItem = { to: string; label: string; icon: ReactNode; roles: Role[] };
type NavGroup = { title: string; items: NavItem[] };
const O: Role = "owner", A: Role = "admin", P: Role = "production", AU: Role = "auditor", S: Role = "salesman";

export const NAV: NavGroup[] = [
  { title: "Overview", items: [
    { to: "/", label: "Dashboard", icon: <Gauge size={17} />, roles: [O, A, AU] },
    { to: "/alerts", label: "Alert centre", icon: <Bell size={17} />, roles: [O, A, P, AU] },
    { to: "/demo", label: "Guided demo", icon: <PlayCircle size={17} />, roles: [O, A, AU, P] },
  ] },
  { title: "Field sales", items: [
    { to: "/m/order", label: "New order", icon: <Smartphone size={17} />, roles: [S] },
    { to: "/m/orders", label: "My orders", icon: <ClipboardList size={17} />, roles: [S] },
    { to: "/m/sales", label: "My customers", icon: <Users size={17} />, roles: [S] },
  ] },
  { title: "Sales & billing", items: [
    { to: "/orders", label: "Orders", icon: <ShoppingCart size={17} />, roles: [O, A, AU] },
    { to: "/invoices", label: "GST invoices", icon: <Receipt size={17} />, roles: [O, A, AU] },
    { to: "/receivables", label: "Payments & dues", icon: <Wallet size={17} />, roles: [O, A, AU] },
  ] },
  { title: "Production", items: [
    { to: "/production", label: "Production runs", icon: <Factory size={17} />, roles: [O, A, P, AU] },
    { to: "/boms", label: "Bill of materials", icon: <FlaskConical size={17} />, roles: [O, A, P, AU] },
    { to: "/batches", label: "Batch traceability", icon: <Layers size={17} />, roles: [O, A, P, AU] },
    { to: "/costing", label: "Cost per packet", icon: <IndianRupee size={17} />, roles: [O, A, P, AU] },
  ] },
  { title: "Inventory", items: [
    { to: "/inventory", label: "Stock summary", icon: <Boxes size={17} />, roles: [O, A, P, AU] },
    { to: "/ledger", label: "Stock ledger", icon: <PackageSearch size={17} />, roles: [O, A, P, AU] },
    { to: "/purchases", label: "Purchases", icon: <Truck size={17} />, roles: [O, A, P, AU] },
  ] },
  { title: "Accounts & audit", items: [
    { to: "/reports", label: "Reports & exports", icon: <FileSpreadsheet size={17} />, roles: [O, A, AU, P] },
    { to: "/audit", label: "Audit trail", icon: <History size={17} />, roles: [O, A, AU] },
    { to: "/masters", label: "Masters", icon: <ClipboardCheck size={17} />, roles: [O, A, P] },
  ] },
];

export const ROLE_LABEL: Record<Role, string> = { owner: "Owner", admin: "Factory admin", salesman: "Salesman", production: "Production supervisor", auditor: "Accountant / auditor" };
export const homeFor = (r: Role) => (r === "salesman" ? "/m/order" : r === "production" ? "/production" : "/");

export default function Layout({ children }: { children: ReactNode }) {
  const user = session.user!;
  const nav = useNavigate();
  const loc = useLocation();
  const [open, setOpen] = useState(false);
  const [alerts, setAlerts] = useState<number | null>(null);
  const [demo, setDemo] = useState(false);
  useEffect(() => setOpen(false), [loc.pathname]);
  useEffect(() => {
    if (user.role !== "salesman") api<any[]>("/alerts").then((a) => setAlerts(a.filter((x) => x.severity === "high").length)).catch(() => {});
    api("/settings").then((s: any) => setDemo(s.demo_mode === "true")).catch(() => {});
  }, [loc.pathname, user.role]);
  const groups = NAV.map((g) => ({ ...g, items: g.items.filter((i) => i.roles.includes(user.role)) })).filter((g) => g.items.length);
  const logout = () => { session.clear(); nav("/login"); };
  const mobile = user.role === "salesman";

  const sidebar = (
    <aside className="flex h-full w-64 flex-col bg-navy-900 text-slate-300">
      <div className="flex h-16 items-center justify-between border-b border-white/5 px-5"><Logo /><button className="lg:hidden" onClick={() => setOpen(false)}><X size={20} /></button></div>
      <nav className="flex-1 space-y-5 overflow-y-auto px-3 py-4">
        {groups.map((g) => (
          <div key={g.title}>
            <p className="px-3 pb-1.5 text-[10px] font-semibold uppercase tracking-[0.14em] text-slate-500">{g.title}</p>
            {g.items.map((i) => (
              <NavLink key={i.to} to={i.to} end={i.to === "/"}
                className={({ isActive }) => `group flex items-center gap-3 rounded-lg px-3 py-2 text-[13.5px] font-medium transition ${isActive ? "bg-white/10 text-white shadow-inner" : "hover:bg-white/5 hover:text-white"}`}>
                {({ isActive }) => (<><span className={isActive ? "text-teal-500" : "text-slate-500 group-hover:text-slate-300"}>{i.icon}</span>{i.label}
                  {i.to === "/alerts" && alerts ? <span className="ml-auto rounded-full bg-red-500 px-1.5 text-[10px] font-bold text-white">{alerts}</span> : null}</>)}
              </NavLink>
            ))}
          </div>
        ))}
      </nav>
      <div className="border-t border-white/5 p-3">
        <div className="flex items-center gap-3 rounded-lg px-2 py-2">
          <div className="flex h-9 w-9 items-center justify-center rounded-full bg-teal-500 text-sm font-bold text-white">{user.full_name[0]}</div>
          <div className="min-w-0 flex-1"><p className="truncate text-sm font-semibold text-white">{user.full_name}</p><p className="truncate text-xs text-slate-400">{ROLE_LABEL[user.role]}</p></div>
          <button onClick={logout} title="Sign out" className="rounded p-1.5 text-slate-400 hover:bg-white/10 hover:text-white" data-testid="logout"><LogOut size={17} /></button>
        </div>
      </div>
    </aside>
  );

  return (
    <div className="flex min-h-screen">
      <div className={`fixed inset-y-0 left-0 z-40 ${mobile ? "hidden" : "hidden lg:block"}`}>{sidebar}</div>
      {open && <div className="fixed inset-0 z-50 flex lg:hidden"><div className="h-full">{sidebar}</div><div className="flex-1 bg-navy-950/50" onClick={() => setOpen(false)} /></div>}
      <div className={`flex min-w-0 flex-1 flex-col ${mobile ? "" : "lg:pl-64"}`}>
        <header className="sticky top-0 z-30 flex h-14 items-center gap-3 border-b border-slate-200 bg-white/90 px-4 backdrop-blur md:px-6">
          <button className={`${mobile ? "" : "lg:hidden"} rounded p-1.5 hover:bg-slate-100`} onClick={() => setOpen(true)} aria-label="Menu" data-testid="menu"><Menu size={20} /></button>
          {mobile && <Logo light={false} size={28} />}
          <div className="ml-auto flex items-center gap-2">
            {demo && <span className="hidden items-center gap-1.5 rounded-full bg-amber-50 px-2.5 py-1 text-[11px] font-semibold text-amber-800 ring-1 ring-amber-600/20 sm:flex" data-testid="demo-badge"><FlaskConical size={12} />DEMO DATA</span>}
            <span className="hidden rounded-full bg-slate-100 px-2.5 py-1 text-[11px] font-semibold text-slate-600 sm:inline">{ROLE_LABEL[user.role]}</span>
            {mobile && <button onClick={logout} className="rounded p-1.5 text-slate-500 hover:bg-slate-100" title="Sign out"><LogOut size={18} /></button>}
          </div>
        </header>
        <main className={`flex-1 ${mobile ? "mx-auto w-full max-w-xl p-4" : "p-4 md:p-6 xl:p-8"}`}>{children}</main>
        {!mobile && <footer className="px-6 pb-4 text-[11px] text-slate-400"><BarChart3 size={11} className="mr-1 inline" />FactoryFlow, an internship prototype for a hypothetical snack manufacturer. All data is dummy demo data. <FileText size={11} className="ml-1 inline" /> API docs at /docs</footer>}
      </div>
    </div>
  );
}
