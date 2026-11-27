// Display formatting only. Amounts arrive from the API as exact decimal strings;
// they are converted to numbers solely to render them.
const inrFmt = new Intl.NumberFormat("en-IN", { minimumFractionDigits: 2, maximumFractionDigits: 2 });

export const inr = (v: unknown) => (v === null || v === undefined || v === "" ? "–" : `₹${inrFmt.format(Number(v))}`);
export const num = (v: unknown, digits = 3) => {
  if (v === null || v === undefined || v === "") return "–";
  const n = Number(v);
  return new Intl.NumberFormat("en-IN", { maximumFractionDigits: digits }).format(n);
};
export const pct = (v: unknown) => (v === null || v === undefined ? "–" : `${Number(v) > 0 ? "+" : ""}${Number(v).toFixed(2)}%`);
export const dt = (v: unknown) => {
  if (!v) return "–";
  const d = new Date(String(v).length === 10 ? `${v}T00:00:00` : String(v));
  return d.toLocaleDateString("en-IN", { day: "2-digit", month: "short", year: "numeric" });
};
export const dtt = (v: unknown) => (v ? new Date(String(v)).toLocaleString("en-IN", { day: "2-digit", month: "short", hour: "2-digit", minute: "2-digit" }) : "–");
export const today = () => new Date().toISOString().slice(0, 10);
export const monthStart = () => { const d = new Date(); return new Date(d.getFullYear(), d.getMonth(), 1, 12).toISOString().slice(0, 10); };
export const unitLabel: Record<string, string> = { kg: "kg", g: "g", l: "L", ml: "ml", pcs: "pcs", pkt: "packets", ctn: "cartons" };
