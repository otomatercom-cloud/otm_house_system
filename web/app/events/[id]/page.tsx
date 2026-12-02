import Link from "next/link";
import Avatar from "@/components/Avatar";
import { EventDetail, odooGet } from "@/lib/odoo";

const PLACE: Record<string, string> = { "1": "🥇 1st", "2": "🥈 2nd", "3": "🥉 3rd" };

export default async function EventPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  if (!/^\d+$/.test(id)) return <div className="center-box"><h1>Event not found</h1></div>;
  const res = await odooGet<{ event: EventDetail; programme: { id: number; name: string } }>(`/otm/house/api/event/${id}`);
  if (!res.ok) return <div className="center-box"><h1>Event not found</h1><p>{res.error}</p></div>;
  const { event: e, programme } = res.data;
  const podium = e.entries.filter((x) => x.position);
  return (
    <>
      <section className="hero">
        <p className="eyebrow"><Link href={`/events?p=${programme.id}`}>← {programme.name}</Link></p>
        <h1>{e.emoji} {e.name}</h1>
        <p className="lead">{e.category}{e.venue ? ` · ${e.venue}` : ""}{e.date ? ` · ${e.date}` : ""}{e.start ? ` · ${e.start}` : ""}</p>
        <div className="hero-stats">
          <div><b>{e.entry_count}</b><span>Entries</span></div>
          <div><b>{e.points.join(" / ")}</b><span>Points 1st/2nd/3rd</span></div>
        </div>
      </section>
      {e.description && <section className="section"><p className="prose">{e.description}</p></section>}
      {e.state === "completed" && podium.length > 0 && (
        <section className="section"><h2>Winners</h2>
          <div className="podium">{podium.map((x) => (
            <div key={x.id} className={`podium-card p${x.position}`} style={{ ["--c" as string]: x.house?.color || "#1d4ed8" }}>
              <div className="place">{PLACE[x.position]}</div>
              <div className="faces">{x.students.slice(0, 4).map((s) => (
                <Avatar key={s.id} src={s.photo} name={s.name} color={x.house?.color || "#1d4ed8"} size={72} />))}</div>
              <b>{x.name}</b><small>{x.house?.name} · +{x.points} pts</small>
            </div>))}</div>
        </section>
      )}
      <section className="section"><h2>Participants</h2>
        {e.entries.length === 0 && <p className="muted">No entries yet.</p>}
        <div className="grid events">{e.entries.map((x) => (
          <div key={x.id} className="event-card" style={{ ["--c" as string]: x.house?.color || "#1d4ed8" }}>
            <b>{x.name}</b>
            <small>{x.house?.name}{x.students[0]?.class_name ? ` · ${x.students[0].class_name}` : ""}</small>
            {!x.attended && <small className="muted">Absent</small>}
          </div>))}</div>
      </section>
    </>
  );
}
