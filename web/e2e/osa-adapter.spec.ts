import { expect, test, type Page } from '@playwright/test';
import { fillOsaForm } from '../extension/adapter';
import {
  OSA_FORM_URL,
  type FillOptions,
  type FillResult,
  type OsaSnapshot,
} from '../src/osa/protocol';
import { syntheticForm, syntheticSnapshot } from './osa-fixture';

async function setup(page: Page, html = syntheticForm()) {
  await page.route(OSA_FORM_URL, (route) =>
    route.fulfill({ contentType: 'text/html', body: html }),
  );
  await page.goto(OSA_FORM_URL);
  await page.addScriptTag({ content: `window.testOsaFill=${fillOsaForm.toString()};` });
}
async function fill(
  page: Page,
  snapshot = syntheticSnapshot,
  options: FillOptions = { overwrite: false, includeGuesses: true },
) {
  return page.evaluate(
    ({ snapshot, options }) =>
      (
        window as unknown as {
          testOsaFill: (s: OsaSnapshot, o: FillOptions) => Promise<FillResult>;
        }
      ).testOsaFill(snapshot, options),
    { snapshot, options },
  );
}
test('adapter fills and verifies all supported controls and reports extra branch questions', async ({
  page,
}) => {
  await setup(page);
  const result = await fill(page);
  expect(
    result.rows
      .filter((row) => row.state === 'filled')
      .map((row) => row.fieldId)
      .sort(),
  ).toEqual(
    [
      'q01',
      'q09',
      'q10',
      'q12',
      'q13',
      'q15',
      'q18',
      'q19',
      'q20',
      'q22',
      'q25',
      'q27',
      'q34',
    ].sort(),
  );
  await expect(page.getByLabel('Chairs', { exact: true })).toHaveValue('12');
  expect(
    result.rows.some(
      (row) => row.label === 'Additional material instructions' && row.state === 'manual',
    ),
  ).toBe(true);
  expect(await page.evaluate(() => (window as unknown as { submits: number }).submits)).toBe(0);
});
test('adapter uses custom calendar cells when typed dates are rejected', async ({ page }) => {
  await setup(page, syntheticForm({ customDates: true }));
  const result = await fill(page);
  for (const id of ['q13', 'q15'])
    expect(result.rows.find((row) => row.fieldId === id)?.state).toBe('filled');
  await expect(page.getByLabel('Start date')).toHaveValue('12/11/2026');
  await expect(page.getByLabel('End date')).toHaveValue('12/11/2026');
});
test('adapter refuses changed headings, invalid dates, excessive text and duplicated choices', async ({
  page,
}) => {
  await setup(
    page,
    syntheticForm({ duplicateSdg: true }).replace('Event/Activity Title', 'An unrelated question'),
  );
  const snapshot = structuredClone(syntheticSnapshot);
  snapshot.answers.find((answer) => answer.fieldId === 'q13')!.value = '2026-02-30';
  snapshot.answers.find((answer) => answer.fieldId === 'q18')!.value = 'x'.repeat(10);
  await page
    .getByLabel('Description', { exact: true })
    .evaluate((el) => el.setAttribute('maxlength', '5'));
  const result = await fill(page, snapshot);
  for (const id of ['q09', 'q12', 'q13', 'q18'])
    expect(result.rows.find((row) => row.fieldId === id)?.state).toBe('manual');
  await expect(page.getByLabel('Event title', { exact: true })).toHaveValue('');
  await expect(page.getByLabel('Description', { exact: true })).toHaveValue('');
  expect(
    await page
      .getByLabel('SDG 4: Quality Education', { exact: true })
      .evaluateAll((elements) => elements.some((el) => (el as HTMLInputElement).checked)),
  ).toBe(false);
});
test('adapter keeps personal and suggested answers; explicit replacement clears old checkbox choices', async ({
  page,
}) => {
  await setup(page);
  await page.getByLabel('Event title', { exact: true }).fill('Personal title');
  await page.getByLabel('Sport', { exact: true }).check();
  const result = await fill(page, syntheticSnapshot, { overwrite: false, includeGuesses: false });
  expect(result.rows.find((row) => row.fieldId === 'q09')?.state).toBe('kept');
  expect(result.rows.find((row) => row.fieldId === 'q10')?.state).toBe('kept');
  expect(result.rows.find((row) => row.fieldId === 'q12')?.state).toBe('manual');
  await expect(page.getByLabel('Student ID')).toHaveValue('');
  await expect(page.getByLabel('Phone', { exact: true })).toHaveValue('');
  await fill(page, syntheticSnapshot, { overwrite: true, includeGuesses: true });
  await expect(page.getByLabel('Sport', { exact: true })).not.toBeChecked();
  await expect(page.getByLabel('Workshop', { exact: true })).toBeChecked();
});
test('adapter never clicks Submit and treats answer markup as plain text', async ({ page }) => {
  await setup(page);
  const snapshot = structuredClone(syntheticSnapshot);
  snapshot.answers.find((answer) => answer.fieldId === 'q09')!.value =
    '<img src=x onerror="window.compromised=true">';
  await fill(page, snapshot);
  await expect(page.getByLabel('Event title', { exact: true })).toHaveValue(
    '<img src=x onerror="window.compromised=true">',
  );
  expect(
    await page.evaluate(() => (window as unknown as { compromised?: boolean }).compromised),
  ).toBeUndefined();
  expect(await page.evaluate(() => (window as unknown as { submits: number }).submits)).toBe(0);
});
test('adapter refuses sign-in shells, concurrent fills and destination changes', async ({
  page,
}) => {
  await setup(page);
  await page.evaluate(() => document.documentElement.setAttribute('data-clubops-filling', 'true'));
  await expect(fill(page)).rejects.toThrow('already being filled');
  await page.evaluate(() => document.documentElement.removeAttribute('data-clubops-filling'));
  await page.evaluate(() => history.replaceState(null, '', '?id=another-form'));
  await expect(fill(page)).rejects.toThrow('supported OSA');
  await setup(page, '<!doctype html><title>Sign in</title><h1>Sign in to AUB</h1>');
  await expect(fill(page)).rejects.toThrow('not ready');
});
test('adapter picks the one club option containing the saved name and closes an unmatched list', async ({
  page,
}) => {
  await setup(
    page,
    syntheticForm({ customClub: true, clubOptions: ['AUB Synthetic Club', 'Chess'] }),
  );
  let result = await fill(page);
  expect(result.rows.find((row) => row.fieldId === 'q01')?.state).toBe('filled');
  await expect(page.getByRole('combobox', { name: 'Club selection' })).toHaveText(
    'AUB Synthetic Club',
  );
  // No matching club: the list is closed again and later fields (the title) still fill.
  await setup(page, syntheticForm({ customClub: true, clubOptions: ['Chess', 'Debate'] }));
  result = await fill(page);
  expect(result.rows.find((row) => row.fieldId === 'q01')).toMatchObject({
    state: 'manual',
    reason: 'Your club is not in this dropdown list; choose it yourself.',
  });
  await expect(page.getByRole('listbox')).toHaveCount(0);
  expect(result.rows.find((row) => row.fieldId === 'q09')?.state).toBe('filled');
  await expect(page.getByLabel('Event title', { exact: true })).not.toHaveValue('');
});
