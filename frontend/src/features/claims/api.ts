import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { http } from "../../api/client";
import { dashboardKeys } from "../dashboard/api";
import { worklistKeys } from "../worklist/api";
import type { ClaimDetail, ClaimFilters, ClaimSummary, StatusChange, StatusChangeResult } from "./types";

/** Cache keys. Invalidating claimKeys.all refreshes every list and every open claim. */
export const claimKeys = {
  all: ["claims"] as const,
  list: (filters: ClaimFilters) => ["claims", "list", filters] as const,
  detail: (id: number) => ["claims", "detail", id] as const,
};

export const claimsApi = {
  list: (filters: ClaimFilters) => http.get<ClaimSummary[]>("/claims", filters),
  detail: (id: number) => http.get<ClaimDetail>(`/claims/${id}`),
  changeStatus: (id: number, change: StatusChange) => http.post<StatusChangeResult>(`/claims/${id}/status`, change),
};

export function useClaims(filters: ClaimFilters) {
  return useQuery({
    queryKey: claimKeys.list(filters),
    queryFn: () => claimsApi.list(filters),
    placeholderData: (previous) => previous, // keep the table on screen while a new search loads
  });
}

export function useClaim(id: number) {
  return useQuery({ queryKey: claimKeys.detail(id), queryFn: () => claimsApi.detail(id) });
}

export function useChangeStatus(id: number) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (change: StatusChange) => claimsApi.changeStatus(id, change),
    // A status change moves the claim on the worklist, in lists and on the dashboard.
    onSuccess: () => Promise.all([
      queryClient.invalidateQueries({ queryKey: claimKeys.all }),
      queryClient.invalidateQueries({ queryKey: worklistKeys.all }),
      queryClient.invalidateQueries({ queryKey: dashboardKeys.all }),
    ]),
  });
}
