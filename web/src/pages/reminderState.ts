import type { Warning } from '../api/types';

// Store only a fingerprint, never warning text or source material in browser storage.
export function reminderFingerprint(warning: Warning): string {
  const value = JSON.stringify([warning.warning_id, warning.name, warning.why, warning.source]);
  let first = 2166136261;
  let second = 2246822519;
  for (let i = 0; i < value.length; i++) {
    first = Math.imul(first ^ value.charCodeAt(i), 16777619);
    second = Math.imul(second ^ value.charCodeAt(i), 3266489917);
  }
  return `${(first >>> 0).toString(16)}-${(second >>> 0).toString(16)}`;
}
