import Link from "next/link";
import { HouseLogo } from "@/components/Avatar";
import AutoRefresh from "@/components/AutoRefresh";
import { BoardRow, EventItem, Programme, odooGet } from "@/lib/odoo";

export const metadata = { title: "Leaderboard" };
type PageProps = { searchParams: Promise<{ p?: string }> };
const MEDAL = ["#8A6A00", "#667085", "#8F5A2B"];

export default async function Leaderboard({ searchParams }: PageProps) {
  const { p } = await searchParams;
  const list = await odooGet<{ programmes: Programme[] }>("/otm/house/api/programmes");
  if (!list.ok || !list.data.programmes.length)
    return <div className="center-box"><h1>No programme yet</h1></div>;
  const progs = list.data.programmes;
  const pid = /^\d+$/.test(p || "") ? Number(p) : progs[0].id;
  const res = await odooGet<{ programme: { id: number; name: string }; events_total: number; events_done: number;
    houses: BoardRow[]; recent: EventItem[] }>(`/otm/house/api/leaderboard/${pid}`);
  if (!res.ok) return <div className="center-box"><h1>Leaderboard unavailable</h1><p>{res.error}</p></div>;
  const { programme, houses, events_done, events_total, recent } = res.data;
  const max = Math.max(1, ...houses.map((h) => h.points));
  const pct = events_total ? Math.round((events_done / events_total) * 100) : 0;
  return (
    <>
      <section className="hero">
        <p className="eyebrow">House Championship</p>
        <h1>Leaderboard</h1>
        <p className="lead">{programme.name} · {events_done} of {events_total} events completed <AutoRefresh /></p>
        {progs.length > 1 && (
          <div className="chips center">
            {progs.map((x) => <Link key={x.id} href={`/leaderboard?p=${x.id}`}
              className={`chip ${x.id === programme.id ? "active" : ""}`}>{x.name}</Link>)}
          </div>
        )}
        <div className="hero-stats"><div><b>{pct}%</b><span>Programme progress</span></div></div>
      </section>

      <section className="board">
        {houses.map((h) => (
          <div key={h.id} className={`board-row rank-${Math.min(h.rank, 4)}`} style={{ ["--c" as string]: h.color }}>
            <div className="board-rank">{h.rank}</div>
            <HouseLogo src={h.logo} name={h.name} color={h.color} height={56} />
            <div className="board-main">
              <div className="board-top">
                <Link href={`/house/${h.id}`}><b>{h.name}</b></Link>
                <span className="medals">
                  <span><i className="g" />{h.gold} gold</span>
                  <span><i className="s" />{h.silver} silver</span>
                  <span><i className="b" />{h.bronze} bronze</span>
                </span>
              </div>
              <div className="bar" aria-label={`${h.points} points`}><i style={{ width: `${(h.points / max) * 100}%` }} /></div>
              {h.by_category.length > 0 && (
                <div className="cat-tags">{h.by_category.map((c) => (
                  <span key={c.category}>{c.category} <b>{c.points}</b></span>))}</div>
              )}
            </div>
            <div className="board-pts"><b>{h.points}</b><span>points</span></div>
          </div>
        ))}
        <p className="board-note">Ranking order: points, then gold, silver and bronze medals. Only events with declared results count.</p>
      </section>

      {recent.length > 0 && (
        <section className="section">
          <h2 className="sub-title">Latest results</h2>
          <div className="rgrid">
            {recent.map((e) => (
              <Link key={e.id} href={`/events/${e.id}`} className="rcard">
                <span className="rc-meta"><b>{e.category}</b><span>{e.date && new Date(e.date + "T00:00:00").toLocaleDateString("en-IN", { day: "numeric", month: "short" })}</span></span>
                <b>{e.name}</b>
                {e.winners.map((w, i) => (
                  <span key={i} className="pl" style={{ ["--c" as string]: w.house.color }}>
                    <i style={{ background: MEDAL[i] || "#667085" }}>{i + 1}</i>
                    <span className="who">{w.name}</span>
                    <em>{w.house.name}</em>
                  </span>))}
              </Link>
            ))}
          </div>
        </section>
      )}
    </>
  );
}
