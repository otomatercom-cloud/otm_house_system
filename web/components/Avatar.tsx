import { imgSrc } from "@/lib/odoo";

export function initials(name: string) {
  return name.split(/\s+/).filter(Boolean).slice(0, 2).map((p) => p[0]?.toUpperCase()).join("");
}

export default function Avatar({
  src, name, color, size = 96, round = true,
}: { src?: string; name: string; color: string; size?: number; round?: boolean }) {
  const style = { width: size, height: size, borderRadius: round ? "50%" : 16 };
  if (src) {
    // eslint-disable-next-line @next/next/no-img-element
    return <img src={imgSrc(src, size > 120 ? 512 : 256)}
      alt={name} loading="lazy" className="avatar" style={style} />;
  }
  return (
    <div className="avatar avatar-fallback" style={{ ...style, background: color, fontSize: size / 3 }}>
      {initials(name)}
    </div>
  );
}

/** House logo: any shape (wide banners like 2.2:1 stay uncropped). Falls back to a coloured badge. */
export function HouseLogo({ src, name, color, height = 96 }: { src?: string; name: string; color: string; height?: number }) {
  if (src) {
    // eslint-disable-next-line @next/next/no-img-element
    return <img src={imgSrc(src, 512)} alt={name} loading="lazy" className="house-logo"
      style={{ height, maxWidth: "100%" }} />;
  }
  return <Avatar name={name} color={color} size={height} round={false} />;
}
