import Link from "next/link";
import { notFound } from "next/navigation";
import { Suspense } from "react";
import Avatar from "@/components/Avatar";
import FilterBar from "@/components/FilterBar";
import { HousePage, odooGet } from "@/lib/odoo";

type Props = {
  params: Promise<{ id: string }>;
  searchParams: Promise<{ q?: string; class_name?: string; gender?: string; page?: string }>;
};
const LIMIT = 24;

export default async function HouseDetail({ params, searchParams }: Props) {
  const { id } = await params;
  if (!/^\d+$/.test(id)) notFound();
  const sp = await searchParams;
  const qs = new URLSearchParams({ limit: String(LIMIT), page: /^\d+$/.test(sp.page || "") ? sp.page! : "1" });
  if (sp.q) qs.set("q", sp.q.slice(0, 60));
  if (sp.class_name) qs.set("class_name", sp.class_name.slice(0, 20));
  if (sp.gender) qs.set("gender", sp.gender);
  const res = await odooGet<HousePage>(`/otm/house/api/house/${id}?${qs}`);
  if (!res.ok) {
    if (res.status === 404) notFound();
    return <div className="center-box"><h1>{res.code === "login" ? "Login required" : "Unavailable"}</h1>
      <p>{res.error}</p><Link className="btn" href="/">Back to houses</Link></div>;
  }
  const { house, programme, students, classes, total, page } = res.data;
  const pages = Math.max(1, Math.ceil(total / LIMIT));
  const link = (n: number) => {
    const p = new URLSearchParams(Object.entries(sp).filter(([, v]) => v) as [string, string][]);
    p.set("page", String(n));
    return `/house/${id}?${p}`;
  };
  return (
    <>
      <section className="house-hero" style={{ ["--c" as string]: house.color }}>
        <Link href="/" className="back">← All houses</Link>
        <div className="house-hero-row">
          <Avatar src={house.logo} name={house.name} color="rgba(255,255,255,.18)" size={128} round={false} />
          <div>
            <p className="eyebrow light">{programme.name}</p>
            <h1>{house.name}</h1>
            {house.motto && <p className="lead light">“{house.motto}”</p>}
            <div className="hero-stats light">
              <div><b>{house.student_count}</b><span>Students</span></div>
              <div><b>{house.boys}</b><span>Boys</span></div>
              <div><b>{house.girls}</b><span>Girls</span></div>
            </div>
          </div>
          {house.captain && (
            <div className="captain-card">
              <Avatar src={house.captain.photo} name={house.captain.name} color="rgba(255,255,255,.25)" size={72} />
              <div><small>House Captain</small><b>{house.captain.name}</b>
                {house.captain.class_name && <small>Class {house.captain.class_name}</small>}</div>
            </div>
          )}
        </div>
      </section>
      <section className="content" style={{ ["--c" as string]: house.color }}>
        <Suspense><FilterBar classes={classes} color={house.color} /></Suspense>
        <p className="count">{total} student{total === 1 ? "" : "s"}</p>
        {students.length ? (
          <div className="grid students">
            {students.map((s) => (
              <article key={s.id} className="student-card">
                <Avatar src={s.photo} name={s.name} color={house.color} size={120} />
                <h3>{s.name}{s.is_captain && <span className="badge">C</span>}</h3>
                <p>{[s.class_name && `Class ${s.class_name}`, s.division].filter(Boolean).join(" · ")}</p>
                {s.admission_no && <small>{s.admission_no}</small>}
              </article>
            ))}
          </div>
        ) : <div className="center-box"><p>No students match your filters.</p></div>}
        {pages > 1 && (
          <nav className="pager" aria-label="Pagination">
            {page > 1 && <Link className="btn" href={link(page - 1)}>← Previous</Link>}
            <span>Page {page} of {pages}</span>
            {page < pages && <Link className="btn" href={link(page + 1)}>Next →</Link>}
          </nav>
        )}
      </section>
    </>
  );
}
