import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { http } from "../../api/client";
import { sessionKey } from "../auth/api";

export type ImportMessage = { row: number | null; message: string };
export type FileReport = {
  filename: string;
  kind: string | null;
  batch_id: number | null;
  counts: Record<string, number>;
  errors: ImportMessage[];
  warnings: ImportMessage[];
  error_count: number;
  warning_count: number;
  failed: boolean;
};
export type ImportBatch = { id: number; kind: string; filename: string; imported_at: string; imported_by: string; row_count: number };

export const importKeys = { history: ["imports", "history"] as const };

export const importsApi = {
  upload: (files: File[]) => {
    const form = new FormData();
    files.forEach((file) => form.append("files", file));
    return http.upload<{ files: FileReport[] }>("/imports", form);
  },
  history: () => http.get<ImportBatch[]>("/imports"),
};

export function useImportHistory() {
  return useQuery({ queryKey: importKeys.history, queryFn: importsApi.history });
}

export function useUploadFiles() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: importsApi.upload,
    // New files can change any claim, list, the worklist and the dashboard: refresh everything but the session.
    onSuccess: () => queryClient.invalidateQueries({ predicate: (query) => query.queryKey[0] !== sessionKey[0] }),
  });
}
