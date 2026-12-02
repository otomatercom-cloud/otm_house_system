import Link from "next/link";
import Avatar from "@/components/Avatar";
import { House, Programme, odooGet } from "@/lib/odoo";

type PageProps = { searchParams: Promise<{ p?: string }> };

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
  return (
    <>
      <section className="hero">
        <p className="eyebrow">{programme.academic_year || "Our Houses"}</p>
        <h1>{programme.name}</h1>
        {programme.description && <p className="lead">{programme.description}</p>}
        <div className="hero-stats">
          <div><b>{houses.length}</b><span>Houses</span></div>
          <div><b>{programme.student_count}</b><span>Students</span></div>
        </div>
        {progs.length > 1 && (
          <div className="chips center">
            {progs.map((x) => (
              <Link key={x.id} href={`/?p=${x.id}`} className={`chip ${x.id === programme.id ? "active" : ""}`}>
                {x.name}
              </Link>
            ))}
          </div>
        )}
      </section>
      <section className="grid houses">
        {houses.map((h) => (
          <Link key={h.id} href={`/house/${h.id}`} className="house-card" style={{ ["--c" as string]: h.color }}>
            <div className="house-band" />
            <Avatar src={h.logo} name={h.name} color={h.color} size={104} round={false} />
            <h2>{h.name}</h2>
            {h.motto && <p className="motto">“{h.motto}”</p>}
            <div className="meta">
              <span><b>{h.student_count}</b> students</span>
              <span><b>{h.boys}</b> boys</span>
              <span><b>{h.girls}</b> girls</span>
            </div>
            {h.captain && <p className="captain">Captain: <b>{h.captain.name}</b></p>}
            <span className="cta">View house →</span>
          </Link>
        ))}
      </section>
    </>
  );
}

function Notice({ title, text }: { title: string; text: string }) {
  return <div className="center-box"><h1>{title}</h1><p>{text}</p></div>;
}
