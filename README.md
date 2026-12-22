# Otomater House & Election System

One repo, one folder: Odoo 19 backend + Next.js student website.

```
addons/
  otm_house_system/   # houses, shuffle, photos, public API  (Phase 1 - done)
  otm_election/       # posts, candidates, EVM booth, secret ballot, results (done)
web/                  # Next.js website (BFF to Odoo)         (Phase 2)
scripts/deploy.sh     # server deployment (stops elysians, updates module, starts)
```

Odoo `addons_path` must include `<repo>/addons`.

## Website (`web/`)
Next.js 16 + React 19 (no extra UI deps). Server-side BFF to Odoo; the API key never reaches the browser.
```
cd web && cp .env.example .env.local   # set ODOO_URL, ODOO_API_KEY
npm install && npm run build && npm start   # port 3015
```
Pages: `/` (houses of latest programme), `/house/[id]` (captain, search/class/gender filter, paging).

## Election flow
1. Odoo > Elections > create election (programme, officer PIN), add **Posts** (school-wide or house-wise, seats, votes per student), **Candidates** (+ symbol), **Booths**.
2. *Generate Voter Roll* > *Start Voting*.
3. Teacher opens the booth link (Booths > Booth Link) on a tablet/phone, enters the Officer PIN, searches the student, taps **Enable ballot**; the student votes (per post, NOTA allowed), reviews and submits.
4. *Close Voting* > *Publish Results* (website shows elected council + vote bars).

Secrecy: `otm.election.vote` has no voter, booth, time or house; the voter roll only says *whether* a student voted.

System parameters: `otm_election.web_url` (website base URL, makes booth links absolute), `otm_house_system.api_key` (shared with `ODOO_API_KEY`, recommended in production).

## Events, winners & house leaderboard (`otm_house_events`)
Odoo: **Houses → Events** (categories: Music, Dance, Drama, Art, Quiz, Sports…; calendar view).
Per event set date/venue, individual or group, points for 1st/2nd/3rd (+ participation points),
add participants (students of one house per entry), mark attendance + place, then **Declare Results**.
Only declared events count. House ranking: points → gold → silver → bronze. Reports: **House Points** (pivot/graph).
Website: `/events` (day-wise programme chart + category filter), `/events/[id]` (winners podium, participants),
`/leaderboard` (live scoreboard, auto-refresh every 20s).
Deploy: `./scripts/deploy.sh lg1db_19 otm_house_events -i` then `./scripts/deploy_web.sh`.

## Photo gallery (`otm_house_gallery`)
Odoo: **Houses → Gallery** → create a category (Music, Dance…), choose Google Drive or OneDrive, paste the folder share
link (must be "Anyone with the link"), click **Sync Now**. Photos are downloaded, resized (max 1600px) and stored in Odoo;
a cron (every 15 min) downloads the rest in batches of 30 and re-syncs daily. Photos removed from the drive are removed here.
System parameters (Settings → Technical → System Parameters):
- `otm_house_gallery.google_api_key` — Google API key with Drive API enabled (required for Google Drive)
- `otm_house_gallery.onedrive_token` — only for OneDrive for Business / SharePoint links (personal OneDrive needs none)
Website: `/gallery` (albums), `/gallery?c=<id>` (masonry grid + lightbox, 48 per page).

## News & notifications (`otm_house_news`)
Odoo: **Houses → News & Notifications**. Two kinds: *News* (article with image + full story) and *Notification* (short alert).
Levels: Info / Good news / Important / Urgent. Options: pin, **show as top banner**, publish date, auto-expiry, optional link
(e.g. `/leaderboard`), optional programme. Website: bell icon in header (unread badge, refreshes every 60s), dismissible
banner, `/news` list and `/news/[id]` article pages. Story HTML is sanitised by Odoo.

## Officer console + voting tablets (two-device voting)

- **Officer** opens `/booth/officer?e=<election id>` (link on the election form: *Officer Console Link*) on a laptop/phone, enters the election Officer PIN, searches a student and clicks *Enable here* on a free booth.
- **Voting tablet** opens the booth's *Voting Tablet Link* (`/booth?t=<token>&m=voter`). It shows "Please wait", polls every 2s, shows the ballot when enabled, then returns to waiting. No PIN, no officer controls.
- The old single-device link (`booth_url`) still works unchanged. Secret ballot, one-vote and house-wise candidates are unchanged.
- 5 wrong PINs lock the officer login for 5 minutes (per election).

## Test copy + volunteers

- On a real election (with posts and candidates) click **Create Test Copy**: a separate `TEST - <name>` election is built with the same posts, approved candidates, real voter roll and one booth per real booth, state *Voting*, random 4-digit officer PIN (shown on the form). Votes there never touch the real election; it is hidden from the public website.
- **Volunteers** tab on the real election: name, phone, optional Odoo login. A linked user gets the group *Election Test Volunteer* = read-only, test copies only, live vote counts. Others only need the officer console link + test PIN.
- **Delete This Test Copy** removes the copy and its test votes; the real election is untouched. Deleting a real draft election removes its copies first.

## Election Results menu

**Elections → Election Results**: winners with vote counts (SQL view `otm.election.result`), grouped by election and post (house posts per house). Shows closed/published real elections, and test copies live. Filters: Winners, Ties, Real / Test. Rule: top `seats` by votes win; a tie for the last seat shows *Tie*; 0 votes never wins.

## Voter guide + practice ballot

`/elections/how-to-vote` (linked from `/elections`): 7 voting steps in English + Malayalam and a **practice ballot** (dummy candidates, runs only in the browser, nothing is sent to Odoo). The voting tablet's "Please wait" screen also shows the 4 short steps.

## Online voting for absent students

- Officer Console (`/booth/officer?e=<id>`): header button **Online voting: OPEN/CLOSED**; search a student, click **Online link** (pending voters only) to get a personal link `/vote/<token>` with Copy and WhatsApp buttons. A new link cancels the old one. Odoo: election form **Open/Close Online Voting**; voter roll list has an **Online link** row button (managers; shows the link once).
- Only the SHA-256 of the link is stored (`online_hash`), so even admins cannot vote as a student. The link works once; after voting it shows "Already voted". It only works while the election is *Voting* and online voting is open; closing voting also closes online voting.
- Same secret ballot, house-wise candidates and one-vote lock (`FOR UPDATE` + voter roll) as booths; the vote row has no link to the voter. A student who is enabled at a booth cannot also vote online.

## Staged result reveal (suspense)

- Election option **Staged result reveal** (default on). On **Publish**, nothing is shown at once: the public page `/elections/<id>` shows each post (and each house for house posts) as "Counting soon".
- **Elections → Result Reveal** (managers): per group buttons **Start counting** → live counting animation (real votes in shuffled order, up to *Animation shows %*, default 75, so the lead can change) → **Reveal next** (last place first, up to the winner with confetti) / **Reveal all** / **Reset**. The website follows every 3 s.
- Nothing is sent to the website before it is revealed (the animation stream is only served at the counting stage and contains just the partial shuffled votes). After all groups are revealed the page shows the normal full results (turnout, NOTA).
- Untick *Staged result reveal* before Publish to show everything at once.
