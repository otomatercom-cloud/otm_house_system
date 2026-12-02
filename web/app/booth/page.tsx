import { Suspense } from "react";
import Booth from "@/components/Booth";

export const metadata = { title: "Voting Booth", robots: { index: false, follow: false } };

export default function BoothPage() {
  return <Suspense><Booth /></Suspense>;
}
