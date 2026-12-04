import { expect, test, type Page } from '@playwright/test';

/** C-60 / F-580: the hidden bottom navigation, in a real browser on synthetic demo data. */
const dockOf = (page: Page) => page.getByRole('navigation', { name: 'Main navigation' });
const menuOf = (page: Page) => page.getByRole('button', { name: 'Menu', exact: true });
/** Longer than the dwell and the hide delay, to prove that something did not happen. */
const SETTLE = 900;

async function ready(page: Page, path: string) {
  await page.goto(path);
  await expect(page.locator('main h1')).toBeVisible();
  await expect(page.locator('.loading-block')).toHaveCount(0);
}

async function expectHidden(page: Page) {
  await expect(dockOf(page)).not.toBeInViewport();
  await expect(menuOf(page)).toHaveAttribute('aria-expanded', 'false');
}

async function restOnEdge(page: Page) {
  const { width, height } = page.viewportSize()!;
  await page.mouse.move(width / 2, height / 2);
  await page.mouse.move(width / 2, height - 2, { steps: 4 });
}

test.describe('mouse', () => {
  test.beforeEach(({ isMobile }) => test.skip(!!isMobile, 'a fine pointer is a desktop behavior'));

  test('the visible island opens on settled hover, expands one surface and retracts without a click', async ({
    page,
  }, info) => {
    await ready(page, '/events');
    const menu = menuOf(page);
    const island = page.locator('.dock-island');
    const surface = () =>
      island.evaluate((el) => parseFloat(getComputedStyle(el, '::before').width));
    await expect.poll(surface).toBe(124);
    const box = await menu.boundingBox();
    await page.screenshot({ path: info.outputPath('island-collapsed.png') });
    await menu.hover();
    await expect(dockOf(page)).toBeInViewport({ ratio: 1 });
    await expect.poll(surface).toBeGreaterThan(650);
    expect(await menu.boundingBox()).toEqual(box);
    await page.screenshot({ path: info.outputPath('island-expanded.png') });
    await dockOf(page)
      .getByRole('link', { name: /^Review/ })
      .hover();
    await page.waitForTimeout(SETTLE);
    await expect(dockOf(page)).toBeInViewport({ ratio: 1 });
    await page.keyboard.press('Escape');
    await expectHidden(page);
    await page.waitForTimeout(SETTLE);
    await expectHidden(page);
    await page.mouse.move(200, 200);
    await menu.hover();
    await expect(dockOf(page)).toBeInViewport({ ratio: 1 });
    await page.mouse.move(200, 200);
    await expectHidden(page);
    await expect.poll(surface).toBe(124);
  });

  test('a moving sweep across the island and the old wide edge do not imply intent', async ({
    page,
  }) => {
    await ready(page, '/events');
    const box = (await menuOf(page).boundingBox())!;
    await page.mouse.move(200, 200);
    for (let i = 0; i < 12; i++) {
      await page.mouse.move(box.x + 2 + i * 10, box.y + box.height / 2);
      await page.waitForTimeout(35);
    }
    await page.mouse.move(200, 200);
    await page.waitForTimeout(SETTLE);
    await expectHidden(page);
    // This is inside the old 720px edge target, but outside the visible island.
    await page.mouse.move(box.x - 100, page.viewportSize()!.height - 2);
    await page.waitForTimeout(SETTLE);
    await expectHidden(page);
    await menuOf(page).hover();
    await expect(dockOf(page)).toBeInViewport({ ratio: 1 });
    await page.mouse.wheel(0, 250);
    await expectHidden(page);
    await page.waitForTimeout(SETTLE);
    await expectHidden(page);
  });

  test('automatic content scrolling preserves hover, while a wheel gesture retracts it', async ({
    page,
  }) => {
    await ready(page, '/chat');
    await page.mouse.move(200, 200);
    await menuOf(page).hover();
    // A reply can auto-scroll while the pointer is still settling on the fixed island.
    for (let i = 0; i < 4; i++) {
      await page.locator('.chat-messages').dispatchEvent('scroll');
      await page.waitForTimeout(40);
    }
    await expect(dockOf(page)).toBeInViewport({ ratio: 1 });
    await page.locator('.chat-messages').dispatchEvent('scroll');
    await page.waitForTimeout(SETTLE);
    await expect(dockOf(page)).toBeInViewport({ ratio: 1 });
    await page.mouse.wheel(0, 100);
    await expectHidden(page);
    await page.waitForTimeout(SETTLE);
    await page.mouse.move(200, 200);
    await menuOf(page).hover();
    await expect(dockOf(page)).toBeInViewport({ ratio: 1 });
    await page.keyboard.press('PageDown');
    await expectHidden(page);
  });

  test('opens on a rest at the bottom edge, holds while used, then leaves', async ({
    page,
  }, testInfo) => {
    await ready(page, '/events');
    await expectHidden(page);
    await page.screenshot({ path: testInfo.outputPath('dock-hidden.png') });

    await restOnEdge(page);
    await expect(dockOf(page)).toBeInViewport({ ratio: 1 });
    await expect(menuOf(page)).toHaveAttribute('aria-expanded', 'true');
    await page.screenshot({ path: testInfo.outputPath('dock-open.png') });

    const review = dockOf(page).getByRole('link', { name: /^Review/ });
    await review.hover();
    await page.waitForTimeout(SETTLE);
    await expect(dockOf(page)).toBeInViewport({ ratio: 1 });

    await review.click();
    await expect(page).toHaveURL(/\/review$/);
    await page.waitForTimeout(SETTLE);
    await expect(dockOf(page)).toBeInViewport({ ratio: 1 });

    await page.mouse.move(200, 200, { steps: 3 });
    await expectHidden(page);
    // The click left no focus behind, so a later key press does not bring the dock back.
    await page.keyboard.press('ArrowDown');
    await expectHidden(page);
  });

  test('switching from keyboard navigation to mouse does not pin old focus', async ({ page }) => {
    await ready(page, '/events');
    await menuOf(page).focus();
    await page.keyboard.press('Tab');
    await expect(dockOf(page).getByRole('link', { name: 'Chat', exact: true })).toBeFocused();
    await page.keyboard.press('Enter');
    await expect(page).toHaveURL(/\/chat$/);
    await dockOf(page).getByRole('link', { name: 'Calendar', exact: true }).click();
    await expect(page).toHaveURL(/\/calendar$/);
    await page.mouse.move(200, 200);
    await expectHidden(page);
  });

  test('does not pop up from passing, scrolling, dragging or the corners', async ({ page }) => {
    await ready(page, '/events');
    const { width, height } = page.viewportSize()!;

    // Touch the edge and move straight back.
    await restOnEdge(page);
    await page.mouse.move(width / 2, height - 200);
    await page.waitForTimeout(SETTLE);
    await expectHidden(page);

    // Corners are not the dock's edge.
    await page.mouse.move(8, height - 2);
    await page.waitForTimeout(SETTLE);
    await expectHidden(page);

    // Wheel while crossing the edge.
    await restOnEdge(page);
    await page.mouse.wheel(0, 400);
    await page.waitForTimeout(SETTLE);
    await expectHidden(page);

    // Dragging (selection, middle-button) down to the edge.
    for (const button of ['left', 'middle'] as const) {
      await page.mouse.move(width / 2, 300);
      await page.mouse.down({ button });
      await page.mouse.move(width / 2, height - 2, { steps: 5 });
      await page.waitForTimeout(SETTLE);
      await expectHidden(page);
      await page.mouse.up({ button });
    }
  });

  test('stays out of the way of typing and dialogs', async ({ page }) => {
    await ready(page, '/chat');
    const input = page.getByRole('textbox', { name: 'Ask your club' });
    await restOnEdge(page);
    await expect(dockOf(page)).toBeInViewport();
    await input.focus();
    await page.keyboard.type('Where');
    await expectHidden(page);
    await expect(input).toBeFocused();

    await ready(page, '/calendar');
    await page.getByRole('button', { name: 'Check the current OSA documents, 1 Oct' }).click();
    await expect(page.getByRole('dialog')).toBeVisible();
    await restOnEdge(page);
    await page.waitForTimeout(SETTLE);
    await expectHidden(page);
  });

  test('lays nothing invisible over the bottom of the page', async ({ page }) => {
    await ready(page, '/events');
    const { width, height } = page.viewportSize()!;
    // Where the open dock would be, the page itself receives the click.
    const covered = await page.evaluate(
      ([x, y]) => Boolean(document.elementFromPoint(x, y)?.closest('.dock-island, .bottom-dock')),
      [width / 2, height - 60],
    );
    expect(covered).toBe(false);
  });
});

