import { useEffect, useState } from "react";
import { useNavigate, Navigate } from "react-router-dom";
import { useAuth } from "../lib/auth";
import { api, formatApiError } from "../lib/api";

/**
 * Studio login — username + password.
 * Signs in against /auth/login (which accepts a username or email in the
 * "email" field). The previous password-free entry has been retired now
 * that a real admin ID + password exist.
 */
export default function AdminLoginPage() {
  const { user, loading, refresh } = useAuth();
  const [id, setId] = useState("");
  const [password, setPassword] = useState("");
  const [err, setErr] = useState("");
  const [busy, setBusy] = useState(false);
  const nav = useNavigate();

  useEffect(() => {
    if (!loading && user) nav("/admin", { replace: true });
  }, [loading, user, nav]);

  if (loading) return <div className="min-h-screen bg-[var(--bg-0)]" />;
  if (user) return <Navigate to="/admin" replace />;

  const submit = async (e) => {
    e.preventDefault();
    if (busy) return;
    setErr(""); setBusy(true);
    try {
      await api.post("/auth/login", { email: id.trim(), password });
      if (refresh) await refresh();
      nav("/admin", { replace: true });
      window.location.replace("/admin");
    } catch (e2) {
      setErr(formatApiError(e2?.response?.data?.detail) || "Invalid ID or password.");
      setBusy(false);
    }
  };

  return (
    <main data-testid="admin-login-page" className="admin-shell min-h-screen flex items-center justify-center px-6 py-24">
      <div className="admin-card w-full max-w-md p-10">
        <div className="text-center mb-8">
          <div className="overline mb-4">Caremanto · Studio</div>
          <h1 className="font-serif text-4xl leading-tight">Admin sign in</h1>
        </div>
        <form onSubmit={submit} className="space-y-5">
          <div>
            <label className="block text-[11px] tracking-[0.2em] uppercase text-[var(--muted)] mb-2" htmlFor="admin-id">ID</label>
            <input
              id="admin-id"
              data-testid="admin-login-id"
              type="text"
              autoComplete="username"
              value={id}
              onChange={(e) => setId(e.target.value)}
              className="admin-input w-full"
              placeholder="Your admin ID"
              required
            />
          </div>
          <div>
            <label className="block text-[11px] tracking-[0.2em] uppercase text-[var(--muted)] mb-2" htmlFor="admin-password">Password</label>
            <input
              id="admin-password"
              data-testid="admin-login-password"
              type="password"
              autoComplete="current-password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              className="admin-input w-full"
              placeholder="Your password"
              required
            />
          </div>
          {err && <div data-testid="admin-error" className="text-[13px] text-[#ef7c7c]">{err}</div>}
          <button data-testid="admin-login-submit" type="submit" className="admin-btn w-full" disabled={busy}>
            {busy ? "Signing in…" : "Enter studio"}
          </button>
        </form>
      </div>
    </main>
  );
}
