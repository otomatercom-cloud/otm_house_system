"use client";
import { useCallback, useEffect, useRef, useState } from "react";
import { useSearchParams } from "next/navigation";
import { imgSrc } from "@/lib/odoo";

type Voter = {
  ballot_id: number; name: string; class_name: string; division: string; state: string; photo: string; online?: boolean;
  house: { name: string; color: string } | null;
};
type BoothRow = { id: number; name: string; busy: boolean; voter: Voter | null };
type Totals = { voters: number; voted: number; online_open?: boolean };

const SK = "otm_officer_session";

async function call(action: string, body: object) {
  const res = await fetch(`/api/officer/${action}`, {
    method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body),
  });
  const json = await res.json().catch(() => ({ ok: false, error: "Network error" }));
  return { status: res.status, json };
}

export default function OfficerConsole() {
  const sp = useSearchParams();
  const eid = Number(sp.get("e") || 0);
  const [session, setSession] = useState("");
  const [name, setName] = useState("");
  const [booths, setBooths] = useState<BoothRow[]>([]);
  const [tot, setTot] = useState<Totals>({ voters: 0, voted: 0 });
  const [err, setErr] = useState("");
  const [ready, setReady] = useState(false);
  const [isTest, setIsTest] = useState(false);

  const expire = useCallback(() => { sessionStorage.removeItem(SK + eid); setSession(""); }, [eid]);

  const refresh = useCallback(async (s: string) => {
    const { status, json } = await call("state", { election_id: eid, session: s });
    if (status === 401) return expire();
    if (json.ok) { setBooths(json.booths); setTot(json.election); setName(json.election.name); setIsTest(!!json.election.is_test); setErr(""); }
    else if (status === 403 || status === 409) setErr(json.error || "Error");
  }, [eid, expire]);

  useEffect(() => {
    const s = sessionStorage.getItem(SK + eid) || "";
    setSession(s); setReady(true);
    if (s) refresh(s);
  }, [eid, refresh]);

  useEffect(() => {
    if (!session) return;
    const t = setInterval(() => { if (!document.hidden) refresh(session); }, 2500);
    return () => clearInterval(t);
  }, [session, refresh]);

  if (!ready) return <div className="booth"><div className="booth-body"><p className="muted">Loading…</p></div></div>;
  if (!eid) return <div className="booth"><div className="booth-body"><div className="panel"><h2>Officer Console</h2>
    <p className="muted">Open the Officer Console link from the election form in Odoo.</p></div></div></div>;

  return (
    <div className="booth">
      {isTest && <div className="test-banner">TEST MODE: votes here are not real</div>}
      <header className="booth-head">
        <div><b>{name || "Officer Console"}</b><br />
          <small>{session ? `${tot.voted}/${tot.voters} voted` : "Election officer"}</small></div>
        {session && <div className="row">
          <button className={`bt-btn ${tot.online_open ? "green" : "ghost"}`} style={{ padding: "10px 16px", fontSize: 15 }}
            onClick={async () => {
              const { status, json } = await call("online_toggle", { election_id: eid, session, open: !tot.online_open });
              if (status === 401) return expire();
              if (json.ok) setTot((t) => ({ ...t, online_open: json.online_open }));
            }}>Online voting: {tot.online_open ? "OPEN" : "CLOSED"}</button>
          <button className="bt-btn ghost" onClick={expire}>Lock</button></div>}
      </header>
      <div className="booth-body wide">
        {!session
          ? <Login eid={eid} onOk={(s, n) => { sessionStorage.setItem(SK + eid, s); setSession(s); setName(n); refresh(s); }} />
          : <Console eid={eid} session={session} booths={booths} err={err}
              onBooths={(b, t) => { setBooths(b); if (t) setTot((x) => ({ ...x, ...t })); }} onExpired={expire} />}
      </div>
    </div>
  );
}

function Login({ eid, onOk }: { eid: number; onOk: (s: string, name: string) => void }) {
  const [pin, setPin] = useState("");
  const [err, setErr] = useState("");
  const [busy, setBusy] = useState(false);
  async function go() {
    setBusy(true);
    const { json } = await call("login", { election_id: eid, pin });
    setBusy(false);
    if (json.ok) onOk(json.session, json.election.name); else { setErr(json.error || "Failed"); setPin(""); }
  }
  return (
    <div className="panel">
      <h2>Election Officer</h2>
      <p className="muted">Enter your PIN. You will enable voters here; students vote on the voting tablets.</p>
      <input className="bt-input pin" type="password" inputMode="numeric" autoComplete="off" value={pin}
        onChange={(e) => setPin(e.target.value.replace(/\D/g, "").slice(0, 8))}
        onKeyDown={(e) => e.key === "Enter" && pin.length >= 4 && go()} placeholder="••••" />
      {err && <p className="err">{err}</p>}
      <div className="row" style={{ marginTop: 14 }}><button className="bt-btn" disabled={busy || pin.length < 4} onClick={go}>Unlock</button></div>
    </div>
  );
}

