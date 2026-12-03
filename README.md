# Praeter Solar Sites

## Purpose

Praeter advisors visit clients to estimate how much electricity solar panels could produce on their roofs. This app helps an advisor record a client's site, view estimated yearly and monthly solar production, and compare the client's estimated solar self-use with and without a home battery.

## Features

- Create an advisor account, sign in, and sign out.
- Add, view, edit, and delete client sites. A site stores the client name, address, latitude, longitude, roof area, and panel capacity in kWp.
- View estimated yearly and monthly solar production for a site.
- Enter estimated annual household electricity use and a battery capacity in kWh, then compare scenarios with and without that battery.
- Review direct solar use, battery charge and discharge, total solar used on site, grid imports and exports, self-consumption and self-sufficiency percentages, and the estimated additional solar use from the battery.
- Keep each advisor's site records private to that advisor.

## Scope, operating size, and limitations

This is a small, single-instance app for low-volume advisor workflows. It is not load-tested or designed as a high-availability, multi-region service, and its maximum supported number of users or sites has not been measured.

### Current scope and assumptions

- PVGIS supplies yearly and monthly production estimates using the site's coordinates and panel capacity. The entered roof area is stored but is not used to calculate production; roof geometry, shading, panel orientation, and obstructions are not modeled.
- PVGIS does not provide household consumption. The advisor enters annual electricity use, which the app distributes across the official 2026 `E1A_AZI` quarter-hour consumption profile. This is a representative standard profile, not the client's measured interval data.
- The battery simulation uses PVGIS hourly production data for 2023 and the 2026 household profile. It assumes an initially empty battery, 95% charge efficiency, 95% discharge efficiency, and no battery power limit. These are planning estimates, not measured outcomes or guarantees.
- The estimate does not include electricity tariffs, bill savings, payback, battery degradation, inverter limits, or optimized control strategies. It does not model charging the battery from the grid.
- Standard-profile data is bundled with the app and seeded into SQLite at startup. The profile is currently fixed to the 2026 source data and must be deliberately updated when a newer profile is adopted.

### Operational limitations and sensible next steps

- SQLite and a Docker volume are suitable for a simple, single-instance installation. For multiple instances or serverless deployments, configure a persistent shared PostgreSQL database using `DATABASE_URL`; local SQLite files are not shared between instances. Schema migrations are still needed before future schema changes.
- Authentication throttling is stored in process memory, is not shared across instances, and does not expire after a failed attempt. A successful authentication action or backend restart clears that action's counter. A production-ready deployment should use a shared, time-windowed limiter.
- There are no organization/team roles, invitations, audit log, or administrator workflows.
- The app has focused unit and API tests but no load, accessibility, browser end-to-end, or production monitoring suite.

With more time, priorities would be persistent database support and schema migrations, reliable shared rate limiting, load and browser-level testing, measured household interval data, and more detailed battery and financial modeling.

## Run with Docker

Requirements: Docker Desktop or another Docker installation.

From the repository root, build and run the complete application:

```sh
docker build -t solar .
docker run -p 8000:8000 solar
```

