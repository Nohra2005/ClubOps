# Reproduce C-54 without a provider key

Use a fresh checkout of `main`, cloned with full history. Requirements: uv, Python 3.11
or 3.12, Node 22.12+, npm and Chromium. No private data, Google account, Docker or
model key is required. Ports 5174, 5175 and 8001 must be free. The live config
always creates its own temporary synthetic database and refuses server reuse.

```sh
uv sync --locked
cd web
npm ci
npx playwright install --with-deps chromium
```

Set bundled Chromium and output locations. POSIX shell:

```sh
export PLAYWRIGHT_CHANNEL=bundled
C54_REPORT=../output/c54/reproduced-http.json node node_modules/@playwright/test/cli.js test --config playwright.c54.http.config.ts --output test-results/c54-reproduced-http
C54_REPORT=../output/c54/reproduced-live.json node node_modules/@playwright/test/cli.js test --config playwright.c54.live.config.ts --output test-results/c54-reproduced-live
```

PowerShell equivalent (browser OS dependencies are installed separately on Linux):

```powershell
$env:PLAYWRIGHT_CHANNEL='bundled'
$env:C54_REPORT='../output/c54/reproduced-http.json'
node node_modules/@playwright/test/cli.js test --config playwright.c54.http.config.ts --output test-results/c54-reproduced-http
$env:C54_REPORT='../output/c54/reproduced-live.json'
node node_modules/@playwright/test/cli.js test --config playwright.c54.live.config.ts --output test-results/c54-reproduced-live
```

Expected: **204 HTTP-fixture passes** (P01–P20, R01–R12, I01 and I02, three
repeats, two screen sizes) and **48 real-local-API passes** (P21–P24 and V01–V04).
Retries are zero. On 5 December 2026 (Windows) the HTTP run gave 204 of 204; the
live run gave 47 of 48, one P22 attempt exceeding a 5-second wait on a busy
machine, and P22 then passed 6 of 6 alone. The committed campaign report below
describes the earlier, smaller campaign. The lost-response cases intentionally cause an error then recover; the
tests pass only when request counts and saved state meet the declared outcome.
Receipts contain synthetic counters/statuses; elapsed times vary by machine.
Do not override the reporter on these campaign commands: that suppresses JSON.

For a quick positive check, run from `web`:

```sh
node node_modules/@playwright/test/cli.js test --config playwright.c54.http.config.ts -g P01 --repeat-each 1
```

Expected: two passes, one per screen size. P01 confirms one start and a visible
question. P23 is the paired denied stale approval and legitimate recovery through
the actual local API; run `-g P23 --repeat-each 1` with the live config.

## Reproduce the original P05 and P06 failures

P05 (a second paid start after an unconfirmed reply) and P06 (a malformed start
reply with no visible error) were found in the app at `fb62137`. Commit
`8a57b6d9` is that app together with the harness that found them, and it is in
`main`'s history. Check out the whole commit in a separate folder. Do not copy
its files into today's app: other files have since changed and it no longer
loads.

From the repository root (POSIX shell):

```sh
git worktree add --detach ../clubops-c54-before 8a57b6d9
cd ../clubops-c54-before/web
npm ci
npx playwright install chromium
PLAYWRIGHT_CHANNEL=bundled node node_modules/@playwright/test/cli.js test --config playwright.c54.http.config.ts -g "P05|P06" --repeat-each 1
```

In PowerShell, replace the last line with:

```powershell
$env:PLAYWRIGHT_CHANNEL='bundled'
node node_modules/@playwright/test/cli.js test --config playwright.c54.http.config.ts -g "P05|P06" --repeat-each 1
```

Expected: **4 failed**, which is the point.

| Case | Failure message, desktop and phone                                                                        |
| ---- | --------------------------------------------------------------------------------------------------------- |
| P05  | `recovery must not submit another paid start`: expected 1, received 2                                     |
| P06  | `getByRole('alert')` expected to contain `/incompatible\|confirm/i`: element not found (no visible error) |

Then run the same two cases in today's checkout, from its `web` folder (set
`PLAYWRIGHT_CHANNEL` as above):

```sh
node node_modules/@playwright/test/cli.js test --config playwright.c54.http.config.ts -g "P05|P06" --repeat-each 1
```

Expected: **4 passed**. Remove the old folder from the repository root when done:

```sh
git worktree remove --force ../clubops-c54-before
```

This shows the harness catching the bugs in the app that had them. It does not
show that today's browser tests would catch a new regression of the same kind.
It invokes no production service or paid model.

From repository root, regenerate the historical tables from committed evidence:

```sh
python web/reliability/c54/summarize.py
cd web
node node_modules/prettier/bin/prettier.cjs --write reliability/c54/results.md reliability/c54/results.json
```

The summarizer refuses changed denominators, duplicate attempt identities,
automatic retries and mismatched before/after case sets. Historical evidence
is not overwritten by a new reproduction run. Compare counters/state, not exact
local elapsed times. The report records all harness corrections and limitations.

If another local service owns port 8001, choose a free synthetic API port without
stopping that service: set `CLUBOPS_TEST_API_PORT=18001` in POSIX, or
`$env:CLUBOPS_TEST_API_PORT='18001'` in PowerShell. The fixture and Vite proxy use
the same port; production settings are unaffected.
