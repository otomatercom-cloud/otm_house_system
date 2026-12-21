"use client";
import { useCallback, useEffect, useState } from "react";
import { Ballot, type Post, type Voter } from "./Booth";

type St = { election: { name: string; is_test?: boolean }; ballot: { voter: Voter; posts: Post[] } };

async function call(action: string, body: object) {
  const res = await fetch(`/api/vote/${action}`, {
    method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body),
  });
  const json = await res.json().catch(() => ({ ok: false, error: "Network error" }));
  return { status: res.status, json };
}

export default function OnlineVote({ token }: { token: string }) {
  const [st, setSt] = useState<St | null>(null);
  const [msg, setMsg] = useState<{ text: string; code?: string } | null>(null);
  const [done, setDone] = useState(false);
  const [loading, setLoading] = useState(true);

  const load = useCallback(async () => {
    const { status, json } = await call("state", { token });
    if (json.ok) { setSt(json); setMsg(null); }
    else if (status >= 500 || status === 0) setMsg({ text: "Connection problem. Please try again." });
    else setMsg({ text: json.error || "Unavailable", code: json.code });
    setLoading(false);
  }, [token]);

  useEffect(() => { load(); }, [load]);

  // while the officer has not opened online voting yet, keep checking
  useEffect(() => {
    if (msg?.code !== "closed") return;
    const t = setInterval(() => { if (!document.hidden) load(); }, 8000);
    return () => clearInterval(t);
  }, [msg, load]);

  const castFn = async (selections: { post_id: number; candidate_ids: number[] }[]) => {
    const { json } = await call("cast", { token, selections });
    return json;
  };

  return (
    <div className="booth">
      {st?.election.is_test && <div className="test-banner">TEST MODE: votes here are not real</div>}
      <header className="booth-head">
        <div><b>{st?.election.name || "Online voting"}</b><br /><small>Student Council Election</small></div>
      </header>
      <div className="booth-body">
        {loading ? <p className="muted">Loading…</p>
          : done ? (
            <div className="waiting"><div className="pulse" />
              <h1>Thank you!</h1>
              <p className="muted">Your vote has been recorded. It is secret and cannot be changed. You can close this page.</p>
            </div>
          ) : st ? (
            <Ballot token={token} data={st.ballot} voterMode cast={castFn}
              onDone={() => setDone(true)} onCancelled={load} onExpired={load} />
          ) : (
            <div className="waiting">
              <h1>{msg?.code === "voted" ? "Already voted" : msg?.code === "closed" ? "Not open yet" : "Cannot open"}</h1>
              <p className="muted">{msg?.text}</p>
              {msg?.code === "closed" && <p className="muted">This page checks again automatically.</p>}
            </div>
          )}
      </div>
    </div>
  );
}
