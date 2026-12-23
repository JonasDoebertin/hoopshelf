# About Section Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add an "About" section at the end of the settings page that shows the maker, the running version, links to the source, whether an update exists, and every bundled open-source library with its license.

**Architecture:** The backend gains an `about` package: one module asks GitHub for the latest release, compares it with the running version and caches the answer for 24 hours; another lists the licenses of the runtime Python packages from their installed metadata and adds the frontend's list, which a small Vite plugin writes into the frontend build. Three new API routes serve this. The frontend adds an "About" settings section, the license list and the license text: a dialog on laptop and tablet, pages on the phone, both driven by the URL.

**Tech Stack:** FastAPI, stdlib `importlib.metadata`, `httpx2` (already used by the AI client), SvelteKit 3.5 with Svelte 5 runes, Vite 8 plugin API, Playwright.

**Spec:** GitHub issue #35 ("About section at the end of the settings page") and the frames in `docs/ui/hoopshelf.pen`:
- Components (page "Design System", section "About & open-source licenses"): About Card `a7jsJ`, Update Status `YR27z` (all states) and its states `mZPZH` (up to date), `avbhx` (update available), `uBsFn` (not a release), `p8RIa` (check failed), `EdWhh` (checking), `nXfJg` (turned off), Fact Row `KDorF`, License Row `LiuJG`.
- Screens (flow "9 · Settings", `Q8khLj`): Settings: Laptop `dpivw`, Settings: Tablet `xaM1J`, Settings: Laptop: Open-source libraries `zrObt`, Settings: Laptop: License text `PTFaK`, Settings: Tablet: Open-source libraries `dh0x5`, Settings: Tablet: License text `h6KAKk`, Settings: Phone `u4vUO`, Settings: Phone (update available) `fST2X`, Settings: Phone: About `zHB8b`, Settings: Phone: Open-source libraries `bMNKZ`, Settings: Phone: License text `xcW0m`.

## Global Constraints

- Read `.pen` files only through the pencil MCP tools, read-only. Never insert, update, delete or save.
- Build against the frames: spacing, type, colors and component usage come from the `.pen`. Colors, radii and spacing come only from `frontend/src/lib/styles/tokens.css`.
- Every interface text exists in `frontend/src/lib/i18n/en.json` and `de.json`. German addresses the person as "du". English copy is the frames' copy, verbatim.
- New API error codes are raised as `ApiError(status, code, params)` and get `error.<code>` entries in both languages.
- After route or model changes, run `scripts/generate-api-types.sh` and commit `frontend/src/lib/api/schema.d.ts`.
- Touch targets stay at least 44 px. No new colors.
- The server is the only party that talks to GitHub. The browser never makes a request to another origin, and the e2e fixtures fail any test that does.
- Nothing about the library (patterns, file names, counts, settings) is sent to GitHub. The request carries only a `User-Agent: Hoopshelf/<version>` and an `Accept: application/vnd.github+json` header.
- The update check runs only when someone views the About section or the phone settings menu, at most once per 24 hours per server process. There is no background polling.
- Maker: `Jonas Döbertin`, linked to `https://github.com/JonasDoebertin`. Repository: `https://github.com/JonasDoebertin/hoopshelf`.
- Release notes of a version `X.Y.Z` live at `https://github.com/JonasDoebertin/hoopshelf/releases/tag/vX.Y.Z`.

## Review Focus

