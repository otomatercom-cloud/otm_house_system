"use client";
import { useEffect, useLayoutEffect, useMemo, useRef, useState } from "react";
import Avatar from "./Avatar";

const PALETTE = ["#ef4444", "#3b82f6", "#10b981", "#f59e0b", "#8b5cf6", "#ec4899", "#06b6d4", "#84cc16", "#f97316", "#6366f1"];
const colorOf = (cands: { id: number }[], id: number) => PALETTE[Math.max(0, cands.findIndex((c) => c.id === id)) % PALETTE.length];
function Bar({ pct, color }: { pct: number; color: string }) {
  return (
    <div className="rv-bar"><i style={{ width: `${pct}%`, background: `linear-gradient(90deg, ${color}, ${color}cc)` }} /></div>
  );
}

type RCand = { id: number; number: number; name: string; photo: string; house: string };
type Group = {
  id: number; stage: number; max_stage: number; nota?: number;
  post: { id: number; name: string; seats: number; scope: string };
  house: { name: string; color: string } | null;
  candidates: RCand[];
  revealed: { id: number; votes: number; rank: number; result: string }[];
  anim: { stream: number[]; shown_pct: number } | null;
};

export default function RevealBoard({ electionId, onViewResults }: { electionId: number; onViewResults?: () => void }) {
  const [groups, setGroups] = useState<Group[]>([]);
  const [loaded, setLoaded] = useState(false);
  const [winnersShown, setWinnersShown] = useState(false);
  const [focusId, setFocusId] = useState<number | null>(null);

  function openFocus(id: number) {
    setFocusId(id);
    try { document.documentElement.requestFullscreen?.(); } catch { /* optional */ }
  }
  function closeFocus() {
    setFocusId(null);
    try { if (document.fullscreenElement) document.exitFullscreen(); } catch { /* optional */ }
  }
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => { if (e.key === "Escape") setFocusId(null); };
    const onFs = () => { if (!document.fullscreenElement) setFocusId(null); };
    window.addEventListener("keydown", onKey);
    document.addEventListener("fullscreenchange", onFs);
    return () => { window.removeEventListener("keydown", onKey); document.removeEventListener("fullscreenchange", onFs); };
  }, []);

  useEffect(() => {
    let stop = false;
    async function load() {
      try {
        const r = await fetch(`/api/reveal/${electionId}`, { cache: "no-store" });
        const j = await r.json();
        if (!stop && j.ok) { setGroups(j.groups); setWinnersShown(!!j.winners_shown); setLoaded(true); }
      } catch { /* keep the last screen */ }
    }
    load();
    const t = setInterval(() => { if (!document.hidden) load(); }, 3000);
    return () => { stop = true; clearInterval(t); };
  }, [electionId]);

  const allDone = loaded && groups.length > 0 && groups.every((g) => g.stage >= g.max_stage);
  // the admin clicked "Show all winners": a full-screen group view moves on to the Congratulations screen
  useEffect(() => {
    if (winnersShown) setFocusId((f) => (f !== null && f !== -1 ? -1 : f));
  }, [winnersShown]);

  if (!loaded) return <p className="muted" style={{ textAlign: "center" }}>Loading…</p>;
  return (
    <div className="reveal-wrap">
      {winnersShown && allDone && (
        <>
          <div className="lg-cta">
            <button className="btn" onClick={() => openFocus(-1)}>Show full screen</button>
            {onViewResults && <button className="btn ghost" onClick={onViewResults}>View full results</button>}
          </div>
          <Congrats groups={groups} />
        </>
      )}
      {groups.map((g) => <GroupCard key={g.id} g={g} onOpen={() => openFocus(g.id)} />)}
      {focusId === -1 && (
        <div className="rv-full">
          <button className="rv-close" onClick={closeFocus} aria-label="Close full screen">✕ Close</button>
          <div className="rv-full-inner"><Congrats groups={groups} /></div>
        </div>
      )}
      {focusId !== null && focusId !== -1 && (() => {
        const g = groups.find((x) => x.id === focusId);
        if (!g) return null;
        return (
          <div className="rv-full">
            <button className="rv-close" onClick={closeFocus} aria-label="Close full screen">✕ Close</button>
            <div className="rv-full-inner"><GroupCard key={`f${g.id}`} g={g} full /></div>
          </div>
        );
      })()}
    </div>
  );
}

