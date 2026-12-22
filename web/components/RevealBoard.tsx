"use client";
import { useEffect, useMemo, useRef, useState } from "react";
import Avatar from "./Avatar";
import { imgSrc } from "@/lib/odoo";

type RCand = { id: number; number: number; name: string; photo: string; house: string };
type Group = {
  id: number; stage: number; max_stage: number; nota?: number;
  post: { id: number; name: string; seats: number; scope: string };
  house: { name: string; color: string } | null;
  candidates: RCand[];
  revealed: { id: number; votes: number; rank: number; result: string }[];
  anim: { stream: number[]; shown_pct: number } | null;
};

export default function RevealBoard({ electionId, onAllDone }: { electionId: number; onAllDone?: () => void }) {
  const [groups, setGroups] = useState<Group[]>([]);
  const [loaded, setLoaded] = useState(false);

  useEffect(() => {
    let stop = false;
    async function load() {
      try {
        const r = await fetch(`/api/reveal/${electionId}`, { cache: "no-store" });
        const j = await r.json();
        if (!stop && j.ok) { setGroups(j.groups); setLoaded(true); }
      } catch { /* keep the last screen */ }
    }
    load();
    const t = setInterval(() => { if (!document.hidden) load(); }, 3000);
    return () => { stop = true; clearInterval(t); };
  }, [electionId]);

  const allDone = loaded && groups.length > 0 && groups.every((g) => g.stage >= g.max_stage);
  useEffect(() => { if (allDone) onAllDone?.(); }, [allDone, onAllDone]);

  if (!loaded) return <p className="muted" style={{ textAlign: "center" }}>Loading…</p>;
  return (
    <div className="reveal-wrap">
      {groups.map((g) => <GroupCard key={g.id} g={g} />)}
    </div>
  );
}

function GroupCard({ g }: { g: Group }) {
  const title = g.house ? `${g.post.name} · ${g.house.name}` : g.post.name;
  const done = g.stage >= g.max_stage;
  return (
    <div className={`rv-card ${done ? "done" : ""}`} style={{ ["--c" as string]: g.house?.color || "#14213D" }}>
      <div className="rv-head">
        <h3>{title}</h3>
        <span className={`rv-pill s${Math.min(g.stage, 2)}`}>
          {g.stage === 0 ? "Counting soon" : g.stage === 1 ? "Counting…" : done ? "Result" : "Revealing…"}
        </span>
      </div>
      {g.stage === 0 && <Waiting g={g} />}
      {g.stage === 1 && g.anim && <Counting g={g} />}
      {g.stage >= 2 && <Reveal g={g} done={done} />}
    </div>
  );
}

function Waiting({ g }: { g: Group }) {
  return (
    <div>
      <p className="rv-note">Votes are counted and verified. The result will be announced here live.</p>
      <div className="rv-grid">
        {g.candidates.map((c) => (
          <div key={c.id} className="rv-cand">
            <Avatar src={imgSrc(c.photo, 96)} name={c.name} color="#14213D" size={44} />
            <b>{c.name}</b>
          </div>
        ))}
      </div>
    </div>
  );
}

