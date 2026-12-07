import { useQuery } from "@tanstack/react-query";
import { http } from "../../api/client";

/* Backend: schemas.DashboardOut. Money is an exact string. */
export type MonthTotal = { month: string; recovered: string; payments: number };
export type MonthRow = MonthTotal & { unmatched: string };
export type HospitalRow = { account_id: string; name: string; recovered: string; unmatched: string; still_owed: string };
export type PayerRow = { payer_id: number | null; name: string; recovered: string; still_owed: string };
export type DashboardData = {
  today: string;
  this_month: MonthTotal;
  last_month: MonthTotal;
  total_recovered: string;
  unmatched_total: string;
  unmatched_count: number;
  deposits_total: string;
  still_owed: string;
  by_month: MonthRow[];
  by_hospital: HospitalRow[];
  by_payer: PayerRow[];
};

export const dashboardKeys = { all: ["dashboard"] as const };

export const dashboardApi = { get: () => http.get<DashboardData>("/dashboard") };

export function useDashboard() {
  return useQuery({ queryKey: dashboardKeys.all, queryFn: dashboardApi.get });
}
