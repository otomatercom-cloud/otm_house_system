import type { Metadata } from "next";
import Link from "next/link";
import "./globals.css";
import "./theme.css";
import Notifications from "@/components/Notifications";
import NavLinks from "@/components/NavLinks";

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
      <head>
        <link rel="preconnect" href="https://fonts.googleapis.com" />
        <link rel="preconnect" href="https://fonts.gstatic.com" crossOrigin="anonymous" />
        {/* eslint-disable-next-line @next/next/no-page-custom-font */}
        <link rel="stylesheet"
          href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=Space+Grotesk:wght@500;600;700&display=swap" />
      </head>
      <body>
        <header className="nav">
          <Link href="/" className="brand">
            {LOGO ? (
              // eslint-disable-next-line @next/next/no-img-element
              <img src={LOGO} alt="" className="brand-logo" />
            ) : <span className="crest" aria-hidden="true">{SCHOOL.charAt(0).toUpperCase()}</span>}
            <span className="bt"><b>{SCHOOL}</b><small>House System</small></span>
          </Link>
          <NavLinks />
          <Notifications />
        </header>
        <main>{children}</main>
        <footer className="footer">© {new Date().getFullYear()} {SCHOOL} · Powered by Otomater</footer>
      </body>
    </html>
  );
}
