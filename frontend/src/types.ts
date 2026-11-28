// Mirror of backend/app/models.py. Keep both files in sync.

export type Sex = "male" | "female" | "other";
export type FactKind = "symptom" | "medication" | "lab" | "exposure" | "history" | "other";
export type HypothesisStatus = "leading" | "alternative" | "rejected";
export type AnswerSource = "patient" | "doctor";

export interface PatientInfo {
  age: number;
  sex: Sex;
}

export interface MedicalRecord {
  conditions: string[];
  medications: string[];
  labs: Record<string, string>;
  encounters: string[];
  notes: string[];
}

export interface CasePublic {
  id: string;
  title: string;
  patient: PatientInfo;
  record: MedicalRecord;
  narrative: string;
}

export interface CaseSummary {
  id: string;
  title: string;
}

export interface Fact {
  id: string;
  text: string;
  kind: FactKind;
  // "narrative", "record.conditions", "record.medications", "record.labs",
  // "record.encounters", "record.notes", "answer.patient", "answer.doctor"
  source: string;
  quote: string | null;
  added_in: number;
}

export interface Hypothesis {
  id: string;
  name: string;
  is_obvious: boolean;
  explains: string[];
  contradicts: string[];
  status: HypothesisStatus;
  reasoning: string;
}

export interface Step {
  order: number;
  text: string;
  fact_ids: string[];
  hypothesis_ids: string[];
}

export interface Question {
  text: string;
  distinguishes: [string, string];
}

export interface Analysis {
  case_id: string;
  revision: number;
  facts: Fact[];
  hypotheses: Hypothesis[];
  trail: Step[];
  next_question: Question | null;
  conclusion: string;
}

export interface AnswerRequest {
  question: string | null;
  answer: string;
  source: AnswerSource;
}

export interface CustomCaseRequest {
  title?: string;
  age: number;
  sex: Sex;
  description: string;
}

export interface BaselineResult {
  case_id: string;
  diagnosis: string;
  explanation: string;
}