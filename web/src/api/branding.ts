import { ApiError } from './errors';

export interface ClubLogo {
  url: string;
  revision: string;
  width: number;
  height: number;
}

export function readClubLogo(value: unknown): ClubLogo | null {
  if (value === null) return null;
  if (value && typeof value === 'object') {
    const logo = value as Record<string, unknown>;
    if (
      typeof logo.revision === 'string' &&
      /^[a-f0-9]{64}$/.test(logo.revision) &&
      logo.url === `/api/club/logo/${logo.revision}` &&
      typeof logo.width === 'number' &&
      Number.isInteger(logo.width) &&
      logo.width > 0 &&
      logo.width <= 4096 &&
      typeof logo.height === 'number' &&
      Number.isInteger(logo.height) &&
      logo.height > 0 &&
      logo.height <= 4096 &&
      logo.width * logo.height <= 8_000_000
    )
      return logo as unknown as ClubLogo;
  }
  throw new ApiError(
    'ClubOps could not confirm the saved logo. Please reload Settings to check it.',
    502,
  );
}

export function readLogoResult(value: unknown, clubId: string): ClubLogo | null {
  if (!value || typeof value !== 'object' || (value as Record<string, unknown>).club_id !== clubId)
    throw new ApiError(
      'ClubOps could not confirm the saved logo. Please reload Settings to check it.',
      502,
    );
  return readClubLogo((value as Record<string, unknown>).logo);
}
