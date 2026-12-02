import { expect, test } from '@playwright/test';

test('light appearance ignores an old dark preference across routes and reloads', async ({
  page,
}) => {
  await page.addInitScript(() => localStorage.setItem('clubops.theme', 'afterdark'));
  for (const route of ['/events', '/knowledge', '/login']) {
    await page.goto(route);
    await expect(page.locator('h1, h2').first()).toBeVisible();
    await expect(page.locator('html')).not.toHaveAttribute('data-theme', 'afterdark');
    await expect(page.getByRole('button', { name: /Switch to .* theme/ })).toHaveCount(0);
    expect(
      await page.locator('html').evaluate((element) => getComputedStyle(element).colorScheme),
    ).toBe('light');
  }
});
