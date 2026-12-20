import type { components } from "./schema.gen";

export type ProblemDetails = components["schemas"]["ProblemDetails"];

/** An error response from the API, described in the RFC 9457 format. */
export class ApiError extends Error {
  readonly problem: ProblemDetails;
  /** From the `Retry-After` header, sent with rate limit errors. */
  readonly retryAfterSeconds: number | undefined;

  constructor(problem: ProblemDetails, retryAfterSeconds?: number) {
    super(problem.title);
    this.name = "ApiError";
    this.problem = problem;
    this.retryAfterSeconds = retryAfterSeconds;
  }

  get status() {
    return this.problem.status;
  }
}

function isProblemDetails(body: unknown): body is ProblemDetails {
  return (
    typeof body === "object" &&
    body !== null &&
    "type" in body &&
    typeof body.type === "string" &&
    "title" in body &&
    typeof body.title === "string"
  );
}

function parseRetryAfter(response: Response) {
  const seconds = Number.parseInt(response.headers.get("Retry-After") ?? "", 10);
  return Number.isNaN(seconds) ? undefined : seconds;
}

export function toApiError(response: Response, body: unknown) {
  // A proxy in front of the API can answer with its own HTML error page.
  const problem = isProblemDetails(body) ? body : { type: "about:blank", title: "Request failed" };
  return new ApiError({ ...problem, status: response.status }, parseRetryAfter(response));
}