Open [http://localhost:8000](http://localhost:8000). The Docker image supplies development defaults for SQLite at `/app/data/solar.db`, an eight-hour session lifetime, and a non-secure cookie suitable for local HTTP. **The baked-in session key is a public dummy value for local development and the assignment demo only. Never use it for production or a shared deployment.**

If you remove the container, its writable filesystem (including the database) is removed too. To preserve the database when replacing the container, mount a named volume:

```powershell
docker run --rm --name praeter-solar -p 8000:8000 -v solar-data:/app/data solar
```

Stop the app with Ctrl+C. For any real or shared deployment, override `SESSION_HASH_KEY` with a unique random value, set `COOKIE_SECURE=true` behind HTTPS, and use appropriate persistent database and rate-limiting infrastructure. For custom local settings, copy `.env.example` to `.env`, replace its sample key, and pass it with `--env-file .env`.

## Run locally

Requirements: Python 3.10+ and Node.js 22+.

For local Python runs, create `.env` from the template and replace `SESSION_HASH_KEY` with a random value:

```powershell
Copy-Item .env.example .env
python -c "import secrets; print(secrets.token_hex(32))"
```

Paste the generated value into `.env`. Then install the backend and frontend dependencies from the repository root:

```powershell
python -m pip install -e "backend[dev]"
Push-Location frontend
npm ci
Pop-Location
```

Run the backend in one PowerShell terminal from the repository root:

```powershell
uvicorn app.main:app --app-dir backend --reload --host 127.0.0.1 --port 8000
```

Run the frontend in a second terminal:

```powershell
Set-Location frontend
npm run dev
```

Open [http://localhost:5173](http://localhost:5173). The Vite development server proxies `/api` requests to the backend on port 8000. Local SQLite data is stored at `backend/data/solar.db`.

## Use a persistent database on Vercel

The backend supports Neon PostgreSQL through `DATABASE_URL`. In Vercel, add the **pooled** Neon connection URL as the `DATABASE_URL` environment variable for the backend service, then redeploy. The app selects psycopg 3 for standard `postgresql://` Neon URLs. Keep `SESSION_HASH_KEY` set to a unique random secret and `COOKIE_SECURE=true` for HTTPS. When `DATABASE_URL` is configured, it takes precedence over `DATABASE_PATH`.

The previous SQLite database on Vercel's temporary filesystem is not copied automatically and may already be unavailable. A new Neon database starts empty, so create a new advisor account and site after deploying. Do not put database credentials in source control.

## Run the tests

From the repository root:

```powershell
python -m pytest backend/tests
python -m ruff check backend
Push-Location frontend
npm test
npm run build
Pop-Location
```

The frontend build also runs the TypeScript project build/type check.

## Project structure and how it works

```text
backend/
  app/
    routes/                 Authentication, site, production, and battery API routes
    auth.py                 Passwords, cookie sessions, CSRF, and auth throttling
    battery.py              Quarter-hour household/battery energy simulation
    config.py               Environment-based application settings
    database.py             SQLite/PostgreSQL engines, sessions, and startup initialization
    models.py               SQLAlchemy database tables
    pvgis.py                Server-side PVGIS requests and response validation
    schemas.py              API input validation and serialization
    seed_profiles.py        Validate and import the standard consumption profile
  data/
    standard-profile-2026.csv
  tests/                    Backend API, database, configuration, and model tests
frontend/
  public/                   Local brand assets
  src/
    features/auth/          Registration and sign-in UI
    features/sites/         Site list, site form, details, and estimates
    api.ts                  Same-origin API client and request types
    App.tsx                 Authentication state and page routing
    styles/                 Application and brand styles
  package.json              Frontend scripts and dependencies
Dockerfile                  Builds the frontend and packages the backend
.env.example                Local configuration template (copy to private .env)
```

### Request and data flow

1. The React single-page app calls the FastAPI backend using same-origin `/api/...` requests. In local development, Vite proxies these requests; the Docker image serves the built frontend and API from one origin.
2. FastAPI validates inputs, checks the advisor's session and CSRF token where needed, and scopes site operations to the signed-in advisor.
3. Site and session records and the standard consumption profile are stored in SQLite by default, or in PostgreSQL when `DATABASE_URL` is configured. On startup, the backend creates tables and idempotently seeds the bundled profile.
4. Production estimates call the European Commission's [PVGIS v5.3 API](https://re.jrc.ec.europa.eu/api/v5_3) from the backend. Requests use the site's latitude, longitude, and panel capacity, 14% system losses, and optimal angles.
5. For battery estimates, the advisor provides annual household use and battery capacity. The backend distributes annual use across the normalized `E1A_AZI` consumption (`A`) factors, converts hourly PVGIS production to quarter-hour intervals, and calculates direct solar use, charging, discharging, grid imports, and exports for each scenario.

The household profile is from the [Energiedatawijzer standard profiles](https://energiedatawijzer.nl/onderwerpen/profielen/standaardprofielen/): `E1A_AZI`, version `1.00`, for calendar year 2026. It contains 35,040 quarter-hour intervals. The `AZI` profile is used because the app accepts annual household use rather than interval-meter readings. Both the profile and PVGIS results are estimates; actual production and consumption vary with site conditions and household behavior.