- GitHub is slow, unreachable, rate-limited (403/429) or answers with something that is not a release (HTML, huge body, missing `tag_name`, a tag such as `v0.2.0-beta`). The About section shows the "check failed" state, nothing else breaks, and the settings page loads as fast as before. Test in Task 1: `test_check_fails_on_unusable_answers`, `test_slow_service_ends_within_the_timeout`.
- "Try again" pressed repeatedly. At most one request to GitHub per 60 seconds; extra presses return the cached result. Test in Task 1: `test_refresh_is_limited_to_once_a_minute`.
- A package without a recognisable license, or with only a classifier, or with its license file in `licenses/`. The list never shows an empty license, and the build fails for an unknown one instead of shipping it. Tests in Task 2: `test_license_from_expression_field_and_classifier`, `test_every_runtime_package_has_a_license`, and the Vite plugin's `fails the build for a package without a license`.
- The license list opened directly by URL on a laptop (`/settings/licenses/12`), with an unknown id, and closed with the browser's back button. The page shows the dialog over settings, an unknown id shows the "not found" text, and back closes the dialog. Test in Task 4: e2e `license dialog follows the URL`.
- Update check switched off. No request goes to GitHub, not even on "Try again", and the section shows "Update check is off". Test in Task 1: `test_check_off_never_calls_github`.

---

### Task 1: Version, update check and the About route (backend)

**Files:**
- Create: `backend/src/hoopshelf/about/__init__.py`, `backend/src/hoopshelf/about/updates.py`, `backend/src/hoopshelf/api/about.py`
- Modify: `backend/src/hoopshelf/__init__.py` (revision), `backend/src/hoopshelf/config.py` (update URL), `backend/src/hoopshelf/settings/store.py` (new setting), `backend/src/hoopshelf/api/settings.py` and `api/schemas.py` (expose and patch the setting), `backend/src/hoopshelf/main.py` (router), `backend/src/hoopshelf/api/testing.py` (fake release for e2e), `scripts/e2e-server.sh`, `Dockerfile`, `.github/workflows/ci.yml`, `docs/self-hosting.md`, `frontend/src/lib/api/schema.d.ts`
- Test: `backend/tests/about/test_updates.py`, `backend/tests/api/test_about.py`, `backend/tests/api/test_settings.py`

**Interfaces:**
- Produces:
  - `hoopshelf.__revision__: str | None`: the short commit (first 7 characters) from env `HOOPSHELF_REVISION`, or `None`.
  - Setting `update_check_enabled: bool = True` in `Settings`, exposed as `SettingsOut.update_check_enabled` and patchable through `SettingsPatch.update_check_enabled`.
  - `Config.update_check_url: str`, from env `HOOPSHELF_UPDATE_CHECK_URL`, default `https://api.github.com/repos/JonasDoebertin/hoopshelf/releases/latest`.
  - `GET /api/about`, operation `get_about`, returns `AboutOut`:
    - `version: str`, `revision: str | None`, `is_release: bool`;
    - `maker_name`, `maker_url`, `repository_url: str`;
    - `release_notes_url: str | None`, set only for a release;
    - `license: str` (`"MIT"`), `library_count: int`. Task 2 fills in the count; until then it is 0.
  - `GET /api/about/update?refresh=false`, operation `get_update_status`, returns `UpdateStatusOut`:
    - `state: Literal["up_to_date", "update_available", "not_a_release", "failed", "off"]`;
    - `latest_version: str | None`, `latest_release_notes_url: str | None`, `checked_at: str | None` (ISO 8601 UTC).

