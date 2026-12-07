import { Navigate, Outlet, useLocation } from "react-router";
import { ErrorMessage, Loading } from "../../components/Status";
import { useSession } from "./session";

/** Guards every route below it: signed-out visitors go to /login and come back afterwards. */
export function RequireAuth() {
  const { data: user, isPending, error } = useSession();
  const location = useLocation();

  if (isPending) return <Loading full />;
  if (error) return <ErrorMessage error={error} />;
  if (!user) return <Navigate to="/login" replace state={{ from: location.pathname + location.search }} />;
  return <Outlet />;
}
