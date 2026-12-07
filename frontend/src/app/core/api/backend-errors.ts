import { HttpErrorResponse } from '@angular/common/http';

/** `true` if `err` is an HTTP error with this `status` and `detail.error_code` code (the backend's error envelope). */
function hasBackendError(err: unknown, status: number, code: string): boolean {
  if (!(err instanceof HttpErrorResponse) || err.status !== status) return false;
  return (err.error as { detail?: { error_code?: string } } | null)?.detail?.error_code === code;
}

/** `true` if `err` is the 410 `expired_sources`: the sources uploaded by the session are gone. */
export function isSourcesExpired(err: unknown): boolean {
  return hasBackendError(err, 410, 'expired_sources');
}

/** `true` if `err` is the 422 `poi_type_unrecognized`: the class sent is not in the server's active set. */
export function isUnknownPoiType(err: unknown): boolean {
  return hasBackendError(err, 422, 'poi_type_unrecognized');
}
