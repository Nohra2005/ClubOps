import { expect, test } from '@playwright/test';
import AxeBuilder from '@axe-core/playwright';
import { fixture, start, receipt, description } from './c54-fixture';
import { eventFor } from '../src/api/fixtures';

const ids = Array.from({ length: 12 }, (_, i) => `R${String(i + 1).padStart(2, '0')}`);
for (const id of ids)
  test(`${id} fresh recovery and waiting practice`, async ({ page }, info) => {
    const { state, runId } = await fixture(page, id);
    try {
      if (id === 'R01') {
        let release!: () => void;
        const gate = new Promise<void>((resolve) => (release = resolve));
        await page.route('**/api/events/plan', async (route) => {
          state.starts++;
          await gate;
          // The original document may have gone away while the server was working.
          await route.fulfill({ status: 202, json: { run_id: runId } }).catch(() => {});
        });
        await start(page);
        await expect(page.locator('.ai-activity')).toBeVisible();
        await page.reload();
        release();
        await expect(page.getByRole('button', { name: 'Plan it', exact: true })).toBeDisabled();
        await expect(page.getByRole('link', { name: 'Check saved events' })).toBeVisible();
        expect(state.starts).toBe(1);
      } else if (id === 'R02') {
        let denied = true;
        await page.route('**/api/events/plan', async (route) => {
          if (!denied) return route.fallback();
          state.starts++;
          await route.fulfill({ status: 403, json: { detail: 'Synthetic denied action.' } });
        });
        await start(page);
        await expect(page.getByRole('alert')).toContainText(
          "You don't have permission for this action.",
        );
        await expect(page.getByLabel('Describe your event')).toHaveValue(description);
        await expect(page.getByRole('button', { name: 'Plan it', exact: true })).toBeEnabled();
        denied = false;
        await page.getByRole('button', { name: 'Try again', exact: true }).click();
        await expect(page.getByPlaceholder('Your answer')).toBeVisible();
        expect(state.starts).toBe(2);
      } else if (['R03', 'R04', 'R05', 'R12'].includes(id)) {
        state.startFailure = true;
        await start(page);
        await expect(page.getByRole('alert')).toBeVisible();
        if (id === 'R03') {
          await page.reload();
          await expect(page.getByRole('button', { name: 'Plan it', exact: true })).toBeDisabled();
          await expect(page.getByLabel('Describe your event')).toHaveValue(description);
          await page.getByRole('link', { name: 'Check saved events' }).click();
          await expect(page).toHaveURL(/\/events$/);
        } else {
          const trigger = page.getByRole('button', { name: 'Start a separate run', exact: true });
          await trigger.click();
          const dialog = page.getByRole('dialog', { name: 'Start a separate run?' });
          await expect(dialog).toBeVisible();
          await expect(dialog).toContainText('up to $0.05');
          if (id === 'R05') {
            state.startFailure = false;
            await dialog.getByRole('button', { name: 'Start a new run', exact: true }).click();
            await expect(page.getByPlaceholder('Your answer')).toBeVisible();
            expect(state.starts).toBe(2);
          } else {
            if (id === 'R12') {
              const scan = await new AxeBuilder({ page }).analyze();
              expect(
                scan.violations.filter((v) => ['serious', 'critical'].includes(v.impact ?? '')),
              ).toEqual([]);
              expect(
                await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth),
              ).toBe(true);
              await page.keyboard.press('Escape');
            } else await dialog.getByRole('button', { name: 'Cancel', exact: true }).click();
            await expect(dialog).toBeHidden();
            await expect(trigger).toBeFocused();
          }
        }
        if (id !== 'R05') expect(state.starts).toBe(1);
      } else if (id === 'R06' || id === 'R07') {
        const continuing = id === 'R06';
        if (continuing) state.status = 'at_limit';
        await start(page);
        if (continuing) {
          state.continueFailure = true;
          await page.getByRole('button', { name: 'Continue planning', exact: true }).click();
        } else {
          state.answerFailure = true;
          await page.getByPlaceholder('Your answer').fill('Synthetic unsent recovery answer');
          await page.getByRole('button', { name: 'Answer and continue', exact: true }).click();
        }
        await expect(page.getByRole('alert')).toBeVisible();
        state.pollFailure = true;
        await page.getByRole('button', { name: 'Check plan status', exact: true }).click();
        await expect(page.getByText('Plan status unavailable', { exact: false })).toBeVisible();
        const submit = page.getByRole('button', {
          name: continuing ? 'Continue planning' : 'Answer and continue',
          exact: true,
        });
        await expect(submit).toBeDisabled();
        if (!continuing)
          await expect(page.getByPlaceholder('Your answer')).toHaveValue(
            'Synthetic unsent recovery answer',
          );
        expect(continuing ? state.continues : state.answers).toBe(1);
        state.pollFailure = false;
        await page.getByRole('button', { name: 'Check plan status', exact: true }).click();
        await expect(page.getByText('Plan status unavailable', { exact: false })).toHaveCount(0);
        expect(continuing ? state.continues : state.answers).toBe(1);
      } else if (id === 'R08') {
        state.status = 'at_limit';
        let denied = true;
        await page.route(`**/api/runs/${runId}/continue`, async (route) => {
          if (!denied) return route.fallback();
          state.continues++;
          await route.fulfill({ status: 400, json: { detail: 'Synthetic known rejection.' } });
        });
        await start(page);
        const submit = page.getByRole('button', { name: 'Continue planning', exact: true });
        await submit.click();
        await expect(page.getByRole('alert')).toBeVisible();
        await expect(submit).toBeEnabled();
        denied = false;
        await submit.click();
        await expect(page.getByPlaceholder('Your answer')).toBeVisible();
        expect(state.continues).toBe(2);
      } else if (id === 'R09' || id === 'R10') {
        let release!: () => void;
        const gate = new Promise<void>((resolve) => (release = resolve));
        const path = id === 'R09' ? '**/api/events/plan' : `**/api/runs/${runId}/answer`;
        await page.route(path, async (route) => {
          await gate;
          await route.fallback();
        });
        await start(page);
        if (id === 'R10') {
          await page.getByPlaceholder('Your answer').fill('18:00 synthetic time');
          await page.getByRole('button', { name: 'Answer and continue', exact: true }).click();
        }
        await expect(page.locator('.ai-activity')).toContainText(
          id === 'R09' ? 'Starting your plan' : 'Sending your answer',
        );
        if (id === 'R09') expect(await page.locator('.agent-steps li').count()).toBe(0);
        else
          await expect(
            page.getByRole('button', { name: 'Continuing', exact: false }),
          ).toBeDisabled();
        release();
        await expect(page.getByPlaceholder('Your answer')).toBeVisible();
        await expect(page.locator('.ai-activity')).toHaveCount(0);
      } else if (id === 'R11') {
        let working = true;
        await page.route(`**/api/runs/${runId}`, async (route) => {
          if (!working) return route.fallback();
          state.polls++;
          await route.fulfill({
            json: {
              run_id: runId,
              club_id: 'running-club',
              event_id: null,
              status: 'running',
              steps_used: 0,
              step_limit: 60,
              cost_usd: '0',
              cost_limit_usd: '0.05',
              steps: [],
            },
          });
        });
        await start(page);
        await expect(page.locator('.ai-activity')).toContainText('Working on your plan');
        await expect(page.locator('.agent-steps li')).toHaveCount(0);
        working = false;
        await expect(page.getByPlaceholder('Your answer')).toBeVisible({ timeout: 10000 });
        await expect(page.locator('.ai-activity')).toHaveCount(0);
        expect(state.starts).toBe(1);
      }
    } finally {
      await receipt(info, id, state);
    }
  });

