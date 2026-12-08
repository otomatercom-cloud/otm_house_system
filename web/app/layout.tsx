import type { Metadata } from "next";
import Link from "next/link";
import "./globals.css";
import Notifications from "@/components/Notifications";

const SCHOOL = process.env.NEXT_PUBLIC_SCHOOL_NAME || "School";
// Put the logo file in web/public (e.g. logo.png) and set NEXT_PUBLIC_SCHOOL_LOGO=/logo.png
const LOGO = process.env.NEXT_PUBLIC_SCHOOL_LOGO || "";

export const metadata: Metadata = {
  title: { default: `Houses | ${SCHOOL}`, template: `%s | ${SCHOOL}` },
  description: "Meet our houses and the students who make them shine.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>
        <header className="nav">
          <Link href="/" className="brand">{LOGO ? (
            // eslint-disable-next-line @next/next/no-img-element
            <img src={LOGO} alt={SCHOOL} className="brand-logo" />
          ) : <span className="dot" />}{SCHOOL}</Link>
          <nav><Link href="/">Houses</Link><Link href="/events">Events</Link><Link href="/leaderboard">Leaderboard</Link><Link href="/gallery">Gallery</Link><Link href="/news">News</Link><Link href="/elections">Elections</Link></nav>
          <Notifications />
        </header>
        <main>{children}</main>
        <footer className="footer">© {new Date().getFullYear()} {SCHOOL} · Powered by Otomater</footer>
      </body>
    </html>
  );
}