- [ ] **Step 1: Write the failing tests in `backend/tests/about/test_updates.py`**

  Drive `check_for_update` with an `httpx2.MockTransport` and a fake clock, as `tests/ai/` does for the AI client.

  | Test | Situation | Expected |
  | --- | --- | --- |
  | `test_newer_release_is_an_update` | version `0.1.0`, GitHub answers `{"tag_name": "v0.2.0", "html_url": ...}` | `state == "update_available"`, `latest_version == "0.2.0"`, `latest_release_notes_url` is the tag URL from the Global Constraints |
  | `test_same_or_older_release_is_up_to_date` | `v0.1.0`, and `v0.0.9` | `"up_to_date"` |
  | `test_versions_compare_as_numbers` | running `0.9.0`, latest `v0.10.0` | `"update_available"` |
  | `test_non_release_builds_do_not_compare` | each of `edge`, `pr-12`, `0.0.0-dev` | `"not_a_release"`, still reports `latest_version` when GitHub answers |
  | `test_check_fails_on_unusable_answers` | 403, 429, 500, an HTML body, `{}`, `{"tag_name": "v0.2.0-beta"}`, a body over 64 KiB | `"failed"`, no exception |
  | `test_slow_service_ends_within_the_timeout` | transport that sleeps past the 5 s timeout | `"failed"` |
  | `test_answer_is_cached_for_a_day` | two checks 23 h apart | one request; a third check at 24 h 1 min makes a second request |
  | `test_failure_is_cached_for_an_hour` | a failed check | retried no sooner than 1 h later |
  | `test_refresh_is_limited_to_once_a_minute` | `refresh=True` three times within 60 s | one request |
  | `test_check_off_never_calls_github` | `enabled=False`, also with `refresh=True` | `"off"`, the transport is never called |
  | `test_request_carries_no_library_data` | any check | the request is a GET without a body or query string, and its headers are exactly `User-Agent`, `Accept` and the transport's defaults |

- [ ] **Step 2: Run them to see them fail**

  Run: `cd backend && uv run pytest tests/about -q`
  Expected: FAIL, `hoopshelf.about.updates` does not exist.

- [ ] **Step 3: Implement `hoopshelf/about/updates.py`**

  Signatures:
  - `class UpdateChecker:` with `__init__(self, url: str, version: str, *, transport: httpx2.BaseTransport | None = None, clock: Callable[[], datetime] = ...)`
  - `check(self, *, enabled: bool, refresh: bool = False) -> UpdateStatus`
  - `UpdateStatus` is a frozen dataclass with the fields of `UpdateStatusOut`.

  Behavior:
  - The check is synchronous, with a 5 s total timeout. The body is capped at 64 KiB, and non-identity encodings are refused, as the AI client does.
  - A process-wide lock means concurrent views make one request.
  - A release version matches `^\d+\.\d+\.\d+$`. A tag is accepted only as `v` followed by such a version.
  - Cache times: success 24 h, failure 1 h. `refresh` bypasses the cache only if the last request is at least 60 s old.

- [ ] **Step 4: Add the setting, the config value, `__revision__` and the routes**

  - Create one `UpdateChecker` in the app's lifespan and keep it on `app.state`.
  - `GET /api/about/update` reads `update_check_enabled` from the settings and calls `check`. It runs in FastAPI's threadpool (a plain `def` route), so a slow GitHub never blocks other requests.
  - `/api/testing` gets `PUT /api/testing/latest-release` (body `{"tag_name": str}` or `{"status": int}`) and `GET /api/testing/latest-release`, which the e2e server uses as its update URL.
  - `scripts/e2e-server.sh` exports `HOOPSHELF_UPDATE_CHECK_URL=http://127.0.0.1:<port>/api/testing/latest-release`.
  - Without an explicit test release, the e2e answer is `v<running version>`, which gives "up to date".

- [ ] **Step 5: Write `backend/tests/api/test_about.py` and extend `test_settings.py`**

  - `test_about_reports_version_and_links`: with `HOOPSHELF_VERSION=0.1.0`, `release_notes_url` ends in `/releases/tag/v0.1.0` and `is_release` is true; with `edge`, `release_notes_url` is null.
  - `test_update_route_uses_the_setting`: with the setting off, the route answers `"off"`.
  - `test_update_check_setting_round_trips`: PATCH `{"update_check_enabled": false}` and read it back.
  - Both routes need a session when a password is set, like every other route; follow the existing access tests.

- [ ] **Step 6: Pass the revision into the image**

  - `Dockerfile`: `ARG HOOPSHELF_REVISION=` and `ENV HOOPSHELF_REVISION=$HOOPSHELF_REVISION`, next to `HOOPSHELF_VERSION`.
  - `.github/workflows/ci.yml`: both `build-args` blocks also pass `HOOPSHELF_REVISION=${{ github.sha }}`.

