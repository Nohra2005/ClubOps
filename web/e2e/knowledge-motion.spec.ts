import { expect, test, type Page } from '@playwright/test';
import AxeBuilder from '@axe-core/playwright';
import { clubs, createWorkspace } from '../src/api/fixtures';

async function fixture(page: Page) {
  const w = createWorkspace('running-club');
  await page.route('**/api/**', async (route) => {
    const url = new URL(route.request().url());
    if (!url.pathname.startsWith('/api/')) return route.fallback();
    if (url.pathname === '/api/me')
      return route.fulfill({
        json: {
          user: w.members[0],
          role: 'president',
          club: clubs[0],
          counts: { overdue_events: 0, review: 0, reminders: 0 },
        },
      });
    if (url.pathname === '/api/knowledge') {
      const tab = url.searchParams.get('tab') || 'rules';
      if (tab === 'tips') await new Promise((resolve) => setTimeout(resolve, 450));
      return route.fulfill({
        json: [
          {
            item_id: `synthetic-${tab}`,
            title: `Synthetic ${tab}`,
            statement: 'Synthetic fixture content.',
            tab,
            kind: 'rule',
            scope: 'aub',
            sources: [],
            status: 'current',
            last_checked: '2026-12-01',
          },
        ],
      });
    }
    return route.fulfill({ json: [] });
  });
  await page.goto('/knowledge');
  await expect(page.getByRole('heading', { name: 'Synthetic rules', exact: true })).toBeVisible();
  await page.locator('.route-enter').evaluate(async (el) => {
    await Promise.all(el.getAnimations().map((animation) => animation.finished));
  });
}

test('Knowledge labels are centered and selection glides without replacing the filters', async ({
  page,
}, info) => {
  await fixture(page);
  const categories = page.getByRole('group', { name: 'Knowledge categories' });
  const rules = categories.getByRole('button', { name: 'AUB rules', exact: true });
  const padding = await rules.evaluate((el) => {
    const s = getComputedStyle(el);
    return [s.paddingLeft, s.paddingRight, s.justifyContent];
  });
  expect(padding[0]).toBe(padding[1]);
  expect(padding[2]).toBe('center');
  const boxes = await categories.getByRole('button').evaluateAll((buttons) =>
    buttons.map((button) => {
      const { width, y } = button.getBoundingClientRect();
      return { width, y };
    }),
  );
  expect(boxes).toHaveLength(4);
  expect(new Set(boxes.map(({ y }) => Math.round(y))).size).toBe(1);
  expect(new Set(boxes.map(({ width }) => Math.round(width))).size).toBe(1);
  const lifetime = page.getByRole('group', { name: 'Knowledge lifetime' });
  const before = await lifetime.boundingBox();
  await categories.getByRole('button', { name: 'Club tips', exact: true }).click();
  await expect(page.locator('.knowledge-results')).toHaveAttribute('aria-busy', 'true');
  await expect(lifetime).toBeVisible();
  expect((await lifetime.boundingBox())?.y).toBe(before?.y);
  await expect
    .poll(() => categories.locator('.section-tab-pill').evaluate((el) => el.getAnimations().length))
    .toBeGreaterThan(0);
  await expect(page.getByRole('heading', { name: 'Synthetic tips', exact: true })).toBeVisible();
  await expect(categories.getByRole('button', { name: 'Club tips' })).toBeFocused();
  await expect
    .poll(async () => {
      return categories.evaluate((el) => {
        const selected = el.querySelector('[aria-pressed="true"]')!.getBoundingClientRect();
        const pill = el.querySelector('.section-tab-pill')!.getBoundingClientRect();
        return Math.abs(selected.x - pill.x) + Math.abs(selected.width - pill.width);
      });
    })
    .toBeLessThan(2);
  await lifetime.getByRole('button', { name: 'Archive', exact: true }).click();
  await expect(page.getByText('No archived knowledge here.', { exact: true })).toBeVisible();
  await lifetime.getByRole('button', { name: 'Current knowledge', exact: true }).click();
  await expect(page.getByRole('heading', { name: 'Synthetic tips', exact: true })).toBeVisible();
  await page.screenshot({ path: `../output/c66-visual/${info.project.name}.png`, fullPage: true });
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
  expect(
    (await new AxeBuilder({ page }).withTags(['wcag2a', 'wcag2aa', 'wcag21aa']).analyze())
      .violations,
  ).toEqual([]);
});

test('rapid category changes retain the newest results and reduced motion skips animation', async ({
  page,
}) => {
  await page.emulateMedia({ reducedMotion: 'reduce' });
  await fixture(page);
  const categories = page.getByRole('group', { name: 'Knowledge categories' });
  await categories.getByRole('button', { name: 'Club tips', exact: true }).click();
  await categories.getByRole('button', { name: 'Contacts', exact: true }).click();
  await expect(
    page.getByRole('heading', { name: 'Synthetic contacts', exact: true }),
  ).toBeVisible();
  // Let the deliberately slower previous response finish; it must not replace Contacts.
  await page.waitForTimeout(500);
  await expect(
    page.getByRole('heading', { name: 'Synthetic contacts', exact: true }),
  ).toBeVisible();
  expect(
    await page.locator('.knowledge-content').evaluate((el) => getComputedStyle(el).animationName),
  ).toBe('none');
  expect(
    await categories
      .locator('.section-tab-pill')
      .evaluate((el) => parseFloat(getComputedStyle(el).transitionDuration)),
  ).toBeLessThan(0.001);
});