for (const integrationId of ['I01', 'I02'])
  test(`${integrationId} merged approval dialog reconciles an unconfirmed write`, async ({
    page,
  }, info) => {
    const { state } = await fixture(page, integrationId);
    const event = eventFor(
      'ev-c54-integration',
      'Synthetic integration practice',
      '2026-12-20',
      'planned',
    );
    event.fields.sponsors = '';
    let saves = 0;
    let rebuilds = 0;
    let reads = 0;
    await page.route('**/api/events/ev-c54-integration', async (route) => {
      if (route.request().method() === 'PATCH') {
        saves++;
        if (integrationId === 'I02') {
          await route.fulfill({ status: 503, json: { detail: 'Synthetic unconfirmed save.' } });
          return;
        }
        event.fields = route.request().postDataJSON().fields;
        event.revision++;
        event.plan_outdated = true;
      } else reads++;
      await route.fulfill({ json: event });
    });
    await page.route('**/api/events/ev-c54-integration/rebuild', async (route) => {
      rebuilds++;
      await route.fulfill({ status: 503, json: { detail: 'Synthetic unconfirmed rebuild.' } });
    });
    try {
      await page.goto('/events/ev-c54-integration');
      await page.getByRole('button', { name: 'Approve plan', exact: true }).click();
      const dialog = page.getByRole('dialog', { name: 'Fill in every detail to approve' });
      await dialog.getByRole('combobox', { name: /sponsors/ }).selectOption('no');
      await dialog.getByRole('button', { name: 'Save and approve', exact: true }).click();
      await expect(dialog.getByRole('alert')).toBeVisible();
      await expect(
        dialog.getByRole('button', { name: 'Save and approve', exact: true }),
      ).toBeDisabled();
      await expect(dialog.getByRole('combobox', { name: /sponsors/ })).toHaveValue('no');
      const before = reads;
      await dialog.getByRole('button', { name: 'Check saved plan', exact: true }).click();
      await expect(dialog).toBeHidden();
      await expect.poll(() => reads).toBeGreaterThan(before);
      expect(rebuilds).toBe(integrationId === 'I01' ? 1 : 0);
      expect(saves).toBe(1);
    } finally {
      await info.attach('c54-receipt', {
        contentType: 'application/json',
        body: JSON.stringify({
          case_id: integrationId,
          layer: 'http_fixture',
          synthetic: true,
          provider_cost_usd: 0,
          saves,
          rebuilds,
          reads,
          requests: state.requests,
        }),
      });
    }
  });