function Congrats({ groups }: { groups: Group[] }) {
  const winners = [...groups]
    .sort((a, b) => (a.house ? 1 : 0) - (b.house ? 1 : 0))
    .flatMap((g) => g.revealed.filter((r) => r.result === "won" || r.result === "tie").map((r) => ({
      g, r, c: g.candidates.find((c) => c.id === r.id),
    })))
    .filter((w) => w.c);
  return (
    <div className="lg-stage lg-congrats">
      <Confetti />
      <div className="lg-strip">
        <span className="lg-live">RESULT</span>
        <span className="lg-strip-t">LOGIC SCHOOL OF MANAGEMENT · HOUSE ELECTION</span>
      </div>
      <div className="lg-body" style={{ textAlign: "center" }}>
        <div className="lg-house" style={{ fontSize: "3rem" }}>Congratulations!</div>
        <p className="lg-win-lbl" style={{ marginTop: 8 }}>to our newly elected leaders, and to every candidate who stood for the school.</p>
        <div className="lg-wgrid">
          {winners.map(({ g, r, c }) => (
            <div key={`${g.id}-${r.id}`} className="lg-wcard" style={{ ["--c" as string]: g.house?.color || "#FFE600" }}>
              <Avatar src={c!.photo} name={c!.name} color="#14291F" size={110} />
              <b>{c!.name}</b>
              <span>{g.post.name}{g.house ? ` · ${g.house.name}` : ""}</span>
              <em>{r.votes} votes</em>
            </div>
          ))}
        </div>
      </div>
      <div className="lg-foot">Thank you to every student who voted.</div>
    </div>
  );
}

function GroupCard({ g, onOpen, full }: { g: Group; onOpen?: () => void; full?: boolean }) {
  const title = g.house ? `${g.post.name} · ${g.house.name}` : g.post.name;
  const done = g.stage >= g.max_stage;
  if (full) {
    const counted = g.anim && g.stage === 1 ? "Counting in progress" : g.stage === 0 ? "Counting soon" : done ? "Final result" : "Revealing";
    return (
      <div className="lg-stage">
        <div className="lg-strip">
          <span className="lg-live">{g.stage === 0 ? "SOON" : done ? "RESULT" : "LIVE"}</span>
          <span className="lg-strip-t">LOGIC SCHOOL OF MANAGEMENT · HOUSE ELECTION</span>
          <span className="lg-strip-r">{counted}</span>
        </div>
        <div className="lg-body">
          <div className="lg-head">
            <div><div className="lg-post">{g.post.name.toUpperCase()}</div><div className="lg-house">{g.house ? g.house.name : "Whole school"}</div></div>
            {g.house && <span className="lg-dot" style={{ background: g.house.color }} />}
          </div>
          {g.stage === 0 && <Waiting g={g} />}
          {g.stage === 1 && g.anim && <Counting g={g} full />}
          {g.stage >= 2 && <Reveal g={g} done={done} full />}
        </div>
        <div className="lg-foot">{done ? "Congratulations to all candidates." : "Votes are shown in a shuffled order. Final result will be announced shortly."}</div>
      </div>
    );
  }
  return (
    <div className={`rv-card ${done ? "done" : ""} ${onOpen ? "clickable" : ""}`} onClick={onOpen} title={onOpen ? "Click for full screen" : undefined} style={{ ["--c" as string]: g.house?.color || "#14213D" }}>
      <div className="rv-head">
        <h3>{title}</h3>
        <span className={`rv-pill s${Math.min(g.stage, 2)}`}>
          {g.stage === 0 ? "Counting soon" : g.stage === 1 ? "Counting…" : done ? "Result" : "Revealing…"}
        </span>
      </div>
      {onOpen && <p className="rv-hint">Click for full screen</p>}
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
            <Avatar src={c.photo} name={c.name} color="#14213D" size={44} />
            <b>{c.name}</b>
          </div>
        ))}
      </div>
    </div>
  );
}

