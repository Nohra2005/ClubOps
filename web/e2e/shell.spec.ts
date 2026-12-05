import { expect, test } from '@playwright/test';

test('opens shareable routes and fits the phone viewport', async ({ page }, testInfo) => {
  const errors: string[] = [];
  page.on('pageerror', (e) => errors.push(e.message));
  for (const route of [
    '/events',
    '/chat',
    '/review',
    '/calendar',
    '/inbox',
    '/knowledge',
    '/handover',
    '/settings',
  ]) {
    await page.goto(route);
    await expect(page.locator('main h1')).toBeVisible();
    await expect(page.locator('.loading-block')).toHaveCount(0);
    expect(
      await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth),
    ).toBe(true);
    if (route === '/events')
      await page.screenshot({
        path: `test-results/shell-${testInfo.project.name}.png`,
        fullPage: true,
      });
  }
  expect(errors).toEqual([]);
});

test('switching clubs clears the visible workspace identity', async ({ page }) => {
  await page.goto('/events');
  await page.getByLabel('Club', { exact: true }).selectOption('asme');
  await expect(page.getByLabel('Club', { exact: true })).toHaveValue('asme');
  await page.locator('.user-menu > summary').click();
  await expect(page.locator('.user-menu .popover-panel')).toContainText('ASME');
});

test('C-80: the account menu closes on mouse leave, outside click, Escape and navigation', async ({
  page,
}, testInfo) => {
  await page.goto('/events');
  const menu = page.locator('.user-menu');
  const summary = menu.locator('> summary');
  const panel = menu.locator('.popover-panel');

  if (testInfo.project.name === 'desktop') {
    // Moving from the trigger into the panel keeps it open; leaving it closes it.
    await summary.click();
    await expect(panel).toBeVisible();
    const box = (await panel.boundingBox())!;
    await page.mouse.move(box.x + box.width / 2, box.y + box.height / 2, { steps: 8 });
    await page.waitForTimeout(450);
    await expect(menu).toHaveAttribute('open', '');
    await page.mouse.move(box.x - 200, box.y + box.height + 200, { steps: 4 });
    await expect(menu).not.toHaveAttribute('open');
  }

  await summary.click();
  await expect(menu).toHaveAttribute('open', '');
  await page.locator('main h1').click();
  await expect(menu).not.toHaveAttribute('open');

  await summary.click();
  await expect(menu).toHaveAttribute('open', '');
  await page.keyboard.press('Escape');
  await expect(menu).not.toHaveAttribute('open');
  await expect(summary).toBeFocused();

  await summary.click();
  await panel.getByRole('link', { name: /settings/i }).click();
  await expect(page).toHaveURL(/\/settings$/);
  await expect(menu).not.toHaveAttribute('open');
});

test('F-514: the bottom dock follows navigation and leaves the composer reachable', async ({
  page,
}, testInfo) => {
  if (testInfo.project.name === 'phone') await page.setViewportSize({ width: 320, height: 760 });
  await page.emulateMedia({ reducedMotion: 'reduce' });
  await page.goto('/chat');
  const dock = page.getByRole('navigation', { name: 'Main navigation' });
  await expect(dock.getByRole('link', { name: 'Chat', exact: true })).toHaveAttribute(
    'aria-current',
    'page',
  );
  const input = page.getByRole('textbox', { name: 'Ask your club' });
  await input.fill('Where does the club meet?');
  const send = page.getByRole('button', { name: 'Ask ClubOps' });
  await send.scrollIntoViewIfNeeded();
  expect(
    await send.evaluate((button) => {
      const bounds = button.getBoundingClientRect();
      return button.contains(
        document.elementFromPoint(bounds.x + bounds.width / 2, bounds.y + bounds.height / 2),
      );
    }),
  ).toBe(true);
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
  await expect(dock.locator('.dock-highlight')).toHaveCSS('transition-property', 'none');

  const events = dock.getByRole('link', { name: /^Events/ });
  await events.focus();
  await events.press('Enter');
  await expect(page).toHaveURL(/\/events$/);
  await expect(events).toHaveAttribute('aria-current', 'page');
});

test('the top bar fits narrow phones without sideways scroll', async ({ page }) => {
  for (const width of [320, 430, 480]) {
    await page.setViewportSize({ width, height: 800 });
    await page.goto('/events');
    await expect(page.locator('.user-menu summary')).toBeInViewport();
    expect(
      await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth),
    ).toBeLessThanOrEqual(0);
  }
});

test('workspace search submits from the toolbar and restores phone focus on Escape', async ({
  page,
}, testInfo) => {
  await page.goto('/events');
  const search = page.getByRole('search', { name: 'Club knowledge' });
  const input = search.getByRole('textbox', { name: 'Search Knowledge' });
  if (testInfo.project.name === 'phone') {
    const trigger = search.getByRole('button', { name: 'Open Knowledge search' });
    await trigger.click();
    await expect(input).toBeFocused();
    await input.press('Escape');
    await expect(input).toBeHidden();
    await expect(trigger).toBeFocused();
    await trigger.click();
  }
  await input.fill('room booking');
  await search.getByRole('button', { name: 'Submit Knowledge search' }).click();
  await expect(page).toHaveURL(/\/knowledge\?q=room%20booking$/);
  await expect(page.getByRole('heading', { name: 'Knowledge', exact: true })).toBeVisible();
});

test('the demo login reopens the workspace after sign-out', async ({ page }) => {
  await page.goto('/events');
  await page.locator('.user-menu > summary').click();
  await page.getByRole('button', { name: 'Sign out', exact: true }).click();
  await expect(page.getByRole('heading', { name: 'ClubOps demo' })).toBeVisible();
  await page.getByRole('link', { name: 'Explore the demo' }).click();
  await expect(page).toHaveURL(/\/events$/);
});
