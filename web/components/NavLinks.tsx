"use client";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useRef } from "react";

const LINKS: [string, string][] = [
  ["/", "Houses"], ["/events", "Events"], ["/leaderboard", "Leaderboard"],
  ["/gallery", "Gallery"], ["/news", "News"], ["/elections", "Elections"],
];

export default function NavLinks() {
  const path = usePathname() || "/";
  const on = (h: string) => (h === "/" ? path === "/" || path.startsWith("/house") : path.startsWith(h));
  const ref = useRef<HTMLElement>(null);
  useEffect(() => {
    const a = ref.current?.querySelector<HTMLElement>("a.active");
    if (a && ref.current) {
      const n = ref.current;
      const left = a.offsetLeft + a.offsetWidth > n.clientWidth ? a.offsetLeft - n.clientWidth / 2 + a.offsetWidth / 2 : 0;
      n.scrollTo({ left: Math.max(left, 0), behavior: "smooth" });
    }
  }, [path]);
  return (
    <nav aria-label="Main" ref={ref}>
      {LINKS.map(([h, l]) => (
        <Link key={h} href={h} className={on(h) ? "active" : undefined} aria-current={on(h) ? "page" : undefined}>{l}</Link>
      ))}
    </nav>
  );
}
