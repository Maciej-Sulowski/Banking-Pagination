import { ApiError } from "@/shared/api/errors";

function formatDelay(seconds: number) {
  const minutes = Math.ceil(seconds / 60);
  return minutes <= 1 ? "in a minute" : `in ${String(minutes)} minutes`;
}

/** Translate a failed login into a message for the user. */
export function getLoginErrorMessage(error: unknown) {
  if (error instanceof ApiError) {
    switch (error.problem.type) {
      case "urn:problem:invalid-credentials":
        return "Invalid email or password.";
      case "urn:problem:validation-error":
        return "Check your email address and password.";
      case "urn:problem:too-many-requests": {
        const delay = error.retryAfterSeconds;
        return `Too many login attempts. Try again ${delay === undefined ? "later" : formatDelay(delay)}.`;
      }
    }
  }
  return "Signing in failed. Check your connection and try again.";
}
