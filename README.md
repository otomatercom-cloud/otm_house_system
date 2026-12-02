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