function Counting({ g, full }: { g: Group; full?: boolean }) {
  const stream = g.anim!.stream;
  const [n, setN] = useState(0);
  const streamRef = useRef(stream);
  streamRef.current = stream;
  const key = `${g.id}:${stream.length}:${stream.slice(0, 5).join(",")}`;

  // restarts only when the stream really changes (polling returns a new array object every 3s)
  useEffect(() => {
    const len = streamRef.current.length;
    setN(0);
    const delay = Math.max(350, Math.min(1300, Math.floor(32000 / Math.max(len, 1))));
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

  // rows are sorted by live votes; FLIP animation slides them up/down smoothly
  const ordered = useMemo(
    () => g.candidates.map((c, i) => ({ c, i })).sort((a, b) => (tally.get(b.c.id) || 0) - (tally.get(a.c.id) || 0) || a.i - b.i).map((x) => x.c),
    [g.candidates, tally],
  );
  const rowRefs = useRef(new Map<number, HTMLDivElement>());
  const prevTops = useRef(new Map<number, number>());
  const orderKey = ordered.map((c) => c.id).join(",");
  useLayoutEffect(() => {
    rowRefs.current.forEach((el, id) => {
      const top = el.getBoundingClientRect().top;
      const prev = prevTops.current.get(id);
      if (prev !== undefined && Math.abs(prev - top) > 1) {
        el.style.transition = "none";
        el.style.transform = `translateY(${prev - top}px)`;
        void el.offsetHeight;
        el.style.transition = "transform .9s cubic-bezier(.2,.8,.2,1)";
        el.style.transform = "";
      }
      prevTops.current.set(id, el.getBoundingClientRect().top);
    });
  }, [orderKey]);

  return (
    <div>
      <p className="rv-note">{full ? <><b>{n}</b> votes counted</> : <>Live count: votes are shown one by one in a shuffled order. <b>{n}</b> counted so far.</>}</p>
      {ordered.map((c, idx) => {
        const v = tally.get(c.id) || 0;
        return (
          <div key={c.id} ref={(el) => { if (el) rowRefs.current.set(c.id, el); else rowRefs.current.delete(c.id); }} className={`rv-row ${lead === c.id ? "lead" : ""}`}>
            {full && <span className="rv-rank lg-rank">{idx + 1}</span>}
            <Avatar src={c.photo} name={c.name} color="#14213D" size={40} />
            <div className="rv-main">
              <div className="rv-top"><b>{c.name}</b><span>{v}</span></div>
              <Bar pct={(v / max) * 100} color={colorOf(g.candidates, c.id)} />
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

function Reveal({ g, done, full }: { g: Group; done: boolean; full?: boolean }) {
  const byId = new Map(g.candidates.map((c) => [c.id, c]));
  const hidden = g.candidates.length - g.revealed.length;
  const rows = [...g.revealed].reverse(); // winner at top once revealed
  const total = g.revealed.reduce((s, r) => s + r.votes, 0);
  if (full && done && rows.length) {
    const w = rows[0], wc = byId.get(w.id);
    const others = rows.slice(1);
    return (
      <div className="lg-win">
        <Confetti />
        <p className="lg-win-lbl">{w.result === "tie" ? "It is a tie" : "The new captain is"}</p>
        {wc && <Avatar src={wc.photo} name={wc.name} color="#14291F" size={150} />}
        <div className="lg-win-name">{wc?.name}</div>
        <span className="lg-win-pill">{w.votes} votes · {w.result === "tie" ? "Tie" : "Elected"}</span>
        <div className="lg-chips">
          {others.map((r) => <span key={r.id} className="lg-chip"><i>{r.rank}</i> {byId.get(r.id)?.name} · {r.votes}</span>)}
        </div>
        {typeof g.nota === "number" && <p className="lg-nota">NOTA / skipped: {g.nota}</p>}
      </div>
    );
  }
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
            <Avatar src={c.photo} name={c.name} color="#14213D" size={won ? 56 : 44} />
            <div className="rv-main">
              <div className="rv-top"><b>{c.name}</b><span><b>{r.votes}</b> votes</span></div>
              <Bar pct={total ? (r.votes / Math.max(...g.revealed.map((x) => x.votes), 1)) * 100 : 0} color={colorOf(g.candidates, r.id)} />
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