test('keyboard focus shows the dock at once and routes work from it', async ({ page }) => {
  await ready(page, '/events');
  const menu = menuOf(page);
  await page.keyboard.press('Tab'); // skip link
  await page.keyboard.press('Tab');
  await expect(menu).toBeFocused();
  await expectHidden(page);

  await page.keyboard.press('Tab');
  const chat = dockOf(page).getByRole('link', { name: 'Chat', exact: true });
  await expect(chat).toBeFocused();
  // Read once, without waiting: the focused link must never be off screen.
  expect(
    await chat.evaluate((link) => {
      const box = link.getBoundingClientRect();
      return box.top >= 0 && box.bottom <= document.documentElement.clientHeight;
    }),
  ).toBe(true);
  await page.waitForTimeout(SETTLE);
  await expect(dockOf(page)).toBeInViewport({ ratio: 1 });

  await page.keyboard.press('Enter');
  await expect(page).toHaveURL(/\/chat$/);
  await expect(chat).toHaveAttribute('aria-current', 'page');

  await page.keyboard.press('Escape');
  await expect(menu).toBeFocused();
  await expectHidden(page);

  // The button opens it for keyboard users too; leaving the navigation closes it.
  await page.keyboard.press('Enter');
  await expect(menu).toHaveAttribute('aria-expanded', 'true');
  await expect(dockOf(page)).toBeInViewport();
  await page.getByLabel('Club', { exact: true }).focus();
  await expectHidden(page);
});

