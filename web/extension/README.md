# ClubOps OSA form filler (C-74)

The extension fills the supported OSA proposal from an event's current saved proposal. It does not
submit, approve the event, upload files or make model calls. Its production origin is
`https://clubops-aub-chris.swedencentral.cloudapp.azure.com`.

## User flow

1. Open an event's **Proposal** tab in ClubOps. Use **Install form filler** after the store release;
   until then the page explicitly offers a test preview with one-time unpacked installation steps.
2. Choose **Open OSA form for this event**. Keep the signed-in ClubOps tab open. Finish AUB sign-in
   on Microsoft Forms yourself.
3. Click the ClubOps extension. It lists open ClubOps tabs, the selected club and its active events.
   An event opened from ClubOps is preselected if it is still available.
4. Optionally enable replacing existing answers or including suggested answers. Click **Fill OSA
   form**. The extension reads the proposal again at this moment, rather than using a cached copy.
5. Review the per-field report and the actual form. Enter ID and phone, attach files, complete any
   missing or changed questions, and submit yourself.

Closing the popup does not stop a worker-owned fill. Reopen it on the same form tab to see the
report. If the form tab navigates or the browser restarts, review the actual form before retrying.

## Build and test

From `web/`:

```powershell
npm ci
npm run extension:build
npm run check
npx playwright install chromium
npx playwright test osa-adapter.spec.ts osa-extension.spec.ts
npm run test:e2e:http -- osa-filler-http.spec.ts
```

`extension:build` generates `dist-extension/` and `public/osa-extension-preview.zip`.
The normal web build includes that ZIP in the served site. These generated artifacts are ignored;
all implementation lives in this folder, `src/osa/` and `scripts/build-osa-extension.mjs`.

The browser extension suite builds a separate `dist-extension-test/` with exact localhost origins
for synthetic tests. It launches actual bundled Chromium with the extension installed and intercepts
the form URL with synthetic HTML; it never calls the real Microsoft/AUB form. The relay runs in an
isolated content-script world, and the adapter is injected with `chrome.scripting.executeScript`.
The separate adapter suite runs desktop and phone viewport cases, even though extension installation
itself is for desktop Chrome. The HTTP UI suite checks the uninstalled setup and copy fallback.

For a local manual test, run `npm run extension:build:test`, load `dist-extension-test/` in
`chrome://extensions`, then open `http://127.0.0.1:5173` (demo) or `http://127.0.0.1:5174` (HTTP test
server). Never distribute the local-permission build as the production extension.

## Trust and data handling

- The production manifest grants only the ClubOps origin and `forms.cloud.microsoft`. External
  messages require an exact allowed origin, a top-level tab and the expected message type. Local
  ports exist only in the separate test build and are checked by exact origin at runtime.
- Credentials remain in their existing browser sessions. The extension has no cookie permission,
  API token, direct API fetch or remote executable code. The authenticated app uses its existing GET
  routes (`/me`, `/events`, `/events/{id}`), checks current membership/feature rights, then rechecks
  the session after the read. A selected club/member scope prevents cross-workspace reuse.
- Proposal transfers are bounded, versioned and validated. Unsupported field IDs, duplicates,
  oversized strings, mismatched events and unavailable/outdated plans are rejected. Names and answers
  are displayed with text nodes, never interpreted as markup or executable instructions.
- Proposal answers are held in memory for the fill, not in extension local/sync/session storage.
  Session storage contains only the open-form event hint and a temporary completion report: event
  title/revision, field labels, states and reasons. Closing the form tab removes it; browser exit
  clears session storage. There is no telemetry or AI processing.
- The adapter verifies the exact OSA origin, response path and single form ID. It uses observed
  labels/aliases rather than filling by screen position or question number alone. Unknown or duplicate
  matches stay manual. Branch-driving choices run first, then newly revealed saved fields are retried.
  Extra visible questions are listed for the user; the extension never invents their answers.
- Existing text and choices are kept unless replacement is explicitly enabled. Checkbox replacement
  replaces the full chosen set. Suggested/default values require separate opt-in. ID, phone and files
  always stay manual. Dates are parsed as calendar dates without UTC day shifts and checked after
  entry; native and accessible custom pickers are supported.

## Store release checklist

Store publication is separate from implementation and requires access to the developer's Chrome Web
Store account. No listing or store installation is claimed by the test preview.

1. Build the production archive, inspect its manifest and run the checks above. Use the app's public
   `/privacy` page for the listing. Describe the exact permissions and user-triggered form filling.
2. Create/upload the extension item in the Chrome Web Store developer dashboard. The checked-in
   preview key is a **public** key for a stable unpacked test ID, not a signing credential. Obtain
   the store item's actual extension ID/public key; do not assume it matches the preview ID.
3. Set `VITE_OSA_EXTENSION_ID` to the store ID and `VITE_OSA_EXTENSION_PUBLISHED=1` for the web build
   only after the listing is installable. These are public build settings; Docker accepts both as
   build arguments. Default builds honestly show the preview instead of a nonexistent store link.
4. Install from the listing in a clean Chrome profile. Check detection from an already-open ClubOps
   tab, current event preselection, AUB sign-in, a real saved event, dates, dropdowns, suggested SDGs,
   and Yes-triggered branches. Inspect the form; do not submit a test proposal to OSA.
5. Record the tested app commit, extension version and observed manual fields. Keep per-answer copy
   and Download text available as fallbacks. A Microsoft form change may require a new adapter release.

The user's bookmarklet tests verified text, native choices and custom dates on the live signed-in
form. That evidence does **not** establish the final extension's live acceptance or store approval.

References: [Chrome messaging](https://developer.chrome.com/docs/extensions/develop/concepts/messaging),
[script injection](https://developer.chrome.com/docs/extensions/reference/api/scripting),
[extension storage](https://developer.chrome.com/docs/extensions/reference/api/storage), and
[publishing](https://developer.chrome.com/docs/webstore/publish).
