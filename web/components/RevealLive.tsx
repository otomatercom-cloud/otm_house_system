"use client";
import { useRouter } from "next/navigation";
import RevealBoard from "./RevealBoard";

// When every group is fully revealed the board shows a Congratulations screen; "View full results" reloads the normal page.
export default function RevealLive({ electionId }: { electionId: number }) {
  const router = useRouter();
  return <RevealBoard electionId={electionId} onViewResults={() => router.refresh()} />;
}
