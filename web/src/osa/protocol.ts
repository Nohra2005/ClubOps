/** Browser-only transfer format. The HTTP/backend contracts stay unchanged. */
export const OSA_FORM_ID =
  'Glu6x7ZB6UOhIG_2VK2hN5jmnxmaqkRAgNSRr466FSJURTdOMzNSWEdEVlNMS01CVDdPMVlQU1hMUC4u';
export const OSA_FORM_URL = `https://forms.cloud.microsoft/Pages/ResponsePage.aspx?id=${OSA_FORM_ID}`;
export const CLUBOPS_ORIGIN = 'https://clubops-aub-chris.swedencentral.cloudapp.azure.com';
export const PREVIEW_EXTENSION_ID = 'njelgjkhcjlnmnkgfdgoncjmopmboohd';
export const BRIDGE_CHANNEL = 'clubops-osa-v1';

export interface OsaScope {
  clubId: string;
  memberId: string;
}
export interface OsaSnapshot {
  version: 1;
  scope: OsaScope;
  clubName: string;
  eventId: string;
  title: string;
  revision: number;
  demo: boolean;
  answers: {
    fieldId: string;
    label: string;
    value: string;
    origin: string;
    file: boolean;
  }[];
}
export interface OsaEventList {
  scope: OsaScope;
  clubName: string;
  demo: boolean;
  events: { id: string; title: string; start: string }[];
}
export interface FillOptions {
  overwrite: boolean;
  includeGuesses: boolean;
}
export interface FillResult {
  eventId: string;
  title: string;
  revision: number;
  rows: { fieldId: string; label: string; state: 'filled' | 'kept' | 'manual'; reason: string }[];
}

export function isOsaForm(url: string): boolean {
  try {
    const parsed = new URL(url);
    return (
      parsed.origin === 'https://forms.cloud.microsoft' &&
      parsed.pathname === '/Pages/ResponsePage.aspx' &&
      parsed.searchParams.getAll('id').length === 1 &&
      parsed.searchParams.get('id') === OSA_FORM_ID
    );
  } catch {
    return false;
  }
}

const object = (value: unknown): value is Record<string, unknown> =>
  !!value && typeof value === 'object' && !Array.isArray(value);
const text = (value: unknown, limit = 300): value is string =>
  typeof value === 'string' && value.length > 0 && value.length <= limit;
export function isScope(value: unknown): value is OsaScope {
  return object(value) && text(value.clubId) && text(value.memberId);
}
export function readSnapshot(value: unknown): OsaSnapshot {
  if (
    !object(value) ||
    value.version !== 1 ||
    !isScope(value.scope) ||
    !text(value.clubName) ||
    !text(value.eventId) ||
    !text(value.title) ||
    !Number.isSafeInteger(value.revision) ||
    (value.revision as number) < 1 ||
    typeof value.demo !== 'boolean' ||
    !Array.isArray(value.answers) ||
    value.answers.length > 100 ||
    JSON.stringify(value).length > 100_000
  )
    throw new Error('The proposal could not be read. Refresh ClubOps and try again.');
  const seen = new Set<string>();
  for (const answer of value.answers) {
    if (
      !object(answer) ||
      typeof answer.fieldId !== 'string' ||
      !/^q\d{2}$/.test(answer.fieldId) ||
      seen.has(answer.fieldId) ||
      !text(answer.label, 600) ||
      typeof answer.value !== 'string' ||
      answer.value.length > 3000 ||
      !['stated', 'retrieved', 'computed', 'inferred', 'default', 'missing'].includes(
        String(answer.origin),
      ) ||
      typeof answer.file !== 'boolean'
    )
      throw new Error('The proposal contains an unsupported field. Refresh ClubOps.');
    seen.add(answer.fieldId);
  }
  return value as unknown as OsaSnapshot;
}
