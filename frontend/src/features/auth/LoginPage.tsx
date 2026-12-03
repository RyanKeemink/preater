import { useState, type FormEvent } from "react";

type Props = {
  onAuthenticate: (
    path: "/api/login" | "/api/register",
    email: string,
    password: string,
  ) => Promise<void>;
};

export function LoginPage({ onAuthenticate }: Props) {
  const [registering, setRegistering] = useState(false);
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError("");
    setBusy(true);
    try {
      await onAuthenticate(registering ? "/api/register" : "/api/login", email, password);
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Unable to sign in");
    } finally {
      setBusy(false);
    }
  }

  return (
    <main className="auth-page">
      <section className="auth-card" aria-labelledby="auth-title">
        <img className="auth-logo" src="/brand/praeter-logo-300.webp" alt="Praeter" />
        <p className="eyebrow">Solar sites</p>
        <h1 id="auth-title">{registering ? "Create your account" : "Sign in"}</h1>
        <p className="muted">
          {registering
            ? "Create an advisor account to manage your client sites."
            : "Sign in to view and manage your client sites."}
        </p>
        <form onSubmit={submit} className="form-stack">
          <label>
            Email
            <input
              type="email"
              autoComplete="email"
              value={email}
              onChange={(event) => setEmail(event.target.value)}
              required
            />
          </label>
          <label>
            Password
            <input
              type="password"
              autoComplete={registering ? "new-password" : "current-password"}
              minLength={12}
              maxLength={128}
              value={password}
              onChange={(event) => setPassword(event.target.value)}
              required
            />
            {registering && <span className="hint">Use at least 12 characters.</span>}
          </label>
          {error && <p className="error-message" role="alert">{error}</p>}
          <button className="button button-primary full-width" type="submit" disabled={busy}>
            {busy ? "Please wait…" : registering ? "Create account" : "Sign in"}
          </button>
        </form>
        <p className="auth-switch">
          {registering ? "Already have an account?" : "New to Praeter Solar Sites?"}{" "}
          <button
            type="button"
            className="text-button"
            onClick={() => {
              setRegistering((value) => !value);
              setError("");
            }}
          >
            {registering ? "Sign in" : "Create account"}
          </button>
        </p>
      </section>
    </main>
  );
}
