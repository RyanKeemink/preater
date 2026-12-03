import { useEffect, useState } from "react";
import { Link, Navigate, Route, Routes, useNavigate } from "react-router-dom";
import { api, setCsrfToken } from "./api";
import { LoginPage } from "./features/auth/LoginPage";
import { SiteDetail } from "./features/sites/SiteDetail";
import { SiteList } from "./features/sites/SiteList";

export default function App() {
  const [email, setEmail] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [actionError, setActionError] = useState("");
  const navigate = useNavigate();

  useEffect(() => {
    let active = true;
    api
      .me()
      .then((user) => {
        if (active) setEmail(user.email);
      })
      .catch(() => {
        setEmail(null);
        setCsrfToken(null);
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, []);

  async function signIn(path: "/api/login" | "/api/register", address: string, password: string) {
    const result = await api.authenticate(path, address, password);
    setCsrfToken(result.csrfToken);
    setEmail(result.email);
    navigate("/");
  }

  async function signOut() {
    try {
      await api.logout();
      setCsrfToken(null);
      setEmail(null);
      navigate("/login");
    } catch (caught) {
      setActionError(caught instanceof Error ? caught.message : "Unable to log out");
    }
  }

  if (loading) {
    return <main className="loading-screen" aria-live="polite">Loading your solar sites…</main>;
  }

  if (!email) {
    return <LoginPage onAuthenticate={signIn} />;
  }

  return (
    <div className="app-shell">
      <header className="topbar">
        <Link to="/" className="brand-lockup" aria-label="Praeter solar sites home">
          <img src="/brand/praeter-logo-300.webp" alt="Praeter" />
          <span>Solar sites</span>
        </Link>
        <div className="account-controls">
          <span className="account-email">{email}</span>
          <button type="button" className="button button-outline" onClick={signOut}>
            Log out
          </button>
        </div>
      </header>
      <main className="page-content">
        {actionError && <p className="error-message" role="alert">{actionError}</p>}
        <Routes>
          <Route path="/" element={<SiteList />} />
          <Route path="/sites/:id" element={<SiteDetail />} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </main>
      <footer className="app-footer">Praeter · Solar site estimates</footer>
    </div>
  );
}
