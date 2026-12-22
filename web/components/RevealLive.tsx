"use client";
import { useRouter } from "next/navigation";
import { useCallback } from "react";
import RevealBoard from "./RevealBoard";

// When every group is fully revealed, reload the page so the normal full results (turnout, NOTA…) appear.
export default function RevealLive({ electionId }: { electionId: number }) {
  const router = useRouter();
  const done = useCallback(() => { setTimeout(() => router.refresh(), 9000); }, [router]);
  return <RevealBoard electionId={electionId} onAllDone={done} />;
}
