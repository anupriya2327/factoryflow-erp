import { ReactNode } from "react";
import { Navigate, Route, Routes } from "react-router-dom";
import { Role, session } from "./api";
import Layout, { homeFor } from "./components/Layout";
import Login from "./pages/Login";
import Dashboard from "./pages/Dashboard";
import Alerts from "./pages/Alerts";
import DemoGuide from "./pages/DemoGuide";
import { MobileOrder, MyOrders, MySales } from "./pages/Salesman";
import { OrderDetail, Orders } from "./pages/Orders";
import { InvoiceDetail, Invoices } from "./pages/Invoices";
import Receivables from "./pages/Receivables";
import { NewRun, ProductionRuns, RunDetail } from "./pages/Production";
import Boms from "./pages/Boms";
import { BatchDetail, Batches } from "./pages/Batches";
import Costing from "./pages/Costing";
import { Inventory, Ledger } from "./pages/Inventory";
import Purchases from "./pages/Purchases";
import Reports from "./pages/Reports";
import Audit from "./pages/Audit";
import Masters from "./pages/Masters";

const O: Role = "owner", A: Role = "admin", P: Role = "production", AU: Role = "auditor", S: Role = "salesman";

function Guard({ roles, children }: { roles: Role[]; children: ReactNode }) {
  const user = session.user;
  if (!user || !session.token) return <Navigate to="/login" replace />;
  if (!roles.includes(user.role)) return <Navigate to={homeFor(user.role)} replace />;
  return <Layout>{children}</Layout>;
}

const routes: [string, Role[], ReactNode][] = [
  ["/", [O, A, AU], <Dashboard />],
  ["/alerts", [O, A, P, AU], <Alerts />],
  ["/demo", [O, A, P, AU], <DemoGuide />],
  ["/m/order", [S], <MobileOrder />],
  ["/m/orders", [S], <MyOrders />],
  ["/m/sales", [S], <MySales />],
  ["/orders", [O, A, AU], <Orders />],
  ["/orders/:id", [O, A, AU], <OrderDetail />],
  ["/invoices", [O, A, AU], <Invoices />],
  ["/invoices/:id", [O, A, AU], <InvoiceDetail />],
  ["/receivables", [O, A, AU], <Receivables />],
  ["/production", [O, A, P, AU], <ProductionRuns />],
  ["/production/new", [O, A, P], <NewRun />],
  ["/production/runs/:id", [O, A, P, AU], <RunDetail />],
  ["/boms", [O, A, P, AU], <Boms />],
  ["/batches", [O, A, P, AU], <Batches />],
  ["/batches/:id", [O, A, P, AU], <BatchDetail />],
  ["/costing", [O, A, P, AU], <Costing />],
  ["/inventory", [O, A, P, AU], <Inventory />],
  ["/inventory/ledger", [O, A, P, AU], <Ledger />],
  ["/ledger", [O, A, P, AU], <Ledger />],
  ["/purchases", [O, A, P, AU], <Purchases />],
  ["/reports", [O, A, P, AU], <Reports />],
  ["/audit", [O, A, AU], <Audit />],
  ["/masters", [O, A, P], <Masters />],
];

export default function App() {
  return (
    <Routes>
      <Route path="/login" element={<Login />} />
      {routes.map(([path, roles, el]) => <Route key={path} path={path} element={<Guard roles={roles}>{el}</Guard>} />)}
      <Route path="*" element={<Navigate to={session.user ? homeFor(session.user.role) : "/login"} replace />} />
    </Routes>
  );
}
