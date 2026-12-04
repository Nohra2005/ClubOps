import { renderToStaticMarkup } from 'react-dom/server';
import { describe, expect, it } from 'vitest';
import { ChatText, chatBlocks } from './ChatText';

describe('ChatText (C-70)', () => {
  it('shows "- " lines as a bullet list after the opening sentence', () => {
    const html = renderToStaticMarkup(
      <ChatText text={'You have three events:\n- Alumni panel\n- Guest talk\n- General meeting'} />,
    );
    expect(html).toBe(
      '<div class="chat-text"><p><span>You have three events:</span></p><ul><li>Alumni panel</li>' +
        '<li>Guest talk</li><li>General meeting</li></ul></div>',
    );
  });

  it('keeps numbered steps, bold words and links, and never reads HTML', () => {
    const html = renderToStaticMarkup(
      <ChatText text={'1. Book the **room**\n2. Send https://forms.example.test/a\n\n<b>x</b>'} />,
    );
    expect(html).toContain('<ol><li>Book the <strong>room</strong></li>');
    expect(html).toContain('<a href="https://forms.example.test/a"');
    expect(html).toContain('&lt;b&gt;x&lt;/b&gt;');
  });

  it('splits paragraphs on blank lines and keeps single line breaks', () => {
    expect(chatBlocks('One\ntwo\n\n\nThree')).toEqual([
      { kind: 'p', lines: ['One', 'two'] },
      { kind: 'p', lines: ['Three'] },
    ]);
    expect(chatBlocks('## Next steps\n3. Later')).toEqual([
      { kind: 'p', lines: ['**Next steps**'] },
      { kind: 'ol', start: 3, items: ['Later'] },
    ]);
  });
});