test('the Menu button opens, follows a route and closes without hover', async ({
  page,
  isMobile,
}, testInfo) => {
  await ready(page, '/events');
  const menu = menuOf(page);
  const press = (target: ReturnType<typeof menuOf>) => (isMobile ? target.tap() : target.click());
  const box = (await menu.boundingBox())!;
  expect(box.height).toBeGreaterThanOrEqual(isMobile ? 44 : 24);
  await expectHidden(page);
  await page.screenshot({ path: testInfo.outputPath('menu-closed.png') });

  await press(menu);
  await expect(dockOf(page)).toBeInViewport({ ratio: 1 });
  // The button does not move from under the finger, and the dock does not cover it.
  expect(await menu.boundingBox()).toEqual(box);
  await page.screenshot({ path: testInfo.outputPath('menu-open.png') });

  await press(menu);
  await expectHidden(page);

  await press(menu);
  const knowledge = dockOf(page).getByRole('link', { name: 'Knowledge', exact: true });
  await press(knowledge);
  await expect(page).toHaveURL(/\/knowledge$/);
  if (isMobile) await expectHidden(page);

  await ready(page, '/events');
  await press(menu);
  await expect(dockOf(page)).toBeInViewport();
  await press(page.locator('main h1') as ReturnType<typeof menuOf>);
  await expectHidden(page);
});

test('reduced motion shows and hides the dock without sliding', async ({ page, isMobile }) => {
  await ready(page, '/events');
  await expect(dockOf(page)).toHaveCSS(
    'transition-property',
    isMobile ? 'transform' : 'transform, opacity',
  );
  await page.emulateMedia({ reducedMotion: 'reduce' });
  await expect(dockOf(page)).toHaveCSS('transition-property', 'none');
  await menuOf(page).click();
  await expect(dockOf(page)).toBeInViewport({ ratio: 1 });
  await expect(dockOf(page)).toHaveCSS('transition-property', 'none');
  expect(
    await page
      .locator('.dock-island')
      .evaluate((el) => getComputedStyle(el, '::before').transitionProperty),
  ).toBe('none');
});

test('touch keeps its stationary tap target and does not depend on hover', async ({
  page,
  isMobile,
}) => {
  test.skip(!isMobile, 'touch behavior');
  await ready(page, '/events');
  const menu = menuOf(page);
  const box = (await menu.boundingBox())!;
  await page.mouse.move(box.x + box.width / 2, box.y + box.height / 2);
  await page.waitForTimeout(SETTLE);
  await expectHidden(page);
  await menu.tap();
  await expect(dockOf(page)).toBeInViewport({ ratio: 1 });
  expect(await menu.boundingBox()).toEqual(box);
  await menu.tap();
  await expectHidden(page);
});

test('the handover interview still has neither the dock nor its button', async ({ page }) => {
  await ready(page, '/handover/interview/president');
  await expect(dockOf(page)).toHaveCount(0);
  await expect(menuOf(page)).toHaveCount(0);
});

test('fits a short laptop window: composer reachable above the Menu button', async ({
  page,
  isMobile,
}, testInfo) => {
  if (!isMobile) await page.setViewportSize({ width: 1366, height: 620 });
  await ready(page, '/chat');
  const send = page.getByRole('button', { name: 'Ask ClubOps' });
  await page.getByRole('textbox', { name: 'Ask your club' }).fill('Where does the club meet?');
  await send.scrollIntoViewIfNeeded();
  const clear = await send.evaluate((button) => {
    const box = button.getBoundingClientRect();
    return button.contains(
      document.elementFromPoint(box.x + box.width / 2, box.y + box.height / 2),
    );
  });
  expect(clear).toBe(true);
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
  await page.screenshot({ path: testInfo.outputPath('chat-short.png') });
  await menuOf(page).click();
  for (const link of await dockOf(page).getByRole('link').all())
    await expect(link).toBeInViewport({ ratio: 1 });
});
