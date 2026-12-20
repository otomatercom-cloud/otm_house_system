import { Suspense } from "react";
import OfficerConsole from "@/components/OfficerConsole";

export const metadata = { title: "Officer Console", robots: { index: false, follow: false } };

export default function OfficerPage() {
  return <Suspense><OfficerConsole /></Suspense>;
}
