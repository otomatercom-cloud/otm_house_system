"use client";
import { useCallback, useEffect, useRef, useState } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import { imgSrc } from "@/lib/odoo";

type Cand = { id: number; number: number; name: string; class_name: string; house?: { name: string } | null; symbol: string; photo: string };
export type Post = { id: number; name: string; max_choices: number; candidates: Cand[] };
export type Voter = {
  ballot_id: number; name: string; class_name: string; division: string; state: string; photo: string;
  house: { name: string; color: string } | null;
};
type State = {
  ok: boolean; booth: string; election: { name: string; state: string; voters: number; voted: number; is_test?: boolean };
  ballot: { voter: Voter; posts: Post[] } | null;
};

const TK = "otm_booth_token";
const SK = "otm_booth_session";
const MK = "otm_booth_mode"; // "voter" = tablet only shows the ballot; officer enables from the console

async function call(action: string, body: object) {
  const res = await fetch(`/api/booth/${action}`, {
    method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body),
  });
  const json = await res.json().catch(() => ({ ok: false, error: "Network error" }));
  return { status: res.status, json };
}

function beep() {
  try {
    const AC = window.AudioContext || (window as unknown as { webkitAudioContext: typeof AudioContext }).webkitAudioContext;
    const ctx = new AC();
    const o = ctx.createOscillator();
    o.type = "square"; o.frequency.value = 1000; o.connect(ctx.destination);
    o.start(); o.stop(ctx.currentTime + 1.2);
  } catch { /* sound is optional */ }
}

