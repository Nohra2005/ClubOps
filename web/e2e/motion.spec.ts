import { expect, test } from '@playwright/test';

test('navigation, filters and dialogs animate while retaining their actions', async ({ page }) => {
  await page.addInitScript(() => {
    if (!document.startViewTransition) return;
    const start = document.startViewTransition.bind(document);
    document.startViewTransition = (...args) => {
      document.documentElement.dataset.transitionCount = String(
        Number(document.documentElement.dataset.transitionCount || 0) + 1,
      );
      return start(...args);
    };
  });
  await page.goto('/calendar');
  const supported = await page.evaluate(() => !!document.startViewTransition);
  await page.getByRole('button', { name: 'All', exact: true }).click();
  if (supported) await expect(page.locator('html')).toHaveAttribute('data-transition-count', '1');
  await page.getByRole('button', { name: 'Check the current OSA documents, 1 Oct' }).click();
  const dialog = page.getByRole('dialog');
  await expect(dialog).toBeVisible();
  expect(
    await dialog.evaluate((element) => getComputedStyle(element).transitionDuration),
  ).toContain('0.22s');
  await page.getByRole('button', { name: 'Close dialog' }).click();
  if (supported) {
    const closing = await page
      .locator('dialog.modal')
      .evaluate((element) =>
        element
          .getAnimations()
          .some((animation) => Number(animation.effect?.getTiming().duration) >= 200),
      );
    expect(closing).toBe(true);
  }
  await expect(dialog).toBeHidden();
  await page.getByRole('button', { name: 'Menu', exact: true }).click();
  await page.getByRole('link', { name: 'Knowledge', exact: true }).click();
  await expect(page.getByRole('heading', { name: 'Knowledge', exact: true })).toBeVisible();
  if (supported) await expect(page.locator('html')).toHaveAttribute('data-transition-count', '2');
});

test('reduced motion skips view transitions and dialog motion', async ({ page }) => {
  await page.emulateMedia({ reducedMotion: 'reduce' });
  await page.goto('/calendar');
  await page.getByRole('button', { name: 'Check the current OSA documents, 1 Oct' }).click();
  const dialog = page.getByRole('dialog');
  await expect(dialog).toBeVisible();
  expect(
    await dialog.evaluate((element) => parseFloat(getComputedStyle(element).transitionDuration)),
  ).toBeLessThan(0.001);
});
