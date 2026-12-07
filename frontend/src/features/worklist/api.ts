import { useQuery } from "@tanstack/react-query";
import { http } from "../../api/client";
import type { ClaimSummary } from "../claims/types";

export type WorklistGroup = { key: "attention" | "not_appealed" | "follow_up"; title: string; description: string; claims: ClaimSummary[] };
export type Worklist = { today: string; groups: WorklistGroup[]; waiting_count: number };

export const worklistKeys = { all: ["worklist"] as const };

export const worklistApi = { get: () => http.get<Worklist>("/worklist") };

export function useWorklist() {
  return useQuery({ queryKey: worklistKeys.all, queryFn: worklistApi.get });
}
