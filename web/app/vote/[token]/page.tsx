import OnlineVote from "@/components/OnlineVote";

export const metadata = { title: "Vote", robots: { index: false, follow: false } };

export default async function Page({ params }: { params: Promise<{ token: string }> }) {
  const { token } = await params;
  return <OnlineVote token={token} />;
}
