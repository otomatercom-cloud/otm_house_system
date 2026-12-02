import { NextRequest } from "next/server";
import { odooPost } from "@/lib/odoo";

const ALLOWED = new Set(["state", "unlock", "search", "enable", "cancel", "cast"]);

export async function POST(req: NextRequest, ctx: { params: Promise<{ action: string }> }) {
  const { action } = await ctx.params;
  if (!ALLOWED.has(action)) return Response.json({ ok: false, error: "Unknown action" }, { status: 404 });
  const body = await req.json().catch(() => null);
  if (!body || typeof body !== "object") {
    return Response.json({ ok: false, error: "Invalid request" }, { status: 400 });
  }
  const { status, json } = await odooPost(`/otm/election/api/booth/${action}`, body);
  return Response.json(json, { status, headers: { "Cache-Control": "no-store" } });
}
