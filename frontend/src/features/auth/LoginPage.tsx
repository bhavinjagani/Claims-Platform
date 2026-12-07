import { FormEvent, useState } from "react";
import { Navigate, useLocation, useNavigate } from "react-router";
import { useLogin, useSession, takeSessionEnded } from "./session";

export function LoginPage() {
  const { data: user } = useSession();
  const login = useLogin();
  const navigate = useNavigate();
  const location = useLocation();
  const [ended] = useState(takeSessionEnded);
  // Back to the page that sent them here, e.g. a claim link opened while signed out.
  const from = (location.state as { from?: string } | null)?.from ?? "/";

  if (user) return <Navigate to={from} replace />;

  function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const data = new FormData(e.currentTarget);
    login.mutate(
      { username: String(data.get("username")), password: String(data.get("password")) },
      { onSuccess: () => navigate(from, { replace: true }) },
    );
  }

  return (
    <main className="login-page">
      <section className="login-card">
        <div className="brand-mark">ER</div>
        <h1>Claims Platform</h1>
        <p>Sign in to your analyst workspace.</p>
        {ended && !login.error && <div className="alert">Your session has ended. Please sign in again.</div>}
        {login.error && <div className="alert">{login.error.message}</div>}
        <form onSubmit={submit}>
          <label>Username<input name="username" autoComplete="username" required /></label>
          <label>Password<input name="password" type="password" autoComplete="current-password" required /></label>
          <button disabled={login.isPending}>{login.isPending ? "Signing in…" : "Sign in"}</button>
        </form>
      </section>
    </main>
  );
}
