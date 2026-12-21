"use client";
import { useState } from "react";
import Link from "next/link";

type MPost = { id: number; name: string; house?: string; cands: { id: number; no: number; name: string; house: string }[] };
const POSTS: MPost[] = [
  { id: 1, name: "Institution Captain", cands: [
    { id: 11, no: 1, name: "Candidate One", house: "AGNI" }, { id: 12, no: 2, name: "Candidate Two", house: "VAYU" },
    { id: 13, no: 3, name: "Candidate Three", house: "JALA" }] },
  { id: 2, name: "House Captain", cands: [
    { id: 21, no: 1, name: "Candidate Four", house: "AGNI" }, { id: 22, no: 2, name: "Candidate Five", house: "AGNI" }] },
];

const STEPS: [string, string][] = [
  ["Wait for the officer to enable your ballot. The screen says “Please wait” until then.",
    "ഓഫീസർ നിങ്ങളുടെ ബാലറ്റ് ആക്ടിവേറ്റ് ചെയ്യുന്നതുവരെ “Please wait” സ്ക്രീനിൽ കാത്തിരിക്കുക."],
  ["Check your name and house shown at the top of the screen.",
    "സ്ക്രീനിന്റെ മുകളിൽ കാണുന്ന നിങ്ങളുടെ പേരും ഹൗസും ശരിയാണോ എന്ന് നോക്കുക."],
  ["Press VOTE next to the candidate you choose. It turns green and shows SELECTED. Press it again to undo.",
    "നിങ്ങൾ തിരഞ്ഞെടുക്കുന്ന സ്ഥാനാർത്ഥിയുടെ നേരെയുള്ള VOTE ബട്ടൺ അമർത്തുക. പച്ച നിറമായി SELECTED എന്ന് കാണും. മാറ്റാൻ വീണ്ടും അമർത്തുക."],
  ["Do not want anyone? Press NOTA (None Of The Above).",
    "ആരെയും വേണ്ടെങ്കിൽ NOTA അമർത്തുക."],
  ["Press Next and vote for every post. Use Back to change an earlier choice.",
    "Next അമർത്തി എല്ലാ സ്ഥാനങ്ങൾക്കും വോട്ട് ചെയ്യുക. മുമ്പത്തേത് മാറ്റാൻ Back അമർത്തുക."],
  ["Check your choices on the Review screen, then press Submit my vote. After submitting, it cannot be changed.",
    "Review സ്ക്രീനിൽ തിരഞ്ഞെടുപ്പ് പരിശോധിച്ച് Submit my vote അമർത്തുക. സമർപ്പിച്ചാൽ മാറ്റാൻ കഴിയില്ല."],
  ["Step away. Do not touch the tablet for the next student. Your vote is secret: the system never records who you voted for.",
    "വോട്ട് ചെയ്ത ശേഷം മാറിനിൽക്കുക. വോട്ട് രഹസ്യമാണ്, ആർക്കാണ് വോട്ട് ചെയ്തതെന്ന് സിസ്റ്റം സൂക്ഷിക്കുന്നില്ല."],
];

export default function VoteGuide() {
  const [mock, setMock] = useState(false);
  if (mock) return <Mock onExit={() => setMock(false)} />;
  return (
    <>
      <section className="hero">
        <p className="eyebrow">Student Council</p>
        <h1>How to vote</h1>
        <p className="lead">Read the steps, then try the practice ballot. Nothing you do in practice is recorded.</p>
      </section>
      <section className="block">
        <ol className="vg-steps">
          {STEPS.map(([en, ml], i) => (
            <li key={i}><span className="vg-n">{i + 1}</span><div><b>{en}</b><p lang="ml">{ml}</p></div></li>
          ))}
        </ol>
        <div className="vg-cta">
          <button className="btn" onClick={() => setMock(true)}>Try the practice ballot</button>
          <Link className="btn ghost" href="/elections">Back to elections</Link>
        </div>
      </section>
    </>
  );
}

function Mock({ onExit }: { onExit: () => void }) {
  const [step, setStep] = useState(0);
  const [sel, setSel] = useState<Record<number, number | null>>({});
  const [done, setDone] = useState(false);
  const post = POSTS[step];
  const review = step >= POSTS.length;
  const nameOf = (p: MPost) => p.cands.find((c) => c.id === sel[p.id])?.name || "NOTA (none of the above)";

  return (
    <div className="booth">
      <div className="test-banner">PRACTICE ONLY: nothing is recorded</div>
      <header className="booth-head"><div><b>Practice ballot</b><br /><small>How to vote</small></div>
        <button className="bt-btn ghost" onClick={onExit}>Exit</button></header>
      <div className="booth-body">
        {done ? (
          <div className="waiting"><div className="pulse" />
            <h1>Practice complete</h1>
            <p className="muted">That is all. In the real vote your choice is saved and the screen returns to “Please wait”.</p>
            <div className="row" style={{ justifyContent: "center", marginTop: 18 }}>
              <button className="bt-btn" onClick={() => { setDone(false); setStep(0); setSel({}); }}>Try again</button>
              <button className="bt-btn ghost" onClick={onExit}>Exit</button></div>
          </div>
        ) : (
          <div className="ballot">
            <div className="ballot-title">
              <p className="muted">Sample Student · AGNI House</p>
              <h1>{review ? "Review your vote" : post.name}</h1>
              {!review && <p className="muted">Step {step + 1} of {POSTS.length}. Press VOTE next to your choice, then Next.</p>}
            </div>
            {!review ? (
              <div>
                {post.cands.map((c) => {
                  const on = sel[post.id] === c.id;
                  return (
                    <div key={c.id} className={`cand ${on ? "sel" : ""}`}>
                      <div className="no">{c.no}</div><div />
                      <div className="nm">{c.name}<small>{c.house} House</small></div><div className="sym" />
                      <button className="vote-btn" aria-pressed={on}
                        onClick={() => setSel((s) => ({ ...s, [post.id]: on ? null : c.id }))}>
                        <span className="lamp" />{on ? "SELECTED" : "VOTE"}</button>
                    </div>
                  );
                })}
                <div className="cand" style={{ background: "#f8fafc" }}>
                  <div className="no">—</div><div />
                  <div className="nm">NOTA<small>None of the above / skip</small></div><div className="sym" />
                  <button className="vote-btn" style={{ background: "#475569" }}
                    onClick={() => setSel((s) => ({ ...s, [post.id]: null }))}>{sel[post.id] ? "CLEAR" : "NOTA ✓"}</button>
                </div>
              </div>
            ) : (
              <div className="panel">
                {POSTS.map((p) => <p key={p.id} style={{ margin: "10px 0" }}><span className="muted">{p.name}:</span> <b style={{ fontSize: 20 }}>{nameOf(p)}</b></p>)}
                <p className="muted">After you submit, the vote cannot be changed.</p>
              </div>
            )}
            {!done && (
              <div className="bar-bottom">
                <button className="bt-btn ghost" disabled={step === 0} onClick={() => setStep(step - 1)}>← Back</button>
                {review
                  ? <button className="bt-btn green" onClick={() => setDone(true)}>Submit my vote</button>
                  : <button className="bt-btn" onClick={() => setStep(step + 1)}>{step === POSTS.length - 1 ? "Review" : "Next →"}</button>}
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  );
}
