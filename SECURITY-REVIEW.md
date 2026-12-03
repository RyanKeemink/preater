# Solar Website Security and Maintainability Review

**Review date:** 2026-12-03

## Security findings

| # | Severity | File | Lines | Finding | Confidence |
|---|----------|------|-------|---------|------------|
| 1 | Medium | `.env` | 4 | The session cookie is configured without the `Secure` attribute. If the application is accessed over plain HTTP outside a trusted local development environment, the browser may send the session cookie unencrypted. The Docker image serves HTTP on port 8000, so production deployments should terminate TLS and set `COOKIE_SECURE=true`. | 9/10 |
| 2 | Medium | `backend/app/auth.py` | 32-62 | Authentication throttling is stored in a process-local dictionary keyed only by client IP and action. Distributed attempts can bypass a per-IP limit, and counters are lost on restart or are not shared across workers/instances. | 8/10 |

## Maintainability and scalability

- The backend is split into FastAPI routers and supporting modules; the frontend uses feature-oriented components. Typed Pydantic schemas and existing tests provide helpful onboarding foundations.
- SQLite is reasonable for a single-instance deployment, but it will constrain concurrent writes and multi-instance scaling. Reassess the database choice and connection strategy before scaling out.
- Database setup uses SQLAlchemy `create_all` rather than versioned migrations. Add a migration workflow before making schema changes that need safe upgrades or rollbacks.
- The validation error handler in `backend/app/main.py` derives aliases from `SiteInput`; as additional request schemas are added, this can produce inconsistent field-error mapping. Consider a schema-independent mapping or a shared validation-error convention.

## Review limitations

- `npm audit` reported no known vulnerabilities in the frontend dependency set at review time.
- A Python dependency audit was not completed because `pip-audit` was unavailable. This is not evidence that the Python dependencies are vulnerability-free.
- The cookie finding is an unsafe deployment configuration when used over HTTP; the README describes local HTTP usage. Production should use HTTPS with secure cookies.
