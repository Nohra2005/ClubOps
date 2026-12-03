import { renderToStaticMarkup } from 'react-dom/server';
import { describe, expect, it } from 'vitest';
import { Linkified } from './Linkified';

describe('Linkified', () => {
  it('turns http(s) addresses into safe links and leaves the rest as text', () => {
    const html = renderToStaticMarkup(
      <Linkified text="Fill https://forms.example.test/a?id=1. Then <b>call</b> 01 234 567" />,
    );
    expect(html).toContain(
      '<a href="https://forms.example.test/a?id=1" target="_blank" rel="noopener noreferrer">',
    );
    expect(html).toContain('</a>. Then');
    expect(html).toContain('&lt;b&gt;call&lt;/b&gt;');
  });

  it('never links other schemes', () => {
    const html = renderToStaticMarkup(<Linkified text="javascript:alert(1) and ftp://x.test" />);
    expect(html).not.toContain('<a ');
  });
});

it('shortens the label, preserves the complete destination, and exposes it on hover', () => {
  const url = 'https://forms.cloud.microsoft/Pages/ResponsePage.aspx?id=SYNTHETIC_123&lang=en';
  const html = renderToStaticMarkup(<Linkified text={`Proposal: ${url}.`} compact />);
  expect(html).toContain(
    'href="https://forms.cloud.microsoft/Pages/ResponsePage.aspx?id=SYNTHETIC_123&amp;lang=en"',
  );
  expect(html).toContain(
    'title="https://forms.cloud.microsoft/Pages/ResponsePage.aspx?id=SYNTHETIC_123&amp;lang=en"',
  );
  expect(html).toContain('>forms.cloud.microsoft/\u2026</a>.');
});

it('leaves invalid and credential-bearing destinations as plain text', () => {
  const html = renderToStaticMarkup(
    <Linkified text="https:// https://user:password@example.test/path" compact />,
  );
  expect(html).not.toContain('<a ');
});
