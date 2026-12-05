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
        const moved = await json(path, 'PATCH', { fields: { date: '2026-12-10' } });
        expect(moved.response.ok()).toBe(true);
        expect(moved.data.fields.date).toBe('2026-12-10');
        expect(moved.data.plan_outdated).toBe(false);
        expect(moved.data.revision).toBeGreaterThan(initial.revision);
        const changed = await json(path, 'PATCH', {
          fields: { has_prizes: moved.data.fields.has_prizes === 'yes' ? 'no' : 'yes' },
        });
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
        const denied = await json(`${path}/approve-plan`, 'POST', {
          revision: current.revision,
          plan_sha256: initial.plan_sha256,
        });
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
        // A rule's notice period changes, so the next rebuild moves a due date but keeps the revision (D-234).
        const rule = (await json('/api/knowledge')).data.find(
          (item: { item_id: string }) => item.item_id === 'kh-aub-proposal',
        );
        expect(
          (
            await json('/api/knowledge/kh-aub-proposal/edit', 'POST', {
              text: rule.statement,
              lead_time_days: (rule.lead_time_days ?? 10) + 7, // relative: both screen sizes share one store
            })
          ).response.ok(),
        ).toBe(true);
        await rebuild();
        const twice = await read();
        expect(twice.status).toBe('planned');
        expect(twice.fields).toEqual(once.fields);
        expect(twice.plan_outdated).toBe(false);
        expect(twice.revision).toBeGreaterThanOrEqual(once.revision);
        expect(twice.plan_sha256).not.toBe(initial.plan_sha256);
        const stale = await json(`${path}/approve-plan`, 'POST', {
          revision: initial.revision,
          plan_sha256: initial.plan_sha256,
        });
        expect(stale.response.status()).toBe(409);
        expect(await read()).toEqual(twice);
        expect(await calendar()).toEqual([]);
        observations.stale_status = 409;
        observations.revision_unchanged = twice.revision === initial.revision;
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
                { revision: initial.revision, plan_sha256: initial.plan_sha256 },
                foreign.request,
              )
            ).response.status(),
          ).toBe(404);
          expect(await read()).toEqual(initial);
          expect(await calendar()).toEqual([]);
          expect(
            (
              await json(`${path}/approve-plan`, 'POST', {
                revision: initial.revision,
                plan_sha256: initial.plan_sha256,
              })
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

for (const id of ['V01', 'V02', 'V03'])
  test(`${id} real API lost-response recovery`, async ({ page, context }, info) => {
    const observations: Record<string, unknown> = {
      case_id: id,
      layer: 'real_local_api_with_response_loss',
      synthetic: true,
      provider_cost_usd: 0,
      external_provider_configured: false,
    };
    let writes = 0;
    const statuses: number[] = [];
    const beforeIds = new Set<string>();
    try {
      expect(
        (
          await context.request.post('/api/auth/dev', {
            headers,
            data: { email: 'president@example.com' },
          })
        ).ok(),
      ).toBe(true);
      if (id === 'V03') {
        let outage = true;
        let reads = 0;
        await page.route('**/api/events', async (route) => {
          reads++;
          if (outage) await route.abort('failed');
          else await route.continue();
        });
        await page.goto('/events');
        await expect(page.locator('.notice.error')).toBeVisible();
        await expect(page.getByRole('button', { name: 'Try again', exact: true })).toBeVisible();
        outage = false;
        await page.getByRole('button', { name: 'Try again', exact: true }).click();
        await expect(page.locator('.loading-block')).toHaveCount(0);
        observations.reads = reads;
        observations.banner_after_success = await page.locator('.connection-banner').isVisible();
        await expect(page.locator('.connection-banner')).toBeHidden();
      } else {
        for (const item of await (await context.request.get('/api/events')).json())
          beforeIds.add(item.event_id);
        if (id === 'V01')
          await page.route('**/api/events/plan', async (route) => {
            writes++;
            const response = await route.fetch();
            statuses.push(response.status());
            const body = await response.json();
            if (response.ok())
              await expect
                .poll(
                  async () =>
                    (await (await context.request.get(`/api/runs/${body.run_id}`)).json()).status,
                )
                .toBe('done');
            if (writes === 1) await route.abort('failed');
            else await route.fulfill({ response });
          });
        await page.goto('/events/new');
        await page
          .getByLabel('Describe your event')
          .fill('Synthetic campus fun run on Green Field');
        await page.getByRole('button', { name: 'Plan it', exact: true }).click();
        if (id === 'V01') {
          await expect(page.locator('.notice.error').first()).toBeVisible();
          const check = page.getByRole('link', { name: 'Check saved events', exact: true });
          if (await check.count()) await check.click();
          else await page.getByRole('button', { name: 'Try again', exact: true }).click();
          await expect
            .poll(
              async () =>
                (await (await context.request.get('/api/events')).json()).filter(
                  (item: { event_id: string }) => !beforeIds.has(item.event_id),
                ).length,
            )
            .toBeGreaterThan(0);
          const events = (await (await context.request.get('/api/events')).json()).filter(
            (item: { event_id: string }) => !beforeIds.has(item.event_id),
          );
          observations.new_events = events.length;
          observations.start_posts = writes;
          expect(writes).toBe(1);
          expect(events).toHaveLength(1);
        } else {
          await expect(
            page.getByRole('button', { name: 'Approve plan', exact: true }),
          ).toBeVisible();
          const eventId = new URL(page.url()).pathname.split('/').at(-1)!;
          await page.route(`**/api/events/${eventId}/approve-plan`, async (route) => {
            writes++;
            const response = await route.fetch();
            statuses.push(response.status());
            if (writes === 1) await route.abort('failed');
            else await route.fulfill({ response });
          });
          await page.getByRole('button', { name: 'Approve plan', exact: true }).click();
          await expect(page.locator('.notice.error').first()).toBeVisible();
          const refresh = page.getByRole('button', { name: 'Load latest revision', exact: true });
          if (await refresh.count()) await refresh.click();
          else await page.getByRole('button', { name: 'Approve plan', exact: true }).click();
          await expect
            .poll(
              async () =>
                (await (await context.request.get(`/api/events/${eventId}`)).json()).status,
            )
            .toBe('approved');
          const current = await (await context.request.get(`/api/events/${eventId}`)).json();
          const items = (
            await (await context.request.get('/api/calendar?month=2026-11')).json()
          ).items.filter((item: { event_id: string }) => item.event_id === eventId);
          observations.approve_posts = writes;
          observations.final_status = current.status;
          observations.final_revision = current.revision;
          observations.calendar_items = items.length;
          expect(writes).toBe(1);
          await page.reload();
          await expect(
            page.getByText('Approved by Synthetic President', { exact: true }),
          ).toBeVisible();
        }
      }
    } finally {
      observations.write_response_statuses = statuses;
      await info.attach('c54-receipt', {
        body: JSON.stringify(observations),
        contentType: 'application/json',
      });
    }
  });

test('V04 real API lost rebuild response recovery', async ({ page, context }, info) => {
  let rebuilds = 0;
  const statuses: number[] = [];
  let savedRevision: number | undefined;
  try {
    expect(
      (
        await context.request.post('/api/auth/dev', {
          headers,
          data: { email: 'president@example.com' },
        })
      ).ok(),
    ).toBe(true);
    await page.goto('/events/new');
    await page.getByLabel('Describe your event').fill('Synthetic campus fun run on Green Field');
    await page.getByRole('button', { name: 'Plan it', exact: true }).click();
    await expect(page.getByRole('button', { name: 'Approve plan', exact: true })).toBeVisible();
    const eventId = new URL(page.url()).pathname.split('/').at(-1)!;
    expect(
      (
        await context.request.patch(`/api/events/${eventId}`, {
          headers,
          data: { fields: { venue: 'Synthetic revised venue' } },
        })
      ).ok(),
    ).toBe(true);
    await page.reload();
    await page.route(`**/api/events/${eventId}/rebuild`, async (route) => {
      rebuilds++;
      const response = await route.fetch();
      statuses.push(response.status());
      const body = await response.json();
      if (response.ok())
        await expect
          .poll(
            async () =>
              (await (await context.request.get(`/api/runs/${body.run_id}`)).json()).status,
          )
          .toBe('done');
      if (rebuilds === 1) await route.abort('failed');
      else await route.fulfill({ response });
    });
    await page.getByRole('button', { name: 'Rebuild plan', exact: true }).click();
    const dialog = page.getByRole('dialog', { name: 'Rebuild this plan?' });
    await dialog.getByRole('button', { name: 'Rebuild plan', exact: true }).click();
    await expect(dialog.locator('.notice.error')).toBeVisible();
    const check = page.getByRole('button', { name: 'Check saved plan', exact: true });
    if (await check.count()) await check.click();
    else await dialog.getByRole('button', { name: 'Rebuild plan', exact: true }).click();
    const current = await (await context.request.get(`/api/events/${eventId}`)).json();
    savedRevision = current.revision;
    expect(current.status).toBe('planned');
    expect(current.plan_outdated).toBe(false);
    expect(rebuilds).toBe(1);
  } finally {
    await info.attach('c54-receipt', {
      body: JSON.stringify({
        case_id: 'V04',
        layer: 'real_local_api_with_response_loss',
        synthetic: true,
        provider_cost_usd: 0,
        rebuild_posts: rebuilds,
        response_statuses: statuses,
        saved_revision: savedRevision,
      }),
      contentType: 'application/json',
    });
  }
});
