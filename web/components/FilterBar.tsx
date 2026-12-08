"use client";
import { useRouter, useSearchParams, usePathname } from "next/navigation";
import { useEffect, useState } from "react";

export default function FilterBar({ classes, color }: { classes: string[]; color: string }) {
  const router = useRouter();
  const path = usePathname();
  const sp = useSearchParams();
  const [q, setQ] = useState(sp.get("q") || "");
  const cls = sp.get("class_name") || "";
  const gender = sp.get("gender") || "";

  function push(next: Record<string, string>) {
    const p = new URLSearchParams(sp.toString());
    Object.entries(next).forEach(([k, v]) => (v ? p.set(k, v) : p.delete(k)));
    p.delete("page");
    router.replace(`${path}?${p.toString()}`, { scroll: false });
  }

  useEffect(() => {
    const t = setTimeout(() => {
      if ((sp.get("q") || "") !== q) push({ q });
    }, 350);
    return () => clearTimeout(t);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [q]);

  const chip = (active: boolean) => ({
    background: active ? color : "#fff", color: active ? "#fff" : "inherit",
    borderColor: active ? color : undefined,
  });

  return (
    <div className="filters">
      <div className="fgroup grow">
        <label className="flabel" htmlFor="student-q">Search students</label>
        <input id="student-q" className="search" type="search" placeholder="Name or class" value={q}
          onChange={(e) => setQ(e.target.value)} />
      </div>
      <div className="fgroup">
        <span className="flabel">Class</span>
        <div className="chips" role="group" aria-label="Class">
          <button className="chip" style={chip(!cls)} onClick={() => push({ class_name: "" })}>All</button>
          {classes.map((c) => (
            <button key={c} className="chip" style={chip(cls === c)} onClick={() => push({ class_name: c })}>{c}</button>
          ))}
        </div>
      </div>
      <div className="fgroup">
        <span className="flabel">Gender</span>
        <div className="chips" role="group" aria-label="Gender">
          {[["", "All"], ["male", "Boys"], ["female", "Girls"]].map(([v, l]) => (
            <button key={v} className="chip" style={chip(gender === v)} onClick={() => push({ gender: v })}>{l}</button>
          ))}
        </div>
      </div>
    </div>
  );
}
