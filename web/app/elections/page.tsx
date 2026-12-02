import Link from "next/link";
import { odooGet } from "@/lib/odoo";

export const metadata = { title: "Elections" };
const LABEL: Record<string, string> = {
  nomination: "Nominations open", voting: "Voting in progress", closed: "Counting", published: "Results declared",
};

export default async function Elections() {
  const res = await odooGet<{ elections: { id: number; name: string; state: string; date: string; programme: string }[] }>(
    "/otm/election/api/elections");
  if (!res.ok) return <div className="center-box"><h1>Elections unavailable</h1><p>{res.error}</p></div>;
  const list = res.data.elections;
  return (
    <>
      <section className="hero"><p className="eyebrow">Student Council</p><h1>Elections</h1>
        <p className="lead">Meet the candidates and see who leads our houses.</p></section>
      <section className="grid houses">
        {list.length === 0 && <div className="center-box"><p>No election has been announced yet.</p></div>}
        {list.map((e) => (
          <Link key={e.id} href={`/elections/${e.id}`} className="house-card" style={{ ["--c" as string]: "#1d4ed8" }}>
            <div className="house-band" />
            <h2>{e.name}</h2>
            <p className="motto">{e.programme}{e.date ? ` · ${e.date}` : ""}</p>
            <span className={`state-pill ${e.state}`}>{LABEL[e.state] || e.state}</span>
            <span className="cta">View →</span>
          </Link>
        ))}
      </section>
    </>
  );
}
