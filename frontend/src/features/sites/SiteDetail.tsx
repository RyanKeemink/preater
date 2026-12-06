import { useEffect, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { api, type BatteryEstimate, type ProductionEstimate, type Site, type SiteInput } from "../../api";
import { parseNumberInput } from "../../numberInput";
import { SiteForm } from "./SiteForm";

const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];

export function SiteDetail() {
  const { id } = useParams();
  const siteId = Number(id);
  const navigate = useNavigate();
  const [site, setSite] = useState<Site | null>(null);
  const [production, setProduction] = useState<ProductionEstimate | null>(null);
  const [pageError, setPageError] = useState("");
  const [editing, setEditing] = useState(false);
  const [capacity, setCapacity] = useState("");
  const [annualUse, setAnnualUse] = useState("");
  const [battery, setBattery] = useState<BatteryEstimate | null>(null);
  const [batteryError, setBatteryError] = useState("");
  const [batteryLoading, setBatteryLoading] = useState(false);

  useEffect(() => {
    let active = true;
    api.getSite(siteId).then((value) => {
      if (active) setSite(value);
    }).catch((caught: unknown) => {
      if (active) setPageError(caught instanceof Error ? caught.message : "Unable to load site");
    });
    api.production(siteId).then((value) => {
      if (active) setProduction(value);
    }).catch((caught: unknown) => {
      if (active) setPageError(caught instanceof Error ? caught.message : "Unable to load production");
    });
    return () => {
      active = false;
    };
  }, [siteId]);

  async function refreshBattery() {
    const capacityKwh = parseNumberInput(capacity);
    const annualUseKwh = parseNumberInput(annualUse);
    if (capacityKwh === null || annualUseKwh === null) {
      setBatteryError("Enter a valid battery capacity and annual household use.");
      return;
    }

    setBatteryLoading(true);
    setBatteryError("");
    try {
      setBattery(await api.battery(siteId, capacityKwh, annualUseKwh));
    } catch (caught) {
      setBatteryError(caught instanceof Error ? caught.message : "Unable to calculate battery estimate");
    } finally {
      setBatteryLoading(false);
    }
  }

  async function saveSite(input: SiteInput) {
    const updated = await api.updateSite(siteId, input);
    setSite(updated);
    setEditing(false);
  }

  async function deleteSite() {
    if (!window.confirm(`Delete the site for ${site?.clientName}? This cannot be undone.`)) return;
    try {
      await api.deleteSite(siteId);
      navigate("/");
    } catch (caught) {
      setPageError(caught instanceof Error ? caught.message : "Unable to delete site");
    }
  }

  if (pageError && !site) {
    return <div className="panel error-message" role="alert">{pageError}</div>;
  }
  if (!site) return <p className="muted" aria-live="polite">Loading site…</p>;

  return (
    <section>
      <Link to="/" className="back-link">← All sites</Link>
      <div className="page-heading detail-heading">
        <div>
          <p className="eyebrow">Client site</p>
          <h1>{site.clientName}</h1>
          <p className="muted">{site.address}</p>
        </div>
        <div className="heading-actions">
          <button type="button" className="button button-outline" onClick={() => setEditing((value) => !value)}>
            {editing ? "Cancel editing" : "Edit site"}
          </button>
          <button type="button" className="button button-danger" onClick={deleteSite}>Delete</button>
        </div>
      </div>
      {pageError && <p className="error-message" role="alert">{pageError}</p>}
      {editing && (
        <section className="panel form-panel">
          <h2>Edit site details</h2>
          <SiteForm initial={site} submitLabel="Save changes" onSubmit={saveSite} onCancel={() => setEditing(false)} />
        </section>
      )}
      <div className="site-facts">
        <div><span>Panel capacity</span><strong>{site.peakKwp} kWp</strong></div>
        <div><span>Roof area</span><strong>{site.roofAreaM2 ? `${site.roofAreaM2} m²` : "Not provided"}</strong></div>
        <div><span>Coordinates</span><strong>{site.latitude.toFixed(3)}, {site.longitude.toFixed(3)}</strong></div>
      </div>
      <section className="panel production-panel">
        <div className="section-title">
          <div>
            <p className="eyebrow">PVGIS estimate</p>
            <h2>Yearly solar production</h2>
          </div>
          <span className="production-total">
            {production ? `${Math.round(production.yearlyKwh).toLocaleString()} kWh` : "—"}
          </span>
        </div>
        {production ? (
          <div className="month-chart" aria-label="Monthly estimated solar production">
            {production.monthlyKwh.map((month) => {
              const max = Math.max(...production.monthlyKwh.map((item) => item.kwh), 1);
              return (
                <div className="month-column" key={month.month}>
                  <span className="month-value">{Math.round(month.kwh)}</span>
                  <div className="month-bar-track">
                    <div className="month-bar" style={{ height: `${Math.max(3, month.kwh / max * 100)}%` }} />
                  </div>
                  <span className="month-label">{MONTHS[month.month - 1]}</span>
                </div>
              );
            })}
          </div>
        ) : (
          <p className="muted" aria-live="polite">{pageError || "Loading production estimate…"}</p>
        )}
      </section>
      <section className="panel battery-panel">
        <div className="section-title">
          <div>
            <p className="eyebrow">Household estimate</p>
            <h2>What could a battery add?</h2>
          </div>
        </div>
        <p className="muted">
          Uses the stored Dutch standard household profile, scaled to the annual use you enter.
          This is an estimate, not client meter data.
        </p>
        <form className="battery-controls" onSubmit={(event) => { event.preventDefault(); void refreshBattery(); }}>
          <label>
            Battery capacity (kWh)
            <input type="number" min="0" max="1000" step="any" value={capacity}
              onChange={(event) => setCapacity(event.target.value)} required />
          </label>
          <label>
            Household use per year (kWh)
            <input type="number" min="1" max="100000" step="any" value={annualUse}
              onChange={(event) => setAnnualUse(event.target.value)} required />
          </label>
          <button type="submit" className="button button-primary" disabled={batteryLoading}>
            {batteryLoading ? "Calculating…" : "Calculate"}
          </button>
        </form>
        {batteryError && <p className="error-message" role="alert">{batteryError}</p>}
        {battery && (
          <div className="battery-results">
            {([
              ["withoutBattery", "Without battery"],
              ["withBattery", "With battery"],
            ] as const).map(([scenario, label]) => {
              const metrics = battery[scenario];
              return (
                <section className={`battery-result ${scenario}`} key={scenario} aria-label={label}>
                  <h3>{label}</h3>
                  <dl className="battery-metrics">
                    <div>
                      <dt>Solar used directly</dt>
                      <dd>{Math.round(metrics.directSolarUsedKwh).toLocaleString()} kWh</dd>
                    </div>
                    <div>
                      <dt>Charged into battery</dt>
                      <dd>{Math.round(metrics.batteryChargedKwh).toLocaleString()} kWh</dd>
                    </div>
                    <div>
                      <dt>Delivered from battery</dt>
                      <dd>{Math.round(metrics.batteryDischargedKwh).toLocaleString()} kWh</dd>
                    </div>
                    <div>
                      <dt>Total solar used on site</dt>
                      <dd>{Math.round(metrics.selfUsedKwh).toLocaleString()} kWh</dd>
                    </div>
                    <div>
                      <dt>Sent to grid</dt>
                      <dd>{Math.round(metrics.gridExportKwh).toLocaleString()} kWh</dd>
                    </div>
                    <div>
                      <dt>Imported from grid</dt>
                      <dd>{Math.round(metrics.gridImportKwh).toLocaleString()} kWh</dd>
                    </div>
                    <div>
                      <dt>Solar self-consumption</dt>
                      <dd>{metrics.selfConsumptionPercent.toFixed(1)}%</dd>
                    </div>
                    <div>
                      <dt>Household use covered</dt>
                      <dd>{metrics.selfSufficiencyPercent.toFixed(1)}%</dd>
                    </div>
                  </dl>
                </section>
              );
            })}
            <div className="battery-added">
              <span>Battery adds</span>
              <strong>+{Math.round(battery.batteryAddsKwh).toLocaleString()} kWh</strong>
              <small>self-used solar energy each year</small>
            </div>
          </div>
        )}
      </section>
    </section>
  );
}
