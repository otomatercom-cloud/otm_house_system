import Link from "next/link";
export default function NotFound() {
  return (
    <div className="center-box"><h1>Page not found</h1>
      <p>The house or programme you are looking for is not available.</p>
      <Link className="btn" href="/">Back to houses</Link></div>
  );
}
