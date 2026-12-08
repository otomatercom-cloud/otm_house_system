"use client";
import Link from "next/link";
import { createPortal } from "react-dom";
import { useCallback, useEffect, useRef, useState } from "react";
import type { NewsItem } from "@/lib/odoo";

const ICON: Record<string, string> = { info: "ℹ️", success: "🎉", warning: "⚠️", urgent: "🚨" };
const SEEN = "otm_seen_ts";
const DISMISS = "otm_banner_dismissed";

function store(key: string, val?: string) {
  try { if (val !== undefined) localStorage.setItem(key, val); return localStorage.getItem(key); } catch { return null; }
}

function target(n: NewsItem) { return n.link || (n.kind === "news" ? `/news/${n.id}` : "/news"); }

export default function Notifications() {
  const [items, setItems] = useState<NewsItem[]>([]);
  const [banner, setBanner] = useState<NewsItem | null>(null);
  const [open, setOpen] = useState(false);
  const [seen, setSeen] = useState(0);
  const [hide, setHide] = useState("");
  const [mounted, setMounted] = useState(false);
  const ref = useRef<HTMLDivElement>(null);

  const load = useCallback(async () => {
    try {
      const r = await fetch("/api/notifications", { cache: "no-store" });
      const d = await r.json();
      setItems(d.items || []); setBanner(d.banner || null);
    } catch { /* offline: keep what we have */ }
  }, []);

  useEffect(() => {
    setMounted(true);
    setSeen(Number(store(SEEN) || 0)); setHide(store(DISMISS) || "");
    load();
    const t = setInterval(() => { if (!document.hidden) load(); }, 60000);
    return () => clearInterval(t);
  }, [load]);

  useEffect(() => {
    if (!open) return;
    const h = (e: MouseEvent) => { if (ref.current && !ref.current.contains(e.target as Node)) setOpen(false); };
    document.addEventListener("mousedown", h);
    return () => document.removeEventListener("mousedown", h);
  }, [open]);

  const unread = items.filter((n) => n.ts > seen).length;
  const toggle = () => {
    setOpen((o) => !o);
    if (!open && items.length) { const m = Math.max(...items.map((n) => n.ts)); store(SEEN, String(m)); setSeen(m); }
  };
  const showBanner = banner && hide !== String(banner.id);

  return (
    <>
      {showBanner && mounted && createPortal(
        <div className={`banner lvl-${banner.level}`} role="status">
          <Link href={target(banner)}>{ICON[banner.level]} <b>{banner.title}</b>{banner.summary ? ` — ${banner.summary}` : ""}</Link>
          <button aria-label="Dismiss" onClick={() => { store(DISMISS, String(banner.id)); setHide(String(banner.id)); }}>×</button>
        </div>, document.body)}
      <div className="bell-wrap" ref={ref}>
        <button className="bell" onClick={toggle} aria-label="Notifications" aria-expanded={open}>
          <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true"><path d="M6 8a6 6 0 0 1 12 0c0 7 3 8 3 8H3s3-1 3-8"/><path d="M10.3 21a1.9 1.9 0 0 0 3.4 0"/></svg>{unread > 0 && <span className="bell-badge">{unread > 9 ? "9+" : unread}</span>}
        </button>
        {open && (
          <div className="bell-panel">
            <div className="bell-head"><b>Notifications</b><Link href="/news" onClick={() => setOpen(false)}>All news →</Link></div>
            {items.length === 0 && <p className="muted bell-empty">No notifications right now.</p>}
            {items.map((n) => (
              <Link key={n.id} href={target(n)} className={`bell-item lvl-${n.level}`} onClick={() => setOpen(false)}>
                <span>{ICON[n.level]}</span>
                <span><b>{n.title}</b>{n.summary && <small>{n.summary}</small>}<small>{n.date}</small></span>
              </Link>
            ))}
          </div>
        )}
      </div>
    </>
  );
}
