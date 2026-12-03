import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api, type SiteInput } from "../../api";
import { SiteForm } from "./SiteForm";

export function SiteList() {
  const [sites, setSites] = useState<Awaited<ReturnType<typeof api.listSites>>>([]);
  const [showForm, setShowForm] = useState(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const refresh = useCallback(async () => {
    try {
      setSites(await api.listSites());
      setError("");
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Unable to load sites");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void refresh();
  }, [refresh]);

  async function createSite(input: SiteInput) {
    await api.createSite(input);
    setShowForm(false);
    await refresh();
  }

  return (
    <section>
      <div className="page-heading">
        <div>
          <p className="eyebrow">Advisor workspace</p>
          <h1>Your solar sites</h1>
          <p className="muted">Manage client roofs and explore their solar potential.</p>
        </div>
        <button
          type="button"
          className="button button-primary"
          onClick={() => setShowForm((value) => !value)}
        >
          {showForm ? "Close form" : "＋ Add site"}
        </button>
      </div>
      {showForm && (
        <section className="panel form-panel" aria-labelledby="add-site-title">
          <h2 id="add-site-title">Add a client site</h2>
          <SiteForm submitLabel="Save site" onSubmit={createSite} onCancel={() => setShowForm(false)} />
        </section>
      )}
      {error && <p className="error-message" role="alert">{error}</p>}
      {loading ? (
        <p className="muted" aria-live="polite">Loading sites…</p>
      ) : sites.length ? (
        <div className="site-grid">
          {sites.map((site) => (
            <article className="site-card" key={site.id}>
              <div className="site-card-icon" aria-hidden="true">⌂</div>
              <div className="site-card-content">
                <h2>{site.clientName}</h2>
                <p className="muted">{site.address}</p>
                <div className="site-card-meta">
                  {site.roofAreaM2 != null && <span>{site.roofAreaM2} m² roof</span>}
                  <span>{site.peakKwp} kWp</span>
                </div>
              </div>
              <Link className="button button-outline" to={`/sites/${site.id}`}>
                View site <span aria-hidden="true">→</span>
              </Link>
            </article>
          ))}
        </div>
      ) : (
        <div className="empty-state panel">
          <span className="empty-icon" aria-hidden="true">☀</span>
          <h2>No client sites yet</h2>
          <p className="muted">Add a site to start estimating yearly solar production.</p>
          {!showForm && (
            <button type="button" className="button button-primary" onClick={() => setShowForm(true)}>
              Add your first site
            </button>
          )}
        </div>
      )}
    </section>
  );
}
