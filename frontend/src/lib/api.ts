import type {
  ApiError,
  HealthResponse,
  JudgeConfig,
  JudgeReceiptSummary,
  JudgeReceiptsResponse,
  JudgeRunRequest,
  JudgeRunResponse,
  JudgeRunsResponse,
  JudgeRunSummary,
  MainnetProof,
} from "@/lib/types";

// Same-origin by default: Next.js rewrites /api/* and /health to the backend.
// NEXT_PUBLIC_API_BASE_URL is only a fallback for local non-Next setups.
export const API_BASE = process.env.NEXT_PUBLIC_API_BASE_URL?.replace(/\/$/, "") || "";

export class JudgeApiError extends Error {
  status: number;
  retryAfter: number | null;
  detail: string;

  constructor(status: number, detail: string, retryAfter: number | null = null) {
    super(detail);
    this.status = status;
    this.detail = detail;
    this.retryAfter = retryAfter;
  }
}

function detailFromBody(body: unknown, fallback: string): string {
  if (!body || typeof body !== "object") return fallback;
  const detail = (body as ApiError).detail;
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail)) return "Check the request and try again.";
  return fallback;
}

async function parseJson(response: Response): Promise<unknown> {
  const text = await response.text();
  if (!text) return null;
  try {
    return JSON.parse(text);
  } catch {
    return null;
  }
}

export async function probeHealth(timeoutMs = 2500): Promise<HealthResponse | null> {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), timeoutMs);
  try {
    const response = await fetch(`${API_BASE}/health`, {
      signal: controller.signal,
      cache: "no-store",
    });
    if (!response.ok) return null;
    const data = (await parseJson(response)) as HealthResponse | null;
    if (!data || data.status !== "ok") return null;
    return data;
  } catch {
    return null;
  } finally {
    clearTimeout(timer);
  }
}

export async function fetchConfig(): Promise<JudgeConfig> {
  const response = await fetch(`${API_BASE}/api/judge/config`, { cache: "no-store" });
  const body = await parseJson(response);
  if (!response.ok) {
    throw new JudgeApiError(
      response.status,
      detailFromBody(body, "Couldn't reach the demo server."),
    );
  }
  return body as JudgeConfig;
}

export async function runJudge(
  payload: JudgeRunRequest,
  timeoutMs = 120_000,
): Promise<JudgeRunResponse> {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), timeoutMs);
  try {
    const response = await fetch(`${API_BASE}/api/judge/run`, {
      method: "POST",
      headers: { "Content-Type": "application/json", Accept: "application/json" },
      body: JSON.stringify(payload),
      signal: controller.signal,
    });
    const body = await parseJson(response);
    if (!response.ok) {
      const retry = response.headers.get("Retry-After");
      throw new JudgeApiError(
        response.status,
        detailFromBody(
          body,
          response.status === 422
            ? "Check the request and try again."
            : "Couldn't reach the demo server.",
        ),
        retry ? Number(retry) : null,
      );
    }
    return body as JudgeRunResponse;
  } catch (error) {
    if (error instanceof JudgeApiError) throw error;
    throw new JudgeApiError(0, "Couldn't reach the demo server.");
  } finally {
    clearTimeout(timer);
  }
}

export async function fetchRun(submissionId: string): Promise<JudgeRunResponse> {
  const response = await fetch(
    `${API_BASE}/api/judge/runs/${encodeURIComponent(submissionId)}`,
    { cache: "no-store" },
  );
  const body = await parseJson(response);
  if (!response.ok) {
    throw new JudgeApiError(
      response.status,
      detailFromBody(body, "judge run not found"),
    );
  }
  return body as JudgeRunResponse;
}

export async function fetchRuns(limit = 50): Promise<JudgeRunSummary[]> {
  const response = await fetch(
    `${API_BASE}/api/judge/runs?limit=${encodeURIComponent(String(limit))}`,
    { cache: "no-store" },
  );
  const body = await parseJson(response);
  if (!response.ok) {
    throw new JudgeApiError(
      response.status,
      detailFromBody(body, "Couldn't load verified runs."),
    );
  }
  const runs = (body as JudgeRunsResponse | null)?.runs;
  return Array.isArray(runs) ? runs : [];
}

export async function fetchReceipts(limit = 50): Promise<JudgeReceiptSummary[]> {
  const response = await fetch(
    `${API_BASE}/api/judge/receipts?limit=${encodeURIComponent(String(limit))}`,
    { cache: "no-store" },
  );
  const body = await parseJson(response);
  if (!response.ok) {
    throw new JudgeApiError(
      response.status,
      detailFromBody(body, "Couldn't load confidential receipts."),
    );
  }
  const receipts = (body as JudgeReceiptsResponse | null)?.receipts;
  return Array.isArray(receipts) ? receipts : [];
}

export async function fetchMainnetProof(): Promise<MainnetProof | null> {
  try {
    const response = await fetch(`${API_BASE}/api/receipts/mainnet-proof`, {
      cache: "no-store",
    });
    if (!response.ok) return null;
    const body = (await parseJson(response)) as MainnetProof | null;
    if (!body || typeof body !== "object" || !body.available || !body.proof) return null;
    return body;
  } catch {
    return null;
  }
}

export function cacheRun(result: JudgeRunResponse) {
  try {
    sessionStorage.setItem(`hc-run:${result.submission_id}`, JSON.stringify(result));
  } catch {
    /* ignore quota */
  }
}

export function readCachedRun(submissionId: string): JudgeRunResponse | null {
  try {
    const raw = sessionStorage.getItem(`hc-run:${submissionId}`);
    return raw ? (JSON.parse(raw) as JudgeRunResponse) : null;
  } catch {
    return null;
  }
}
