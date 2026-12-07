import { useState } from "react";
import { api, formatApiError } from "../../lib/api";
import { toast } from "sonner";

/**
 * Change-password panel — lets the signed-in studio admin update their own
 * password. Verifies the current password server-side, then re-hashes and
 * stores the new one. The session stays valid after the change.
 */
export default function AdminChangePassword() {
  const [current, setCurrent] = useState("");
  const [next, setNext] = useState("");
  const [confirm, setConfirm] = useState("");
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");

  const submit = async (e) => {
    e.preventDefault();
    if (busy) return;
    setErr("");
    if (next !== confirm) { setErr("New passwords don't match."); return; }
    setBusy(true);
    try {
      await api.post("/auth/change-password", { current_password: current, new_password: next });
      toast.success("Password updated");
      setCurrent(""); setNext(""); setConfirm("");
    } catch (e2) {
      setErr(formatApiError(e2?.response?.data?.detail) || "Couldn't update password.");
    } finally {
      setBusy(false);
    }
  };

  return (
    <section data-testid="admin-change-password" className="admin-card max-w-md p-8">
      <div className="overline text-[var(--gold-hi)] mb-2">Studio</div>
      <h2 className="font-serif text-2xl mb-6">Change password</h2>
      <form onSubmit={submit} className="space-y-5">
        <div>
          <label className="block text-[11px] tracking-[0.2em] uppercase text-[var(--muted)] mb-2" htmlFor="cp-current">Current password</label>
          <input id="cp-current" data-testid="cp-current" type="password" autoComplete="current-password"
            value={current} onChange={(e) => setCurrent(e.target.value)} className="admin-input w-full" required />
        </div>
        <div>
          <label className="block text-[11px] tracking-[0.2em] uppercase text-[var(--muted)] mb-2" htmlFor="cp-new">New password</label>
          <input id="cp-new" data-testid="cp-new" type="password" autoComplete="new-password"
            value={next} onChange={(e) => setNext(e.target.value)} className="admin-input w-full" required />
        </div>
        <div>
          <label className="block text-[11px] tracking-[0.2em] uppercase text-[var(--muted)] mb-2" htmlFor="cp-confirm">Confirm new password</label>
          <input id="cp-confirm" data-testid="cp-confirm" type="password" autoComplete="new-password"
            value={confirm} onChange={(e) => setConfirm(e.target.value)} className="admin-input w-full" required />
        </div>
        {err && <div data-testid="cp-error" className="text-[13px] text-[#ef7c7c]">{err}</div>}
        <button data-testid="cp-submit" type="submit" className="admin-btn w-full" disabled={busy}>
          {busy ? "Updating…" : "Update password"}
        </button>
      </form>
    </section>
  );
}