- [ ] **Step 7: Document the outbound request in `docs/self-hosting.md`**

  Add a short section "Update check":
  - What is sent: a GET for the latest release, with the version in the User-Agent.
  - When it happens: at most daily, and only while someone looks at the settings.
  - That it can be switched off in Settings → About.

- [ ] **Step 8: Regenerate the API types, run the suite, commit**

  - Run: `scripts/generate-api-types.sh && cd backend && uv run pytest -q && uv run ruff check . && uv run ruff format --check .`
  - Expected: all pass.
  - Commit: `Report the running version and whether a newer release exists`.

### Task 2: License lists (backend and frontend build)

**Files:**
- Create: `backend/src/hoopshelf/about/licenses.py`, `frontend/build-plugins/licenses.ts`, `frontend/build-plugins/licenses.test.ts`
- Modify: `backend/src/hoopshelf/api/about.py` (two routes, `library_count`), `frontend/vite.config.ts` (register the plugin; include `build-plugins/**/*.test.ts` in the server test project), `frontend/src/lib/api/schema.d.ts`
- Test: `backend/tests/about/test_licenses.py`, `backend/tests/api/test_about.py`

**Interfaces:**
- Consumes: the `about` router and `AboutOut` from Task 1.
- Produces:
  - `GET /api/about/licenses`, operation `list_licenses`, returns `LicenseListOut`: `groups: list[LicenseGroupOut]`.
    - `LicenseGroupOut`: `id: Literal["app", "interface"]`, `packages: list[LicensedPackageOut]`.
    - `LicensedPackageOut`: `id: int`, `name: str`, `version: str`, `license: str`.
  - `GET /api/about/licenses/{license_id}`, operation `get_license`, returns `LicenseTextOut`: `id`, `name`, `version`, `license`, `text: str`. An unknown id raises `ApiError(404, "license_not_found")`.
  - Id `0` is Hoopshelf itself (`name="Hoopshelf"`, the running version, `"MIT"`, the repository's `LICENSE` text); `GET /api/about/licenses` does not list it.
  - The other ids number the app group, then the interface group, each sorted by name, case-insensitive.
  - `AboutOut.library_count` is the number of listed packages, both groups.
  - The frontend build writes `licenses.json`: `[{"name", "version", "license", "text"}]`.
  - The backend reads it from `Config.frontend_dir / "licenses.json"`. When that file or `frontend_dir` is missing (the dev server), the interface group is empty.

- [ ] **Step 1: Write the failing tests in `backend/tests/about/test_licenses.py`**

  - `test_license_from_expression_field_and_classifier`, using fake distributions:
    - `License-Expression: MIT` gives `MIT`;
    - only the classifier `License :: OSI Approved :: BSD License` gives `BSD`;
    - a `License` field with a short value gives that value;
    - a long `License` field that is the full text falls back to the classifier.
  - `test_license_text_from_dist_files`: picks `LICENSE*`, `LICENCE*`, `COPYING*` or `licenses/*` from the distribution's files, concatenated in name order. With none, the text is `"<license> license; no license file was shipped with this package."`.
  - `test_runtime_closure_excludes_dev_tools`:
    - the listed Python packages are the transitive closure of `requires("hoopshelf")`, without extras markers;
    - `pytest` and `ruff` are not listed, `fastapi` and `pillow` are.
  - `test_every_runtime_package_has_a_license`: no listed package has an empty or `UNKNOWN` license. This is the CI check that a new dependency's license is known.

- [ ] **Step 2: Run them to see them fail**

  Run: `cd backend && uv run pytest tests/about/test_licenses.py -q`
  Expected: FAIL, the module does not exist.

- [ ] **Step 3: Implement `hoopshelf/about/licenses.py`**

  - `collect_python_licenses() -> list[LicensedPackage]`, built from `importlib.metadata`. Compute it once per process.
  - `read_interface_licenses(frontend_dir: Path | None) -> list[LicensedPackage]`.
  - `build_license_index(python, interface, own_text: str, version: str) -> LicenseIndex`, which assigns the ids.
  - Hoopshelf's own license text:
    - The image does not contain the repository root, so the Dockerfile copies `LICENSE` to `/app/LICENSE`.
    - Read it from env `HOOPSHELF_LICENSE_FILE`, default `/app/LICENSE`. When it is missing (tests, dev), fall back to the repository's `LICENSE`, found relative to the package source.

- [ ] **Step 4: Write the Vite plugin test, `frontend/build-plugins/licenses.test.ts`**

  - `collects the license of every bundled package`: given module ids under a fixture `node_modules` (a package with `license: "MIT"` and a `LICENSE` file, a scoped package `@scope/pkg`), the emitted JSON has both with their texts.
  - `ignores the app's own modules`: ids under `src/` add nothing.
  - `fails the build for a package without a license`: a package with no `license` field and no license file makes the plugin throw an error naming the package.
  - `lists a package once`: several modules from one package give one entry.

- [ ] **Step 5: Implement `licenses(): Plugin` in `frontend/build-plugins/licenses.ts`**

  - Look up the Vite 8 / Rollup plugin API with Context7 before writing it.
  - In the client build only (not the SSR build SvelteKit also runs), collect `this.getModuleIds()` in `generateBundle`.
  - Map each id to its package root: the nearest `node_modules/<name>` or `node_modules/@scope/<name>`. Read `package.json` (`name`, `version`, `license`) and the license file (`LICENSE*`, `LICENCE*`, `COPYING*`).
  - Emit `licenses.json` with `this.emitFile({ type: 'asset', fileName: 'licenses.json', ... })`, sorted by name.
  - Register the plugin in `vite.config.ts` after `sveltekit(...)`.
  - Check that `npm run build` puts `build/licenses.json` next to `index.html`. With adapter-static, the client output lands in `build/`; if the emitted asset lands elsewhere, write it in `closeBundle` to the adapter's output instead.

- [ ] **Step 6: Add the two routes and `library_count`, then `test_about.py` cases**

  - `test_license_list_groups_and_ids`: ids start at 1 and are unique; the groups are `app` then `interface`.
  - `test_own_license_is_id_zero`: id 0 is `Hoopshelf`, `MIT`, and its text contains `MIT License`.
  - `test_unknown_license_is_not_found`: unknown id gives 404 with code `license_not_found`.
  - Add `error.license_not_found` in `en.json` ("This license could not be found.") and `de.json` ("Diese Lizenz wurde nicht gefunden.").

- [ ] **Step 7: Copy `LICENSE` in the Dockerfile, regenerate the API types, run everything, commit**

  - `COPY LICENSE /app/LICENSE` in the runtime stage.
  - Run:
    - `scripts/generate-api-types.sh`
    - `cd backend && uv run pytest -q`
    - `cd frontend && npm run test:unit -- --run && npm run build && test -s build/licenses.json`
  - Expected: all pass, and `licenses.json` lists `svelte` and `@sveltejs/kit`.
  - Commit: `List the licenses of the bundled open-source libraries`.

### Task 3: About section and update status (frontend)

**Files:**
- Create: `frontend/src/lib/api/about.ts`, `frontend/src/lib/features/settings/AboutCard.svelte`, `frontend/src/lib/features/settings/UpdateStatus.svelte`, `frontend/src/lib/components/FactRow.svelte`
- Modify: `frontend/src/lib/features/settings/sections.ts` (add `'about'` last), `SettingsPage.svelte` (card, side navigation item), `PhoneSettingsMenu.svelte` (About row with version and update dot), `frontend/src/routes/settings/[[section=settingsSection]]/+page.ts` (load `getAbout`), `frontend/src/lib/i18n/en.json`, `de.json`
- Test: `frontend/src/lib/features/settings/UpdateStatus.svelte.test.ts`, `AboutCard.svelte.test.ts`, `frontend/e2e/about.spec.ts`

**Interfaces:**
- Consumes:
  - `GET /api/about` and `GET /api/about/update` from Task 1, through the generated types;
  - `SettingsPatch.update_check_enabled`;
  - `AboutOut.library_count` from Task 2.
- Produces:
  - `getAbout(fetch): Promise<About>`, `getUpdateStatus(options?: { refresh?: boolean }): Promise<UpdateStatus>` in `lib/api/about.ts`.
  - The About card links its "Open-source libraries" row to `/settings/licenses` and the "License" fact to `/settings/licenses/0`. Task 4 serves those routes.

- [ ] **Step 1: Write the component tests**

  - `UpdateStatus.svelte.test.ts` renders each state with the frame's text:
    - `up_to_date`: "You’re on the latest version" and a relative "Checked 2 hours ago";
    - `update_available`: a Banner titled "Hoopshelf 0.2.0 is available", the body "You’re on 0.1.0. Pull the new image, or use Check for Updates on Unraid." and a "Release notes" link to `latest_release_notes_url`;
    - `not_a_release`: "Development build: edge (sha-1a2b3c4)" and the link "Latest release: 0.1.0";
    - `failed`: "Couldn’t reach GitHub to check for updates" and a "Try again" button that calls `onretry`;
    - checking: "Checking for updates…";
    - `off`: "Update check is off".
  - `AboutCard.svelte.test.ts`:
    - the facts "Made by", "Source code" and "License" link to the URLs from `AboutOut`;
    - turning "Check for updates" off calls `updateSettings({ update_check_enabled: false })` and shows the off state without a new update request;
    - the count reads "84 libraries" for `library_count: 84`.

- [ ] **Step 2: Run them to see them fail**

  Run: `cd frontend && npm run test:unit -- --run src/lib/features/settings`
  Expected: the new tests FAIL.

- [ ] **Step 3: Build `FactRow`, `UpdateStatus` and `AboutCard` against the frames**

  - Match Fact Row `KDorF`, the Update Status states and About Card `a7jsJ`, and the screens `dpivw`, `xaM1J` and `zHB8b` for placement.
  - On the phone, fact rows put the label above the value, as the frames do.
  - The card loads the update status when it mounts. Keep the settings page's first render independent of that request.
  - "Try again" calls `getUpdateStatus({ refresh: true })`.

- [ ] **Step 4: Wire the section**

  - Append `'about'` to `SETTINGS_SECTIONS`. That adds the side navigation item and the `/settings/about` phone page through the existing mechanism.
  - `PhoneSettingsMenu` gets an "About" row with the version as trailing value. It shows an accent dot (with a visually hidden "Update available" text) when the update status is `update_available` (frame `fST2X`).
  - Add the German texts. Keep "GitHub", version numbers and package names untranslated.

- [ ] **Step 5: Write `frontend/e2e/about.spec.ts`**

  - `about shows the version and that it is up to date`: all three projects.
  - `about shows an available update`: set the fake release to `v99.0.0` through `/api/testing/latest-release` first; check the banner and its link.
  - `failed check offers try again`: fake status 503 shows the failed state. Set the release to the running version again, press "Try again" after the minute limit is reset by `/api/testing/reset`, and the state turns to up to date.
  - `switching the check off`: the state shows off and stays off after a reload.
  - Extend `/api/testing/reset` to clear the update checker's cache. Run the axe scan of `e2e/a11y.ts` on the About section, as the other settings specs do.

- [ ] **Step 6: Run the checks and commit**

  - Run: `cd frontend && npm run check && npm run lint && npm run test:unit -- --run && npm run build && npx playwright test e2e/about.spec.ts e2e/settings*.spec.ts`
  - Expected: all pass.
  - Commit: `Add the About section to the settings`.

### Task 4: License list and license text (frontend)

**Files:**
- Create:
  - `frontend/src/routes/settings/licenses/+page.svelte`, `+page.ts`
  - `frontend/src/routes/settings/licenses/[id=integer]/+page.svelte`, `+page.ts`
  - `frontend/src/lib/features/settings/LicenseList.svelte`, `LicenseText.svelte`, `LicensesView.svelte`
  - `frontend/src/lib/components/LicenseRow.svelte`
  - an `integer` matcher in `frontend/src/params.ts`, if none exists
- Modify: `frontend/src/lib/api/about.ts`, `frontend/src/lib/i18n/en.json`, `de.json`
- Test: `frontend/src/lib/features/settings/LicenseList.svelte.test.ts`, `frontend/e2e/about.spec.ts`

**Interfaces:**
- Consumes:
  - `GET /api/about/licenses` and `GET /api/about/licenses/{id}` from Task 2;
  - the links `/settings/licenses` and `/settings/licenses/0` from Task 3.
- Produces: `listLicenses(fetch)`, `getLicense(fetch, id)` in `lib/api/about.ts`.

- [ ] **Step 1: Write the component test**

  - `LicenseList.svelte.test.ts` renders the groups.
  - Headings "App" and "Interface", and the intro "Hoopshelf is built on these open-source projects. Thank you."
  - Each row shows the name, the version in monospace and the license badge, and links to `/settings/licenses/<id>`.
  - An empty interface group is left out.

- [ ] **Step 2: Run it to see it fail**

  Run: `cd frontend && npm run test:unit -- --run src/lib/features/settings/LicenseList.svelte.test.ts`
  Expected: FAIL.

- [ ] **Step 3: Build `LicenseRow`, `LicenseList`, `LicenseText` and `LicensesView` against the frames**

  - Frames: `LiuJG`, `zrObt`, `PTFaK`, `dh0x5`, `h6KAKk`, `bMNKZ`, `xcW0m`.
  - `LicensesView` decides the shape by width:
    - Both `+page.ts` files load what the settings route's `+page.ts` loads (reuse its load function), plus the list or the text.
  - Laptop and tablet: it renders the settings page with the Dialog open over it. The Dialog shows the list, or the text with a back button that links to `/settings/licenses`. Closing it (button, Escape, backdrop) navigates to `/settings/about`.
    - Phone: it renders pages with the Phone Page Header. The list's back arrow goes to `/settings/about`, the text's to `/settings/licenses`.
  - The license text is monospace 13 px, wrapping, on `surface-sunken` with 16 px padding, as `PTFaK` and `xcW0m` show.
  - On the phone, the version and badge go under the package name, as the frames do.
  - An unknown id shows the `error.license_not_found` text in place of the license text, with the same back link.

- [ ] **Step 4: Extend `frontend/e2e/about.spec.ts`**

  - `license list opens from about`: all projects. Click "Open-source libraries", see the "Interface" group with `svelte`, open `svelte`, and see text containing "Permission is hereby granted".
  - `own license opens from the license fact`: "MIT" opens text with "MIT License".
  - `license dialog follows the URL`, laptop project:
    - `page.goto('/settings/licenses/1')` shows the dialog over settings;
    - the browser's back button returns to the list;
    - Escape goes to `/settings/about` without a full reload (no `allowReload()`);
    - `/settings/licenses/99999` shows the not-found text.
  - Run the axe scan on the list and the text view on the phone and the laptop.

- [ ] **Step 5: Run the checks and commit**

  - Run: `cd frontend && npm run check && npm run lint && npm run test:unit -- --run && npm run build && npm run test:e2e`
  - Expected: all pass.
  - Commit: `Show the open-source libraries and their license texts`.

- [ ] **Step 6: Tick the new frames in `docs/ui/screen-checklist.md`**

  Add the eleven screens from the Spec line to the checklist, ticked once compared with the running app. Commit: `Track the About screens in the screen checklist`.
