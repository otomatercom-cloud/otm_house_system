import Link from "next/link";
import Avatar, { HouseLogo } from "@/components/Avatar";
import AutoRefresh from "@/components/AutoRefresh";
import { BoardRow, EventItem, Programme, odooGet } from "@/lib/odoo";

export const metadata = { title: "Leaderboard" };
type PageProps = { searchParams: Promise<{ p?: string }> };
const MEDAL = ["🥇", "🥈", "🥉"];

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
  return (
    <>
      <section className="hero">
        <p className="eyebrow">House Championship</p>
        <h1>{programme.name}</h1>
        <p className="lead">{events_done} of {events_total} events completed <AutoRefresh /></p>
        {progs.length > 1 && (
          <div className="chips center">
            {progs.map((x) => <Link key={x.id} href={`/leaderboard?p=${x.id}`}
              className={`chip ${x.id === programme.id ? "active" : ""}`}>{x.name}</Link>)}
          </div>
        )}
      </section>
      <section className="board">
        {houses.map((h) => (
          <div key={h.id} className={`board-row rank-${Math.min(h.rank, 4)}`} style={{ ["--c" as string]: h.color }}>
            <div className="board-rank">{MEDAL[h.rank - 1] || h.rank}</div>
            <HouseLogo src={h.logo} name={h.name} color={h.color} height={56} />
            <div className="board-main">
              <div className="board-top"><Link href={`/house/${h.id}`}><b>{h.name}</b></Link>
                <span className="board-medals">🥇{h.gold} 🥈{h.silver} 🥉{h.bronze}</span></div>
              <div className="bar"><i style={{ width: `${(h.points / max) * 100}%` }} /></div>
              {h.by_category.length > 0 && (
                <div className="cat-tags">{h.by_category.map((c) => (
                  <span key={c.category}>{c.emoji} {c.category} <b>{c.points}</b></span>))}</div>
              )}
            </div>
            <div className="board-pts"><b>{h.points}</b><span>pts</span></div>
          </div>
        ))}
      </section>
      {recent.length > 0 && (
        <section className="section">
          <h2>Latest results</h2>
          <div className="grid events">
            {recent.map((e) => (
              <Link key={e.id} href={`/events/${e.id}`} className="event-card">
                <span className="ev-emoji">{e.emoji || "🎯"}</span>
                <b>{e.name}</b>
                {e.winners.map((w, i) => (
                  <span key={i} className="winner" style={{ ["--c" as string]: w.house.color }}>
                    🥇 {w.name} · {w.house.name}</span>))}
              </Link>
            ))}
          </div>
        </section>
      )}
    </>
  );
}
