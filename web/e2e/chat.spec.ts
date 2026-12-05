import { expect, test, type Page } from '@playwright/test';

/** On a phone the conversation list sits behind the Chat history toggle. */
async function openHistory(page: Page) {
  await page.locator('nav[aria-label="Chat spaces"]').waitFor({ state: 'attached' });
  const toggle = page.getByRole('button', { name: 'Chat history' });
  if ((await toggle.isVisible()) && (await toggle.getAttribute('aria-expanded')) === 'false')
    await toggle.click();
}

test('chat shows sources, admits uncertainty and queues teaching for review', async ({ page }) => {
  await page.goto('/chat');
  await page
    .getByLabel('Ask your club', { exact: true })
    .fill('What did we learn from the last run?');
  await page.getByRole('button', { name: 'Ask ClubOps' }).click();
  await expect(page.locator('.source-list')).toContainText('Welcome run debrief');
  await page.getByLabel('Ask your club', { exact: true }).fill('Who handles open-water insurance?');
  await page.getByRole('button', { name: 'Ask ClubOps' }).click();
  await expect(page.getByText("I don't have that in your club's records yet.")).toBeVisible();
  await expect(page.getByText('Who might know:')).toBeVisible();
  // C-69: the caption is muted and smaller than the reply, not body text.
  await expect(page.locator('.reply-caption')).toHaveCSS('font-size', '13px');
  await expect(page.getByText("I don't know this yet.")).toHaveCount(0);
  await expect(page.locator('.not-sure')).toHaveCount(0);
  await page.getByRole('button', { name: 'Teach the club', exact: true }).click();
  await page
    .getByLabel('Teach your club', { exact: true })
    .fill('Synthetic lesson: carry spare water cups.');
  await page.getByRole('button', { name: 'Send fact for review' }).click();
  await expect(page.getByText('New fact sent for review', { exact: true })).toBeVisible();
  await page.reload();
  await page.getByRole('heading', { name: /^How can I help/ }).waitFor();
  await openHistory(page);
  await page
    .getByRole('navigation', { name: 'Conversations' })
    .getByRole('button', { name: 'What did we learn from the last run?', exact: true })
    .click();
  await expect(page.getByText('New fact sent for review', { exact: true })).toBeVisible();
  await page.getByLabel('Club', { exact: true }).selectOption('asme');
  await page.goto('/chat');
  await expect(page.getByRole('heading', { name: /^How can I help/ })).toBeVisible();
  await expect(
    page.getByText('Synthetic lesson: carry spare water cups.', { exact: true }),
  ).toHaveCount(0);
});

test('a greeting gets a plain reply and conversations can be saved, reopened and deleted', async ({
  page,
}) => {
  await page.goto('/chat');
  const history = page.getByRole('navigation', { name: 'Conversations' });
  await openHistory(page);
  await expect(history.getByText('No conversations yet')).toBeVisible();
  await page.getByLabel('Ask your club', { exact: true }).fill('hi');
  await page.getByRole('button', { name: 'Ask ClubOps' }).click();
  const transcript = page.locator('.chat-messages');
  await expect(transcript).toContainText(/^[\s\S]*Hi \w+!/);
  await expect(page.getByText("I don't know this yet.")).toHaveCount(0);
  await openHistory(page);
  await expect(history.getByRole('button', { name: 'hi', exact: true })).toBeVisible();

  await page.getByRole('button', { name: 'New chat' }).click();
  await expect(page.getByRole('heading', { name: /^How can I help/ })).toBeVisible();
  await page.getByLabel('Ask your club', { exact: true }).fill('thanks');
  await page.getByRole('button', { name: 'Ask ClubOps' }).click();
  await expect(transcript).toContainText("You're welcome");
  await openHistory(page);
  await expect(history.getByRole('button', { name: /^(hi|thanks)$/ })).toHaveCount(2);
  await expect(history.getByRole('button', { name: 'thanks', exact: true })).toBeVisible();

  await history.getByRole('button', { name: 'hi', exact: true }).click();
  await expect(transcript).toContainText('Hi ');
  await expect(transcript).not.toContainText("You're welcome");
  await page.getByLabel('Ask your club', { exact: true }).fill('how are you?');
  await page.getByRole('button', { name: 'Ask ClubOps' }).click();
  await expect(transcript).toContainText("I'm doing well");
  await openHistory(page);
  await expect(history.getByRole('button', { name: /^(hi|thanks)$/ })).toHaveCount(2);

  await openHistory(page);
  await page.getByRole('button', { name: 'Delete conversation hi' }).click();
  await page.getByRole('button', { name: 'Delete conversation', exact: true }).click();
  await expect(history.getByRole('button', { name: 'hi', exact: true })).toHaveCount(0);
  await expect(history.getByRole('button', { name: 'thanks', exact: true })).toBeVisible();
  await expect(page.getByRole('heading', { name: /^How can I help/ })).toBeVisible();
});

