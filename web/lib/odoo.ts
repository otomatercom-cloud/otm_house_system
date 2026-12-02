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
