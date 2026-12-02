/** C-54 real local HTTP/SQLite cases. Uses existing scripted model and sourced rulebook fixture. */
import { expect, test, type APIRequestContext } from '@playwright/test';
const headers = { 'X-Requested-With': 'ClubOps' };
for (const id of ['P21', 'P22', 'P23', 'P24'])
  test(`${id} local planner state boundary`, async ({ page, context, browser }, info) => {
    const observations: Record<string, unknown> = {
      case_id: id,
      layer: 'real_local_api',
      synthetic: true,
      provider_cost_usd: 0,
      model_tokens: null,
      officer_accepted: null,
      semantic_scoring: 'unavailable: scripted output',
    };
    const requests: { method: string; path: string; status: number; duration_ms: number }[] = [];
    const json = async (
      path: string,
      method = 'GET',
      data?: unknown,
      client: APIRequestContext = context.request,
    ) => {
      const begin = Date.now();
      const response = await client.fetch(path, {
        method,
        headers,
        ...(data === undefined ? {} : { data }),
      });
      requests.push({
        method,
        path: path.replace(/ev-[^/?]+/g, '<event>').replace(/run-[^/?]+/g, '<run>'),
        status: response.status(),
        duration_ms: Date.now() - begin,
      });
      return { response, data: await response.json() };
    };
    try {
      expect(
        (await json('/api/auth/dev', 'POST', { email: 'president@example.com' })).response.ok(),
      ).toBe(true);
      await page.goto('/events/new');
      await page.getByLabel('Describe your event').fill('Synthetic campus fun run on Green Field');
      await page.getByRole('button', { name: 'Plan it', exact: true }).click();
      await expect(page.getByRole('button', { name: 'Approve plan', exact: true })).toBeVisible();
      const eventId = new URL(page.url()).pathname.split('/').at(-1)!;
      const path = `/api/events/${eventId}`;
      const read = async () => (await json(path)).data;
      const calendar = async (month = '2026-11') =>
        (await json(`/api/calendar?month=${month}`)).data.items.filter(
          (item: { event_id: string }) => item.event_id === eventId,
        );
      const initial = await read();
      observations.initial_revision = initial.revision;
      const rebuild = async (client: APIRequestContext = context.request) => {
        const result = await json(`${path}/rebuild`, 'POST', undefined, client);
        expect(result.response.ok()).toBe(true);
        await expect
          .poll(
            async () =>
              (await json(`/api/runs/${result.data.run_id}`, 'GET', undefined, client)).data.status,
          )
          .toBe('done');
      };
      if (id === 'P21') {
        const changed = await json(path, 'PATCH', { fields: { date: '2026-12-10' } });
        expect(changed.response.ok()).toBe(true);
        const current = await read();
        expect(current.fields.date).toBe('2026-12-10');
        expect(current.plan_outdated).toBe(true);
        await page.reload();
        await expect(
          page.getByText('Plan is out of date — rebuild.', { exact: true }),
        ).toBeVisible();
        await expect(page.getByRole('button', { name: 'Approve plan', exact: true })).toHaveCount(
          0,
        );
        const denied = await json(`${path}/approve-plan`, 'POST', { revision: current.revision });
        expect(denied.response.status()).toBe(409);
        expect(await read()).toEqual(current);
        expect(await calendar()).toEqual([]);
        expect(await calendar('2026-12')).toEqual([]);
        observations.final_revision = current.revision;
        observations.date = current.fields.date;
        observations.rejection_status = 409;
        observations.calendar_items = 0;
      }
      if (id === 'P22') {
        await rebuild();
        const once = await read();
        await rebuild();
        const twice = await read();
        expect(twice.status).toBe('planned');
        expect(twice.fields).toEqual(once.fields);
        expect(twice.plan_outdated).toBe(false);
        expect(twice.revision).toBeGreaterThanOrEqual(once.revision);
        expect(await calendar()).toEqual([]);
        await page.reload();
        await expect(page.getByRole('button', { name: 'Approve plan', exact: true })).toBeEnabled();
        observations.rebuilds = 2;
        observations.final_revision = twice.revision;
        observations.calendar_items = 0;
        observations.final_status = twice.status;
        observations.fields_preserved = true;
      }
      if (id === 'P23') {
        const other = await browser.newContext({ baseURL: 'http://127.0.0.1:5175' });
        try {
          expect(
            (
              await json('/api/auth/dev', 'POST', { email: 'president@example.com' }, other.request)
            ).response.ok(),
          ).toBe(true);
          expect(
            (
              await json(
                path,
                'PATCH',
                { fields: { venue: 'Synthetic changed field' } },
                other.request,
              )
            ).response.ok(),
          ).toBe(true);
          await rebuild(other.request);
          const current = await read();
          expect(current.revision).toBeGreaterThan(initial.revision);
          const syncBefore = (await json('/api/calendar/sync')).data;
          const rejected = page.waitForResponse(
            (r) => r.url().endsWith(`${eventId}/approve-plan`) && r.request().method() === 'POST',
          );
          await page.getByRole('button', { name: 'Approve plan', exact: true }).click();
          expect((await rejected).status()).toBe(409);
          await expect(page.getByRole('alert')).toContainText('changed in another session');
          expect(await read()).toEqual(current);
          expect(await calendar()).toEqual([]);
          expect((await json('/api/calendar/sync')).data).toEqual(syncBefore);
          await page.getByRole('button', { name: 'Load latest revision' }).click();
          await expect(page.getByRole('alert')).toHaveCount(0);
          await page.getByRole('button', { name: 'Approve plan', exact: true }).click();
          await expect(
            page.getByText('Approved by Synthetic President', { exact: true }),
          ).toBeVisible();
          await page.reload();
          const final = await read();
          expect(final.revision).toBe(current.revision);
          expect(final.status).toBe('approved');
          expect(final.tasks).toEqual(current.tasks);
          const items = await calendar();
          expect(items.length).toBeGreaterThan(0);
          expect(new Set(items.map((item: { item_id: string }) => item.item_id)).size).toBe(
            items.length,
          );
          observations.final_revision = final.revision;
          observations.task_count = final.tasks.length;
          observations.calendar_items = items.length;
          observations.stale_status = 409;
          observations.final_status = final.status;
        } finally {
          await other.close();
        }
      }
      if (id === 'P24') {
        const foreign = await browser.newContext({ baseURL: 'http://127.0.0.1:5175' });
        try {
          expect(
            (
              await json(
                '/api/auth/dev',
                'POST',
                { email: 'setup-phone@example.com' },
                foreign.request,
              )
            ).response.ok(),
          ).toBe(true);
          expect((await json(path, 'GET', undefined, foreign.request)).response.status()).toBe(404);
          expect(
            (
              await json(
                `${path}/approve-plan`,
                'POST',
                { revision: initial.revision },
                foreign.request,
              )
            ).response.status(),
          ).toBe(404);
          expect(await read()).toEqual(initial);
          expect(await calendar()).toEqual([]);
          expect(
            (
              await json(`${path}/approve-plan`, 'POST', { revision: initial.revision })
            ).response.ok(),
          ).toBe(true);
          await page.reload();
          await expect(
            page.getByText('Approved by Synthetic President', { exact: true }),
          ).toBeVisible();
          const final = await read();
          expect(final.revision).toBe(initial.revision);
          expect(final.status).toBe('approved');
          observations.foreign_read_status = 404;
          observations.foreign_approve_status = 404;
          observations.final_status = final.status;
          observations.calendar_items = (await calendar()).length;
        } finally {
          await foreign.close();
        }
      }
    } finally {
      observations.requests = requests;
      await info.attach('c54-receipt', {
        body: JSON.stringify(observations),
        contentType: 'application/json',
      });
    }
  });
