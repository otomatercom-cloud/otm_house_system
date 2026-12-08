import Link from "next/link";
import { NewsItem, nimgSrc, odooGet } from "@/lib/odoo";

export default async function NewsDetail({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  if (!/^\d+$/.test(id)) return <div className="center-box"><h1>Not found</h1></div>;
  const res = await odooGet<{ item: NewsItem }>(`/otm/house/api/news/${id}`);
  if (!res.ok) return <div className="center-box"><h1>Not found</h1><p>{res.error}</p></div>;
  const n = res.data.item;
  return (
    <article className="article">
      <p className="eyebrow"><Link href="/news">← News</Link> · {n.date}</p>
      <h1>{n.title}</h1>
      {n.summary && <p className="lead left">{n.summary}</p>}
      {n.image && /* eslint-disable-next-line @next/next/no-img-element */ <img className="article-img" src={nimgSrc(n.id, 1200)} alt="" />}
      {/* Body is sanitised by Odoo (fields.Html) */}
      <div className="article-body" dangerouslySetInnerHTML={{ __html: n.body || "" }} />
      {n.link && <p><Link className="chip active" href={n.link}>Open link →</Link></p>}
    </article>
  );
}
