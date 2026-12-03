import { describe, expect, it } from 'vitest';
import { readClubLogo, readLogoResult } from './branding';

const revision = 'a'.repeat(64);
const logo = { url: `/api/club/logo/${revision}`, revision, width: 240, height: 80 };
describe('shared logo responses', () => {
  it('accepts only a bounded image at its authenticated content revision', () => {
    expect(readClubLogo(logo)).toEqual(logo);
    expect(readClubLogo(null)).toBeNull();
    expect(readLogoResult({ club_id: 'synthetic', logo }, 'synthetic')).toEqual(logo);
  });
  it.each([
    { ...logo, url: 'https://example.com/tracker.png' },
    { ...logo, url: 'javascript:alert(1)' },
    { ...logo, width: 4097 },
    { ...logo, width: 3000, height: 3000 },
    { ...logo, height: 0 },
    { ...logo, revision: 'wrong' },
    undefined,
  ])('rejects unsafe or incompatible metadata: %j', (value) => {
    expect(() => readClubLogo(value)).toThrow();
  });
  it('does not acknowledge another club’s mutation', () => {
    expect(() => readLogoResult({ club_id: 'other', logo }, 'synthetic')).toThrow();
  });
});
