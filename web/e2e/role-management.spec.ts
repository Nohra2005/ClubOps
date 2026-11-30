import { expect, test } from '@playwright/test';
import { clubs, createWorkspace } from '../src/api/fixtures';
import { clubFeatures } from '../src/api/types';

test('president manages custom roles and assigns a role when adding a member', async ({ page }) => {
  const workspace = createWorkspace('running-club');
  const baseRole = {
    key: 'treasurer',
    name: 'Treasurer',
    task_label: 'treasurer',
    features: ['chat'],
    base: true,
    editable: false,
    holders: 1,
  };
  let custom: typeof baseRole | undefined;
  const writes: { path: string; body: unknown }[] = [];
  let failSave = true;
  await page.route('**/api/**', async (route) => {
    const path = new URL(route.request().url()).pathname;
    if (!path.startsWith('/api/')) return route.fallback();
    const method = route.request().method();
    if (path === '/api/me')
      return route.fulfill({
        json: {
          user: workspace.members[0],
          role: 'president',
          role_key: 'president',
          role_name: 'President',
          features: [...clubFeatures],
          club: clubs[0],
          counts: { overdue_events: 0, review: 0, reminders: 0 },
        },
      });
    if (path === '/api/roles' && method === 'GET')
      return route.fulfill({
        json: {
          roles: [baseRole, ...(custom ? [custom] : [])],
          features: [...clubFeatures],
          task_labels: ['treasurer', 'secretary'],
        },
      });
    if (method !== 'GET') {
      const body = route.request().postData() ? route.request().postDataJSON() : null;
      writes.push({ path, body });
      if (path === '/api/roles') {
        if (failSave) {
          failSave = false;
          return route.fulfill({ status: 409, json: { detail: 'Name already exists' } });
        }
        custom = {
          ...baseRole,
          ...body,
          key: 'logistics',
          base: false,
          editable: true,
          holders: 0,
        };
        return route.fulfill({ status: 201, json: custom });
      }
      if (path === '/api/roles/logistics' && method === 'PATCH') {
        custom = { ...custom!, ...body };
        return route.fulfill({ json: custom });
      }
      if (path === '/api/roles/logistics' && method === 'DELETE') {
        custom = undefined;
        return route.fulfill({ status: 204 });
      }
      if (path === '/api/cabinet')
        return route.fulfill({
          status: 201,
          json: { member_id: 'new-synthetic', ...body, role: 'treasurer' },
        });
      return route.fulfill({ status: 404, json: { detail: 'Unsupported' } });
    }
    if (path === '/api/cabinet') return route.fulfill({ json: workspace.members });
    if (path === '/api/knowledge') return route.fulfill({ json: [] });
    if (path === '/api/calendar') return route.fulfill({ json: { connected: false, items: [] } });
    return route.fulfill({ status: 404, json: { detail: 'Fixture unavailable' } });
  });
  await page.goto('/settings');
  await page.getByRole('button', { name: 'New role', exact: true }).click();
  const dialog = page.getByRole('dialog');
  await dialog.getByLabel('Role name').fill('Logistics');
  await dialog.getByLabel('Use Chat').check();
  await dialog.getByRole('button', { name: 'Save role' }).click();
  await expect(dialog.getByRole('alert')).toBeVisible();
  await expect(dialog.getByLabel('Role name')).toHaveValue('Logistics');
  await dialog.getByRole('button', { name: 'Save role' }).click();
  await expect(dialog).not.toBeVisible();
  await page.getByRole('button', { name: 'Edit Logistics', exact: true }).click();
  await dialog.getByLabel('Update tasks').check();
  await dialog.getByRole('button', { name: 'Save role' }).click();
  await expect(dialog).not.toBeVisible();
  await page.getByRole('button', { name: 'Add member', exact: true }).click();
  await dialog.getByLabel('Name', { exact: true }).fill('Synthetic Officer');
  await dialog.getByLabel('Email', { exact: true }).fill('officer@example.com');
  await dialog.getByRole('combobox', { name: 'Role', exact: true }).selectOption('logistics');
  await dialog.getByRole('button', { name: 'Add member', exact: true }).click();
  await expect(dialog).not.toBeVisible();
  expect(writes.find((item) => item.path === '/api/cabinet')?.body).toEqual({
    name: 'Synthetic Officer',
    email: 'officer@example.com',
    role_key: 'logistics',
  });
  await page.getByRole('button', { name: 'Delete Logistics', exact: true }).click();
  await dialog.getByRole('button', { name: 'Cancel', exact: true }).click();
  expect(writes.filter((item) => item.body === null)).toHaveLength(0);
  await page.getByRole('button', { name: 'Delete Logistics', exact: true }).click();
  await dialog.getByRole('button', { name: 'Delete role', exact: true }).click();
  await expect(page.getByRole('button', { name: 'Edit Logistics', exact: true })).toHaveCount(0);
});

test('club request sends the verified Google credential once and stores no credential', async ({
  page,
}) => {
  await page.addInitScript(() => {
    let accept: (data: { credential: string }) => void;
    window.google = {
      accounts: {
        id: {
          initialize(options) {
            accept = options.callback;
          },
          renderButton(element) {
            const button = document.createElement('button');
            button.textContent = 'Verify Google account';
            button.onclick = () => {
              accept({ credential: 'synthetic-signup-token' });
              accept({ credential: 'synthetic-signup-token' });
            };
            element.append(button);
          },
          disableAutoSelect() {},
        },
      },
    };
  });
  await page.route('**/api/me', (route) =>
    route.fulfill({ status: 401, json: { detail: 'Sign in' } }),
  );
  const requests: unknown[] = [];
  await page.route('**/api/clubs/requests', async (route) => {
    requests.push(route.request().postDataJSON());
    await route.fulfill({ status: 201, json: { id: 'request-synthetic', status: 'pending' } });
  });
  await page.goto('/login');
  await page.getByRole('button', { name: 'Request access for a new club' }).click();
  const dialog = page.getByRole('dialog');
  await dialog.getByLabel('Your name').fill('Synthetic President');
  await dialog.getByLabel('Club name').fill('Synthetic Club');
  await dialog.getByRole('button', { name: 'Continue with Google' }).click();
  await dialog.getByRole('button', { name: 'Verify Google account' }).click();
  await expect(dialog.getByRole('heading', { name: 'Request received' })).toBeVisible();
  expect(requests).toEqual([
    {
      name: 'Synthetic President',
      club_name: 'Synthetic Club',
      credential: 'synthetic-signup-token',
    },
  ]);
  expect(await page.evaluate(() => JSON.stringify(Object.entries(localStorage)))).not.toContain(
    'synthetic-signup-token',
  );
  await expect(page).toHaveURL(/\/login$/);
  const signIns: unknown[] = [];
  await page.route('**/api/auth/google', async (route) => {
    signIns.push(route.request().postDataJSON());
    await route.fulfill({ status: 403, json: { detail: 'Synthetic denial' } });
  });
  await dialog.getByRole('button', { name: 'Close dialog' }).click();
  await page.getByRole('button', { name: 'Verify Google account' }).click();
  await expect.poll(() => signIns.length).toBe(1);
  expect(requests).toHaveLength(1);
});
