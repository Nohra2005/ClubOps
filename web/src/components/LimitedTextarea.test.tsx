import { renderToStaticMarkup } from 'react-dom/server';
import { describe, expect, it } from 'vitest';
import { LimitedTextarea } from './LimitedTextarea';

const html = (value: string) =>
  renderToStaticMarkup(<LimitedTextarea value={value} maxLength={1000} readOnly />);

describe('LimitedTextarea (F-634)', () => {
  it('stays quiet well under the limit', () => {
    expect(html('x'.repeat(899))).not.toContain('characters');
  });

  it('shows the count near the limit', () => {
    expect(html('x'.repeat(950))).toContain('950 / 1000 characters.');
  });

  it('says the end was not kept once a paste hits the limit', () => {
    const out = html('x'.repeat(1000));
    expect(out).toContain('1000 / 1000 characters');
    expect(out).toContain('Anything past it was not kept');
    expect(out).toContain('maxLength="1000"');
  });
});
