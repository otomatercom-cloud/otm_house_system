import { NextRequest } from "next/server";
import { odooHeaders, odooUrl } from "@/lib/odoo";

export async function GET(req: NextRequest, ctx: { params: Promise<{ kind: string; id: string }> }) {
  const { kind, id } = await ctx.params;
  if (!["symbol", "photo"].includes(kind) || !/^\d+$/.test(id)) return new Response("Not found", { status: 404 });
  const w = req.nextUrl.searchParams.get("w");
  const size = w && /^\d{2,3}$/.test(w) ? `?w=${w}` : "";
  try {
    const res = await fetch(odooUrl(`/otm/election/img/${kind}/${id}${size}`), { headers: odooHeaders(), cache: "no-store" });
    if (!res.ok) return new Response("Not found", { status: 404 });
    return new Response(res.body, { headers: {
      "Content-Type": res.headers.get("content-type") || "image/png",
      "Cache-Control": "public, max-age=600, stale-while-revalidate=3600" } });
  } catch {
    return new Response("Unavailable", { status: 503 });
  }
}
