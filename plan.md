# Security measures

- **Password storage**: Hash passwords with Argon2id using a maintained library; never store, log, or return plaintext passwords.
- **Session security**: Use high-entropy opaque session and CSRF tokens, store only their hashes, expire and revoke sessions, and compare CSRF values safely. Set the session cookie `HttpOnly` and `SameSite=Lax`; set `Secure` whenever served over HTTPS.
- **CSRF and browser boundary**: Require the returned CSRF token in `X-CSRF-Token` for state-changing requests. Serve the React app and API from one origin; do not enable permissive CORS.
- **SQL injection**: Use SQLAlchemy ORM expressions and bound parameters for all database access. Do not concatenate user input into SQL; allow-list any future dynamic sort or filter fields.
- **Authorization / IDOR**: Get the advisor identity only from the validated session. Scope every site read, update, and delete by both site ID and owner ID; return the repository-standard not-found response for another advisor's site.
- **Input validation**: Validate request bodies and query parameters with Pydantic, enforce numeric ranges and finite values, normalize email before uniqueness checks, and set reasonable text/input length limits.
- **XSS**: Render client-provided strings as text through React's normal escaping. Do not use `dangerouslySetInnerHTML` for site data.
- **Secrets and configuration**: Keep secrets and database paths in environment configuration, not source control. Do not include passwords, cookies, CSRF/session tokens, or sensitive request bodies in logs.
- **PVGIS request safety**: Call a fixed PVGIS host from the backend only, with bounded timeouts and response validation. Never accept a user-supplied URL; return clear errors without stack traces or upstream internals.
- **Transport and headers**: Use HTTPS in a deployed environment, enable `Secure` cookies there, and set defensive response headers (including content-type sniffing and frame protections). The required local HTTP Docker run remains usable.
- **Authentication abuse**: Use a deliberately slow password hash and add modest login/register throttling with generic credential errors; do not reveal whether an email is registered.

# Implementation Plan: Praeter Solar Sites

**Date**: 2026-12-02 | **Spec**: User-provided Solar Sites assessment (conversation; no spec file)

## Summary

Build a single-origin web application for solar advisors. The backend will use FastAPI, SQLite, and SQLAlchemy; React with TypeScript and Vite will provide the UI. The API owns authentication, site data, PVGIS requests, standard-profile data, and battery calculations. SQLite keeps this small app simple to run locally and in the required single-container Docker setup. The UI will use Praeter's public brand colors and typography with a practical, accessible advisor-dashboard layout.

The implementation order follows the requested database → API → webpage sequence, with a brief project/API foundation first. The frontend will consume the exact supplied API routes and JSON names. Authentication uses an opaque HttpOnly session cookie plus a CSRF token returned by register/login. PVGIS requests are made only by the backend.

Battery estimates will use PVGIS hourly production for 2023 and the supplied Energiedatawijzer electricity standard profile at 15-minute resolution. The `A` (afname/consumption) direction will distribute `annualUseKwh` across the year; the `I` (invoeding/feed-in) direction will also be stored, but is not household demand. PVGIS hourly energy will be split evenly across four quarter-hours. A chronological, capacity-limited battery simulation will assume 95% charge and 95% discharge efficiency, no power limit, and zero starting charge. The README will explain that this is a standardized load shape, not measured client use, and describe the representative-year and interval-alignment assumptions.

## Technical Context

