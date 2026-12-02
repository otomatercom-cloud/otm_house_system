import { NextRequest } from "next/server";
import { odooHeaders, odooUrl } from "@/lib/odoo";

export async function GET(req: NextRequest, ctx: { params: Promise<{ id: string }> }) {
  const { id } = await ctx.params;
  if (!/^\d+$/.test(id)) return new Response("Not found", { status: 404 });
  const w = req.nextUrl.searchParams.get("w");
  const q = w && /^\d{2,4}$/.test(w) ? `?w=${w}` : "";
  try {
    const res = await fetch(odooUrl(`/otm/gallery/img/${id}${q}`), { headers: odooHeaders(), cache: "no-store" });
    if (!res.ok) return new Response("Not found", { status: 404 });
    return new Response(res.body, {
      headers: {
        "Content-Type": res.headers.get("content-type") || "image/jpeg",
        "Cache-Control": "public, max-age=86400, stale-while-revalidate=604800",
      },
    });
  } catch {
    return new Response("Unavailable", { status: 503 });
  }
}
