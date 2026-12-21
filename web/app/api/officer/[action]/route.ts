import { NextRequest } from "next/server";
import { odooPost } from "@/lib/odoo";

const ALLOWED = new Set(["login", "state", "search", "enable", "release", "online_link", "online_toggle"]);

export async function POST(req: NextRequest, ctx: { params: Promise<{ action: string }> }) {
  const { action } = await ctx.params;
  if (!ALLOWED.has(action)) return Response.json({ ok: false, error: "Unknown action" }, { status: 404 });
  const body = await req.json().catch(() => null);
  if (!body || typeof body !== "object") {
    return Response.json({ ok: false, error: "Invalid request" }, { status: 400 });
  }
  const { status, json } = await odooPost(`/otm/election/api/officer/${action}`, body);
  return Response.json(json, { status, headers: { "Cache-Control": "no-store" } });
}
