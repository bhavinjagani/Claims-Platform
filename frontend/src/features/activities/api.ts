import { useMutation, useQueryClient } from "@tanstack/react-query";
import { http } from "../../api/client";
import { claimKeys } from "../claims/api";
import { worklistKeys } from "../worklist/api";
import type { Activity, ActivityCorrection, NewActivity } from "./types";

export const activitiesApi = {
  log: (claimId: number, entry: NewActivity) => http.post<Activity>(`/claims/${claimId}/activities`, entry),
  correct: (claimId: number, activityId: number, change: ActivityCorrection) =>
    http.put<Activity>(`/claims/${claimId}/activities/${activityId}`, change),
};

/** Entries are shown on the claim page; setting a follow-up also moves the claim on the worklist. */
function useRefreshClaim(claimId: number) {
  const queryClient = useQueryClient();
  return () => Promise.all([
    queryClient.invalidateQueries({ queryKey: claimKeys.detail(claimId) }),
    queryClient.invalidateQueries({ queryKey: worklistKeys.all }),
  ]);
}

export function useLogWork(claimId: number) {
  const refresh = useRefreshClaim(claimId);
  return useMutation({ mutationFn: (entry: NewActivity) => activitiesApi.log(claimId, entry), onSuccess: refresh });
}

export function useCorrectEntry(claimId: number, activityId: number) {
  const refresh = useRefreshClaim(claimId);
  return useMutation({
    mutationFn: (change: ActivityCorrection) => activitiesApi.correct(claimId, activityId, change),
    onSuccess: refresh,
  });
}
