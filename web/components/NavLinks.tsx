"use client";
import Link from "next/link";
import { usePathname } from "next/navigation";

const LINKS: [string, string][] = [
  ["/", "Houses"], ["/events", "Events"], ["/leaderboard", "Leaderboard"],
  ["/gallery", "Gallery"], ["/news", "News"], ["/elections", "Elections"],
];

export default function NavLinks() {
  const path = usePathname() || "/";
  const on = (h: string) => (h === "/" ? path === "/" || path.startsWith("/house") : path.startsWith(h));
  return (
    <nav aria-label="Main">
      {LINKS.map(([h, l]) => (
        <Link key={h} href={h} className={on(h) ? "active" : undefined} aria-current={on(h) ? "page" : undefined}>{l}</Link>
      ))}
    </nav>
  );
}
