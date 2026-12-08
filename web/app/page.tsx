import Link from "next/link";
import Avatar from "@/components/Avatar";
import { imgSrc, BoardRow, EventItem, House, NewsItem, Programme, odooGet } from "@/lib/odoo";

type PageProps = { searchParams: Promise<{ p?: string }> };
const LEVEL: Record<string, string> = { info: "Info", success: "Good news", warning: "Important", urgent: "Urgent" };

export default async function Home({ searchParams }: PageProps) {
  const { p } = await searchParams;
  const list = await odooGet<{ programmes: Programme[] }>("/otm/house/api/programmes");
  if (!list.ok) return <Notice title="Houses are not available right now" text={list.error} />;
  const progs = list.data.programmes;
  if (!progs.length) return <Notice title="No programme published yet" text="Please check back soon." />;
  const pid = /^\d+$/.test(p || "") ? Number(p) : progs[0].id;
  const res = await odooGet<{ programme: Programme; houses: House[] }>(`/otm/house/api/programme/${pid}`);
  if (!res.ok) {
    return res.code === "login"
      ? <Notice title="Login required" text="This programme is visible to logged-in members only." />
      : <Notice title="Programme not found" text={res.error} />;
  }
  const { programme, houses } = res.data;

  // Optional extras: if one of these calls fails the section is simply hidden.
  const [board, news, events] = await Promise.all([
    odooGet<{ events_total: number; events_done: number; houses: BoardRow[] }>(`/otm/house/api/leaderboard/${pid}`),
    odooGet<{ items: NewsItem[] }>("/otm/house/api/news?kind=&page=1"),
    odooGet<{ events: EventItem[] }>(`/otm/house/api/events/${pid}`),
  ]);
  const standings = board.ok ? board.data.houses : [];
  const max = Math.max(1, ...standings.map((h) => h.points));
  const newsItems = news.ok ? news.data.items.slice(0, 3) : [];
  const upcoming = events.ok ? events.data.events.filter((e) => e.state !== "completed").slice(0, 3) : [];

  return (
    <>
      <section className="hero hero-split">
        <div className="hero-main">
          <p className="eyebrow">{programme.academic_year ? `Academic year ${programme.academic_year}` : "Our Houses"}</p>
          <h1>{programme.name}</h1>
          {programme.description
            ? <p className="lead">{programme.description}</p>
            : <p className="lead">Meet our houses, follow the live scoreboard and see which house leads this year’s championship.</p>}
          {progs.length > 1 && (
            <div className="chips center">
              {progs.map((x) => (
                <Link key={x.id} href={`/?p=${x.id}`} className={`chip ${x.id === programme.id ? "active" : ""}`}>{x.name}</Link>
              ))}
            </div>
          )}
          <div className="hero-stats">
            <div><b>{houses.length}</b><span>Houses</span></div>
            <div><b>{programme.student_count.toLocaleString("en-IN")}</b><span>Students</span></div>
            {board.ok && <div><b>{board.data.events_done} / {board.data.events_total}</b><span>Events done</span></div>}
          </div>
        </div>

        {standings.length > 0 && (
          <aside className="standings" aria-label="Championship standings">
            <div className="st-head"><b>Championship standings</b><span className="st-live">Live</span></div>
            {standings.map((s) => (
              <div key={s.id} className="st-row" style={{ ["--c" as string]: s.color }}>
                <div className="st-line">
                  <span><em>{s.rank}</em><i />{s.name}</span>
                  <b>{s.points} <small>pts</small></b>
                </div>
                <div className="st-track"><i style={{ width: `${(s.points / max) * 100}%` }} /></div>
              </div>
            ))}
            <Link href="/leaderboard">Open full leaderboard</Link>
          </aside>
        )}
      </section>

      <section className="block">
        <div className="block-head">
          <h2>Our houses</h2>
          <span>Select a house to browse its students</span>
        </div>
        <div className="houses-grid">
          {houses.map((h) => (
            <Link key={h.id} href={`/house/${h.id}`} className="hcard" style={{ ["--c" as string]: h.color }}>
              <div className="hc-top">
                <span className="hc-name">{h.name}</span>
                <span className="hc-mark" aria-hidden="true">
                  {h.logo
                    // eslint-disable-next-line @next/next/no-img-element
                    ? <img src={imgSrc(h.logo, 256)} alt="" />
                    : h.name.charAt(0).toUpperCase()}
                </span>
              </div>
              <div className="hc-body">
                {h.motto && <p className="hc-motto">“{h.motto}”</p>}
                <div className="hc-stats">
                  <div><b>{h.student_count}</b><span>Students</span></div>
                  <div><b>{h.boys}</b><span>Boys</span></div>
                  <div><b>{h.girls}</b><span>Girls</span></div>
                </div>
                {h.captain && (
                  <div className="hc-cap">
                    <Avatar src={h.captain.photo} name={h.captain.name} color={h.color} size={40} />
                    <span><small>House captain</small><b>{h.captain.name}</b></span>
                  </div>
                )}
                <span className="hc-cta">View house →</span>
              </div>
            </Link>
          ))}
        </div>
      </section>

      {(newsItems.length > 0 || upcoming.length > 0) && (
        <section className="duo">
          {newsItems.length > 0 && (
            <div className="wcard wide">
              <div className="wc-head"><h2>Latest news</h2><Link href="/news">All news</Link></div>
              {newsItems.map((n) => (
                <Link key={n.id} href={n.kind === "news" ? `/news/${n.id}` : (n.link || "/news")} className="nrow">
                  <span className={`pill lvl-${n.level}`}>{LEVEL[n.level] || "Info"}</span>
                  <span><b>{n.title}</b><small>{n.date}</small></span>
                </Link>
              ))}
            </div>
          )}
          {upcoming.length > 0 && (
            <div className="wcard slim">
              <div className="wc-head"><h2>Coming up</h2><Link href="/events">Programme</Link></div>
              {upcoming.map((e) => {
                const d = e.date ? new Date(e.date + "T00:00:00") : null;
                return (
                  <Link key={e.id} href={`/events/${e.id}`} className="urow">
                    <span className="datebox">
                      <b>{d ? String(d.getDate()).padStart(2, "0") : "—"}</b>
                      <span>{d ? d.toLocaleString("en-IN", { month: "short" }).toUpperCase() : "TBA"}</span>
                    </span>
                    <span><b>{e.name}</b><small>{[e.start, e.venue].filter(Boolean).join(" · ") || "Details soon"}</small></span>
                  </Link>
                );
              })}
            </div>
          )}
        </section>
      )}
    </>
  );
}

function Notice({ title, text }: { title: string; text: string }) {
  return <div className="center-box"><h1>{title}</h1><p>{text}</p></div>;
}
