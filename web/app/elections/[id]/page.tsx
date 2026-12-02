import Link from "next/link";
import { notFound } from "next/navigation";
import Avatar from "@/components/Avatar";
import { ECandidate, EElection, EPost, odooGet } from "@/lib/odoo";

type Props = { params: Promise<{ id: string }> };

export default async function ElectionDetail({ params }: Props) {
  const { id } = await params;
  if (!/^\d+$/.test(id)) notFound();
  const res = await odooGet<{ election: EElection; posts: EPost[] }>(`/otm/election/api/election/${id}`);
  if (!res.ok) {
    if (res.status === 404) notFound();
    return <div className="center-box"><h1>{res.code === "login" ? "Login required" : "Unavailable"}</h1>
      <p>{res.error}</p><Link className="btn" href="/elections">Back</Link></div>;
  }
  const { election: e, posts } = res.data;
  const winners = posts.flatMap((p) => p.candidates.filter((c) => c.winner).map((c) => ({ p, c })));
  return (
    <>
      <section className="hero">
        <p className="eyebrow">{e.programme}{e.date ? ` · ${e.date}` : ""}</p>
        <h1>{e.name}</h1>
        {e.published ? (
          <div className="hero-stats">
            <div><b>{e.voted}</b><span>Votes cast</span></div>
            <div><b>{e.turnout}%</b><span>Turnout</span></div>
          </div>
        ) : <p className="lead">{e.state === "voting" ? "Voting is in progress. Results will be announced after counting."
          : e.state === "closed" ? "Voting is closed. Results will be announced soon." : "Candidates for this election."}</p>}
      </section>

      {e.published && winners.length > 0 && (
        <section className="content">
          <h2 className="section-title">Elected Council</h2>
          <div className="grid students">
            {winners.map(({ p, c }) => (
              <article key={c.id} className="student-card winner" style={{ ["--c" as string]: c.house?.color || "#1d4ed8" }}>
                <Avatar src={c.photo} name={c.name} color={c.house?.color || "#1d4ed8"} size={120} />
                <h3>{c.name}</h3>
                <p><b>{p.name}</b></p>
                {c.house && <small style={{ color: c.house.color }}>{c.house.name} House</small>}
              </article>
            ))}
          </div>
        </section>
      )}

      {posts.map((p) => (
        <section key={p.id} className="content">
          <h2 className="section-title">{p.name}
            <small>{p.scope === "house" ? "House-wise" : "Whole school"}</small></h2>
          {groupByHouse(p).map(([house, cands]) => (
            <div key={house}>
              {p.scope === "house" && <h3 className="house-sub">{house} House</h3>}
              <div className="grid students">
                {cands.map((c) => <Candidate key={c.id} c={c} published={e.published} max={Math.max(...cands.map((x) => x.votes || 0), 1)} />)}
              </div>
            </div>
          ))}
          {e.published && typeof p.nota === "number" && <p className="count">NOTA / skipped: {p.nota}</p>}
        </section>
      ))}
    </>
  );
}

function groupByHouse(p: EPost): [string, ECandidate[]][] {
  if (p.scope !== "house") return [["All", p.candidates]];
  const m = new Map<string, ECandidate[]>();
  p.candidates.forEach((c) => {
    const k = c.house?.name || "—";
    m.set(k, [...(m.get(k) || []), c]);
  });
  return [...m.entries()];
}

function Candidate({ c, published, max }: { c: ECandidate; published: boolean; max: number }) {
  const color = c.house?.color || "#1d4ed8";
  return (
    <article className={`student-card ${c.winner ? "winner" : ""}`} style={{ ["--c" as string]: color }}>
      <span className="ballot-no">{c.number}</span>
      <Avatar src={c.photo} name={c.name} color={color} size={120} />
      <h3>{c.name}{c.winner && <span className="badge">Elected</span>}{c.tie && <span className="badge tie">Tie</span>}</h3>
      <p>{c.class_name && `Class ${c.class_name}`}</p>
      {c.symbol && <Avatar src={c.symbol} name={c.name} color={color} size={44} round={false} />}
      {published && (
        <div className="bar" aria-label={`${c.votes} votes`}>
          <i style={{ width: `${Math.round(((c.votes || 0) / max) * 100)}%`, background: color }} />
          <span>{c.votes} votes</span>
        </div>
      )}
    </article>
  );
}
