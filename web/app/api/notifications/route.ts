import { odooGet, NewsItem } from "@/lib/odoo";

export async function GET() {
  const res = await odooGet<{ items: NewsItem[]; banner: NewsItem | null }>("/otm/house/api/notifications");
  if (!res.ok) return Response.json({ items: [], banner: null });
  return Response.json({ items: res.data.items, banner: res.data.banner }, {
    headers: { "Cache-Control": "no-store" },
  });
}
