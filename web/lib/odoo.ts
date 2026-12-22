const ODOO_URL = (process.env.ODOO_URL || "http://127.0.0.1:8069").replace(/\/$/, "");
const KEY = process.env.ODOO_API_KEY || "";

export type Programme = {
  id: number; name: string; academic_year: string; description: string;
  visibility: string; show_photos: boolean; student_count: number; state: string;
};
export type Captain = { id: number; name: string; class_name: string; photo: string };
export type House = {
  id: number; name: string; code: string; color: string; motto: string; description: string;
  logo: string; student_count: number; boys: number; girls: number; captain: Captain | null;
};
export type Student = {
  id: number; name: string; class_name: string; division: string; gender: string;
  admission_no: string; is_captain: boolean; photo: string;
};
export type HousePage = {
  programme: Programme; house: House; classes: string[];
  total: number; page: number; limit: number; students: Student[];
};

export type ApiResult<T> =
  | { ok: true; data: T }
  | { ok: false; status: number; code?: string; error: string };

export function odooHeaders(): HeadersInit {
  return KEY ? { "X-OTM-Key": KEY } : {};
}
export function odooUrl(path: string) {
  return ODOO_URL + path;
}

export async function odooGet<T>(path: string): Promise<ApiResult<T>> {
  try {
    const res = await fetch(odooUrl(path), { headers: odooHeaders(), cache: "no-store" });
    const json = await res.json().catch(() => null);
    if (!res.ok || !json?.ok) {
      return { ok: false, status: res.status, code: json?.code, error: json?.error || "Request failed" };
    }
    return { ok: true, data: json as T };
  } catch {
    return { ok: false, status: 503, error: "Server unreachable" };
  }
}

export type ECandidate = {
  id: number; number: number; name: string; class_name: string;
  house: { id: number; name: string; color: string } | null;
  symbol: string; photo: string; votes?: number; winner?: boolean; tie?: boolean;
};
export type EPost = {
  id: number; name: string; scope: "school" | "house"; seats: number;
  candidates: ECandidate[]; nota?: number;
};
export type EElection = {
  id: number; name: string; state: string; date: string; programme: string;
  published: boolean; reveal?: boolean; turnout: number | null; voters: number | null; voted: number | null;
};

/** Map an Odoo image path to our same-origin proxy route. */
export function imgSrc(path: string, size = 256) {
  if (!path) return "";
  const m = path.match(/^\/otm\/(house|election)\/img\/(\w+)\/(\d+)/);
  if (!m) return "";
  return m[1] === "house" ? `/api/img/${m[2]}/${m[3]}?w=${size}` : `/api/eimg/${m[2]}/${m[3]}?w=${size}`;
}

export async function odooPost(path: string, body: unknown) {
  try {
    const res = await fetch(odooUrl(path), {
      method: "POST", cache: "no-store",
      headers: { "Content-Type": "application/json", ...odooHeaders() },
      body: JSON.stringify(body),
    });
    const json = await res.json().catch(() => ({ ok: false, error: "Bad response" }));
    return { status: res.status, json };
  } catch {
    return { status: 503, json: { ok: false, error: "Server unreachable" } };
  }
}

// ---- events & leaderboard ----
export type HouseBrief = { id: number; name: string; color: string; logo: string };
export type EventItem = {
  id: number; name: string; state: string; category: string; emoji: string; venue: string;
  type: string; date: string; start: string; end: string; entry_count: number; points: number[];
  winners: { name: string; house: HouseBrief }[];
};
export type EventEntry = {
  id: number; name: string; house: HouseBrief | null; attended: boolean; position: string; points: number;
  students: { id: number; name: string; class_name: string; photo: string }[];
};
export type EventDetail = EventItem & { description: string; participation_points: number; entries: EventEntry[] };
export type BoardRow = HouseBrief & {
  rank: number; points: number; gold: number; silver: number; bronze: number;
  by_category: { category: string; emoji: string; points: number }[];
};

// ---- gallery ----
export type GalleryCategory = { id: number; name: string; emoji: string; count: number; cover: string; programme: string };
export type GalleryPhoto = { id: number; name: string };
export function gimgSrc(id: number, w = 600) { return `/api/gimg/${id}?w=${w}`; }

// ---- news & notifications ----
export type NewsItem = {
  id: number; title: string; kind: "news" | "notice"; level: "info" | "success" | "warning" | "urgent";
  summary: string; link: string; pinned: boolean; banner: boolean; image: string; date: string; ts: number; body?: string;
};
export function nimgSrc(id: number, w = 800) { return `/api/nimg/${id}?w=${w}`; }
