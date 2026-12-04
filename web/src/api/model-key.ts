import { ApiError } from './errors';

/** C-75: which OpenRouter key the server's AI calls use. The key itself never reaches the browser. */
export interface ModelKeyStatus {
  source: 'app' | 'host' | 'none';
  last4: string | null;
  set_by: string | null;
  set_at: string | null;
  credit?: { limit: number | null; usage: number | null };
}

const unconfirmed = () =>
  new ApiError('The AI key status could not be confirmed. Reload Settings to check it.', 502);

function money(value: unknown): number | null {
  return typeof value === 'number' && Number.isFinite(value) && value >= 0 ? value : null;
}

export function readModelKey(value: unknown): ModelKeyStatus {
  if (!value || typeof value !== 'object' || Array.isArray(value)) throw unconfirmed();
  const row = value as Record<string, unknown>;
  const text = (v: unknown) => (typeof v === 'string' ? v : null);
  if (!['app', 'host', 'none'].includes(String(row.source))) throw unconfirmed();
  const last4 = text(row.last4);
  if (row.source === 'app' && (!last4 || last4.length > 4)) throw unconfirmed();
  const status: ModelKeyStatus = {
    source: row.source as ModelKeyStatus['source'],
    last4: row.source === 'app' ? last4 : null,
    set_by: text(row.set_by),
    set_at: text(row.set_at),
  };
  if (row.credit && typeof row.credit === 'object') {
    const credit = row.credit as Record<string, unknown>;
    status.credit = { limit: money(credit.limit), usage: money(credit.usage) };
  }
  return status;
}
