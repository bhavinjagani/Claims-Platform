import { Suspense } from "react";
import { NavLink, Outlet, useNavigate } from "react-router";
import { Loading } from "../components/Status";
import { useLogout, useSession } from "../features/auth/session";

const NAV = [
  { to: "/", label: "Today’s work", end: true },
  { to: "/claims", label: "All claims" },
  { to: "/dashboard", label: "Recovered" },
  { to: "/import", label: "Import data" },
];

export function AppLayout() {
  const { data: user } = useSession();
  const logout = useLogout();
  const navigate = useNavigate();

  return (
    <div className="shell">
      <aside className="sidebar">
        <div className="brand"><div className="brand-mark">ER</div><strong>Claims</strong></div>
        <nav aria-label="Main">
          {NAV.map((item) => <NavLink key={item.to} to={item.to} end={item.end}>{item.label}</NavLink>)}
        </nav>
        <div className="sidebar-footer">
          <span className="user">{user?.display_name}</span>
          <button type="button" onClick={() => logout.mutate(undefined, { onSettled: () => navigate("/login") })}>Sign out</button>
        </div>
      </aside>
      <main>
        {/* Pages load on demand; this shows while a page's code arrives. */}
        <Suspense fallback={<Loading />}>
          <Outlet />
        </Suspense>
      </main>
    </div>
  );
}
