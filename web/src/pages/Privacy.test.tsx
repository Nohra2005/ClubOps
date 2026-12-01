import { renderToStaticMarkup } from 'react-dom/server';
import { MemoryRouter } from 'react-router';
import { describe, expect, it } from 'vitest';
import Privacy, { PRIVACY_CONTACT } from './Privacy';

describe('Privacy page', () => {
  it('states the Google Limited Use commitment and has a real contact address', () => {
    const html = renderToStaticMarkup(
      <MemoryRouter>
        <Privacy />
      </MemoryRouter>,
    );
    expect(html).toContain('Limited Use requirements');
    expect(html).toContain('Google API Services User Data Policy');
    expect(PRIVACY_CONTACT).toMatch(/^[^@\s]+@[^@\s]+\.[^@\s]+$/);
  });
});
