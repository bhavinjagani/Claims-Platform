import type { Activity } from "../activities/types";

/** A claim as lists show it (backend: schemas.ClaimSummary). Money is an exact string. */
export type ClaimSummary = {
  id: number;
  account_id: string;
  hospital_name: string | null;
  claim_number: string;
  payer_name: string | null;
  status: string;
  payment_state: "Unpaid" | "Partially paid" | "Paid in full";
  expected_amount: string;
  received_amount: string;
  balance: string;
  appeal_deadline: string | null;
  deadline_estimated: boolean;
  days_left: number | null;
  next_follow_up: string | null;
  issues: string[];
  reason: string | null;
};

export type StatusEvent = {
  id: number;
  from_status: string | null;
  to_status: string;
  reason: string | null;
  appeal_filed_on: string | null;
  changed_by: string;
  changed_at: string;
};

export type Payment = { id: number; payment_date: string; amount: string; reference: string | null };

export type ClaimDetail = {
  claim: {
    id: number;
    account_id: string;
    claim_number: string;
    patient_ref: string | null;
    status: string;
    denial_reason: string | null;
    date_of_service: string | null;
    denial_date: string | null;
    denial_received_date: string | null;
    appeal_filed_on: string | null;
  };
  summary: ClaimSummary;
  hospital: { hospital_name: string } | null;
  payments: Payment[];
  activities: Activity[];
  status_history: StatusEvent[];
  allowed_statuses: string[];
};

export type ClaimFilters = { q?: string; status?: string };

export type StatusChange = {
  status: string;
  expected_status: string;
  reason?: string;
  appeal_filed_on?: string;
  next_follow_up?: string;
};

export type StatusChangeResult = { summary: ClaimSummary; warnings: string[] };
