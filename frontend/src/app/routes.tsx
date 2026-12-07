import { lazy } from "react";
import { Link, Route, Routes } from "react-router";
import { PageHeader } from "../components/PageHeader";
import { LoginPage } from "../features/auth/LoginPage";
import { RequireAuth } from "../features/auth/RequireAuth";
import { AppLayout } from "./AppLayout";

// Each page is its own bundle, loaded when first visited, so the app's first load stays
// small however many screens are added.
const WorklistPage = lazy(() => import("../features/worklist/WorklistPage"));
const ClaimsPage = lazy(() => import("../features/claims/ClaimsPage"));
const ClaimPage = lazy(() => import("../features/claims/ClaimPage"));
const DashboardPage = lazy(() => import("../features/dashboard/DashboardPage"));
const ImportPage = lazy(() => import("../features/imports/ImportPage"));

/** Every URL in the app. To add a screen: create features/<feature>/<Name>Page.tsx and add a route here. */
export function AppRoutes() {
  return (
    <Routes>
      <Route path="/login" element={<LoginPage />} />
      <Route element={<RequireAuth />}>
        <Route element={<AppLayout />}>
          <Route index element={<WorklistPage />} />
          <Route path="claims" element={<ClaimsPage />} />
          <Route path="claims/:claimId" element={<ClaimPage />} />
          <Route path="dashboard" element={<DashboardPage />} />
          <Route path="import" element={<ImportPage />} />
          <Route path="*" element={<NotFound />} />
        </Route>
      </Route>
    </Routes>
  );
}

function NotFound() {
  return (
    <>
      <PageHeader title="Page not found" />
      <section className="content"><p>There's nothing here. <Link to="/">Go to today's work</Link>.</p></section>
    </>
  );
}
