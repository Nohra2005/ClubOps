export class ApiError extends Error {
  status: number;
  constructor(message: string, status = 0) {
    super(message);
    this.name = 'ApiError';
    this.status = status;
  }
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