export default function Booth() {
  const router = useRouter();
  const sp = useSearchParams();
  const [token, setToken] = useState("");
  const [session, setSession] = useState("");
  const [st, setSt] = useState<State | null>(null);
  const [err, setErr] = useState("");
  const [loading, setLoading] = useState(true);
  const [phase, setPhase] = useState<"main" | "done">("main");
  const [voterMode, setVoterMode] = useState(false);
  const [offline, setOffline] = useState(false);
  const hasBallot = !!st?.ballot;
  const [fs, setFs] = useState(false);
  useEffect(() => {
    const on = () => setFs(!!document.fullscreenElement);
    document.addEventListener("fullscreenchange", on);
    return () => document.removeEventListener("fullscreenchange", on);
  }, []);
  const canFs = typeof document !== "undefined" && !!document.documentElement.requestFullscreen;
  function goFullscreen() { document.documentElement.requestFullscreen?.().catch(() => {}); }

  const refresh = useCallback(async (tk: string) => {
    const { status, json } = await call("state", { token: tk });
    if (json.ok) { setSt(json); setErr(""); setOffline(false); }
    else if (status === 404) { setErr(json.error || "Error"); setSt(null); }
    else setOffline(true); // network blip / server busy: keep the screen (and any half-made selection)
    setLoading(false);
  }, []);

  useEffect(() => {
    const fromUrl = sp.get("t");
    const m = sp.get("m");
    if (fromUrl) {
      localStorage.setItem(TK, fromUrl);
      if (m === "voter") localStorage.setItem(MK, "voter"); else localStorage.removeItem(MK);
      router.replace("/booth");
    }
    setVoterMode(localStorage.getItem(MK) === "voter");
    const tk = fromUrl || localStorage.getItem(TK) || "";
    setToken(tk);
    setSession(sessionStorage.getItem(SK) || "");
    if (tk) refresh(tk); else setLoading(false);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  // Voting tablet: poll until the officer enables a student (no PIN, no officer controls here).
  useEffect(() => {
    if (!voterMode || !token || phase === "done") return;
    // 2s while waiting; 5s while a student is voting (only needed to notice an officer cancel)
    const t = setInterval(() => { if (!document.hidden) refresh(token); }, hasBallot ? 5000 : 2000);
    return () => clearInterval(t);
  }, [voterMode, token, phase, refresh, hasBallot]);

  function lock() { sessionStorage.removeItem(SK); setSession(""); }

  if (loading) return <div className="booth"><div className="booth-body"><p className="muted">Loading…</p></div></div>;

  return (
    <div className="booth">
      {st?.election.is_test && <div className="test-banner">TEST MODE: votes here are not real</div>}
      {offline && <div className="test-banner off">Connection problem. Retrying…</div>}
      <header className="booth-head">
        <div><b>{st?.election.name || "Voting Booth"}</b><br /><small>{st ? `${st.booth} · ${st.election.voted}/${st.election.voters} voted` : ""}</small></div>
        {voterMode && canFs && !fs && !st?.ballot && <button className="bt-btn ghost" onClick={goFullscreen}>⛶ Full screen</button>}
        {!voterMode && session && !st?.ballot && <button className="bt-btn ghost" onClick={lock}>Lock booth</button>}
      </header>
      <div className="booth-body">
        {!token || (!st && err) ? (
          <Setup err={err} onSave={(t) => { localStorage.setItem(TK, t); setToken(t); setLoading(true); refresh(t); }} />
        ) : st && st.election.state !== "voting" ? (
          <div className="panel"><h2>Voting is not open</h2><p className="muted">Status: {st.election.state}. Please contact the election officer.</p></div>
        ) : phase === "done" ? (
          <Done onBack={() => { setPhase("main"); refresh(token); }} />
        ) : st?.ballot ? (
          <Ballot token={token} data={st.ballot} voterMode={voterMode} onDone={() => { beep(); setPhase("done"); }}
            onCancelled={() => refresh(token)} onExpired={lock} />
        ) : voterMode ? (
          <Waiting />
        ) : !session ? (
          <Unlock token={token} onOk={(s) => { sessionStorage.setItem(SK, s); setSession(s); }} />
        ) : (
          <Officer token={token} session={session} st={st!} onChange={() => refresh(token)} onExpired={lock} />
        )}
      </div>
    </div>
  );
}

function Setup({ err, onSave }: { err: string; onSave: (t: string) => void }) {
  const [t, setT] = useState("");
  return (
    <div className="panel">
      <h2>Connect this device</h2>
      <p className="muted">Open the booth link from Odoo, or paste the device token.</p>
      <input className="bt-input" value={t} onChange={(e) => setT(e.target.value.trim())} placeholder="Device token" />
      {err && <p className="err">{err}</p>}
      <div className="row" style={{ marginTop: 14 }}><button className="bt-btn" disabled={!t} onClick={() => onSave(t)}>Connect</button></div>
    </div>
  );
}

function Unlock({ token, onOk }: { token: string; onOk: (s: string) => void }) {
  const [pin, setPin] = useState("");
  const [err, setErr] = useState("");
  const [busy, setBusy] = useState(false);
  async function go() {
    setBusy(true);
    const { json } = await call("unlock", { token, pin });
    setBusy(false);
    if (json.ok) onOk(json.session); else { setErr(json.error || "Failed"); setPin(""); }
  }
  return (
    <div className="panel">
      <h2>Election Officer</h2>
      <p className="muted">Enter your PIN to start enabling voters.</p>
      <input className="bt-input pin" type="password" inputMode="numeric" autoComplete="off" value={pin}
        onChange={(e) => setPin(e.target.value.replace(/\D/g, "").slice(0, 8))}
        onKeyDown={(e) => e.key === "Enter" && pin.length >= 4 && go()} placeholder="••••" />
      {err && <p className="err">{err}</p>}
      <div className="row" style={{ marginTop: 14 }}><button className="bt-btn" disabled={busy || pin.length < 4} onClick={go}>Unlock</button></div>
    </div>
  );
}

function Officer({ token, session, st, onChange, onExpired }:
  { token: string; session: string; st: State; onChange: () => void; onExpired: () => void }) {
  const [q, setQ] = useState("");
  const [voters, setVoters] = useState<Voter[]>([]);
  const [err, setErr] = useState("");
  const seq = useRef(0);

  useEffect(() => {
    if (q.trim().length < 2) { setVoters([]); return; }
    const my = ++seq.current;
    const t = setTimeout(async () => {
      const { status, json } = await call("search", { token, session, q });
      if (my !== seq.current) return;
      if (status === 401) return onExpired();
      setVoters(json.voters || []);
    }, 300);
    return () => clearTimeout(t);
  }, [q, token, session, onExpired]);

  async function enable(v: Voter) {
    setErr("");
    const { status, json } = await call("enable", { token, session, ballot_id: v.ballot_id });
    if (status === 401) return onExpired();
    if (!json.ok) return setErr(json.error);
    setQ(""); setVoters([]); onChange();
  }

  return (
    <div className="panel">
      <h2>Enable next voter</h2>
      <p className="muted">Check the student’s identity, then enable the ballot.</p>
      <input className="bt-input" value={q} onChange={(e) => setQ(e.target.value)} autoFocus
        placeholder="Search name…" />
      {err && <p className="err">{err}</p>}
      {voters.map((v) => (
        <div key={v.ballot_id} className="voter-row">
          {v.photo ? /* eslint-disable-next-line @next/next/no-img-element */
            <img src={imgSrc(v.photo, 128)} alt="" width={64} height={64} style={{ borderRadius: 14, objectFit: "cover" }} />
            : <div className="avatar avatar-fallback" style={{ width: 64, height: 64, borderRadius: 14, background: v.house?.color || "#334155" }}>{v.name[0]}</div>}
          <div className="grow"><b>{v.name}</b><br />
            <small className="muted">{v.class_name}{v.division ? ` ${v.division}` : ""} · {v.house?.name} House</small></div>
          {v.state === "voted" ? <span className="tag voted">Voted</span>
            : v.state === "enabled" ? <span className="tag enabled">At a booth</span>
              : <button className="bt-btn green" onClick={() => enable(v)}>Enable ballot</button>}
        </div>
      ))}
      <p className="muted" style={{ marginTop: 18 }}>{st.election.voted} of {st.election.voters} students have voted.</p>
    </div>
  );
}

function Waiting() {
  return (
    <div className="waiting">
      <div className="pulse" />
      <h1>Please wait</h1>
      <p className="muted">The election officer will enable your ballot shortly.</p>
      <ol className="waiting-steps">
        <li>Check your name and house at the top.</li>
        <li>Press <b>VOTE</b> next to your choice (or <b>NOTA</b> for none).</li>
        <li>Press <b>Next</b> for every post, then <b>Submit my vote</b>.</li>
        <li>Your vote is secret and cannot be changed after submitting.</li>
      </ol>
    </div>
  );
}

export function Ballot({ token, data, voterMode, cast, onDone, onCancelled, onExpired }:
  { token: string; voterMode?: boolean; cast?: (sel: { post_id: number; candidate_ids: number[] }[]) => Promise<{ ok: boolean; error?: string }>; data: { voter: Voter; posts: Post[] }; onDone: () => void; onCancelled: () => void; onExpired: () => void }) {
  const posts = data.posts;
  const [step, setStep] = useState(0); // posts.length = review
  const [sel, setSel] = useState<Record<number, number[]>>({});
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  const [showCancel, setShowCancel] = useState(false);
  const [pin, setPin] = useState("");

  const post = posts[step];
  const review = step >= posts.length;

  function toggle(p: Post, id: number) {
    setSel((s) => {
      const cur = s[p.id] || [];
      if (p.max_choices === 1) return { ...s, [p.id]: cur[0] === id ? [] : [id] };
      if (cur.includes(id)) return { ...s, [p.id]: cur.filter((x) => x !== id) };
      if (cur.length >= p.max_choices) return s;
      return { ...s, [p.id]: [...cur, id] };
    });
  }

  async function submit() {
    if (busy) return;
    setBusy(true); setErr("");
    const selections = posts.map((p) => ({ post_id: p.id, candidate_ids: sel[p.id] || [] }));
    const json = cast ? await cast(selections) : (await call("cast", { token, selections })).json;
    setBusy(false);
    if (json.ok) onDone(); else setErr(json.error || "Could not record the vote");
  }

  async function officerCancel() {
    const u = await call("unlock", { token, pin });
    if (!u.json.ok) return setErr(u.json.error);
    const c = await call("cancel", { token, session: u.json.session });
    if (c.status === 401) return onExpired();
    onCancelled();
  }

  const nameOf = (p: Post) => (sel[p.id] || []).map((id) => p.candidates.find((c) => c.id === id)?.name).filter(Boolean).join(", ") || "NOTA (none of the above)";

  return (
    <div className="ballot">
      <div className="ballot-title">
        <p className="muted">{data.voter.name} · {data.voter.house?.name} House</p>
        <h1>{review ? "Review your vote" : post.name}</h1>
        {!review && <p className="muted">Step {step + 1} of {posts.length}{post.max_choices > 1 ? ` · choose up to ${post.max_choices}` : ""}</p>}
      </div>

      {!review ? (
        <div>
          {post.candidates.map((c) => {
            const on = (sel[post.id] || []).includes(c.id);
            return (
              <div key={c.id} className={`cand ${on ? "sel" : ""}`}>
                <div className="no">{c.number}</div>
                {c.photo ? /* eslint-disable-next-line @next/next/no-img-element */
                  <img src={imgSrc(c.photo, 128)} alt="" width={64} height={64} style={{ borderRadius: 12, objectFit: "cover" }} />
                  : <div />}
                <div className="nm">{c.name}<small>{c.house?.name ? `${c.house.name} House` : ""}</small></div>
                <div className="sym">{c.symbol && /* eslint-disable-next-line @next/next/no-img-element */
                  <img src={imgSrc(c.symbol, 128)} alt="" width={56} height={56} style={{ objectFit: "contain" }} />}</div>
                <button className="vote-btn" onClick={() => toggle(post, c.id)} aria-pressed={on}><span className="lamp" />{on ? "SELECTED" : "VOTE"}</button>
              </div>
            );
          })}
          <div className="cand" style={{ background: (sel[post.id] || []).length ? "#f1f5f9" : "#f8fafc" }}>
            <div className="no">—</div><div />
            <div className="nm">NOTA<small>None of the above / skip</small></div><div className="sym" />
            <button className="vote-btn" style={{ background: "#475569" }} onClick={() => setSel((s) => ({ ...s, [post.id]: [] }))}>
              {(sel[post.id] || []).length ? "CLEAR" : "NOTA ✓"}</button>
          </div>
        </div>
      ) : (
        <div className="panel">
          {posts.map((p) => <p key={p.id} style={{ margin: "10px 0" }}><span className="muted">{p.name}:</span> <b style={{ fontSize: 20 }}>{nameOf(p)}</b></p>)}
          <p className="muted">After you submit, the vote cannot be changed.</p>
        </div>
      )}

      {err && <p className="err" style={{ textAlign: "center" }}>{err}</p>}
      <div className="bar-bottom">
        <button className="bt-btn ghost" disabled={step === 0 || busy} onClick={() => setStep(step - 1)}>← Back</button>
        {review
          ? <button className="bt-btn green" disabled={busy} onClick={submit}>{busy ? "Submitting…" : "Submit my vote"}</button>
          : <button className="bt-btn" onClick={() => setStep(step + 1)}>{step === posts.length - 1 ? "Review" : "Next →"}</button>}
      </div>
      {!voterMode && <p style={{ textAlign: "center", marginTop: 26 }}>
        <button className="bt-btn ghost" style={{ fontSize: 13, padding: "8px 14px" }} onClick={() => setShowCancel(!showCancel)}>Officer: cancel this ballot</button>
      </p>}
      {!voterMode && showCancel && (
        <div className="row" style={{ justifyContent: "center", marginTop: 8 }}>
          <input className="bt-input" style={{ maxWidth: 200 }} type="password" inputMode="numeric" value={pin}
            onChange={(e) => setPin(e.target.value.replace(/\D/g, ""))} placeholder="Officer PIN" />
          <button className="bt-btn red" disabled={pin.length < 4} onClick={officerCancel}>Cancel ballot</button>
        </div>
      )}
    </div>
  );
}

function Done({ onBack }: { onBack: () => void }) {
  useEffect(() => { const t = setTimeout(onBack, 4000); return () => clearTimeout(t); }, [onBack]);
  return (
    <div className="done"><div className="tick">✓</div><h1>Vote recorded</h1>
      <p className="muted">Thank you. Please step aside for the next student.</p></div>
  );
}
