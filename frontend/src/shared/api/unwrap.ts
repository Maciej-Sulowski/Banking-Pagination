import { toApiError } from "./errors";

interface ApiResult<Data> {
  data?: Data;
  error?: unknown;
  response: Response;
}

/**
 * Return the data of an API call or throw an `ApiError`.
 *
 * The client reports errors as a value, while TanStack Query expects a rejected promise.
 */
export async function unwrap<Data>(call: Promise<ApiResult<Data>>): Promise<Data> {
  const { data, error, response } = await call;
  // Checks the status, because `error` is empty when an error response has no body.
  if (!response.ok) {
    throw toApiError(response, error);
  }
  return data as Data;
}
