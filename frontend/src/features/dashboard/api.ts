import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { http } from "../../api/client";
import type { AiText } from "../ai/types";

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

export const dashboardKeys = {
  all: ["dashboard"] as const,
  totals: ["dashboard", "totals"] as const,
  // Under "dashboard": anything that changes the money also rechecks whether the narrative is stale.
  narrative: ["dashboard", "narrative"] as const,
};

export const dashboardApi = {
  get: () => http.get<DashboardData>("/dashboard"),
  narrative: () => http.get<AiText>("/dashboard/narrative"),
  writeNarrative: () => http.post<AiText>("/dashboard/narrative"),
};

export function useDashboard() {
  return useQuery({ queryKey: dashboardKeys.totals, queryFn: dashboardApi.get });
}

/** The saved AI narrative. Reading it never calls the model. */
export function useDashboardNarrative() {
  return useQuery({ queryKey: dashboardKeys.narrative, queryFn: dashboardApi.narrative });
}

export function useWriteDashboardNarrative() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: dashboardApi.writeNarrative,
    onSuccess: (narrative) => queryClient.setQueryData(dashboardKeys.narrative, narrative),
  });
}