function Counting({ g }: { g: Group }) {
  const stream = g.anim!.stream;
  const [n, setN] = useState(0);
  const streamRef = useRef(stream);
  streamRef.current = stream;
  const key = `${g.id}:${stream.length}:${stream.slice(0, 5).join(",")}`;

  // restarts only when the stream really changes (polling returns a new array object every 3s)
  useEffect(() => {
    const len = streamRef.current.length;
    setN(0);
    const delay = Math.max(40, Math.min(400, Math.floor(12000 / Math.max(len, 1))));
    let i = 0;
    const t = setInterval(() => {
      i += 1; setN(i);
      if (i >= len) clearInterval(t);
    }, delay);
    return () => clearInterval(t);
  }, [key]);

  const tally = useMemo(() => {
    const m = new Map<number, number>();
    for (let i = 0; i < n; i++) m.set(stream[i], (m.get(stream[i]) || 0) + 1);
    return m;
  }, [n, stream]);
  const max = Math.max(1, ...Array.from(tally.values()));
  const lead = useMemo(() => {
    let best = -1, id = 0;
    g.candidates.forEach((c) => { const v = tally.get(c.id) || 0; if (v > best) { best = v; id = c.id; } });
    return best > 0 ? id : 0;
  }, [tally, g.candidates]);
  const hasNota = stream.includes(0);
  const finished = n >= stream.length;

  return (
    <div>
      <p className="rv-note">Live count: votes are shown one by one in a shuffled order. <b>{n}</b> counted so far.</p>
      {g.candidates.map((c) => {
        const v = tally.get(c.id) || 0;
        return (
          <div key={c.id} className={`rv-row ${lead === c.id ? "lead" : ""}`}>
            <Avatar src={imgSrc(c.photo, 96)} name={c.name} color="#14213D" size={40} />
            <div className="rv-main">
              <div className="rv-top"><b>{c.name}</b><span>{v}</span></div>
              <div className="ebar"><i style={{ width: `${(v / max) * 100}%`, transition: "width .25s" }} /></div>
            </div>
            {lead === c.id && <span className="rv-lead">Leading</span>}
          </div>
        );
      })}
      {hasNota && <p className="rv-note" style={{ marginTop: 8 }}>NOTA: {tally.get(0) || 0}</p>}
      {finished && <p className="rv-hold">Counting paused. Final votes are being verified…</p>}
    </div>
  );
}

function Reveal({ g, done }: { g: Group; done: boolean }) {
  const byId = new Map(g.candidates.map((c) => [c.id, c]));
  const hidden = g.candidates.length - g.revealed.length;
  const rows = [...g.revealed].reverse(); // winner at top once revealed
  const total = g.revealed.reduce((s, r) => s + r.votes, 0);
  return (
    <div>
      {done && <Confetti />}
      {Array.from({ length: hidden }).map((_, i) => (
        <div key={`h${i}`} className="rv-row hidden"><div className="rv-q">?</div>
          <div className="rv-main"><b>Revealing…</b></div></div>
      ))}
      {rows.map((r) => {
        const c = byId.get(r.id);
        if (!c) return null;
        const won = r.result === "won", tie = r.result === "tie";
        return (
          <div key={r.id} className={`rv-row pop ${won ? "win" : ""}`}>
            <span className="rv-rank">{r.rank}</span>
            <Avatar src={imgSrc(c.photo, 96)} name={c.name} color="#14213D" size={won ? 56 : 44} />
            <div className="rv-main">
              <div className="rv-top"><b>{c.name}</b><span><b>{r.votes}</b> votes</span></div>
              <div className="ebar"><i style={{ width: `${total ? (r.votes / Math.max(...g.revealed.map((x) => x.votes), 1)) * 100 : 0}%` }} /></div>
            </div>
            {won && done && <span className="elected">Elected</span>}
            {tie && done && <span className="elected" style={{ background: "#B45309" }}>Tie</span>}
          </div>
        );
      })}
      {done && typeof g.nota === "number" && <p className="rv-note">NOTA / skipped: {g.nota}</p>}
    </div>
  );
}

function Confetti() {
  const bits = useMemo(() => Array.from({ length: 36 }, (_, i) => ({
    left: (i * 97) % 100, delay: (i % 12) * 0.12, dur: 2.2 + (i % 5) * 0.4, hue: (i * 47) % 360,
  })), []);
  return (
    <div className="confetti" aria-hidden>
      {bits.map((b, i) => <i key={i} style={{ left: `${b.left}%`, animationDelay: `${b.delay}s`, animationDuration: `${b.dur}s`, background: `hsl(${b.hue} 85% 55%)` }} />)}
    </div>
  );
}
