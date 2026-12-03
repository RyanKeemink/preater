# Praeter Solar Sites

A single-origin application for Praeter advisors to manage client solar sites, view PVGIS production estimates, and compare household self-consumption with and without a home battery.

## Run with Docker

From the repository root:

```sh
cp .env.example .env
# Replace SESSION_HASH_KEY with a random value before starting.
docker build -t solar .
docker run --rm --env-file .env -e DATABASE_PATH=/app/data/solar.db -p 8000:8000 -v solar-data:/app/data solar
```

Open [http://localhost:8000](http://localhost:8000), register an advisor account, and add a site. The container stores SQLite data at `/app/data/solar.db`. To persist it across container replacement, mount a volume:

```sh
docker run --rm --env-file .env -e DATABASE_PATH=/app/data/solar.db -p 8000:8000 -v solar-data:/app/data solar
```

The application requires `DATABASE_PATH`, `SESSION_HASH_KEY`, `SESSION_TTL_SECONDS`, and `COOKIE_SECURE`. It fails startup with a configuration validation error if any are missing or invalid. Local Python runs load these from the root `.env`; copy `.env.example` and create a private key with `python -c "import secrets; print(secrets.token_hex(32))"`. Keep `.env` out of source control and container images. Set `COOKIE_SECURE=true` when using HTTPS; keep it `false` for local HTTP.

## Vercel services

The root `vercel.json` defines two services: a FastAPI `backend` rooted at `backend/` and a Vite `frontend` rooted at `frontend/`. Public requests to `/api` and `/api/*` go to the backend; all other paths go to the frontend. The frontend calls the API through same-origin `/api/...` URLs, so no service binding is needed.

Configure `SESSION_HASH_KEY`, `SESSION_TTL_SECONDS`, `COOKIE_SECURE=true`, and `DATABASE_PATH` as Vercel project environment variables. **Do not deploy with the current SQLite database for persistent user data:** Vercel function filesystems are not a durable, shared database, and this application currently supports only SQLite file paths. A persistent external database and corresponding application database support are required before using this deployment for real accounts or sites.

Run `vercel dev` from the repository root to test the services locally. Vercel services are currently in Beta.

## Local development

Requirements: Python 3.10+ and Node.js 22+.

Install dependencies:

```powershell
Copy-Item .env.example .env
# Replace SESSION_HASH_KEY with a generated random value before starting.
python -m pip install -e "backend[dev]"
cd frontend
npm ci
```

Run the API from the repository root:

```powershell
uvicorn app.main:app --app-dir backend --reload --host 127.0.0.1 --port 8000
```

Run the frontend dev server separately with `npm run dev` from `frontend/`. The Vite server is for UI development; the Docker image serves the production build and API together on port 8000.

## Design and implementation choices

- **Backend:** Python 3.12 in Docker, FastAPI, Pydantic, SQLAlchemy, and SQLite. FastAPI/Pydantic provide typed validation and a small API surface; SQLite avoids an additional service and fits the one-container assessment requirement. SQLAlchemy keeps queries parameterized and owner-scoped.
- **Frontend:** React, TypeScript, and Vite. The single-page app uses same-origin API requests and local Praeter assets.
- **Praeter styling:** white spacious surfaces, blue headings and links, green primary actions, charcoal text, restrained borders, and responsive advisor screens. Official logo and icon assets are local in `frontend/public/brand/`; source pages are [praeter.nl](https://praeter.nl/), [logo](https://praeter.nl/images/brand/logo-praeter-300.webp), and [favicon resources](https://praeter.nl/favicon.ico). Brand typography uses Basic/Karla font stacks with system fallbacks; font files are not bundled.
- **Sessions:** opaque random server-side sessions are represented in SQLite only by HMAC-SHA256 token hashes keyed by the required `SESSION_HASH_KEY`. The browser receives an HttpOnly, SameSite=Lax cookie. Register/login return a CSRF token, required in `X-CSRF-Token` for mutations; the SPA keeps it in tab-scoped `sessionStorage` so a page refresh in the same tab can continue safely. Set `COOKIE_SECURE=true` when serving over HTTPS.
- **Security:** passwords are hashed with Argon2id; invalid login responses are generic and authentication attempts are throttled. Pydantic validates input, SQLAlchemy binds values, and every site query is scoped to the authenticated owner. Other advisors' site IDs return 404. React renders user strings as text. PVGIS is called only from Python at a fixed host with a bounded timeout. The API sets `X-Content-Type-Options`, `X-Frame-Options`, and `Referrer-Policy` headers. The application does not enable cross-origin access.

## API

The JSON contract follows the supplied appendix (`camelCase` fields):

- `POST /api/register`, `POST /api/login`, `POST /api/logout`, `GET /api/me`
- `GET /api/sites`, `POST /api/sites`, `GET /api/sites/{id}`, `PUT /api/sites/{id}`, `DELETE /api/sites/{id}`
- `GET /api/sites/{id}/production`
- `GET /api/sites/{id}/battery?capacityKwh=8&annualUseKwh=4200`

Validation errors return `fieldErrors` alongside a readable `message`. Authentication and ownership errors do not disclose another user's data.

## PVGIS production and battery model

All PVGIS calls are made by the backend using the public European Commission PVGIS v5.3 API. The production summary uses `PVcalc` with the site's coordinates and peak capacity, 14% system losses, and optimal angles. The battery simulation uses the hourly `seriescalc` output for 2023 (8,760 hours). Missing PVGIS data is reported distinctly from upstream availability failures.

PVGIS does not provide household electricity consumption. The app therefore bundles the provided Energiedatawijzer standard-profile CSV and imports it into SQLite at startup:

- Source: [Energiedatawijzer standard profiles](https://energiedatawijzer.nl/onderwerpen/profielen/standaardprofielen/).
- Profile: `E1A_AZI` consumption (`A`) and feed-in (`I`), version `1.00`, extracted from the official 2026 electricity profiles. Its 35,040 quarter-hour intervals cover calendar year 2026. The `AZI` variant is used because the estimate receives annual consumption only, not interval-meter readings.
- Both `A` (afname/consumption) and `I` (invoeding/feed-in) factors and the bundled extract checksum/original totals are stored. Each direction is independently normalized to sum to 1; household demand uses only the `E1A_AZI_A` factors.
- The advisor enters annual household use; that total is distributed over the intervals according to the normalized standard profile. PVGIS hourly energy is divided equally across four quarter-hours and aligned by chronological interval index, not ambiguous local clock labels around daylight-saving transitions.
- The battery simulation applies direct solar use first, charges surplus up to the entered kWh capacity, then discharges into later deficits. It assumes 95% charge efficiency, 95% discharge efficiency, no power limit, and an initially empty battery. The reported self-used solar energy excludes storage losses and is bounded by both annual demand and PV production.
- The battery estimate reports, for both scenarios, solar used directly, solar charged into the battery, energy delivered from the battery, total solar used on site, solar exported to the grid, grid imports, self-consumption percentage (share of production used on site), and self-sufficiency percentage (share of household use covered by solar). Exported energy is surplus PV not used directly or sent into the battery; charge/discharge losses and energy remaining in the battery at year-end are not counted as grid exports.

These are planning estimates, not measured consumption or a guarantee of actual performance. The PVGIS production endpoint's monthly/yearly estimate and the 2023 hourly series used for battery simulation are distinct API outputs.

## Database

SQLite tables are initialized on startup:

- `users`: normalized unique email and Argon2id password hash.
- `sessions`: user relation, hashed session/CSRF tokens, creation and expiration timestamps.
- `sites`: site details and indexed owner foreign key.
- `standard_profiles`: the `E1A_AZI` profile identity, source URL/filename/hash, direction totals, application year, and calendar year.
- `standard_profile_intervals`: ordered 15-minute factors for both directions, keyed by profile and interval index.

The standard-profile seed is idempotent and transactional. Configure required `DATABASE_PATH` to select the SQLite file. The `.env.example` local path is `backend/solar.db`; the Docker command overrides it to `/app/data/solar.db`.

## Validation

```powershell
python -m pytest backend/tests
python -m ruff check backend
cd frontend
npm test
npm run build
```

For the submission container requirement, run the Docker build and startup commands at the top of this README.
