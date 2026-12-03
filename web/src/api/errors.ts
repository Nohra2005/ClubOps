export class ApiError extends Error {
  status: number;
  /** The page's own wait ran out; the server may still be working, so this is not a failure. */
  timedOut: boolean;
  constructor(message: string, status = 0, timedOut = false) {
    super(message);
    this.name = 'ApiError';
    this.status = status;
    this.timedOut = timedOut;
  }
}

export function isTimeout(error: unknown): boolean {
  return error instanceof ApiError && error.timedOut;
}

/** A write may have reached the server even when its response did not reach this browser. */
export function isUnconfirmedMutation(error: unknown): boolean {
  return (
    !(error instanceof ApiError) ||
    error.status === 0 ||
    error.status === 408 ||
    (error.status >= 500 && error.status !== 501)
  );
}
