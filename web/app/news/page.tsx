import Link from "next/link";
import { NewsItem, nimgSrc, odooGet } from "@/lib/odoo";

export const metadata = { title: "News" };
type PageProps = { searchParams: Promise<{ k?: string; page?: string }> };
const ICON: Record<string, string> = { info: "ℹ️", success: "🎉", warning: "⚠️", urgent: "🚨" };

export default async function News({ searchParams }: PageProps) {
  const { k, page } = await searchParams;
  const kind = k === "news" || k === "notice" ? k : "";
  const pg = /^\d+$/.test(page || "") ? Number(page) : 1;
  const res = await odooGet<{ items: NewsItem[]; pages: number }>(`/otm/house/api/news?kind=${kind}&page=${pg}`);
  if (!res.ok) return <div className="center-box"><h1>News unavailable</h1><p>{res.error}</p></div>;
  const { items, pages } = res.data;
  const q = (kk: string, p = 1) => `/news?${kk ? `k=${kk}&` : ""}page=${p}`;
  return (
    <>
      <section className="hero"><p className="eyebrow">Stay updated</p><h1>News &amp; Notices</h1>
        <div className="chips center">
          <Link href={q("")} className={`chip ${!kind ? "active" : ""}`}>All</Link>
          <Link href={q("news")} className={`chip ${kind === "news" ? "active" : ""}`}>News</Link>
          <Link href={q("notice")} className={`chip ${kind === "notice" ? "active" : ""}`}>Notices</Link>
        </div></section>
      <section className="section">
        {items.length === 0 && <div className="center-box"><p>Nothing posted yet.</p></div>}
        <div className="news-list">
          {items.map((n) => (
            <Link key={n.id} href={n.kind === "news" ? `/news/${n.id}` : (n.link || "/news")} className={`news-card lvl-${n.level}`}>
              {n.image && /* eslint-disable-next-line @next/next/no-img-element */ <img src={nimgSrc(n.id, 600)} alt="" loading="lazy" />}
              <div>
                <small>{n.pinned ? "📌 " : ""}{ICON[n.level]} {n.kind === "news" ? "News" : "Notice"} · {n.date}</small>
                <b>{n.title}</b>
                {n.summary && <p>{n.summary}</p>}
              </div>
            </Link>
          ))}
        </div>
        {pages > 1 && (
          <div className="chips center pager">
            {Array.from({ length: pages }, (_, i) => i + 1).map((n) => (
              <Link key={n} href={q(kind, n)} className={`chip ${n === pg ? "active" : ""}`}>{n}</Link>))}
          </div>)}
      </section>
    </>
  );
}
