/** AI-written text (backend: schemas.AiTextOut). `text` is null until someone asks for one. */
export type AiText = {
  text: string | null;
  /** Problems the app found by checking the text against the records. */
  warnings: string[];
  model: string | null;
  generated_at: string | null;
  /** The records changed after this text was written. */
  stale: boolean;
};
