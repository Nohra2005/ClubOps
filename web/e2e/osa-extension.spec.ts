import {
  chromium,
  expect,
  test,
  type BrowserContext,
  type Page,
  type Worker,
} from '@playwright/test';
import { execFileSync } from 'node:child_process';
import { resolve } from 'node:path';
import { OSA_FORM_URL, PREVIEW_EXTENSION_ID, type OsaSnapshot } from '../src/osa/protocol';
import { syntheticForm, syntheticSnapshot } from './osa-fixture';

test.describe('actual Chrome extension', () => {
  test.skip(({ isMobile }) => isMobile, 'Chrome extensions are a desktop feature.');
  test.beforeAll(({ browserName }, info) => {
    expect(browserName).toBe('chromium');
    if (info.project.name !== 'phone')
      execFileSync(process.execPath, ['scripts/build-osa-extension.mjs', '--dev'], {
        cwd: process.cwd(),
        stdio: 'pipe',
      });
  });
  async function launch() {
    const path = resolve('dist-extension-test');
    const context = await chromium.launchPersistentContext('', {
      baseURL: 'http://127.0.0.1:5173',
      channel: 'chromium',
      headless: true,
      args: [`--disable-extensions-except=${path}`, `--load-extension=${path}`],
    });
    let worker = context.serviceWorkers()[0];
    if (!worker) worker = await context.waitForEvent('serviceworker');
    expect(worker.url()).toContain(PREVIEW_EXTENSION_ID);
    return { context, worker };
  }
  async function popup(context: BrowserContext, worker: Worker, form: Page) {
    await form.bringToFront();
    const created = context.waitForEvent('page');
    await worker.evaluate(
      (id) => chrome.tabs.create({ url: `chrome-extension://${id}/popup.html`, active: false }),
      PREVIEW_EXTENSION_ID,
    );
    const page = await created;
    await expect(page.locator('#refresh')).toBeEnabled();
    return page;
  }
  async function syntheticApp(context: BrowserContext, snapshot: OsaSnapshot) {
    await context.route('http://127.0.0.1:5173/extension-fixture', (route) =>
      route.fulfill({
        contentType: 'text/html',
        body: `<!doctype html><title>Synthetic ClubOps</title><p>Test connection</p><script>window.snapshot=${JSON.stringify(snapshot).replace(/</g, '\\u003c')};window.addEventListener('message',event=>{const data=event.data;if(data?.channel!=='clubops-osa-v1'||data.direction!=='to-app')return;const s=window.snapshot;const value=data.request.type==='LIST_EVENTS'?{scope:s.scope,clubName:s.clubName,demo:true,events:[{id:s.eventId,title:s.title,start:'2026-12-11'}]}:s;window.postMessage({channel:data.channel,direction:'from-app',id:data.id,ok:true,value},location.origin)});</script>`,
      }),
    );
    const app = await context.newPage();
    await app.goto('http://127.0.0.1:5173/extension-fixture');
    return app;
  }
  async function formPage(context: BrowserContext, options = {}) {
    await context.route(OSA_FORM_URL, (route) =>
      route.fulfill({ contentType: 'text/html', body: syntheticForm(options) }),
    );
    const form = await context.newPage();
    await form.goto(OSA_FORM_URL);
    return form;
  }
  test('fills native controls and newly revealed fields from a fresh proposal; never submits or stores answers', async () => {
    const { context, worker } = await launch();
    try {
      const app = await syntheticApp(context, syntheticSnapshot);
      const form = await formPage(context);
      const view = await popup(context, worker, form);
      await expect(view.locator('#event')).toContainText('Synthetic Workshop');
      // Change the saved answer after listing; Fill must request a fresh snapshot.
      await app.evaluate(() => {
        const state = window as unknown as { snapshot: OsaSnapshot };
        state.snapshot.revision = 3;
        state.snapshot.answers.find((answer) => answer.fieldId === 'q09')!.value =
          'Fresh synthetic title';
      });
      await view.getByLabel('Include suggested answers').check();
      await view.locator('#fill').click();
      await expect(view.locator('#result')).toBeVisible({ timeout: 20_000 });
      await expect(form.getByLabel('Event title', { exact: true })).toHaveValue(
        'Fresh synthetic title',
      );
      await expect(form.getByLabel('Start date')).toHaveValue('2026-12-11');
      await expect(form.getByLabel('End date')).toHaveValue('2026-12-11');
      await expect(form.getByLabel('Description', { exact: true })).toHaveValue(
        'Synthetic text\nwith a second line.',
      );
      await expect(form.getByLabel('Workshop', { exact: true })).toBeChecked();
      await expect(form.getByLabel('SDG 4: Quality Education', { exact: true })).toBeChecked();
      await expect(form.getByLabel('Chairs', { exact: true })).toHaveValue('12');
      await expect(form.getByLabel('Club', { exact: true })).toHaveValue('Synthetic Club');
      await expect(form.getByLabel('Student ID')).toHaveValue('');
      await expect(form.getByLabel('Phone', { exact: true })).toHaveValue('');
      await expect(view.locator('#summary')).toContainText('revision 3');
      await expect(view.locator('#rows')).toContainText('Additional material instructions');
      expect(await form.evaluate(() => (window as unknown as { submits: number }).submits)).toBe(0);
      const storage = await worker.evaluate(async () => ({
        local: await chrome.storage.local.get(null),
        session: await chrome.storage.session.get(null),
      }));
      expect(JSON.stringify(storage)).not.toContain('Fresh synthetic title');
      expect(JSON.stringify(storage)).not.toContain('Synthetic text');
    } finally {
      await context.close();
    }
  });
  test('handles custom date pickers, keeps existing answers, and replaces checkbox sets only on consent', async () => {
    const { context, worker } = await launch();
    try {
      await syntheticApp(context, syntheticSnapshot);
      const form = await formPage(context, { customDates: true, customClub: true });
      await form.getByLabel('Event title', { exact: true }).fill('Person’s own title');
      await form.getByLabel('Sport', { exact: true }).check();
      const view = await popup(context, worker, form);
      await expect(view.locator('#event')).toContainText('Synthetic Workshop');
      await view.locator('#fill').click();
      await expect(view.locator('#result')).toBeVisible({ timeout: 20_000 });
      await expect(form.getByLabel('Event title', { exact: true })).toHaveValue(
        'Person’s own title',
      );
      await expect(form.getByLabel('Sport', { exact: true })).toBeChecked();
      await expect(form.getByLabel('SDG 4: Quality Education', { exact: true })).not.toBeChecked();
      await expect(form.getByLabel('Start date')).toHaveValue('12/11/2026');
      await expect(form.getByLabel('End date')).toHaveValue('12/11/2026');
      await expect(form.getByRole('combobox', { name: 'Club selection' })).toHaveText(
        'Synthetic Club',
      );
      await view.getByLabel('Replace answers').check();
      await view.getByLabel('Include suggested answers').check();
      await view.locator('#fill').click();
      await expect(view.locator('#result')).toBeVisible({ timeout: 20_000 });
      await expect(form.getByLabel('Event title', { exact: true })).toHaveValue(
        'Synthetic Workshop',
      );
      await expect(form.getByLabel('Sport', { exact: true })).not.toBeChecked();
      await expect(form.getByLabel('Workshop', { exact: true })).toBeChecked();
    } finally {
      await context.close();
    }
  });
  test('refuses a different form and reports ambiguous options without guessing', async () => {
    const { context, worker } = await launch();
    try {
      await syntheticApp(context, syntheticSnapshot);
      const form = await formPage(context, { duplicateSdg: true });
      const view = await popup(context, worker, form);
      await expect(view.locator('#event')).toContainText('Synthetic Workshop');
      await view.getByLabel('Include suggested answers').check();
      await view.locator('#fill').click();
      await expect(view.locator('#result')).toBeVisible({ timeout: 20_000 });
      await expect(view.locator('#rows')).toContainText('An option is missing or ambiguous');
      expect(
        await form
          .getByLabel('SDG 4: Quality Education', { exact: true })
          .evaluateAll((elements) => elements.some((el) => (el as HTMLInputElement).checked)),
      ).toBe(false);
      await context.route(
        'https://forms.cloud.microsoft/Pages/ResponsePage.aspx?id=other',
        (route) => route.fulfill({ contentType: 'text/html', body: syntheticForm() }),
      );
      await form.goto('https://forms.cloud.microsoft/Pages/ResponsePage.aspx?id=other');
      await view.locator('#fill').click();
      await expect(view.locator('#error')).toContainText('form tab moved');
      await expect(form.getByLabel('Event title', { exact: true })).toHaveValue('');
    } finally {
      await context.close();
    }
  });
  test('connects to the actual ClubOps app, opens the form from an event and preselects that event', async () => {
    const { context, worker } = await launch();
    try {
      const app = await context.newPage();
      await app.goto('/events');
      await app.locator('.event-card').first().click();
      const eventId = new URL(app.url()).pathname.split('/').at(-1)!;
      await app.getByRole('button', { name: 'Proposal', exact: true }).click();
      const region = app.getByRole('region', { name: 'Fill the OSA form', exact: true });
      await expect(region.getByText('Extension connected.', { exact: true })).toBeVisible();
      await context.route(OSA_FORM_URL, (route) =>
        route.fulfill({ contentType: 'text/html', body: syntheticForm() }),
      );
      const created = context.waitForEvent('page');
      await region.getByRole('button', { name: 'Open OSA form for this event' }).click();
      const form = await created;
      await expect(form).toHaveURL(OSA_FORM_URL);
      // A tab created by the extension is not intercepted by context.route; reload it in the
      // same tab (the event hint is kept per tab) so the synthetic form is served offline.
      await form.goto(OSA_FORM_URL);
      await expect(form.getByLabel('Event title', { exact: true })).toBeVisible();
      const view = await popup(context, worker, form);
      await expect(view.locator('#event')).toHaveValue(eventId);
      await view.locator('#fill').click();
      await expect(view.locator('#result')).toBeVisible({ timeout: 20_000 });
      await expect(form.getByLabel('Event title', { exact: true })).not.toHaveValue('');
      expect(await form.evaluate(() => (window as unknown as { submits: number }).submits)).toBe(0);
    } finally {
      await context.close();
    }
  });
  test('a worker-owned fill survives popup closure and rejects a changed workspace', async () => {
    const { context, worker } = await launch();
    try {
      const app = await syntheticApp(context, syntheticSnapshot);
      const form = await formPage(context);
      const view = await popup(context, worker, form);
      await expect(view.locator('#event')).toContainText('Synthetic Workshop');
      await view.locator('#fill').click();
      await view.close();
      await expect(form.getByLabel('Event title', { exact: true })).toHaveValue(
        'Synthetic Workshop',
      );
      const reopened = await popup(context, worker, form);
      await expect(reopened.locator('#result')).toBeVisible({ timeout: 20_000 });
      await app.evaluate(() => {
        (window as unknown as { snapshot: OsaSnapshot }).snapshot.scope.clubId = 'another-club';
      });
      await reopened.getByLabel('Replace answers').check();
      await reopened.locator('#fill').click();
      await expect(reopened.locator('#error')).toContainText('club or account changed');
      expect(await form.evaluate(() => (window as unknown as { submits: number }).submits)).toBe(0);
    } finally {
      await context.close();
    }
  });
});
