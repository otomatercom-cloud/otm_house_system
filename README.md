# Otomater House & Election System

One repo, one folder: Odoo 19 backend + Next.js student website.

```
addons/
  otm_house_system/   # houses, shuffle, photos, public API  (Phase 1 - done)
  otm_election/       # posts, candidates, EVM booth, results (planned)
web/                  # Next.js website (BFF to Odoo)         (Phase 2)
scripts/deploy.sh     # server deployment (stops elysians, updates module, starts)
```

Odoo `addons_path` must include `<repo>/addons`.

## Website (`web/`)
Next.js 16 + React 19 (no extra UI deps). Server-side BFF to Odoo; the API key never reaches the browser.
```
cd web && cp .env.example .env.local   # set ODOO_URL, ODOO_API_KEY
npm install && npm run build && npm start   # port 3010
```
Pages: `/` (houses of latest programme), `/house/[id]` (captain, search/class/gender filter, paging).
