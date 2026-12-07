export const ACTIVITY_TYPES = ["Call", "Email", "Chat", "Note"] as const;

export type ActivityVersion = {
  revision: number;
  type: string;
  activity_date: string;
  text: string;
  written_by: string;
  written_at: string;
  replaced_by: string;
  replaced_at: string;
};

/** A work entry (backend: schemas.ActivityOut). */
export type Activity = {
  id: number;
  type: string;
  activity_date: string;
  text: string;
  author: string;
  imported: boolean;
  created_at: string;
  revision: number;
  edited_at: string | null;
  edited_by: string | null;
  follow_up_set_to: string | null;
  can_edit: boolean;
  earlier_versions: ActivityVersion[]; // newest first; the original is last
};

export type NewActivity = { type: string; activity_date: string; text: string; next_follow_up?: string };
export type ActivityCorrection = { type: string; activity_date: string; text: string; expected_revision: number };
