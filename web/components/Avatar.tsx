export function initials(name: string) {
  return name.split(/\s+/).filter(Boolean).slice(0, 2).map((p) => p[0]?.toUpperCase()).join("");
}

export default function Avatar({
  src, name, color, size = 96, round = true,
}: { src?: string; name: string; color: string; size?: number; round?: boolean }) {
  const style = { width: size, height: size, borderRadius: round ? "50%" : 16 };
  if (src) {
    // eslint-disable-next-line @next/next/no-img-element
    return <img src={`/api${src.replace("/otm/house/img", "/img")}${size > 120 ? "" : "?w=256"}`}
      alt={name} loading="lazy" className="avatar" style={style} />;
  }
  return (
    <div className="avatar avatar-fallback" style={{ ...style, background: color, fontSize: size / 3 }}>
      {initials(name)}
    </div>
  );
}
