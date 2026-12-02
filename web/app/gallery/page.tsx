import Link from "next/link";
import Lightbox from "@/components/Lightbox";
import { GalleryCategory, GalleryPhoto, gimgSrc, odooGet } from "@/lib/odoo";

export const metadata = { title: "Gallery" };
type PageProps = { searchParams: Promise<{ c?: string; page?: string }> };

export default async function Gallery({ searchParams }: PageProps) {
  const { c, page } = await searchParams;
  const list = await odooGet<{ categories: GalleryCategory[] }>("/otm/house/api/gallery");
  if (!list.ok) return <div className="center-box"><h1>Gallery unavailable</h1><p>{list.error}</p></div>;
  const cats = list.data.categories.filter((x) => x.count > 0);
  if (!cats.length) return <div className="center-box"><h1>Gallery</h1><p>Photos will appear here soon.</p></div>;
  const cid = /^\d+$/.test(c || "") ? Number(c) : 0;
  const pg = /^\d+$/.test(page || "") ? Number(page) : 1;
  const chips = (
    <div className="chips center">
      <Link href="/gallery" className={`chip ${!cid ? "active" : ""}`}>All albums</Link>
      {cats.map((x) => (
        <Link key={x.id} href={`/gallery?c=${x.id}`} className={`chip ${x.id === cid ? "active" : ""}`}>
          {x.emoji} {x.name} <small>({x.count})</small></Link>))}
    </div>
  );
  if (!cid) {
    return (
      <>
        <section className="hero"><p className="eyebrow">Memories</p><h1>Photo Gallery</h1>{chips}</section>
        <section className="section"><div className="grid albums">
          {cats.map((x) => (
            <Link key={x.id} href={`/gallery?c=${x.id}`} className="album-card">
              {/* eslint-disable-next-line @next/next/no-img-element */}
              <img src={gimgSrc(Number(x.cover.split("/").pop()), 600)} alt={x.name} loading="lazy" />
              <div><b>{x.emoji} {x.name}</b><small>{x.count} photos</small></div>
            </Link>))}
        </div></section>
      </>
    );
  }
  const res = await odooGet<{ category: { name: string; emoji: string }; total: number; page: number; pages: number;
    photos: GalleryPhoto[] }>(`/otm/house/api/gallery/${cid}?page=${pg}`);
  if (!res.ok) return <div className="center-box"><h1>Album not found</h1><p>{res.error}</p></div>;
  const { category, photos, pages, total } = res.data;
  return (
    <>
      <section className="hero"><p className="eyebrow">{total} photos</p><h1>{category.emoji} {category.name}</h1>{chips}</section>
      <section className="section">
        <Lightbox photos={photos} />
        {pages > 1 && (
          <div className="chips center pager">
            {Array.from({ length: pages }, (_, n) => n + 1).map((n) => (
              <Link key={n} href={`/gallery?c=${cid}&page=${n}`} className={`chip ${n === pg ? "active" : ""}`}>{n}</Link>))}
          </div>
        )}
      </section>
    </>
  );
}
