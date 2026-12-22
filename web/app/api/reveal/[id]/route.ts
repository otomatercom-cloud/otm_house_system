import { NextRequest } from "next/server";
import { odooHeaders, odooUrl } from "@/lib/odoo";

export async function GET(_req: NextRequest, ctx: { params: Promise<{ id: string }> }) {
  const { id } = await ctx.params;
  if (!/^\d+$/.test(id)) return Response.json({ ok: false, error: "Not found" }, { status: 404 });
  const res = await fetch(odooUrl(`/otm/election/api/reveal/${id}`), { headers: odooHeaders(), cache: "no-store" });
  const json = await res.json().catch(() => ({ ok: false, error: "Unavailable" }));
  return Response.json(json, { status: res.status, headers: { "Cache-Control": "no-store" } });
}
