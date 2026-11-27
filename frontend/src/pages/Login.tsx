import { FormEvent, useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { ArrowRight, CheckCircle2, Factory, LineChart, Receipt, Smartphone } from "lucide-react";
import { api, session, User } from "../api";
import { Logo, homeFor, ROLE_LABEL } from "../components/Layout";
import { Button } from "../components/ui";

type Demo = { username: string; password: string; full_name: string; role: User["role"] };

export default function Login() {
  const nav = useNavigate();
  const [username, setU] = useState("");
  const [password, setP] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [demo, setDemo] = useState<Demo[]>([]);
  useEffect(() => { api<Demo[]>("/auth/demo-users").then(setDemo).catch(() => {}); }, []);

  const signIn = async (u: string, p: string) => {
    setBusy(true); setError(null);
    try {
      const r = await api<{ token: string; user: User }>("/auth/login", { body: { username: u, password: p } });
      session.save(r.token, r.user);
      nav(homeFor(r.user.role), { replace: true });
    } catch (e: any) { setError(e.message); } finally { setBusy(false); }
  };
  const submit = (e: FormEvent) => { e.preventDefault(); signIn(username, password); };

  return (
    <div className="grid min-h-screen lg:grid-cols-[1.1fr_1fr]">
      <div className="relative hidden overflow-hidden bg-navy-900 p-12 text-white lg:flex lg:flex-col">
        <div className="absolute -right-32 -top-32 h-96 w-96 rounded-full bg-teal-500/10" />
        <div className="absolute -bottom-40 -left-20 h-[28rem] w-[28rem] rounded-full bg-brand-500/10" />
        <Logo size={44} />
        <div className="relative mt-auto max-w-lg">
          <h1 className="text-4xl font-bold leading-tight">One flow from the salesman's order to the auditor's report.</h1>
          <p className="mt-4 text-slate-300">FactoryFlow connects field sales, BOM-based production, a ledger-backed inventory, GST billing, costing and audit reporting for small food manufacturers.</p>
          <ul className="mt-8 space-y-3 text-sm text-slate-200">
            {[[<Smartphone size={16} />, "Mobile order entry that works on a weak network"], [<Factory size={16} />, "Recipe-driven production with planned vs actual variance"],
              [<Receipt size={16} />, "GST invoices with CGST/SGST or IGST by place of supply"], [<LineChart size={16} />, "Cost per packet, stock ledger and month-end reports"]].map(([i, t], k) => (
              <li key={k} className="flex items-center gap-3"><span className="rounded-md bg-white/10 p-1.5 text-teal-500">{i}</span>{t as string}</li>))}
          </ul>
        </div>
        <p className="relative mt-12 text-xs text-slate-500">Integrated Order-to-Audit Management System · internship prototype with dummy data</p>
      </div>
      <div className="flex items-center justify-center p-6">
        <div className="w-full max-w-sm">
          <div className="mb-8 lg:hidden"><Logo light={false} /></div>
          <h2 className="text-2xl font-bold text-navy-900">Sign in</h2>
          <p className="mt-1 text-sm text-slate-500">Each role sees only the screens it needs.</p>
          <form onSubmit={submit} className="mt-6 space-y-4">
            <label className="block"><span className="label">Username</span><input className="input" name="username" autoComplete="username" value={username} onChange={(e) => setU(e.target.value)} required /></label>
            <label className="block"><span className="label">Password</span><input className="input" name="password" type="password" autoComplete="current-password" value={password} onChange={(e) => setP(e.target.value)} required /></label>
            {error && <p className="rounded-md bg-red-50 px-3 py-2 text-sm text-red-700">{error}</p>}
            <Button type="submit" busy={busy} className="w-full" size="lg">Sign in <ArrowRight size={16} /></Button>
          </form>
          {demo.length > 0 && (
            <div className="mt-8">
              <p className="label">Demo logins (one click)</p>
              <div className="mt-2 grid grid-cols-2 gap-2">
                {demo.map((d) => (
                  <button key={d.username} onClick={() => signIn(d.username, d.password)} data-testid={`demo-login-${d.username}`}
                    className="rounded-lg border border-slate-200 bg-white px-3 py-2 text-left text-xs shadow-sm transition hover:border-brand-500 hover:bg-brand-50">
                    <span className="flex items-center gap-1 font-semibold text-navy-900"><CheckCircle2 size={12} className="text-teal-500" />{d.full_name.split(" (")[0]}</span>
                    <span className="text-slate-500">{ROLE_LABEL[d.role]} · {d.username}</span>
                  </button>
                ))}
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