function Console({ eid, session, booths, err: topErr, onBooths, onExpired }:
  { eid: number; session: string; booths: BoothRow[]; err: string;
    onBooths: (b: BoothRow[], t?: Totals) => void; onExpired: () => void }) {
  const [q, setQ] = useState("");
  const [voters, setVoters] = useState<Voter[]>([]);
  const [pick, setPick] = useState<Voter | null>(null);
  const [err, setErr] = useState("");
  const [link, setLink] = useState<{ name: string; url: string } | null>(null);
  const [copied, setCopied] = useState(false);
  const seq = useRef(0);

  useEffect(() => {
    if (q.trim().length < 2) { setVoters([]); return; }
    const my = ++seq.current;
    const t = setTimeout(async () => {
      const { status, json } = await call("search", { election_id: eid, session, q });
      if (my !== seq.current) return;
      if (status === 401) return onExpired();
      setVoters(json.voters || []);
    }, 300);
    return () => clearTimeout(t);
  }, [q, eid, session, onExpired]);

  async function enable(booth: BoothRow) {
    if (!pick) return;
    setErr("");
    const { status, json } = await call("enable", { election_id: eid, session, booth_id: booth.id, ballot_id: pick.ballot_id });
    if (status === 401) return onExpired();
    if (!json.ok) return setErr(json.error);
    onBooths(json.booths, json.election);
    setPick(null); setQ(""); setVoters([]);
  }

  async function makeLink(v: Voter) {
    if (v.online && !confirm("This student already has a link. A new link will make the old one stop working. Continue?")) return;
    setErr("");
    const { status, json } = await call("online_link", { election_id: eid, session, ballot_id: v.ballot_id });
    if (status === 401) return onExpired();
    if (!json.ok) return setErr(json.error);
    setLink({ name: v.name, url: json.url.startsWith("/") ? window.location.origin + json.url : json.url }); setCopied(false);
    setVoters((list) => list.map((x) => (x.ballot_id === v.ballot_id ? { ...x, online: true } : x)));
  }

  async function release(booth: BoothRow) {
    const { status, json } = await call("release", { election_id: eid, session, booth_id: booth.id });
    if (status === 401) return onExpired();
    if (json.ok) onBooths(json.booths, json.election); else setErr(json.error);
  }

  const freeCount = booths.filter((b) => !b.busy).length;
  return (
    <div className="officer-grid">
      <div className="panel">
        <h2>1. Find the student</h2>
        <input className="bt-input" value={q} onChange={(e) => { setQ(e.target.value); setPick(null); }} autoFocus placeholder="Search name…" />
        {link && (
          <div className="link-box">
            <b>Voting link for {link.name}</b>
            <p className="muted" style={{ margin: "6px 0" }}>Send this only to the student. It works once, and creating a new link cancels this one. It is shown only now.</p>
            <input className="bt-input" readOnly value={link.url} onFocus={(e) => e.target.select()} />
            <div className="row" style={{ marginTop: 10 }}>
              <button className="bt-btn" onClick={() => { navigator.clipboard?.writeText(link.url); setCopied(true); }}>{copied ? "Copied ✓" : "Copy"}</button>
              <a className="bt-btn green" style={{ textDecoration: "none" }} target="_blank" rel="noreferrer"
                href={`https://wa.me/?text=${encodeURIComponent(`Your personal link to vote in the school election (one time, keep it private): ${link.url}`)}`}>WhatsApp</a>
              <button className="bt-btn ghost" onClick={() => setLink(null)}>Done</button>
            </div>
          </div>
        )}
        {voters.map((v) => (
          <div key={v.ballot_id} className={`voter-row ${pick?.ballot_id === v.ballot_id ? "picked" : ""}`}>
            <Photo v={v} />
            <div className="grow"><b>{v.name}</b><br />
              <small className="muted">{v.class_name}{v.division ? ` ${v.division}` : ""} · {v.house?.name} House</small></div>
            {v.state === "voted" ? <span className="tag voted">Voted</span>
              : v.state === "enabled" ? <span className="tag enabled">At a booth</span>
                : <div className="row">
                  <button className="bt-btn green" onClick={() => setPick(v)}>Select</button>
                  <button className="bt-btn ghost" style={{ padding: "12px 14px", fontSize: 14 }} onClick={() => makeLink(v)}>
                    {v.online ? "New link" : "Online link"}</button></div>}
          </div>
        ))}
      </div>

      <div className="panel">
        <h2>2. {pick ? `Send ${pick.name} to a booth` : "Booths"}</h2>
        {(err || topErr) && <p className="err">{err || topErr}</p>}
        {!booths.length && <p className="muted">No booths configured. Add booths in Odoo.</p>}
        {booths.map((b) => (
          <div key={b.id} className={`booth-card ${b.busy ? "busy" : "free"}`}>
            <div className="grow">
              <b>{b.name}</b><br />
              {b.busy && b.voter
                ? <small className="muted">Voting now: {b.voter.name} · {b.voter.class_name}{b.voter.division ? ` ${b.voter.division}` : ""}</small>
                : <small className="muted">Waiting for a student</small>}
            </div>
            {b.busy
              ? <button className="bt-btn red" onClick={() => release(b)}>Cancel</button>
              : <button className="bt-btn green" disabled={!pick} onClick={() => enable(b)}>Enable here</button>}
          </div>
        ))}
        {pick && freeCount === 0 && <p className="muted">All booths are busy. Wait for a student to finish.</p>}
      </div>
    </div>
  );
}

function Photo({ v }: { v: Voter }) {
  return v.photo ? /* eslint-disable-next-line @next/next/no-img-element */
    <img src={imgSrc(v.photo, 128)} alt="" width={64} height={64} style={{ borderRadius: 14, objectFit: "cover" }} />
    : <div className="avatar avatar-fallback" style={{ width: 64, height: 64, borderRadius: 14, background: v.house?.color || "#334155" }}>{v.name[0]}</div>;
}
