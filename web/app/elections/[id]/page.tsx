import Link from "next/link";
import { notFound } from "next/navigation";
import Avatar from "@/components/Avatar";
import RevealLive from "@/components/RevealLive";
import { ECandidate, EElection, EPost, odooGet } from "@/lib/odoo";

type Props = { params: Promise<{ id: string }> };
const LABEL: Record<string, string> = {
  nomination: "Nominations open", voting: "Voting in progress", closed: "Counting", published: "Results published",
};
const pct = (v: number, t: number) => (t ? Math.round((v / t) * 1000) / 10 : 0);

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
  const school = posts.filter((p) => p.scope !== "house");
  const houseWise = posts.filter((p) => p.scope === "house");
  return (
    <>
      <section className="hero">
        <span className={`st-pill ${e.state}`}>{LABEL[e.state] || e.state}</span>
        <h1>{e.name}</h1>
        <p className="lead">{e.programme}{e.date ? ` · ${e.date}` : ""}</p>
        {e.published ? (
          <div className="hero-stats">
            <div><b>{e.turnout}%</b><span>Turnout</span></div>
            <div><b>{e.voted}</b><span>{e.voters ? `of ${e.voters} voted` : "Votes cast"}</span></div>
            <div><b>{posts.length}</b><span>Posts filled</span></div>
          </div>
        ) : e.reveal ? <p className="lead" style={{ marginTop: 16 }}>Results are being announced live. Watch this page!</p>
        : <p className="lead" style={{ marginTop: 16 }}>{e.state === "voting" ? "Voting is in progress. Results will be announced after counting."
          : e.state === "closed" ? "Voting is closed. Results will be announced soon." : "Candidates for this election."}</p>}
      </section>

      {e.reveal && <section className="block"><RevealLive electionId={e.id} /></section>}
      {!e.reveal && school.length > 0 && (
        <section className="block">
          <h2 className="sub-title">School-wide posts <small>Every student votes</small></h2>
          <div className="posts">
            {school.map((p) => <PostCard key={p.id} p={p} published={e.published} />)}
          </div>
        </section>
      )}

      {!e.reveal && houseWise.map((p) => (
        <section key={p.id} className="block">
          <h2 className="sub-title">{p.name} <small>Each house votes for its own</small></h2>
          <div className="hres">
            {groupByHouse(p).map(([house, cands]) => <HouseCard key={house} house={house} cands={cands} published={e.published} />)}
          </div>
          {e.published && typeof p.nota === "number" && <p className="secret-note">NOTA / skipped: {p.nota}</p>}
        </section>
      ))}

      <section className="block">
        <p className="secret-note">Ballots are secret. The system stores whether a student voted, never how they voted, which booth they used or when.</p>
      </section>
    </>
  );
}

function PostCard({ p, published }: { p: EPost; published: boolean }) {
  const total = p.candidates.reduce((s, c) => s + (c.votes || 0), 0) + (p.nota || 0);
  return (
    <div className="pcard">
      <div className="pc-head"><h3>{p.name}</h3><span>{p.seats} seat{p.seats === 1 ? "" : "s"}</span></div>
      {p.candidates.map((c) => <Row key={c.id} c={c} total={total} published={published} />)}
      {published && typeof p.nota === "number" && (
        <div className="crow">
          <span className="no">–</span>
          <div className="cmain">
            <div className="ctop"><span><b>NOTA</b> <small>None of the above</small></span>
              <span className="v"><b>{p.nota}</b> · {pct(p.nota, total)}%</span></div>
            <div className="ebar"><i style={{ width: `${pct(p.nota, total)}%` }} /></div>
          </div>
        </div>
      )}
    </div>
  );
}

function Row({ c, total, published }: { c: ECandidate; total: number; published: boolean }) {
  const v = c.votes || 0;
  return (
    <div className={`crow ${c.winner ? "win" : ""}`}>
      <span className="no">{c.number}</span>
      <Avatar src={c.photo} name={c.name} color="#14213D" size={44} />
      <div className="cmain">
        <div className="ctop">
          <span><b>{c.name}</b> <small>{c.house?.name ? `${c.house.name} House` : ""}</small></span>
          {published && <span className="v"><b>{v}</b> · {pct(v, total)}%</span>}
        </div>
        {published && <div className="ebar"><i style={{ width: `${pct(v, total)}%` }} /></div>}
      </div>
      {c.winner && <span className="elected">Elected</span>}
      {c.tie && <span className="elected" style={{ background: "#B45309" }}>Tie</span>}
    </div>
  );
}

function HouseCard({ house, cands, published }: { house: string; cands: ECandidate[]; published: boolean }) {
  const color = cands[0]?.house?.color || "#14213D";
  const total = cands.reduce((s, c) => s + (c.votes || 0), 0);
  return (
    <div className="hres-card" style={{ ["--c" as string]: color }}>
      <div className="hres-head"><b>{house}</b>{published && <span>{total} votes</span>}</div>
      <div className="hres-body">
        {cands.map((c) => (
          <div key={c.id}>
            <div className="hres-line">
              <span className="n"><b>{c.name}</b>{c.winner && <span className="tag">Elected</span>}</span>
              {published && <span>{c.votes || 0}</span>}
            </div>
            {published && <div className={`hbar ${c.winner ? "win" : ""}`}><i style={{ width: `${pct(c.votes || 0, total)}%` }} /></div>}
          </div>
        ))}
      </div>
    </div>
  );
}

function groupByHouse(p: EPost): [string, ECandidate[]][] {
  const m = new Map<string, ECandidate[]>();
  p.candidates.forEach((c) => {
    const k = c.house?.name || "—";
    m.set(k, [...(m.get(k) || []), c]);
  });
  return [...m.entries()];
}
