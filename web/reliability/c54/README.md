# Reproduce C-54 without a provider key

Use a fresh checkout of the published campaign PR. Requirements: uv, Python 3.11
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

Expected: **192 HTTP-fixture passes** (P01–P20 and R01–R12, three repeats, two
screen sizes) and **48 real-local-API passes** (P21–P24 and V01–V04). Retries are
zero. The lost-response cases intentionally cause an error then recover; the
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

To demonstrate the gate catches the original malformed-acknowledgement bug,
use a disposable clone of this campaign branch with no valuable local edits:

```sh
git restore --source fb62137 -- web/src/api/client.ts web/src/api/contract-responses.ts web/src/pages/NewEvent.tsx web/src/pages/EventDetail.tsx web/src/components/AgentSteps.tsx web/src/AppContext.tsx
cd web
node node_modules/@playwright/test/cli.js test --config playwright.c54.http.config.ts -g P06 --repeat-each 1
```

Expected: two failures because the old UI provides no visible malformed-start
error. This is an intentional broken-interface check, not an ordinary suite to
accept as green. Restore the current checkout before repeating:

```sh
cd ..
git restore --source HEAD -- web/src/api/client.ts web/src/api/contract-responses.ts web/src/pages/NewEvent.tsx web/src/pages/EventDetail.tsx web/src/components/AgentSteps.tsx web/src/AppContext.tsx
cd web
node node_modules/@playwright/test/cli.js test --config playwright.c54.http.config.ts -g P06 --repeat-each 1
```

Expected: two passes. Do not perform the mutation check in a worktree with
unsaved application edits. It invokes no production service or paid model.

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
