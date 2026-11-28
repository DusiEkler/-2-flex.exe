// Thin client for the FastAPI backend. In development, Vite proxies /api to port 8000.

import type {
  Analysis,
  AnswerRequest,
  BaselineResult,
  CasePublic,
  CaseSummary,
  CustomCaseRequest,
} from "./types";

const BASE = "/api";

export class ApiError extends Error {
  readonly status: number;

  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${BASE}${path}`, {
    headers: { "Content-Type": "application/json" },
    ...init,
  });
  if (!response.ok) {
    // FastAPI puts the reason in `detail`.
    const body = await response.json().catch(() => null);
    const detail = typeof body?.detail === "string" ? body.detail : response.statusText;
    throw new ApiError(response.status, detail);
  }
  return response.json() as Promise<T>;
}

const post = <T>(path: string, body?: unknown) =>
  request<T>(path, { method: "POST", body: body === undefined ? undefined : JSON.stringify(body) });

export const api = {
  listCases: () => request<CaseSummary[]>("/cases"),
  getCase: (caseId: string) => request<CasePublic>(`/cases/${caseId}`),
  createCustomCase: (body: CustomCaseRequest) => post<CasePublic>("/cases/custom", body),
  analyze: (caseId: string) => post<Analysis>(`/cases/${caseId}/analyze`),
  answer: (caseId: string, body: AnswerRequest) => post<Analysis>(`/cases/${caseId}/answer`, body),
  baseline: (caseId: string) => post<BaselineResult>(`/cases/${caseId}/baseline`),
};