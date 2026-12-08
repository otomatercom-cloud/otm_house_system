import Link from "next/link";
import { EventItem, Programme, odooGet } from "@/lib/odoo";

export const metadata = { title: "Events" };
type PageProps = { searchParams: Promise<{ p?: string; cat?: string }> };
const STATE: Record<string, string> = { scheduled: "Upcoming", live: "Live now", completed: "Results declared" };
const COLORS = ["#7C3AED", "#DB2777", "#B45309", "#0E7490", "#4F46E5", "#15803D", "#BE123C", "#0369A1"];
const TZ = process.env.NEXT_PUBLIC_TZ || "Asia/Kolkata";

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
  const all = res.data.events;
  const events = all.filter((e) => !cat || e.category === cat);
  const days = new Map<string, EventItem[]>();
  for (const e of events) { const k = e.date || "Date to be announced"; days.set(k, [...(days.get(k) || []), e]); }
  const q = (c?: string) => `/events?p=${pid}${c ? `&cat=${encodeURIComponent(c)}` : ""}`;
  const dot = (c: string) => COLORS[Math.max(0, categories.indexOf(c)) % COLORS.length];
  const today = new Date().toLocaleDateString("en-CA", { timeZone: TZ });
  const isDate = (d: string) => /^\d{4}-/.test(d);
  const fmt = (d: string, o: Intl.DateTimeFormatOptions) => new Date(d + "T00:00:00").toLocaleDateString("en-IN", o);
  const doneCount = all.filter((e) => e.state === "completed").length;

  return (
    <>
      <section className="hero">
        <p className="eyebrow">Programme Chart</p>
        <h1>Events programme</h1>
        <p className="lead">{programme.name} · {all.length} events, {doneCount} with results declared.</p>
        {progs.length > 1 && (
          <div className="chips center">{progs.map((x) => (
            <Link key={x.id} href={`/events?p=${x.id}`} className={`chip ${x.id === programme.id ? "active" : ""}`}>{x.name}</Link>))}</div>
        )}
      </section>

      <section className="section">
        {days.size > 0 && (
          <div className="dstrip">
            {[...days.entries()].map(([day, evs]) => {
              const done = evs.filter((e) => e.state === "completed").length;
              const on = day === today;
              return (
                <a key={day} href={`#day-${day}`} className={`dcard ${on ? "on" : ""}`}>
                  <small>{isDate(day) ? fmt(day, { weekday: "short" }) : "TBA"}{on ? " · Today" : ""}</small>
                  <b>{isDate(day) ? fmt(day, { day: "numeric", month: "short" }) : day}</b>
                  <span>{evs.length} event{evs.length === 1 ? "" : "s"} · {done === evs.length ? "all declared" : `${done} declared`}</span>
                </a>
              );
            })}
          </div>
        )}
        <div className="cats">
          <Link href={q()} className={`chip ${!cat ? "active" : ""}`}>All events</Link>
          {categories.map((c) => (
            <Link key={c} href={q(c)} className={`chip ${cat === c ? "active" : ""}`} style={{ ["--d" as string]: dot(c) }}>
              <i className="cdot" />{c}
            </Link>
          ))}
        </div>

        {events.length === 0 && <div className="center-box"><p>No events scheduled yet.</p></div>}
        {[...days.entries()].map(([day, evs]) => (
          <div key={day} id={`day-${day}`} className="day">
            <h2 className="day-title">
              {isDate(day) ? fmt(day, { weekday: "long", day: "numeric", month: "long" }) : day}
              <small>{day === today ? "Today · " : ""}{evs.length} event{evs.length === 1 ? "" : "s"}</small>
            </h2>
            <div className="daycard">
              {evs.map((e) => (
                <Link key={e.id} href={`/events/${e.id}`} className="event-row">
                  <span className="ev-time">{e.start || "—"}</span>
                  <span className="ev-main"><b>{e.name}</b>
                    <span className="ev-meta">
                      <span style={{ ["--d" as string]: dot(e.category) }}><i className="cdot" />{e.category}</span>
                      <span>{e.type === "group" ? "Group" : "Individual"}</span>
                      {e.venue && <span>{e.venue}</span>}
                    </span>
                  </span>
                  <span className="ev-detail">
                    {e.winners.length > 0
                      ? <>Winner: <b>{e.winners[0].name}</b>, {e.winners[0].house.name}</>
                      : `${e.entry_count} ${e.entry_count === 1 ? "entry" : "entries"}`}
                  </span>
                  <span className={`state-pill ${e.state}`}>{STATE[e.state] || e.state}</span>
                </Link>
              ))}
            </div>
          </div>
        ))}
      </section>
    </>
  );
}
