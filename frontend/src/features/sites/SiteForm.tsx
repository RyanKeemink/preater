import { useState, type FormEvent } from "react";
import type { ApiError, Site, SiteInput } from "../../api";
import { parseNumberInput } from "../../numberInput";

type Props = {
  initial?: Site;
  submitLabel: string;
  onSubmit: (input: SiteInput) => Promise<void>;
  onCancel?: () => void;
};

type NumericSiteField = "latitude" | "longitude" | "roofAreaM2" | "peakKwp";

type SiteFormValues = Omit<SiteInput, NumericSiteField> & Record<NumericSiteField, string>;

const emptyValues: SiteFormValues = {
  clientName: "",
  address: "",
  latitude: "",
  longitude: "",
  roofAreaM2: "",
  peakKwp: "",
};

function formValuesFromSite(site?: Site): SiteFormValues {
  if (!site) return { ...emptyValues };

  return {
    clientName: site.clientName,
    address: site.address,
    latitude: String(site.latitude),
    longitude: String(site.longitude),
    roofAreaM2: site.roofAreaM2 === null ? "" : String(site.roofAreaM2),
    peakKwp: String(site.peakKwp),
  };
}

export function SiteForm({ initial, submitLabel, onSubmit, onCancel }: Props) {
  const [values, setValues] = useState<SiteFormValues>(() => formValuesFromSite(initial));
  const [fieldErrors, setFieldErrors] = useState<Record<string, string>>({});
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  function update<K extends keyof SiteFormValues>(key: K, value: SiteFormValues[K]) {
    setValues((current) => ({ ...current, [key]: value }));
    setFieldErrors((current) => ({ ...current, [key]: "" }));
  }

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError("");

    const latitude = parseNumberInput(values.latitude);
    const longitude = parseNumberInput(values.longitude);
    const roofAreaM2 = parseNumberInput(values.roofAreaM2);
    const peakKwp = parseNumberInput(values.peakKwp);
    if (
      latitude === null ||
      longitude === null ||
      peakKwp === null ||
      (values.roofAreaM2.trim() !== "" && roofAreaM2 === null)
    ) {
      const invalidFields: Record<string, string> = {};
      if (latitude === null) invalidFields.latitude = "Enter a valid latitude.";
      if (longitude === null) invalidFields.longitude = "Enter a valid longitude.";
      if (peakKwp === null) invalidFields.peakKwp = "Enter a valid panel capacity.";
      if (values.roofAreaM2.trim() !== "" && roofAreaM2 === null) {
        invalidFields.roofAreaM2 = "Enter a valid roof area.";
      }
      setFieldErrors((current) => ({ ...current, ...invalidFields }));
      setError("Please correct the highlighted fields.");
      return;
    }

    setBusy(true);
    try {
      await onSubmit({
        clientName: values.clientName,
        address: values.address,
        latitude,
        longitude,
        roofAreaM2,
        peakKwp,
      });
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
            onChange={(event) => update("latitude", event.target.value)}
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
            onChange={(event) => update("longitude", event.target.value)}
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
            value={values.roofAreaM2}
            onChange={(event) => update("roofAreaM2", event.target.value)}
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
            onChange={(event) => update("peakKwp", event.target.value)}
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
