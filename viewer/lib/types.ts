export type Category = "invented" | "dropped" | "flipped";
export type Severity = "unsafe" | "review";

export interface Finding {
  category: Category;
  severity: Severity;
  detector: string;
  note_span: [number, number] | null;
  note_text: string;
  transcript_span: string | null;
  evidence: string;
  confidence: number;
  rule: string;
}

export interface Report {
  encounter: string;
  note_source: string;
  model: string;
  counts: Record<Category, number>;
  unsafe: number;
  findings: Finding[];
}
