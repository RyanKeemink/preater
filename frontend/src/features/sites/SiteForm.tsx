import { useState, type FormEvent } from "react";
import type { ApiError, Site, SiteInput } from "../../api";

type Props = {
  initial?: Site;
  submitLabel: string;
  onSubmit: (input: SiteInput) => Promise<void>;
  onCancel?: () => void;
};

const emptyValues: SiteInput = {
  clientName: "",
  address: "",
  latitude: 52.08,
  longitude: 4.31,
  roofAreaM2: null,
  peakKwp: 5,
};

export function SiteForm({ initial, submitLabel, onSubmit, onCancel }: Props) {
  const [values, setValues] = useState<SiteInput>(initial ?? emptyValues);
  const [fieldErrors, setFieldErrors] = useState<Record<string, string>>({});
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  function update<K extends keyof SiteInput>(key: K, value: SiteInput[K]) {
    setValues((current) => ({ ...current, [key]: value }));
    setFieldErrors((current) => ({ ...current, [key]: "" }));
  }

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError("");
    setBusy(true);
    try {
      await onSubmit(values);
    } catch (caught) {
      const apiError = caught as ApiError;
      setError(apiError.message || "Unable to save this site");
      setFieldErrors(apiError.fieldErrors ?? {});
    } finally {
      setBusy(false);
    }
  }

  return (
    <form className="site-form" onSubmit={submit}>
      <div className="form-grid">
        <label>
          Client name
          <input
            value={values.clientName}
            onChange={(event) => update("clientName", event.target.value)}
            required
            maxLength={120}
            aria-invalid={Boolean(fieldErrors.clientName)}
          />
          {fieldErrors.clientName && <span className="field-error">{fieldErrors.clientName}</span>}
        </label>
        <label>
          Address
          <input
            value={values.address}
            onChange={(event) => update("address", event.target.value)}
            required
            maxLength={300}
            aria-invalid={Boolean(fieldErrors.address)}
          />
          {fieldErrors.address && <span className="field-error">{fieldErrors.address}</span>}
        </label>
        <label>
          Latitude
          <input
            type="number"
            step="any"
            min="-90"
            max="90"
            value={values.latitude}
            onChange={(event) => update("latitude", Number(event.target.value))}
            required
            aria-invalid={Boolean(fieldErrors.latitude)}
          />
          {fieldErrors.latitude && <span className="field-error">{fieldErrors.latitude}</span>}
        </label>
        <label>
          Longitude
          <input
            type="number"
            step="any"
            min="-180"
            max="180"
            value={values.longitude}
            onChange={(event) => update("longitude", Number(event.target.value))}
            required
            aria-invalid={Boolean(fieldErrors.longitude)}
          />
          {fieldErrors.longitude && <span className="field-error">{fieldErrors.longitude}</span>}
        </label>
        <label>
          Roof area (m²) <span className="optional">Optional</span>
          <input
            type="number"
            step="any"
            min="0.01"
            value={values.roofAreaM2 ?? ""}
            onChange={(event) =>
              update("roofAreaM2", event.target.value ? Number(event.target.value) : null)
            }
            aria-invalid={Boolean(fieldErrors.roofAreaM2)}
          />
          {fieldErrors.roofAreaM2 && (
            <span className="field-error">{fieldErrors.roofAreaM2}</span>
          )}
        </label>
        <label>
          Panel capacity (kWp)
          <input
            type="number"
            step="any"
            min="0.01"
            value={values.peakKwp}
            onChange={(event) => update("peakKwp", Number(event.target.value))}
            required
            aria-invalid={Boolean(fieldErrors.peakKwp)}
          />
          {fieldErrors.peakKwp && <span className="field-error">{fieldErrors.peakKwp}</span>}
        </label>
      </div>
      {error && <p className="error-message" role="alert">{error}</p>}
      <div className="form-actions">
        {onCancel && (
          <button type="button" className="button button-outline" onClick={onCancel}>
            Cancel
          </button>
        )}
        <button type="submit" className="button button-primary" disabled={busy}>
          {busy ? "Saving…" : submitLabel}
        </button>
      </div>
    </form>
  );
}
