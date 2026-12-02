"use client";
import { useCallback, useEffect, useState } from "react";

type P = { id: number; name: string };

export default function Lightbox({ photos }: { photos: P[] }) {
  const [i, setI] = useState<number | null>(null);
  const close = useCallback(() => setI(null), []);
  const step = useCallback((d: number) => setI((x) => (x === null ? x : (x + d + photos.length) % photos.length)), [photos.length]);
  useEffect(() => {
    if (i === null) return;
    const k = (e: KeyboardEvent) => {
      if (e.key === "Escape") close();
      if (e.key === "ArrowRight") step(1);
      if (e.key === "ArrowLeft") step(-1);
    };
    window.addEventListener("keydown", k);
    return () => window.removeEventListener("keydown", k);
  }, [i, close, step]);
  return (
    <>
      <div className="gallery-grid">
        {photos.map((p, n) => (
          <button key={p.id} className="g-item" onClick={() => setI(n)} aria-label={p.name || "Open photo"}>
            {/* eslint-disable-next-line @next/next/no-img-element */}
            <img src={`/api/gimg/${p.id}?w=480`} alt={p.name} loading="lazy" />
          </button>
        ))}
      </div>
      {i !== null && (
        <div className="lb" onClick={close} role="dialog" aria-modal="true">
          <button className="lb-x" onClick={close} aria-label="Close">×</button>
          <button className="lb-n prev" onClick={(e) => { e.stopPropagation(); step(-1); }} aria-label="Previous">‹</button>
          {/* eslint-disable-next-line @next/next/no-img-element */}
          <img src={`/api/gimg/${photos[i].id}?w=1600`} alt={photos[i].name} onClick={(e) => e.stopPropagation()} />
          <button className="lb-n next" onClick={(e) => { e.stopPropagation(); step(1); }} aria-label="Next">›</button>
          <span className="lb-c">{i + 1} / {photos.length}</span>
        </div>
      )}
    </>
  );
}
