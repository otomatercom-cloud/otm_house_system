import Link from "next/link";
import { EventItem, Programme, odooGet } from "@/lib/odoo";

export const metadata = { title: "Events" };
type PageProps = { searchParams: Promise<{ p?: string; cat?: string }> };
const STATE: Record<string, string> = { scheduled: "Upcoming", live: "Live now", completed: "Results out" };

export default async function Events({ searchParams }: PageProps) {
  const { p, cat } = await searchParams;
  const list = await odooGet<{ programmes: Programme[] }>("/otm/house/api/programmes");
  if (!list.ok || !list.data.programmes.length)
    return <div className="center-box"><h1>No programme yet</h1></div>;
  const progs = list.data.programmes;
  const pid = /^\d+$/.test(p || "") ? Number(p) : progs[0].id;
  const res = await odooGet<{ programme: { id: number; name: string }; categories: string[]; events: EventItem[] }>(
    `/otm/house/api/events/${pid}`);
  if (!res.ok) return <div className="center-box"><h1>Events unavailable</h1><p>{res.error}</p></div>;
  const { programme, categories } = res.data;
  const events = res.data.events.filter((e) => !cat || e.category === cat);
  const days = new Map<string, EventItem[]>();
  for (const e of events) { const k = e.date || "Date to be announced"; days.set(k, [...(days.get(k) || []), e]); }
  const q = (c?: string) => `/events?p=${pid}${c ? `&cat=${encodeURIComponent(c)}` : ""}`;
  return (
    <>
      <section className="hero">
        <p className="eyebrow">Programme Chart</p>
        <h1>{programme.name}</h1>
        <p className="lead">Schedule, participants and winners of every event.</p>
        {progs.length > 1 && (
          <div className="chips center">{progs.map((x) => (
            <Link key={x.id} href={`/events?p=${x.id}`} className={`chip ${x.id === programme.id ? "active" : ""}`}>{x.name}</Link>))}</div>
        )}
        <div className="chips center">
          <Link href={q()} className={`chip ${!cat ? "active" : ""}`}>All</Link>
          {categories.map((c) => <Link key={c} href={q(c)} className={`chip ${cat === c ? "active" : ""}`}>{c}</Link>)}
        </div>
      </section>
      <section className="section">
        {events.length === 0 && <div className="center-box"><p>No events scheduled yet.</p></div>}
        {[...days.entries()].map(([day, evs]) => (
          <div key={day} className="day">
            <h2 className="day-title">{/^\d{4}-/.test(day)
              ? new Date(day + "T00:00:00").toLocaleDateString("en-IN", { weekday: "long", day: "numeric", month: "long" }) : day}</h2>
            {evs.map((e) => (
              <Link key={e.id} href={`/events/${e.id}`} className="event-row">
                <span className="ev-time">{e.start || "—"}{e.end ? `–${e.end}` : ""}</span>
                <span className="ev-emoji">{e.emoji || "🎯"}</span>
                <span className="ev-main"><b>{e.name}</b>
                  <small>{e.category}{e.venue ? ` · ${e.venue}` : ""} · {e.type === "group" ? "Group" : "Individual"} · {e.entry_count} entries</small>
                  {e.winners.map((w, i) => (
                    <small key={i} className="winner" style={{ ["--c" as string]: w.house.color }}>🥇 {w.name} · {w.house.name}</small>))}
                </span>
                <span className={`state-pill ${e.state}`}>{STATE[e.state] || e.state}</span>
              </Link>
            ))}
          </div>
        ))}
      </section>
    </>
  );
}