test('the + menu supports keyboard navigation and a failed upload asks for the file again', async ({
  page,
}) => {
  await page.goto('/chat');
  const add = page.getByRole('button', { name: 'Add a document' });
  await add.focus();
  await page.keyboard.press('Enter');
  await expect(page.getByRole('menu')).toBeVisible();
  const upload = page.getByRole('menuitem', { name: /^Upload a document/ });
  const paste = page.getByRole('menuitem', { name: /^Paste text/ });
  await expect(upload).toBeFocused();
  await page.keyboard.press('ArrowDown');
  await expect(paste).toBeFocused();
  await page.keyboard.press('ArrowDown');
  await expect(upload).toBeFocused();
  await page.keyboard.press('Escape');
  await expect(page.getByRole('menu')).toHaveCount(0);
  await expect(add).toBeFocused();
  await page.keyboard.press('Enter');
  await expect(upload).toBeFocused();
  await page.keyboard.press('Tab');
  await expect(page.getByRole('menu')).toHaveCount(0);
  await expect(page.getByRole('button', { name: 'Ask', exact: true })).toBeFocused();
  await page.getByLabel('Ask your club', { exact: true }).fill('Typed question stays unsent');
  await page.getByLabel('Upload source document').setInputFiles({
    name: 'synthetic-image.png',
    mimeType: 'image/png',
    buffer: Buffer.from('not a document'),
  });
  await expect(page.getByRole('button', { name: 'Choose the file again' })).toBeVisible();
  await expect(page.getByRole('button', { name: 'Try again' })).toHaveCount(0);
  await expect(page.getByLabel('Ask your club', { exact: true })).toHaveValue(
    'Typed question stays unsent',
  );
});

test('chat fills the window width on a laptop (F-556)', async ({ page }, testInfo) => {
  test.skip(testInfo.project.name !== 'desktop', 'laptop layout only');
  for (const width of [1280, 1440, 1920]) {
    await page.setViewportSize({ width, height: 860 });
    await page.goto('/chat');
    await page.locator('.chat-library').waitFor();
    const sizes = await page.evaluate(() => ({
      page: document.querySelector('.page')!.getBoundingClientRect().width,
      library: document.querySelector('.chat-library')!.getBoundingClientRect().width,
      window: window.innerWidth,
    }));
    expect(sizes.page).toBeGreaterThan(sizes.window * 0.9);
    expect(sizes.library).toBeGreaterThan(sizes.page * 0.9);
  }
});

test('F-558: a list of events comes back as bullets, not one comma-separated paragraph', async ({
  page,
}) => {
  await page.goto('/chat');
  await page.getByLabel('Ask your club', { exact: true }).fill('Which events do we have?');
  await page.getByRole('button', { name: 'Ask ClubOps' }).click();
  const list = page.locator('.message-assistant .chat-text ul');
  await expect(list.locator('li')).toHaveCount(4);
  await expect(list.locator('li').first().locator('strong')).not.toBeEmpty();
  await expect(page.locator('.message-assistant .chat-text p').first()).toHaveText(
    'Your club has 4 events:',
  );
});