**Language/Version**: Python 3.12; TypeScript; React  
**Primary Dependencies**: FastAPI, Pydantic, SQLAlchemy, SQLite, an Argon2 password-hashing library, HTTPX; React, Vite, TypeScript  
**Storage**: SQLite `users`, `sites`, server-side `sessions`, `standard_profiles`, and `standard_profile_intervals` tables. Site rows reference an owner user; standard-profile intervals reference their imported profile.  
**Testing**: pytest with FastAPI test client and mocked PVGIS HTTP responses; frontend build/type-check and focused component tests where useful; Docker build/run smoke test.  
**Target Platform**: Docker container, serving frontend and API on `http://localhost:8000`  
**Performance Goals**: Small-assessment scale; bounded PVGIS timeouts and clear upstream errors. No performance target was specified.  
**Constraints**: Exact API routes and camelCase JSON names from the assignment; Python backend, React/TypeScript frontend; every PVGIS call goes through Python; advisors may only access their own sites; root Dockerfile must support `docker build -t solar .` and `docker run -p 8000:8000 solar`.

### Decisions and rationale

- **FastAPI + SQLite/SQLAlchemy**: FastAPI provides request validation and typed API schemas with little setup; SQLite avoids a separate database service and makes the required Docker startup straightforward. SQLAlchemy keeps persistence access explicit and testable.
- **React + TypeScript + Vite**: A small, typed SPA is a good fit for site forms and estimate views, and Vite provides a straightforward production build.
- **Same-origin cookie session**: Store a random opaque session credential in an HttpOnly, SameSite=Lax cookie; store only its hash server-side. Return a CSRF token from register/login and require it in `X-CSRF-Token` for state-changing requests. No cross-origin setup is needed when FastAPI serves the built UI.
- **PVGIS parameters**: Use the supplied PVGIS v5.3 endpoints and the example system loss of 14%. Keep `peakKwp` as the PV input; retain `roofAreaM2` as site information rather than deriving panel capacity from area.
- **Battery model**: The standard profile supplies a reproducible 15-minute load shape, scaled by the advisor-entered annual consumption. Simulate direct use, charging surplus up to capacity, and discharging against deficits at quarter-hour steps. Report actual solar-derived use after storage losses, not total household use.
- **Standard-profile model**: Bundle the supplied CSV from [Energiedatawijzer](https://energiedatawijzer.nl/onderwerpen/profielen/standaardprofielen/) as a versioned seed dataset and load it idempotently into SQLite. Store its metadata and both directions, independently normalize each direction's weights to sum to 1 at import, and use only `A` to allocate `annualUseKwh`. The source file's direction totals are about 2 rather than 1 (`A`: 1.99996572; `I`: 2.00000013); retain those original totals and the source checksum for traceability. Keep application year and interval calendar year as separate metadata: the file declares application year 2025 while its intervals span 2026. Preserve source timestamps and interval order, including daylight-saving transitions, rather than treating local labels as unique instants.
- **Ownership**: Derive the user exclusively from the validated session, and include both `site.id` and `owner_id` in every site query/mutation. Never trust an owner identifier supplied by the browser.
- **Persistence**: Keep the SQLite path configurable for local/Docker use. The required `docker run -p 8000:8000 solar` command works without a database service; document that data in a container filesystem is not durable across container replacement unless a volume is mounted.

## Praeter Visual Direction

The public [Praeter website](https://praeter.nl/) uses a white, spacious layout with blue headings and links, green call-to-action accents, charcoal text, pale blue-gray surfaces, restrained borders, and responsive spacing. Reuse its visual language without copying the marketing homepage, its text, photos, or full stylesheet.

| Design token | Value |
|---|---|
| Brand blue | `#2981B7` |
| Action blue | `#1F6FA3` |
| Deep blue | `#185A85` |
| Green accent | `#86C768` |
| Body text | `#6C6E71` |
| Dark text | `#1F242E` |
| Surface | `#F3F7F7` |
| Border | `#DDDDDD` |
| Base | `#FFFFFF` |
| Headings / body | `Basic`, `Trebuchet MS`, sans-serif / `Karla`, `Helvetica Neue`, Arial, sans-serif |

Use the green accent for primary actions with dark text, not for small body copy; keep keyboard focus outlines and text contrast clear. Use compact 5–6px rounding and the existing site's restrained use of borders.

The advisor app should have:

- A white responsive header with the local Praeter logo, a concise "Solar sites" app label, and the signed-in advisor/logout controls.
- A spacious, centered content area with blue page headings, a prominent "Add site" action, and readable site cards or rows.
- A site detail view with annual production summary, monthly production visualization, and a distinct battery estimate section.
- Clear, consistent form labels, validation/error states, loading states, and mobile layouts; no marketing imagery or unrelated public-site navigation.

Store the official logo and favicon files locally in `frontend/public/brand/` and point the Vite HTML entry at those local files. The app must not hotlink brand assets at runtime.

| Local asset | Official source |
|---|---|
| `frontend/public/brand/praeter-logo-300.webp` | `https://praeter.nl/images/brand/logo-praeter-300.webp` |
| `frontend/public/brand/praeter-logo-600.webp` | `https://praeter.nl/images/brand/logo-praeter-600.webp` |
| `frontend/public/brand/favicon.ico` | `https://praeter.nl/favicon.ico` |
| `frontend/public/brand/favicon-32.png` | `https://praeter.nl/images/favicon/favicon-32.png` |
| `frontend/public/brand/icon-192.png` | `https://praeter.nl/images/favicon/icon-192.png` |
| `frontend/public/brand/apple-touch-icon.png` | `https://praeter.nl/images/favicon/apple-touch-icon.png` |

These are official public Praeter assets downloaded for this Praeter-branded assessment app and staged under `frontend/public/brand/`. Keep the source URLs in this plan or README. Fonts are not copied as local files; use the stated CSS font stacks with fallbacks.

## Proposed Database Tables

Database column names are snake_case; API schemas expose the required camelCase names. Foreign keys and unique constraints are enforced in SQLite, and the ORM is the only application query path.

| Table | Columns and constraints |
|---|---|
| `users` | `id` primary key; `email` normalized to lowercase and unique; `password_hash`; `created_at`. |
| `sessions` | `id` primary key; `user_id` foreign key to `users`; unique `session_token_hash`; `csrf_token_hash`; `created_at`; `expires_at`. Index by `user_id` and expiry for lookup/revocation/cleanup. |
| `sites` | `id` primary key; `owner_id` foreign key to `users` and indexed; `client_name`; `address`; `latitude`; `longitude`; nullable `roof_area_m2`; `peak_kwp`; `created_at`; `updated_at`. The owner is never accepted from client input. |
| `standard_profiles` | `id` primary key; `profile_code` (`E1A_AZI`); `profile_version` (`1.00`); `category_code` (`E1A`); `profile_type` (`AZI`); available direction codes (`A`, `I`); `application_year`; `data_calendar_year`; `source_url`; `source_filename`; SHA-256 `source_hash`; original `afname_sum` and `invoeding_sum`; `imported_at`. Keep application year separate from the year derived from interval dates. Uniquely identify an imported source/profile version. |
| `standard_profile_intervals` | Composite primary key `(profile_id, interval_index)`; `profile_id` foreign key to `standard_profiles`; source `cet_timestamp`, `cest_start`, and `cest_end`; normalized `afname_factor` and `invoeding_factor`. Index/primary key order supports reading all intervals chronologically. Keep source row order because local timestamps around DST are not unique instants. |

The supplied file is expected to yield 35,040 interval rows. Its `A` and `I` source weights are normalized independently on import, while their unnormalized sums and the source-file checksum are retained in `standard_profiles`. The seed operation is transactional and idempotent: a repeat startup must not duplicate intervals, and malformed/incomplete input must fail visibly rather than leave a partial profile. Document the source link and the 2025-application/2026-data-year distinction in the README.

## Constitution Check

No project constitution or existing application files were present in the workspace. The plan follows the assignment constraints and introduces no known policy conflict. Re-check if project-specific rules are supplied before implementation.

## Applied Guidelines

No migration or framework-transformation guidelines apply to this greenfield assignment.

## Implementation Steps

### Phase 1: Setup

#### Step 1.1: Project skeleton and local developer workflow
- **Requirements**: REQ-005, REQ-006, REQ-008
- **Description**: Establish a clear `backend/` and `frontend/` layout, dependency manifests, environment configuration, and a local development workflow. Keep frontend API calls same-origin and typed. Define a configurable SQLite location and app secret/session settings without committing secrets.

Tasks:
- [ ] T001 [Plan:1.1] Create `backend/app/`, `backend/tests/`, `frontend/src/`, `frontend/public/brand/`, and root-level build/config files for the FastAPI and React/Vite applications.
- [ ] T002 [P] [Plan:1.1] Add Python dependency and test configuration in `backend/pyproject.toml`.
- [ ] T003 [P] [Plan:1.1] Add React/Vite/TypeScript scripts and dependencies in `frontend/package.json` and `frontend/tsconfig.json`.

### Phase 2: Foundational — database first

#### Step 2.1: Persistence models and database lifecycle
- **Requirements**: REQ-001, REQ-002, REQ-007
- **Description**: Create SQLAlchemy models and initialization/session lifecycle for users, owned sites, server-side sessions, and imported standard profiles. Add database constraints for unique normalized email, ownership relationships, profile identity, and ordered profile intervals. Keep DB column names conventional; API schemas will expose the required camelCase names.

Tasks:
- [ ] T004 [Plan:2.1,2.3] Implement SQLAlchemy `User`, `Site`, `Session`, `StandardProfile`, and `StandardProfileInterval` models in `backend/app/models.py`, including ownership, source metadata, ordered factors, and uniqueness constraints.
- [ ] T005 [Plan:2.1,2.3] Implement engine, session dependency, schema initialization, and an idempotent transactional profile seed in `backend/app/database.py` and `backend/app/seed_profiles.py`, with a configurable SQLite file path and test override.
- [ ] T006 [Plan:2.1,2.3] Test relational constraints and profile import in `backend/tests/test_database.py`, including source metadata, row count, independent normalization, idempotency, and daylight-saving transition rows.

#### Step 2.2: Shared API schemas, validation, and error conventions
- **Requirements**: REQ-002, REQ-003, REQ-004, REQ-005
- **Description**: Define request/response schemas using explicit camelCase aliases. Standardize validation errors as field-specific messages and API errors as clear JSON. Validate numeric ranges and non-empty strings before persistence or PVGIS requests. Preserve the supplied route and response contract.

Tasks:
- [ ] T007 [Plan:2.2] Define Pydantic request/response schemas with camelCase aliases in `backend/app/schemas.py`, including site, production, and battery response shapes.
- [ ] T008 [Plan:2.2] Add shared API error handling and field-level validation response tests in `backend/app/main.py` and `backend/tests/test_schemas.py`.

#### Step 2.3: Import and persist the supplied standard profile
- **Requirements**: REQ-004, REQ-007
- **Description**: Package the supplied `Standaardprofielen elektriciteit 2026 versie 1.00.csv` as a versioned seed file under `backend/data/`. Parse its semicolon-delimited metadata and rows; retain the profile code/version, category, both directions, application year, interval calendar year, source URL, and source hash. Store all 35,040 ordered quarter-hour intervals and both `A` and `I` directions. Normalize `A` and `I` independently to a sum of 1, use only `A` for household consumption, and retain original totals. The CSV's declared application year (2025) and interval year (2026) must remain separate, visible values; do not silently rewrite either.
- **Implementation tasks**: Shared with Step 2.1 (`T004`–`T006`), which carry both `[Plan:2.1,2.3]` references.

### Phase 3: User story 1 — advisor accounts and sessions

#### Step 3.1: Secure account and session endpoints
- **Requirements**: REQ-001, REQ-005
- **Description**: Implement register, login, logout, and current-user routes. Hash passwords with Argon2id, normalize email consistently, reject duplicate email, apply modest login/register throttling, and use generic invalid-credential errors. Issue an opaque HttpOnly session cookie and a CSRF token at registration/login; require the CSRF header for state-changing requests and revoke the session on logout.

Tasks:
- [ ] T009 [Plan:3.1] Implement Argon2id password hashing, credential verification, modest login/register throttling, opaque session creation/lookup/revocation, expiry, and CSRF validation in `backend/app/auth.py`.
- [ ] T010 [US1] [Plan:3.1] Implement `POST /api/register`, `POST /api/login`, `POST /api/logout`, and `GET /api/me` in `backend/app/routes/auth.py` with the exact request/response fields and cookie behavior.
- [ ] T011 [US1] [Plan:3.1] Add auth tests for registration, duplicate email, throttling, generic wrong-credential responses, cookie flags, session persistence, CSRF enforcement, logout, and unauthenticated `/api/me` in `backend/tests/test_auth.py`.

### Phase 4: User story 2 — client site management

#### Step 4.1: Owner-scoped site CRUD
- **Requirements**: REQ-002, REQ-005
- **Description**: Implement all site routes. Apply the authenticated owner constraint on list, detail, update, and delete queries, including the not-found behavior for another advisor's site. Validate client name, address, latitude, longitude, optional roof area, and peak capacity with field-specific errors.

Tasks:
- [ ] T012 [US2] [Plan:4.1] Implement site create/list/detail/update/delete routes in `backend/app/routes/sites.py` using exact camelCase field names and owner-scoped database operations.
- [ ] T013 [US2] [Plan:4.1] Add site API tests for CRUD, field validation, optional `roofAreaM2`, cross-account isolation, and safe handling of SQL-shaped user input in `backend/tests/test_sites.py`.

### Phase 5: User story 3 — PV production estimates

#### Step 5.1: Backend PVGIS client and production endpoint
- **Requirements**: REQ-003, REQ-005
- **Description**: Add an HTTPX PVGIS client that calls only from the Python backend. Use PVcalc to return `yearlyKwh` and exactly 12 `monthlyKwh` entries. Send the site's latitude, longitude, and `peakKwp`, with loss 14 and optimal angles. Set a finite timeout, validate upstream response shape, and report no-data, timeout, and upstream errors clearly.

Tasks:
- [ ] T014 [Plan:5.1] Implement the PVGIS v5.3 client, request parameters, timeout, response parsing, and explicit upstream error types in `backend/app/pvgis.py`.
- [ ] T015 [US3] [Plan:5.1] Implement owner-checked `GET /api/sites/{id}/production` returning the exact yearly/monthly contract in `backend/app/routes/production.py`.
- [ ] T016 [US3] [Plan:5.1] Add mocked PVGIS tests for monthly/yearly parsing, exactly 12 months, no-data responses, malformed responses, and timeouts in `backend/tests/test_production.py`.

### Phase 6: User story 4 — battery self-consumption estimate

#### Step 6.1: Hourly PV production and quarter-hour battery simulation
- **Requirements**: REQ-004, REQ-005, REQ-007
- **Description**: Fetch PVGIS seriescalc production for calendar year 2023 and the ordered standard-profile factors from SQLite. Verify the PVGIS series has 8,760 hourly records and the imported source has 35,040 quarter-hour intervals. Convert each hourly PV value to kWh and divide it evenly across four quarter-hours; set each household interval's use to `annualUseKwh * afname_factor`. Simulate direct use, charge surplus up to requested capacity, and discharge against deficits at 15-minute steps, with 95% charge and 95% discharge efficiency, no power limit, and zero starting charge. Track per-interval battery charge, state of charge, direct solar use, battery discharge, grid imports, and grid exports, and return annual totals. Align by chronological annual interval index, not ambiguous local timestamp strings; explicitly test the source's DST transitions. Return production, consumption, with/without battery breakdowns, `batteryAddsKwh` (the increase in self-use), and self-consumption and self-sufficiency percentages. Grid export is surplus production not directly used or charged. Treat zero capacity as the no-battery case.

Tasks:
- [ ] T017 [Plan:6.1] Extend the PVGIS client to retrieve and validate hourly 2023 production from seriescalc in `backend/app/pvgis.py`.
- [ ] T018 [Plan:6.1] Implement chronological 15-minute battery dispatch using normalized `A` profile factors and documented output metrics in `backend/app/battery.py`.
- [ ] T019 [US4] [Plan:6.1] Implement owner-checked `GET /api/sites/{id}/battery` with validated `capacityKwh` and `annualUseKwh` query parameters in `backend/app/routes/battery.py`.
- [ ] T020 [US4] [Plan:6.1] Add battery tests for profile-derived annual load, no production, no battery, capacity-limited charging, efficiency losses, DST-safe interval order, and self-use bounds in `backend/tests/test_battery.py`.

### Phase 7: React advisor experience

#### Step 7.1: Praeter app shell, theme, and authentication
- **Requirements**: REQ-001, REQ-005, REQ-008
- **Description**: Create shared Praeter color/type/spacing tokens and responsive app shell, use local logo/favicon assets, and implement registration/login/logout. Keep the CSRF token in app memory, send cookies with same-origin requests, attach `X-CSRF-Token` on mutations, and show accessible loading/error states.

Tasks:
- [ ] T021 [US1] [Plan:7.1] Implement Praeter design tokens and responsive shared app shell in `frontend/src/styles/brand.css` and `frontend/src/App.tsx`, referencing local assets in `frontend/public/brand/` and `frontend/index.html`.
- [ ] T022 [US1] [Plan:7.1] Implement typed same-origin API helpers, session-aware registration/login, session restoration, and logout in `frontend/src/api.ts` and `frontend/src/features/auth/`.

#### Step 7.2: Praeter-styled site list and CRUD screens
- **Requirements**: REQ-002, REQ-005, REQ-008
- **Description**: Implement advisor-owned site listing and create/edit/delete flows using the shared Praeter theme, with client-side feedback that complements, but does not replace, backend validation.

Tasks:
- [ ] T023 [US2] [Plan:7.2] Implement site list, create/edit form, detail navigation, and delete confirmation in `frontend/src/features/sites/`.
- [ ] T024 [US2] [Plan:7.2] Add site form validation and API error presentation using field-level responses in `frontend/src/features/sites/`.

#### Step 7.3: Praeter-styled production and battery estimate screens
- **Requirements**: REQ-003, REQ-004, REQ-005, REQ-008
- **Description**: Display annual and monthly production, accept battery capacity and annual household use, and present self-use before/after battery plus the added self-use. Use the shared theme for summary cards and visualization; clearly label that household load follows the stored standard profile, not client-meter data, and show upstream errors.

Tasks:
- [ ] T025 [US3] [Plan:7.3] Implement yearly/monthly production display for a selected site in `frontend/src/features/production/`.
- [ ] T026 [US4] [Plan:7.3] Implement battery estimate inputs and before/after self-use comparison in `frontend/src/features/battery/`.
- [ ] T027 [US3] [Plan:7.3] Add readable loading, no-data, and PVGIS error states across estimate views in `frontend/src/features/`.

### Phase 8: Packaging, documentation, and end-to-end verification

#### Step 8.1: Single-container deployment and handoff
- **Requirements**: REQ-001, REQ-002, REQ-003, REQ-004, REQ-005, REQ-006, REQ-008
- **Description**: Build the frontend and serve its static assets, including local logo and favicon files, from FastAPI in production. Add a root multi-stage Dockerfile so the required build and run commands start the whole application on port 8000. Document setup, selected technologies, API/session behavior, PVGIS parameters, the Energiedatawijzer source and profile normalization, Praeter design/asset sources, battery assumptions, data persistence, and validation commands. Run the required Docker smoke test.

Tasks:
- [ ] T028 [Plan:8.1] Configure FastAPI static asset serving and SPA fallback without shadowing `/api` routes in `backend/app/main.py`.
- [ ] T029 [Plan:8.1] Add a root `Dockerfile` using frontend build and Python runtime stages, expose port 8000, and start FastAPI with a production server.
- [ ] T030 [Plan:8.1] Write root `README.md` covering run commands, architecture and security choices, API behavior, PVGIS calls, Energiedatawijzer source/profile normalization, battery assumptions/limitations, and SQLite persistence.
- [ ] T031 [Plan:8.1] Run backend tests, frontend build/type-check, `docker build -t solar .`, and `docker run -p 8000:8000 solar`; verify the UI and API are reachable on port 8000.

## Project Structure

```text
.
├── Dockerfile
├── README.md
├── backend/
│   ├── pyproject.toml
│   ├── data/
│   │   └── standard-profile-2026.csv
│   ├── app/
│   │   ├── main.py
│   │   ├── database.py
│   │   ├── models.py
│   │   ├── schemas.py
│   │   ├── auth.py
│   │   ├── pvgis.py
│   │   ├── battery.py
│   │   └── routes/
│   │       ├── auth.py
│   │       ├── sites.py
│   │       ├── production.py
│   │       └── battery.py
│   └── tests/
│       ├── test_database.py
│       ├── test_schemas.py
│       ├── test_auth.py
│       ├── test_sites.py
│       ├── test_production.py
│       └── test_battery.py
└── frontend/
    ├── package.json
    ├── tsconfig.json
    ├── vite.config.ts
    ├── index.html
    ├── public/
    │   └── brand/
    │       ├── praeter-logo-300.webp
    │       ├── praeter-logo-600.webp
    │       ├── favicon.ico
    │       ├── favicon-32.png
    │       ├── icon-192.png
    │       └── apple-touch-icon.png
    └── src/
        ├── api.ts
        ├── App.tsx
        ├── styles/
        │   └── brand.css
        └── features/
            ├── auth/
            ├── sites/
            ├── production/
            └── battery/
```

## Testing Strategy

- **appType**: SPA served by a Python API.
- **Critical user journeys**:
  1. Register, receive a session, fetch `/api/me`, log out, and verify the session is ended.
  2. Create and manage sites; verify a second advisor cannot list or access the first advisor's sites.
  3. Request production and render yearly plus 12 monthly values; verify no-data/upstream errors are visible.
  4. Import the profile once, verify 35,040 ordered rows and normalized directions, then request battery results and verify that the `A` weights sum annual demand to `annualUseKwh`.
  5. Request battery results with and without capacity and verify self-use, losses, and capacity constraints across DST boundaries.
  6. Verify local logo/favicon URLs, responsive advisor screens, keyboard focus, and readable contrast.
  7. Build and run the root Docker image and use the app at `http://localhost:8000`.
- **primaryValidationStack**: pytest + FastAPI test client with isolated SQLite and mocked PVGIS HTTP; frontend TypeScript/Vite production build; Docker build and HTTP smoke test.
- **fallbackMatrix**:
  - `infra-tier`: SQLite test database → temporary SQLite file. Prerequisite: Python dependencies.
  - `browser-tier`: typed API/client tests and production build → manual browser smoke test. Prerequisite for automated browser tests: Node.js and browser test tooling.
- **Environment requirements**: Python 3.12, Node.js/npm for local builds, Docker for the required image acceptance test, and internet access only for a live PVGIS integration check. Unit tests should mock PVGIS and need no network.
- **knownGaps**: Mocked PVGIS tests do not guarantee live upstream availability or future response-schema compatibility; one manually run live PVGIS check addresses this. The standardized `E4A` profile is not client-meter data. The CSV identifies application year 2025 but contains 2026 intervals, and its direction totals are about 2; retain and explain these source facts while normalizing each direction for annual allocation. The representative PVGIS year, quarter-hour interpolation, and idealized battery power limit do not represent a physical installation precisely.
- **Test data strategy**: Create fresh temporary SQLite databases and unique advisor emails per test; stub PVGIS responses and avoid depending on live solar data in unit tests.
- **Acceptance criteria**: All required routes and field names work; invalid site inputs have per-field errors; ownership isolation holds; auth state-changing routes require CSRF; PVGIS no-data/network failures are explicit; monthly response has 12 entries; profile seed is idempotent and totals 35,040 ordered intervals; normalized `A` factors sum to 1 and allocate exactly `annualUseKwh`; battery results obey energy/capacity bounds; the Praeter brand assets load locally and the UI is responsive and keyboard accessible; Docker starts the combined app at port 8000.
- **Validation review expectations**: Check that the README assumptions match battery code, no frontend call targets PVGIS directly, no site query bypasses owner filtering, no secret or password is returned, and the prescribed Docker commands work.

## Requirement Mapping

| REQ ID | Description | Plan Items | Implementation Evidence |
|--------|-------------|------------|------------------------|
| REQ-001 | Advisors can register, log in, inspect their current identity, and log out securely. | 2.1, 3.1, 7.1, 8.1 | `backend/app/models.py`, `backend/app/auth.py`, `backend/app/routes/auth.py`, `backend/tests/test_auth.py`, `frontend/src/features/auth/` |
| REQ-002 | Advisors can create, view, edit, and delete only their own sites with required fields and validation. | 2.1, 2.2, 4.1, 7.2, 8.1 | `backend/app/models.py`, `backend/app/schemas.py`, `backend/app/routes/sites.py`, `backend/tests/test_sites.py`, `frontend/src/features/sites/` |
| REQ-003 | A site has yearly and 12-month PVGIS production estimates, with clear errors when data is unavailable. | 2.2, 5.1, 7.3, 8.1 | `backend/app/pvgis.py`, `backend/app/routes/production.py`, `backend/tests/test_production.py`, `frontend/src/features/production/` |
| REQ-004 | Battery endpoint estimates solar self-use with and without requested storage and documented household-use assumptions. | 2.2, 2.3, 6.1, 7.3, 8.1 | `backend/app/pvgis.py`, `backend/app/models.py`, `backend/app/seed_profiles.py`, `backend/app/battery.py`, `backend/app/routes/battery.py`, `backend/tests/test_battery.py`, `README.md`, `frontend/src/features/battery/` |
| REQ-005 | Use the exact supplied API routes and camelCase fields; route every PVGIS call through Python. | 1.1, 2.2, 3.1, 4.1, 5.1, 6.1, 7.1, 7.2, 7.3, 8.1 | `backend/app/routes/`, `backend/app/schemas.py`, `backend/app/pvgis.py`, `frontend/src/api.ts`, API tests |
| REQ-006 | Root Dockerfile starts the whole app with the prescribed commands; README explains running and design choices. | 1.1, 8.1 | `Dockerfile`, `README.md` |
| REQ-007 | Import the provided Energiedatawijzer standard profile into SQLite and use its 15-minute `A` consumption shape in battery estimates. | 2.1, 2.3, 6.1, 7.3, 8.1 | `backend/data/standard-profile-2026.csv`, `backend/app/models.py`, `backend/app/seed_profiles.py`, `backend/app/battery.py`, profile/battery tests, `README.md` |
| REQ-008 | Use Praeter's visual identity and locally stored logo/favicon assets in a responsive, accessible advisor UI. | 1.1, 7.1, 7.2, 7.3, 8.1 | `frontend/public/brand/`, `frontend/index.html`, `frontend/src/styles/brand.css`, `frontend/src/App.tsx`, browser validation |
