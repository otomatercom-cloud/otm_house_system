import Link from "next/link";
import { odooGet } from "@/lib/odoo";

export const metadata = { title: "Elections" };
const LABEL: Record<string, string> = {
  nomination: "Nominations open", voting: "Voting in progress", closed: "Counting", published: "Results published",
};

export default async function Elections() {
  const res = await odooGet<{ elections: { id: number; name: string; state: string; date: string; programme: string }[] }>(
    "/otm/election/api/elections");
  if (!res.ok) return <div className="center-box"><h1>Elections unavailable</h1><p>{res.error}</p></div>;
  const list = res.data.elections;
  return (
    <>
      <section className="hero">
        <p className="eyebrow">Student Council</p>
        <h1>Elections</h1>
        <p className="lead">Meet the candidates and see who leads our houses.</p>
        <p style={{ marginTop: 16 }}><Link className="btn" href="/elections/how-to-vote">How to vote · try a practice ballot</Link></p>
      </section>
      <section className="block">
        {list.length === 0 && <div className="center-box"><p>No election has been announced yet.</p></div>}
        <div className="el-grid">
          {list.map((e) => (
            <Link key={e.id} href={`/elections/${e.id}`} className="el-card">
              <span className={`st-pill ${e.state}`}>{LABEL[e.state] || e.state}</span>
              <h2>{e.name}</h2>
              <p>{e.programme}{e.date ? ` · ${e.date}` : ""}</p>
              <span className="cta">View →</span>
            </Link>
          ))}
        </div>
      </section>
    </>
  );
}
