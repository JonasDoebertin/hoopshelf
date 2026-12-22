# Hoopshelf Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build Hoopshelf, a self-hosted web app that turns uploaded pattern ZIPs into a browsable library of machine embroidery patterns, shipped as one Docker image on GHCR.

**Architecture:** One repository, one image, one process. A FastAPI backend (`backend/`) owns ZIP ingest, SQLite, previews, search and the optional AI call, and serves a SvelteKit single-page app (`frontend/`) built to static files. Long work runs in one worker thread fed by a job queue stored in SQLite, and the browser polls job state.

**Tech Stack:** Python 3.14, FastAPI 0.168, uvicorn, stdlib `sqlite3` with FTS5, pyembroidery 1.5, pypdf 7, python-docx 1.2, Pillow 13, httpx2, uv, pytest, ruff. SvelteKit 3 with `@sveltejs/adapter-static` 4, Svelte 5, Vite 8, TypeScript 7, openapi-typescript 7 with openapi-fetch, Vitest 5, Playwright. Docker Buildx, GitHub Actions, GHCR.

**Spec:** `docs/superpowers/specs/2026-12-18-hoopshelf-design.md` (German, source of truth for scope). UI brief: `docs/ui/ui-design-prompt.md`. UI design: `docs/ui/hoopshelf.pen` (pages "Design System" and "Flows", read only through the pencil MCP tools). `docs/ui/scripts/stitch.js` only draws mock previews and is not app code.

## Global Constraints

- One Docker container with one process. No second container, no process manager, no Celery, no Redis.
- SQLite is the only database: one file in `/data`.
- Two volumes that mount separately: `/data` (database, previews, settings) and `/library` (original ZIPs and unpacked files). A backup is both volumes.
- Without AI settings the app makes no outbound network request of any kind. This includes fonts, icons and scripts in the frontend.
- The original ZIP is stored byte-identical and never changes. No uploaded file is lost by a correction.
- Uploaded ZIPs are untrusted: path traversal, ZIP bombs and oversized files must be caught.
- Only ZIP uploads. One ZIP per upload. No import of existing folders.
- One pattern per ZIP. No user accounts. One optional shared password, and `HOOPSHELF_PASSWORD` takes precedence over the setting.
- Image `ghcr.io/jonasdoebertin/hoopshelf`, `linux/amd64` required (target: UGREEN DXP4800, Intel N100, Unraid), `linux/arm64` when it costs nothing extra.
- `PUID` and `PGID` set the runtime user. Defaults 99 and 100 (Unraid).
- UI default language English, German from day one, further languages without code changes.
- No full page load after the first one. Skeletons or inline progress instead of blank screens.
- Breakpoints from the design file: phone below 640 px, tablet 640 to 1199 px, laptop from 1200 px. Touch targets at least 44 px on phone and tablet. Text contrast WCAG AA. Light mode only.
- Everything written is English: code, comments, docs, commit messages, error codes. Inclusive language (allowlist/blocklist, primary/replica, main branch).
- Readable code over comments. Plain prose in docs and UI copy, no em dashes, no filler. UI copy that exists in the `.pen` file is used verbatim.
- Component names in `frontend/src/lib/components` match the component names in the `.pen` file.
- Previews and photos are never cropped: every preview frame shows the whole image (`object-fit: contain`) on its frame background, even where the design file draws a cropped fill.

## Review Focus

Inputs the spec implies but does not spell out. Each line names the task that carries its test.

1. An embroidery file with a known extension and damaged content. Expected: the design is kept without preview and without measurements, and the upload still succeeds. Test in Task 5.3.
2. The same file name in two size folders, for example `10x10/leaf.pes` and `13x18/leaf.pes`. Expected: two designs with distinguishable names, not one design flagged for a doubled format. Test in Task 4.1.
3. A ZIP without any embroidery file. Expected: a pattern with zero designs whose files sit under "Other files", so she can see what arrived and discard it. Test in Task 5.3.
4. An upload that breaks off mid-stream, and a container restart while a job runs. Expected: no half pattern, no leftover temp files, and the interrupted job either resumes or fails with a clear state. Tests in Tasks 5.3 and 5.5.
5. File names that differ only in case or Unicode form (`Blätter.pes` from Windows, `Blätter.exp` from macOS in decomposed form). Expected: one design, and no file overwritten on disk. Tests in Tasks 3.2, 3.3 and 4.1.

---

## How to read this plan

- Twelve milestones, M1 to M12. Each milestone is one pull request into `main` and ends in a state that runs and can be tested. From M1 on, every milestone goes through the real CI and image pipeline.
- Each task lists files, the interfaces it consumes and produces, and its steps. Steps follow one rhythm: write the named failing tests, run them and watch them fail, implement the named signatures, run them and watch them pass, commit.
- A code block appears only where it pins something the implementer could not derive: exact values, an algorithm, configuration that carries decisions.
- Decisions are numbered `D-01` to `D-65` in the decision register. Those that resolve a point the design doc leaves to the builder are marked **(builder point)**. Milestones name the decisions they settle. Numbers above 56 were added while the milestones were written and sit with their topic.
- Backend commands run in `backend/`, frontend commands in `frontend/`, scripts from the repository root.

| Milestone | Ends with |
| --- | --- |
| M1 Walking skeleton and delivery pipeline | An image on GHCR that serves a one-screen app, built and tested by CI |
| M2 Foundations | Schema, settings, request rules, design tokens, translations, base components and the empty library on three screen sizes |
| M3 Safe ZIP ingest | A command that unpacks any ZIP within fixed limits and says what each file is |
| M4 Understanding the content | Designs, flags, measurements, previews, instruction text and a title for any ZIP |
| M5 Upload pipeline end to end | Upload in the browser with progress, patterns in the library, the same ZIP refused |
| M6 Review and corrections | The review page with every correction, for small and large sets |
| M7 Library, filters and search | Browsing, filtering, sorting and full-text search |
| M8 Pattern detail and downloads | Detail page, downloads, PDF viewing, editing and deleting |
| M9 Settings and access | Preferred format, categories, language, optional password and sign-in |
| M10 AI suggestions | Optional suggestions with accept, dismiss and undo, and a clean failure path |
| M11 Hardening | Three screen sizes, accessibility, German, failure states and speed checked across the app |
| M12 Release | Unraid template, documentation and version 0.1.0 on GHCR |

| Purpose | Command |
| --- | --- |
| Backend tests | `uv run pytest` |
| Backend lint | `uv run ruff check . && uv run ruff format --check .` |
| Frontend unit and component tests | `npm run test:unit -- --run` |
| Frontend type check and lint | `npm run check && npm run lint` |
| End-to-end tests | `npm run test:e2e` |
| API types up to date | `scripts/generate-api-types.sh --check` |
| Image smoke test | `scripts/smoke-test.sh hoopshelf:local` |

## Verified stack

Versions and APIs were checked on 2026-12-20 with Context7 and the package registries.

| Piece | Version | What was verified |
| --- | --- | --- |
| SvelteKit | 3.5 | SPA mode is supported: `export const ssr = false` in the root layout plus `adapter-static` with a `fallback` page. Configuration now lives in `vite.config.ts` as options of the `sveltekit()` plugin; `svelte.config.js` is no longer read. Needs Node 22.17 or newer, TypeScript 6 or newer, Vite 8. |
| `@sveltejs/adapter-static` | 4.0 | `adapter({ fallback: 'index.html' })` writes the SPA entry page. |
| FastAPI | 0.168 | `app.frontend("/", directory=..., fallback="index.html")` serves a static build with a fallback for client routes (GET and HEAD that accept HTML). API routes win over frontend files. `Request.stream()` for raw bodies, `lifespan`, `FileResponse(content_disposition_type=...)`, `app.openapi()`. `fastapi.sse.EventSourceResponse` exists but is not used, see D-33. |
| pyembroidery | 1.5.1 | `read(path)` returns `None` for unknown extensions. `EmbPattern.bounds()` in 1/10 mm, `count_stitches()`, `count_threads()`, `count_color_changes()`, `threadlist`, `get_as_colorblocks()`. `write_png(pattern, path, settings)` with `background`, `linewidth`, `fancy`, `guides`. `supported_formats()` lists reader modules and categories. Pure Python. Reads PES, DST, EXP, JEF, VP3, HUS, XXX and about 30 more. Does not read ART or VIP. |
| pypdf | 7.4 | `PdfReader`, `page.extract_text(visitor_text=...)` passes font size and matrices per text chunk, `reader.metadata.title`. Pure Python, BSD-3-Clause. |
| python-docx | 1.2 | `Document(path)`, `.paragraphs`, `.tables`, `paragraph.style.name`. MIT. Depends on lxml, which ships wheels for amd64 and arm64. |
| Pillow | 13.0 | `Image.thumbnail`, `ImageOps.exif_transpose`, WebP `save(quality=...)`, `MAX_IMAGE_PIXELS` with `DecompressionBombError`. |
| openapi-typescript | 7.13 | `openapi-typescript <schema> -o <file>`, `--check` fails when the output is stale. |
| openapi-fetch | 0.17 | `createClient<paths>({ baseUrl })`, `client.use({ onRequest, onResponse })`. |
| Vitest | 5.1 | Projects with a Node environment and a browser project (`@vitest/browser-playwright`), components rendered with `vitest-browser-svelte` 3. |
| Playwright | 1.66 | End-to-end tests and downloads. `webServer` can be set per project (new in 1.66) or as an array; in both cases `baseURL` is set explicitly. `@axe-core/playwright` 4.14 for accessibility scans. |
| httpx2 | 2.18 | Shipped instead of httpx: the FastAPI test client already uses it, and `import httpx` does not exist in the environment. `httpx2.Timeout(60.0, connect=10.0)`, `Client.stream(...)` with `Response.iter_bytes()`, `httpx2.MockTransport(handler)` for tests, redirects are not followed unless asked. |
| `@lucide/svelte` | 1.94 | The design file uses the lucide icon set. |
| GitHub Actions | | `actions/checkout@v7`, `actions/setup-node@v7`, `astral-sh/setup-uv` v10.4.0 (pinned by commit as its README does), `docker/setup-qemu-action@v4`, `docker/setup-buildx-action@v4`, `docker/login-action@v4`, `docker/metadata-action@v6`, `docker/build-push-action@v7`. |

**SvelteKit verdict.** The planned choice fits. Nothing is prerendered, so the adapter's fallback page can be named `index.html`, which is the one fallback name FastAPI's `app.frontend()` accepts besides `404.html`. Plain Svelte with Vite is not needed. The repository pins the current Node LTS, 26, in `frontend/.nvmrc`, which nvm on the development Mac and `actions/setup-node` both read. The image builds the frontend with `node:26-slim`.

**Not verified against documentation.** Four things come from experience and are checked by the task that first uses them: `setpriv` being present in `python:3.14-slim` (the smoke test of Task 1.5 proves it), the variable `DOCKER_METADATA_ANNOTATIONS_LEVELS` for index annotations (Task 1.6, step 4 shows whether the annotations arrived), pyembroidery's PNG writer running without further packages (Task 4.3), and the format of the Unraid template (Task 12.1).

## Decision register

### Structure and stack

- **D-01 Frontend.** SvelteKit 3 in SPA mode: `ssr = false` and `prerender = false` in `src/routes/+layout.ts`, `adapter({ fallback: 'index.html' })`. FastAPI serves the build with `app.frontend("/", directory=frontend_dir, fallback="index.html")`. A catch-all for `/api/{rest:path}` returns a JSON 404 so that a mistyped API URL never answers with the app shell.
- **D-02 Backend runtime.** Python 3.14, uv, FastAPI, uvicorn with one worker. Path operations are plain `def` functions (FastAPI runs them in its thread pool), because they do blocking SQLite and file work. The upload endpoint is the one `async def`, because it streams the request body.
- **D-03 Database access (builder point: data model).** Standard library `sqlite3`, no ORM. WAL mode, `foreign_keys = ON`, `busy_timeout = 5000`. One connection per request and one for the worker. Migrations are numbered SQL files applied at startup and tracked with `PRAGMA user_version`. Reason: FTS5 tables and the handful of queries are plain SQL anyway, and this keeps the dependency list short.
- **D-04 Styling.** CSS custom properties copied from the `.pen` variables plus Svelte scoped styles. No CSS framework. Icons from `@lucide/svelte`. Fonts Hanken Grotesk and IBM Plex Mono are bundled with Fontsource packages, so the browser never contacts a font host.
- **D-05 i18n.** A small module in `frontend/src/lib/i18n` loads every `*.json` next to it with `import.meta.glob`. Dropping `fr.json` into the folder adds French to the language switch with no code change. Each catalog names itself (`$name`) and its number and date locale (`$intl`). The server sends codes and numbers, never sentences, so all text is translated in one place.
- **D-06 API types.** `frontend/src/lib/api/schema.d.ts` is generated by openapi-typescript from `app.openapi()` and committed. CI regenerates it with `--check`. The client is openapi-fetch.
- **D-07 Test tooling (builder point: tests).** Backend: pytest with ZIPs built in the test run by small builders (no binary fixtures in git). Frontend: Vitest Node project for modules, Vitest browser project for components, Playwright for end-to-end runs against the real backend serving the built app.

### Storage

- **D-08 `/library` layout (builder point).** One folder per pattern, named `<title> (<id>)`, directly under `/library`. Inside: `original/<uploaded name>.zip` and `files/` with the unpacked tree exactly as in the ZIP (nested ZIPs become folders). Work in progress lives in `/library/.hoopshelf/incoming/`. Corrections such as moving a file to another design change only the database, so the tree stays what the shop delivered.
- **D-09 `/data` layout.** `hoopshelf.db` and `previews/<pattern_id>/image-<image_id>-thumb.webp` (longest side 480 px) and `-full.webp` (1600 px). Photos from the ZIP and stitch previews are both rows in `images` and both get these two derivatives.
- **D-10 Original ZIP.** Moved into `original/` once, set to mode `0444`, opened read-only ever after. Tests compare its SHA-256 before and after every kind of correction.
- **D-11 Folder name follows the title.** When the title changes, the folder is renamed with one `os.rename`. The `(<id>)` suffix keeps names unique and lets startup reconciliation find a folder again if a crash fell between rename and commit. Characters `/ \ : * ? " < > |` and control characters become spaces, the title part is cut at 80 characters, an empty result becomes `Pattern`. The title part is also cut so that the whole folder name, suffix included, stays within 200 UTF-8 bytes. The cut never splits a character.

### Ingest

- **D-12 Upload transport.** `POST /api/uploads?filename=<name>` with the ZIP as the raw request body. The server streams it to `/library/.hoopshelf/incoming/<job_id>.zip.part` while hashing and counting. No multipart parsing and no spooling into the container's temp directory. The browser uses `XMLHttpRequest` to get upload progress.
- **D-13 Upload size limit (builder point).** 512 MB by default, set with `HOOPSHELF_MAX_UPLOAD_MB`. Checked against `Content-Length` first and against the bytes actually received.
- **D-14 Unpack limits.** Constants in `IngestLimits`: at most 10,000 entries, 512 MiB per file, 2 GiB unpacked in total, compression ratio at most 200 for entries above 1 MiB, nesting depth 2, at most 50 nested archives. Bytes are counted while they are written; header sizes are not trusted.
- **D-15 Path safety.** `extractall` is never used. Backslashes become slashes, drive letters and leading slashes are dropped, `.` and empty components are dropped. Any `..` component rejects the whole archive. Symlink entries are skipped. Encrypted entries reject the archive. Every target path is checked to lie inside the staging folder before it is opened with exclusive create.
- **D-16 File name encoding (builder point).** With the UTF-8 flag set: UTF-8. Without it: the raw bytes are tried as UTF-8 first (macOS archives), then decoded as cp850 (Windows archives with umlauts). All names are normalized to NFC.
- **D-17 System files (builder point).** Skipped without error: anything under `__MACOSX`, `.DS_Store`, `._*`, `Thumbs.db`, `ehthumbs.db`, `desktop.ini`, `.Spotlight-V100`, `.Trashes`, `~$*`. Matching ignores case.
- **D-18 Nested ZIPs.** Unpacked in place into a folder named after the nested archive without `.zip`. The nested archive itself is not stored again, since the original ZIP contains it. Below depth 2, or when a nested archive is damaged or encrypted, it is kept as an ordinary file.
- **D-19 File kinds.** By extension only. Embroidery: every extension pyembroidery reads in its `embroidery` category except `dat`, plus the known formats it cannot read (`art`, `emb`, `vip`, `vp4`, `csd`, `jan`, `pxf`, `ofm`). Image: `jpg`, `jpeg`, `png`, `gif`, `webp`, `bmp`. Instruction: `pdf`, `docx`, `doc`. Everything else, including SVG and TIFF, is `other`.
- **D-20 Grouping (builder point).** Embroidery files with the same stem key are one design. Stem key: file name without extension, trimmed, NFC, casefolded; a file named only by its extension uses its whole name. Only when such a group would hold a format twice is it split, because then the folders carry meaning (hoop sizes, variants). Folder key of one parent folder: its name casefolded, split at non-alphanumeric characters, stripped of tokens that are embroidery extensions, and rejoined; empty results are dropped. The group is split only by the folder keys that tell the doubled files apart, meaning keys that some but not all files of a doubled format sit under. Files that share these keys stay together, whatever other folders they sit in, and the design name gets that folder name without format words as its label (D-21). So `PES/A.pes`, `EXP/A.exp` and `Brother JEF/a.JEF` are one design, `10x10/leaf.pes` and `13x18/leaf.pes` are two, and `4x4/Brother/leaf.pes`, `4x4/Janome/leaf.jef`, `5x7/Brother/leaf.pes`, `5x7/Janome/leaf.jef` are two designs, `leaf (4x4)` and `leaf (5x7)`, with two files each. `PES 4x4` and `JEF 4x4` both give the label `4x4`. A group that still holds a format twice after the split stays one design and is flagged (D-22).
- **D-21 Design names.** The stem as written in the files (most frequent spelling). When two designs of a pattern would share a name, the last distinguishing folder name is appended in parentheses. Designs are listed in natural, case-insensitive order of their current name.
- **D-22 "Needs a look" rule.** A format is expected in a pattern when more than half of its designs have it. A design is flagged when it lacks an expected format or holds a format twice. Flags are computed from the current files on every read, so a correction clears them at once. A flagged design whose formats are exactly what one other flagged design lacks gets that design as `likely_match` (ties broken by the longest shared name ending). The strict majority keeps sets quiet where the large hoop sizes ship in fewer formats.
- **D-23 Checksums and duplicates.** SHA-256 of the ZIP (unique in `patterns`) and of every unpacked file. Same ZIP again: answered directly by the upload request with the existing pattern, no job, nothing stored. The check is not a queue step, which differs from the phone mock that shows it after "Reading designs"; doing it first avoids unpacking for nothing. Embroidery files that equal files of another pattern: computed live for the review page, the upload proceeds.
- **D-24 Preview source (builder point).** Per design, candidates in this order: formats that carry thread colors (`PES`, `VP3`, `JEF`, `HUS`, `XXX`, `PEC`, `SEW`, `SHV`, `PCS`), then the preferred format, then the rest alphabetically. The first candidate that reads and has thread colors wins, otherwise the first that reads. Size, stitch count and color count come from the same file. Color count is color changes plus one. A design with no readable file keeps its files and has no preview and no measurements.
- **D-25 Drawing previews.** pyembroidery's `write_png` behind one function, `render_stitch_preview`. The pattern is scaled so the longer side is at most 1200 px, the background stays transparent, colorless formats get a fixed eight-color palette so the result is deterministic. A benchmark test reports the time for a 20,000-stitch design; if the pure-Python writer is too slow on the target NAS, the function body can switch to Pillow line drawing without touching callers.
- **D-26 Photos.** Pillow writes the two WebP derivatives after applying EXIF orientation. Images above 60 megapixels and unreadable images get no derivative and are listed without picture. The app only ever serves derivatives inline; originals are downloads.
- **D-27 Cover default.** The first photo in path order, else the first stitch preview in design order, else none. The same rule applies again when the current cover disappears.
- **D-28 PDF and DOCX text (builder point).** pypdf and python-docx. Both are permissively licensed and run unchanged on arm64. PyMuPDF was ruled out for its AGPL license, pdfminer.six for speed. Caps: 50 MB per document, 50 pages, 200,000 characters. Old `.doc` files are stored and offered for download only.
- **D-29 PDF heading (builder point).** On page 1, text chunks are collected with their effective font size (`font_size` times the scale of the text and transformation matrices). Runs of equal size become candidates when they have 3 to 120 characters and at least two letters and are not a URL or an e-mail address. The largest candidate wins if it is larger than the page's most common size. Otherwise the metadata title is used unless it looks generated (ends in `.doc`, `.docx`, `.pdf` or `.indd`, starts with `Microsoft Word`, or is `untitled`). Otherwise there is no heading.
- **D-30 ZIP name cleanup (builder point).** Remove `.zip`, remove a trailing browser copy counter such as ` (1)`, turn `_`, `-`, `+` and `.` into spaces, collapse whitespace. A name that is all lowercase gets a capital at each word. Mixed and all-uppercase names stay as they are. An empty result falls back to the raw name, then to `Pattern`.
- **D-31 Title suggestion.** Heading of the first instruction PDF that has one (PDFs ordered by folder depth, then name), else the cleaned ZIP name. The pattern stores the suggestion, its source (`pdf_heading` or `zip_name`) and the source text, so the review page can say where the title came from.

### Processing and progress

- **D-32 Job queue (builder point: background processing).** Table `jobs` in SQLite and one daemon worker thread started in the FastAPI lifespan. One job at a time. Pattern rows are committed first, then files are moved into the pattern folder by an idempotent `finalize_pattern_folder`. At startup, interrupted jobs are recovered: without a pattern they restart from the staged ZIP, with a pattern they finish the move and continue with previews.
- **D-33 Progress transport (builder point): polling.** The browser asks `GET /api/uploads/{id}` every 500 ms while a job is active. Reasons: a job lasts seconds; state lives in SQLite, so one poll is one cheap read; polling survives reverse proxies that buffer event streams (common on Unraid setups) and phone browsers that suspend a tab and come back; a reload or a second device picks up the same job with no extra code. Server-sent events would need reconnect and replay logic for the same result.
- **D-34 Steps.** Keys in order: `uploading`, `unpacking`, `reading_designs`, `checking_duplicates`, `drawing_previews`, `ai_suggestions`. The last one exists only when AI is switched on. Each step has a state (`pending`, `active`, `done`, `skipped`, `failed`) and a small detail object with numbers. The progress panel has no row for `checking_duplicates`; matching files are reported on the review page. The row "Checking for duplicates" with "Same ZIP found" of the phone mock is drawn by the browser when the upload request answers `duplicate_zip`.
- **D-35 Stuck jobs.** Parsers run in the worker thread with the caps from D-14, D-26 and D-28. A job that runs longer than 15 minutes is marked failed with `timed_out`, its thread is abandoned and a fresh worker thread takes the next job. This stays inside the one-process rule.
- **D-58 When processing ends.** The corner panel on laptop and tablet, and the upload screen on the phone, switch to "Ready to review" with "Later" and "Review now". Nothing navigates on its own, because she may be in the middle of another edit. A job that fails after its pattern exists leaves the pattern in the library, marked to review.

### Review and corrections

- **D-36 Saving model.** Every edit on the review page is stored at once (fields after a 600 ms pause, file actions immediately). "Save to library" only changes the status from `to_review` to `saved`. "Finish later" only navigates away. "Discard upload" deletes the pattern with its files. The same editor serves saved patterns.
- **D-37 Corrections.** A file moves to another design of the same pattern or to "Other files" (`design_id` null). Only embroidery and other files can move; images and instructions stay in their sections. A design without files is deleted in the same transaction. Affected designs get their measurements and preview recomputed in the request. Deleting a file removes it from `files/` and never touches `original/`.
- **D-38 Mutation responses.** Every change to a pattern, a design or a file answers with the full, fresh `PatternDetail`. The page replaces its state with the answer.
- **D-59 Where a file is listed.** A file with a design belongs to that design. Without a design, images go to the gallery, instructions to the instructions, and everything else to "Other files", including an embroidery file she moved out of its design.
- **D-60 Large sets.** A pattern with more than 12 designs uses the compact list of the 26-design mocks in review. The detail page opens such a pattern in "Tiles" and smaller ones in "Details", and remembers her choice in the browser.
- **D-63 Editing a saved pattern.** `/patterns/[id]/edit` shows the review editor without the upload actions. Edits are stored at once, as in review.

### Library and search

- **D-39 Full-text search (builder point).** One FTS5 row per pattern with the columns `title`, `category`, `tags`, `design_names`, `notes`, `design_comments`, `pdf_text`, `docx_text`. Tokenizer `trigram remove_diacritics 1`, so a term matches anywhere inside a word ("blatter" finds "Herbstblätter"), without regard to case and diacritics. The row is rebuilt in application code by `reindex_pattern` after every change to those fields. Queries turn each word of three or more characters into a quoted term joined with `AND`. Trigram queries cannot match terms shorter than three characters, so those are matched with `LIKE` over the same table; with `remove_diacritics` that is a scan of the table, which is fine at the size of a household library and is measured in Task 11.4. For hits outside the title the response says where the match was found and gives the matching name or a snippet. Snippets are cut in Python around the first hit, because `snippet()` counts trigram tokens, not words.
- **D-40 Filters and order.** Status, one category, any number of tags (all must match). Sort: newest, oldest, title A to Z, title Z to A. Pages of 60, more loaded on scroll. The URL query string is the source of truth for the library view.
- **D-41 Categories and tags.** Names are unique without regard to case. Deleting a category leaves its patterns without one. A tag that no pattern uses any more is deleted.
- **D-57 Order of formats.** Wherever formats are listed, the preferred format comes first, then the order of the settings tiles (EXP, PES, JEF, DST, VP3, HUS, XXX, VIP), then the rest alphabetically. This reproduces the card texts of the mocks.
- **D-61 Search results.** They follow the selected sort; there is no separate relevance order. With a search term and no chosen view the list view is used, because only rows have room for the line that says where the term was found.
- **D-62 Hoop sizes.** The detail header names the hoops the designs fit ("in 10x10 and 13x18 cm"). Each design is assigned the smallest hoop of a fixed list that it fits in either orientation. Research on the right list is tracked in issue #1.

### Downloads

- **D-42 Downloads.** Single file, original ZIP, and all design files of one format as a ZIP built on request and named `<Title-With-Hyphens>_<FORMAT>.zip`. Everything is sent as an attachment with `X-Content-Type-Options: nosniff`, except PDFs, which have a second, inline route for the browser's viewer.
- **D-64 Per-format archive.** It holds every file of that format that belongs to a design, flat, under the file's own name; equal names get a counter. It is written to `/library/.hoopshelf/outgoing/`, sent and removed.

### Settings and access

- **D-43 Settings.** Key and JSON value rows in table `settings`. Defaults: preferred format `PES`, language `en`, no password, AI off. PES is the format most home machines read; the owner's install switches to EXP once in the settings. Tests and end-to-end specs that reproduce the mocks, which show EXP as the preferred format, set EXP first: the backend fixture `exp_preferred` and the Playwright helper `preferFormat(page, 'EXP')` in the global setup.
- **D-44 Password and sessions.** `HOOPSHELF_PASSWORD` wins and locks the setting. A password set in the UI is stored as an scrypt hash. Sessions are random tokens stored hashed in table `sessions`, valid 365 days and extended on use. Cookie: `HttpOnly`, `SameSite=Lax`, `Secure` when the request came over HTTPS. Changing or removing the password ends all other sessions. More than five wrong attempts per minute answer with 429.
- **D-45 Request hardening.** Every API request that changes state must carry the header `X-Hoopshelf-Request: 1`, which a foreign web page cannot send without a CORS preflight that the app never grants. This protects installs without a password from cross-site requests on the home network. SvelteKit writes a Content-Security-Policy meta tag that limits scripts, connections and images to the app's own origin.
- **D-46 Language.** A server-side setting, delivered by the public `GET /api/session`, so the sign-in page is already translated and phone and laptop agree.
- **D-65 Password changed outside the app.** At startup a fingerprint of the active password is compared with the stored one. When `HOOPSHELF_PASSWORD` was added, changed or removed, all sessions end.

### AI suggestions

- **D-47 Request.** A POST to the endpoint URL exactly as entered. `Authorization: Bearer <key>` only when a key is set. Body: the extra parameters from settings merged with `messages`. The system message asks for one JSON object with `title`, `category` and `tags`, tells the model to reuse the given categories and tags when they fit, and to answer in the UI language. The user message carries ZIP name, current title, file names (up to 200), instruction text (up to 6,000 characters), existing categories and tags, and up to four images as JPEG data URLs (photos first, then stitch previews, longest side 768 px).
  - *Recommended configuration (verified live in M10):* endpoint `https://inference.hetzner.com/v1/chat/completions`, extra parameters `{"model": "Qwen/Qwen4-35B-A3B", "reasoning_effort": "none"}`; `max_tokens` can be added to the extra parameters. Without `reasoning_effort` a reasoning model costs more per upload and can run into the 60 s limit; without `model` most services answer 400, which costs two requests per upload (the retry without images). To be documented where she enters it (M12 docs at the latest).
- **D-48 Degradation (builder point).** Timeouts: 10 s to connect, 60 s for each read, and 70 s for the whole request; an answer larger than 1 MiB is not read further and counts as not the expected JSON. If a request with images is refused with a 4xx other than 401, 403 or 429, it is sent once more without images. Unreachable host, timeout, error status or an answer that is not the expected JSON all end the same way: the step is marked failed, the pattern records an error code, the upload is complete and usable. No AI client object exists unless AI is enabled with an endpoint; a test fixture that blocks sockets proves that ingest makes no connection.
- **D-49 Suggestion state.** Stored per pattern as JSON: title, category and each tag with a state `pending`, `accepted` or `dismissed`, plus the previous value for undo, kept on the server only: the API does not return it. Accepting applies the value on the server. Suggestions that equal the current value are dropped. The request to the service always runs as a job of kind `ai_suggest`, queued by "Ask again" or handed on by an upload once its previews are drawn; the worker claims uploads before these jobs; when it fails, the suggestions already stored stay and only the error code is recorded.
- **D-50 API key.** Stored in the settings table in clear text, because it must be sent. The API never returns it, only whether one is set and its last four characters.

### Delivery

- **D-51 Image.** Multi-stage `Dockerfile` at the root. The Node stage runs on the build platform (`FROM --platform=$BUILDPLATFORM`), since its output is platform-neutral. The Python stages use `python:3.14-slim` and `uv sync --locked`. The entrypoint runs as root only long enough to fix ownership of the two volume roots and then drops to `PUID:PGID` with `setpriv`. Port 8080. Health check on `/api/health`.
- **D-52 CI (builder point).** One workflow, `.github/workflows/ci.yml`, on pull requests, pushes to `main` and tags `v*`. Jobs: `backend`, `frontend`, `api-types`, `e2e`, then `image`, which builds on every run, smoke-tests the amd64 image and pushes on `main` and on tags.
- **D-53 Tags (builder point: publishing).** Git tag `v1.2.3` gives `1.2.3`, `1.2` and `latest` (`1` too once the major is above zero). Pre-release tags give only their own version. `main` gives `edge`, a moving tag for people who want the newest build, and `sha-<short>`, a fixed tag per commit for pinning and rollback. Pull requests build but do not push.
- **D-54 Platforms.** `linux/amd64` and `linux/arm64` with QEMU. All Python dependencies are pure Python or ship aarch64 wheels (Pillow, lxml, pydantic-core), so arm64 adds build minutes but no work. The smoke test runs on amd64 only.
- **D-55 Package metadata.** `docker/metadata-action` supplies the OCI labels, including `org.opencontainers.image.source`, and the same values as index annotations for the multi-arch manifest. The `Dockerfile` also carries a static source label. Making the GHCR package public is a one-time manual step, listed under "Manual steps".
- **D-56 Dependency updates.** `.github/dependabot.yml` watches GitHub Actions, npm, uv and the Dockerfile.

## Repository layout

```
.github/
  dependabot.yml
  workflows/ci.yml
Dockerfile
.dockerignore
docker-compose.yml
docker/
  entrypoint.sh
  unraid/hoopshelf.xml
  unraid/hoopshelf.png
scripts/
  generate-api-types.sh
  smoke-test.sh
  e2e-server.sh
  check-release-files.sh
backend/
  pyproject.toml
  uv.lock
  .python-version
  src/hoopshelf/
    __init__.py            version
    main.py                create_app, lifespan, worker start
    config.py              Config from environment
    paths.py               every path under /data and /library
    api/                   routers, schemas, errors, dependencies, security middleware
    db/                    connection, migrations, one repository module per table group
    settings/              settings store, password, preferred format choices
    ingest/                zip names, limits, unpack, classify, grouping, needs_look,
                           duplicates, documents, titles, library folders, corrections,
                           pipeline, export
    previews/              embroidery reading and drawing, image derivatives, hoop sizes
    search/                FTS index and queries
    ai/                    prompt, client, suggestion state, job step
    jobs/                  worker thread (the queue table is handled in db/jobs.py)
  tests/
    conftest.py
    builders/              ZIP, embroidery, PDF, DOCX and image builders, sample scenarios
    api/ db/ ingest/ previews/ search/ ai/ jobs/ settings/
frontend/
  package.json
  package-lock.json
  .nvmrc
  vite.config.ts
  playwright.config.ts
  src/
    app.html
    app.css
    lib/
      styles/tokens.css
      i18n/                en.json, de.json, index.svelte.ts
      api/                 schema.d.ts (generated), client.ts, upload.ts
      stores/              session, upload, toasts
      format/              numbers, sizes, dimensions, dates
      components/          one file per component of the design file
      features/            screen-level compositions (upload, library, editor, detail, settings)
    routes/                see "Screens and routes"
  e2e/
docs/
  self-hosting.md
  development.md
  ui/screen-checklist.md
```

`jobs/` is the one package added to the decided list, because the queue serves ingest and AI jobs alike.

## Data model

**D-03 in detail.** `backend/src/hoopshelf/db/migrations/0001_initial.sql`:

```sql
CREATE TABLE settings (
  key   TEXT PRIMARY KEY,
  value TEXT NOT NULL
) STRICT;

CREATE TABLE sessions (
  token_hash   TEXT PRIMARY KEY,
  created_at   TEXT NOT NULL,
  last_seen_at TEXT NOT NULL,
  expires_at   TEXT NOT NULL
) STRICT;

CREATE TABLE categories (
  id   INTEGER PRIMARY KEY,
  name TEXT NOT NULL UNIQUE COLLATE NOCASE
) STRICT;

CREATE TABLE tags (
  id   INTEGER PRIMARY KEY,
  name TEXT NOT NULL UNIQUE COLLATE NOCASE
) STRICT;

CREATE TABLE patterns (
  id                      INTEGER PRIMARY KEY AUTOINCREMENT,
  title                   TEXT NOT NULL,
  status                  TEXT NOT NULL CHECK (status IN ('to_review', 'saved')),
  category_id             INTEGER REFERENCES categories(id) ON DELETE SET NULL,
  notes                   TEXT NOT NULL DEFAULT '',
  cover_image_id          INTEGER,
  folder_name             TEXT NOT NULL UNIQUE,
  zip_name                TEXT NOT NULL,
  zip_size_bytes          INTEGER NOT NULL,
  zip_sha256              TEXT NOT NULL UNIQUE,
  title_suggestion        TEXT NOT NULL,
  title_suggestion_source TEXT NOT NULL CHECK (title_suggestion_source IN ('pdf_heading', 'zip_name')),
  title_suggestion_detail TEXT NOT NULL,
  ai_state                TEXT,
  created_at              TEXT NOT NULL,
  updated_at              TEXT NOT NULL
) STRICT;

CREATE TABLE pattern_tags (
  pattern_id INTEGER NOT NULL REFERENCES patterns(id) ON DELETE CASCADE,
  tag_id     INTEGER NOT NULL REFERENCES tags(id) ON DELETE CASCADE,
  PRIMARY KEY (pattern_id, tag_id)
) STRICT, WITHOUT ROWID;

CREATE TABLE designs (
  id                     INTEGER PRIMARY KEY,
  pattern_id             INTEGER NOT NULL REFERENCES patterns(id) ON DELETE CASCADE,
  name                   TEXT NOT NULL,
  comment                TEXT NOT NULL DEFAULT '',
  width_mm               REAL,
  height_mm              REAL,
  stitch_count           INTEGER,
  color_count            INTEGER,
  preview_source_file_id INTEGER
) STRICT;

CREATE TABLE files (
  id             INTEGER PRIMARY KEY,
  pattern_id     INTEGER NOT NULL REFERENCES patterns(id) ON DELETE CASCADE,
  design_id      INTEGER REFERENCES designs(id) ON DELETE SET NULL,
  kind           TEXT NOT NULL CHECK (kind IN ('embroidery', 'image', 'instruction', 'other')),
  format         TEXT,
  name           TEXT NOT NULL,
  original_path  TEXT NOT NULL,
  stored_path    TEXT NOT NULL,
  size_bytes     INTEGER NOT NULL,
  sha256         TEXT NOT NULL,
  extracted_text TEXT,
  heading        TEXT,
  page_count     INTEGER
) STRICT;

CREATE INDEX files_by_pattern ON files(pattern_id);
CREATE INDEX files_by_sha256 ON files(sha256);
CREATE INDEX designs_by_pattern ON designs(pattern_id);

CREATE TABLE images (
  id         INTEGER PRIMARY KEY,
  pattern_id INTEGER NOT NULL REFERENCES patterns(id) ON DELETE CASCADE,
  kind       TEXT NOT NULL CHECK (kind IN ('photo', 'stitch')),
  file_id    INTEGER REFERENCES files(id) ON DELETE CASCADE,
  design_id  INTEGER REFERENCES designs(id) ON DELETE CASCADE,
  version    INTEGER NOT NULL DEFAULT 1,
  CHECK ((kind = 'photo') = (file_id IS NOT NULL)),
  CHECK ((kind = 'stitch') = (design_id IS NOT NULL))
) STRICT;

CREATE TABLE jobs (
  id          TEXT PRIMARY KEY,
  kind        TEXT NOT NULL CHECK (kind IN ('ingest', 'ai_suggest')),
  state       TEXT NOT NULL CHECK (state IN ('queued', 'running', 'done', 'failed')),
  filename    TEXT,
  size_bytes  INTEGER,
  zip_sha256  TEXT,
  steps       TEXT NOT NULL,
  pattern_id  INTEGER REFERENCES patterns(id) ON DELETE SET NULL,
  result      TEXT,
  error       TEXT,
  created_at  TEXT NOT NULL,
  started_at  TEXT,
  finished_at TEXT
) STRICT;

CREATE VIRTUAL TABLE pattern_search USING fts5(
  title, category, tags, design_names, notes, design_comments, pdf_text, docx_text,
  tokenize = "trigram remove_diacritics 1"
);
```

Notes that the DDL does not show: `pattern_search.rowid` is the pattern id. `patterns.id` uses `AUTOINCREMENT` so an id is never reused and folder suffixes stay unique. `files.format` is the upper-case extension of embroidery files. `files.stored_path` is relative to the pattern's `files/` folder. `images.version` goes up when a derivative is redrawn and is part of the image URL. Timestamps are ISO 8601 in UTC. "Needs a look" and duplicate matches are not stored.

**Storage layout (D-08, D-09).**

```
/library/
  .hoopshelf/incoming/<job_id>.zip.part     upload in flight
  .hoopshelf/incoming/<job_id>.zip          uploaded, waiting for the worker
  .hoopshelf/incoming/<job_id>/             unpacked, not yet attached to a pattern
  Autumn Leaves Set (12)/
    original/Herbstblaetter_2026.zip
    files/HB_eiche_100.exp
    files/PES/HB_eiche_100.pes
    files/Herbst_Anleitung.pdf
/data/
  hoopshelf.db
  previews/12/image-87-thumb.webp
  previews/12/image-87-full.webp
```

## API

All routes live under `/api` and speak JSON unless noted. Errors have one shape, `{"error": {"code": "...", "params": {...}}}`, and the frontend turns `code` into text.

| Method and path | Purpose | Milestone |
| --- | --- | --- |
| `GET /api/health` | `{status, version}`. Always open. | M1 |
| `GET /api/session` | `{password_required, signed_in, password_source, language, version}`. Always open. | M2, M9 |
| `POST /api/session` | Sign in with `{password}`. Sets the cookie. | M9 |
| `GET /api/library/summary` | `{pattern_count, design_count, to_review_count}` | M2, M5 |
| `POST /api/uploads?filename=` | Raw ZIP body. Answers `{outcome: "accepted", job}` or `{outcome: "duplicate_zip", existing}`. | M5 |
| `GET /api/uploads` | Queued and running jobs. | M5 |
| `GET /api/uploads/{job_id}` | One job with its steps. | M5 |
| `GET /api/patterns` | List with `q`, `status`, `category_id`, `tag` (repeatable), `sort`, `limit`, `offset`. Answers `{items, total}`. | M5, M7 |
| `GET /api/patterns/{id}` | `PatternDetail` | M6 |
| `PATCH /api/patterns/{id}` | `title`, `category_id`, `tags`, `notes`, `cover_image_id`, `status: "saved"` | M6 |
| `DELETE /api/patterns/{id}` | Delete with all files. Also "Discard upload". | M6 |
| `PATCH /api/designs/{id}` | `name`, `comment` | M6 |
| `PATCH /api/files/{id}` | `design_id` (number or null) | M6 |
| `DELETE /api/files/{id}` | Delete one file. | M6 |
| `GET /api/images/{id}/thumb`, `/full` | WebP derivative. | M5 |
| `GET /api/categories`, `POST`, `PATCH /{id}`, `DELETE /{id}` | Categories with pattern counts. | M6 |
| `GET /api/tags?q=` | Tag suggestions. | M6 |
| `GET /api/files/{id}/download` | Attachment. | M6 |
| `GET /api/files/{id}/view` | Inline, PDFs only. | M6 |
| `GET /api/patterns/{id}/original` | The original ZIP. | M8 |
| `GET /api/patterns/{id}/download?format=` | All design files of one format as a ZIP. | M8 |
| `GET /api/settings`, `PATCH /api/settings` | Preferred format, language, AI fields. | M9, M10 |
| `PUT /api/settings/password`, `DELETE` | Set or remove the password. 409 when locked by the environment. | M9 |
| `POST /api/settings/ai/test` | `{ok, latency_ms, error_code}` | M10 |
| `PUT /api/patterns/{id}/suggestions/title`, `/category`, `/tags/{tag}`, `/tags` | `{state}` to accept, dismiss or undo. | M10 |
| `POST /api/patterns/{id}/suggestions` | Ask the AI again. Answers with a job. | M10 |

Shapes the frontend relies on (Pydantic models in `backend/src/hoopshelf/api/schemas.py`, mirrored by the generated types):

```
PatternSummary   id, title, status, category {id, name} | null, tags [str], design_count,
                 cover {id, kind, thumb_url} | null, formats [str], preferred_format,
                 has_preferred_format, created_at, match {field, text} | null
PatternDetail    PatternSummary fields plus notes, zip_name, file_count,
                 title_suggestion {value, source, detail}, images [ImageOut], designs [DesignOut],
                 instructions [InstructionOut], other_files [FileOut], needs_look_count,
                 duplicate_matches [DuplicateMatch], hoop_sizes [str],
                 downloads [{format, file_count, total_bytes, is_preferred}],
                 ai {status, error_code, title, category, tags} | null
DesignOut        id, name, comment, width_mm, height_mm, stitch_count, color_count, image_id | null,
                 thumb_url | null, files [FileOut], formats [str], missing_formats [str],
                 duplicate_formats [str], needs_look, likely_match_design_id | null
FileOut          id, name, format | null, kind, size_bytes, is_preferred, download_url
ImageOut         id, kind ("photo" | "stitch"), design_id | null, file_id | null, thumb_url, full_url, is_cover
InstructionOut   FileOut fields plus document_type ("pdf" | "docx" | "doc"), heading | null, page_count | null, view_url | null
DuplicateMatch   pattern PatternSummary, files [{file_id, design_id, design_name, format}]
JobOut           id, kind, state, filename, size_bytes, steps [{key, state, detail}], pattern_id | null,
                 result {title, design_count, format_count, has_duplicate_files} | null, error {code, params} | null
```

## Screens and routes

| Route | Screens in `docs/ui/hoopshelf.pen`, page "Flows" | Notes |
| --- | --- | --- |
| `/` | 1 "Empty: Laptop / Tablet / Phone", 6 "Library: Laptop / Tablet / Phone", "Search Results: Laptop, list", 2 "Upload 1 to 3", 4 "Duplicate (a)" | Query string holds `q`, `status`, `category`, `tag`, `sort`, `view`. |
| `/to-review` | Top bar and tab bar entry "To review" with count | The library view with the status fixed. |
| `/upload` | 5 "Phone 1 to 4", 4 "Duplicate (a): Phone" | Phone only. On laptop and tablet the Upload button opens the file picker and progress shows in a corner panel. |
| `/patterns/[id]` | 7 and 8 "Detail: Laptop (Autumn Leaves Set)", "Detail: Laptop (School Alphabet, 26 designs)", "Detail: Tablet", "Detail: Phone", "Delete: Laptop dialog", "Delete: Phone sheet" | A pattern still to review redirects to its review page. |
| `/patterns/[id]/review` | 3 "Review: Laptop (no AI)", "(AI suggestions on)", "Review: Tablet", "Review: Phone (details)", "(designs, file menu)", "Review: Laptop (26 designs)", "Review: Phone (26 designs)", "(26 designs, move file)", 4 "Duplicate (b)" laptop and phone | |
| `/patterns/[id]/edit` | Not drawn. Reuses the review layout. | See open question 3. |
| `/settings/[[section]]` | 9 "Settings: Laptop", "Settings: Phone", "Settings: Laptop (delete category)", "Settings: Phone: Categories", "(rename category)", "(delete category)" | Laptop and tablet show all sections on one page. The phone shows a list and one section per page. |
| `/sign-in` | 10 "Sign in: Laptop / Tablet / Phone (wrong password)" | Only reachable when a password is active. |

**Component inventory** (page "Design System", each becomes `frontend/src/lib/components/<Name>.svelte`):

| Component | Variants and props taken from the design file |
| --- | --- |
| `Logo`, `IconButton`, `TagChip`, `StitchPreview`, `SkeletonCard`, `EmptyState`, `Toast`, `Dialog`, `BottomSheet`, `ActionMenu`, `DocumentPreview`, `PatternLink`, `GalleryMoreTile`, `CategoryRow`, `StickyActionBar` | none |
| `Button` | `type`: primary, secondary, ghost, danger. `size`: md, sm. `loading` (design: "Button Loading"). |
| `Badge` | `tone`: neutral, accent, review, success, warning, danger, info |
| `FormatPill` | `preferred` |
| `Field`, `Textarea`, `Combobox`, `TagInput` | Field kinds text, search, password. Textarea has a monospace option for JSON. Combobox creates an option inline (design: "Combobox Open"). |
| `SuggestionField` | value, accept, dismiss |
| `PatternCard`, `PatternRow` | cover, title, category, design count, preferred format marker, "To review" badge, search match line on the row |
| `DesignItem`, `FileRow` | preview, name, measurements, comment, files with preferred format first |
| `DesignListRow`, `FileChip`, `FilterChip`, `DesignPicker` | Large sets. FileChip `state`: default, preferred, flagged, missing, open. FilterChip `active`. |
| `GalleryThumb` | `kind`: photo, stitch (design: "Gallery Thumb" and "Gallery Thumb Stitch"), "Set as cover" |
| `Dropzone`, `ProgressStep`, `UploadProgressPanel`, `UploadReadyPanel` | ProgressStep `state`: done, active, pending |
| `Banner` | `tone`: info, warning, danger, success |
| `TopBar`, `PhoneHeader`, `PhonePageHeader`, `PhoneTabBar`, `FilterBar` | navigation |
| `Toggle` | `on` |

**UI states the API has to carry**, each seen in the design file:

- Upload steps with numbers: "27 files found", "6 designs in 4 formats", "4 of 6 designs", "Waiting".
- Outcome "same ZIP": title, category, design count and upload date of the existing pattern.
- Outcome "ready": title, "6 designs · 4 formats".
- Status "To review" with a library-wide count for the navigation.
- Per card: formats, whether the preferred format is included ("EXP" with "+ PES, JEF, DST", or "No EXP" with "PES, JEF, HUS").
- Per design: missing formats ("PES missing"), a lone format ("Only PES"), the likely partner design, measurements, stitch and color counts.
- Per pattern in review: where the title came from, files matching another pattern grouped by that pattern, number of designs that need a look.
- AI: suggested title, category and tags, each pending, accepted or dismissed, and whether AI is on at all.
- Settings: password locked by the environment variable, AI key present without revealing it, connection test result with latency.
- Search: where a match was found (design name, tag, PDF text) with the name or a snippet.

---

## M1: Walking skeleton and delivery pipeline

**Goal:** A container built by CI and published to GHCR that serves a one-screen Svelte app from FastAPI. Every later milestone ships through this pipeline.

**Settles:** D-01, D-02, D-06, D-51, D-52, D-53, D-54, D-55, D-56.

### Task 1.1: Backend skeleton with a health endpoint

**Files:**
- Create: `.gitignore`, `backend/pyproject.toml`, `backend/.python-version` (`3.14`), `backend/uv.lock`
- Create: `backend/src/hoopshelf/__init__.py`, `backend/src/hoopshelf/config.py`, `backend/src/hoopshelf/main.py`, `backend/src/hoopshelf/api/__init__.py`, `backend/src/hoopshelf/api/health.py`
- Test: `backend/tests/conftest.py`, `backend/tests/test_config.py`, `backend/tests/api/test_health.py`

**Interfaces:**
- Produces: `hoopshelf.__version__: str` (environment variable `HOOPSHELF_VERSION` if set, else the package metadata version).
- Produces: `Config` (frozen dataclass: `data_dir: Path`, `library_dir: Path`, `frontend_dir: Path | None`, `password: str | None`, `max_upload_bytes: int`) and `load_config(env: Mapping[str, str]) -> Config`. Variables: `HOOPSHELF_DATA_DIR` (default `/data`), `HOOPSHELF_LIBRARY_DIR` (default `/library`), `HOOPSHELF_FRONTEND_DIR` (default unset), `HOOPSHELF_PASSWORD` (empty means none), `HOOPSHELF_MAX_UPLOAD_MB` (default `512`).
- Produces: `create_app(config: Config) -> FastAPI` and `create_default_app() -> FastAPI` (reads `os.environ`), used by `uvicorn hoopshelf.main:create_default_app --factory`.
- Produces: pytest fixtures `config` (directories under `tmp_path`) and `client` (`TestClient(create_app(config))`).

- [ ] **Step 1: Scaffold the package.** Run `uv init --package --name hoopshelf --python 3.14 backend`, then in `backend/`: `uv add "fastapi>=0.168,<0.169" "uvicorn>=0.58"` and `uv add --dev pytest httpx ruff`. Keep the `[build-system]` block uv generates. Add to `pyproject.toml`:

```toml
[tool.pytest.ini_options]
testpaths = ["tests"]
pythonpath = ["."]
markers = ["slow: long-running checks"]

[tool.ruff]
line-length = 100
```

- [ ] **Step 2: Write the failing tests.**

```python
def test_defaults():
    config = load_config({})
    assert config.data_dir == Path("/data")
    assert config.library_dir == Path("/library")
    assert config.frontend_dir is None
    assert config.password is None
    assert config.max_upload_bytes == 512 * 1024 * 1024


def test_empty_password_means_no_password():
    assert load_config({"HOOPSHELF_PASSWORD": ""}).password is None


def test_health_reports_ok_and_version(client):
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "version": hoopshelf.__version__}
```

- [ ] **Step 3: Run `uv run pytest`.** Expected: FAIL, `load_config` and `create_app` do not exist.
- [ ] **Step 4: Implement** `config.py`, `main.py` and the `health` router (prefix `/api`, operation id `get_health`, response model `HealthOut`).
- [ ] **Step 5: Run `uv run pytest && uv run ruff check . && uv run ruff format --check .`.** Expected: 3 passed, no lint findings.
- [ ] **Step 6: Commit.** `git commit -m "Add backend service skeleton with health endpoint"`

### Task 1.2: Frontend skeleton as a single-page app

**Files:**
- Create: `frontend/` via the Svelte CLI, then `frontend/.nvmrc` (`26`)
- Modify: `frontend/vite.config.ts`, `frontend/package.json` (scripts)
- Create: `frontend/src/routes/+layout.ts`, `frontend/src/routes/+layout.svelte`, `frontend/src/routes/+page.svelte`
- Test: `frontend/src/routes/page.svelte.test.ts`

**Interfaces:**
- Produces: `npm run build` writes the static app to `frontend/build/` with `index.html` as the fallback page.
- Produces: npm scripts `dev`, `build`, `check`, `lint`, `format`, `test:unit`, `test:e2e`.

- [ ] **Step 1: Scaffold.** `npx sv create frontend --template minimal --types ts --add prettier eslint vitest playwright --install npm`, then `npm install -D @sveltejs/adapter-static` in `frontend/`. Delete the generated demo tests and the default adapter import.
- [ ] **Step 2: Configure SPA mode.** In `vite.config.ts` keep what the Vitest add-on wrote and set the plugin options and the dev proxy:

```ts
import adapter from '@sveltejs/adapter-static';
import { sveltekit } from '@sveltejs/kit/vite';
import { defineConfig } from 'vite';

export default defineConfig({
	plugins: [
		sveltekit({
			adapter: adapter({ fallback: 'index.html' })
		})
	],
	server: {
		proxy: { '/api': 'http://127.0.0.1:8000' }
	}
});
```

`src/routes/+layout.ts`:

```ts
export const ssr = false;
export const prerender = false;
```

- [ ] **Step 3: Write the failing component test.** `page.svelte.test.ts` renders `+page.svelte` and expects a level-1 heading with the text `Hoopshelf`.
- [ ] **Step 4: Run `npm run test:unit -- --run`.** Expected: FAIL, the page has no heading yet.
- [ ] **Step 5: Implement** `+page.svelte`: heading `Hoopshelf` and the backend version read from `/api/health` with `fetch`.
- [ ] **Step 6: Run `npm run test:unit -- --run && npm run check && npm run lint && npm run build`.** Expected: all pass and `frontend/build/index.html` exists.
- [ ] **Step 7: Commit.** `git commit -m "Add single-page frontend skeleton"`

### Task 1.3: FastAPI serves the built app

**Files:**
- Modify: `backend/src/hoopshelf/main.py`
- Test: `backend/tests/api/test_frontend.py`
- Create: `scripts/e2e-server.sh`, `frontend/e2e/shell.spec.ts`; Modify: `frontend/playwright.config.ts`

**Interfaces:**
- Consumes: `Config.frontend_dir`.
- Produces: when `frontend_dir` exists, `create_app` calls `app.frontend("/", directory=config.frontend_dir, fallback="index.html")` after all API routers and registers `/api/{rest:path}` for every method, answering 404 with `{"error": {"code": "not_found", "params": {}}}`.
- Produces: `scripts/e2e-server.sh [PORT]` starts uvicorn on `127.0.0.1:PORT` (default 8099) with fresh temp directories for data and library and `HOOPSHELF_FRONTEND_DIR=frontend/build`. It passes through any `HOOPSHELF_*` variables it finds. Playwright's `webServer` uses it and waits for `/api/health`; `use.baseURL` is `http://127.0.0.1:8099`.

- [ ] **Step 1: Write the failing tests** with a temp `frontend_dir` holding `index.html` (`<title>shell</title>`) and `_app/app.js`:

```python
def test_root_serves_the_app(frontend_client):
    assert "shell" in frontend_client.get("/", headers={"accept": "text/html"}).text


def test_client_route_falls_back_to_the_app(frontend_client):
    response = frontend_client.get("/patterns/12/review", headers={"accept": "text/html"})
    assert response.status_code == 200
    assert "shell" in response.text


def test_missing_asset_is_not_the_app(frontend_client):
    assert frontend_client.get("/_app/missing.js").status_code == 404


def test_unknown_api_path_is_a_json_404(frontend_client):
    response = frontend_client.get("/api/nope", headers={"accept": "text/html"})
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "not_found"
```

- [ ] **Step 2: Run them.** Expected: FAIL, `/` answers 404.
- [ ] **Step 3: Implement** the frontend mount and the API catch-all.
- [ ] **Step 4: Run `uv run pytest`.** Expected: PASS.
- [ ] **Step 5: Add the end-to-end spec** `shell.spec.ts`: opening `/` shows the heading `Hoopshelf` and a version; opening `/patterns/1` directly also shows the app (fallback works in the real server). Run `npm run build && npm run test:e2e`. Expected: 2 passed.
- [ ] **Step 6: Commit.** `git commit -m "Serve the frontend build from the backend with client route fallback"`

### Task 1.4: Generated API types with a freshness check

**Files:**
- Create: `backend/src/hoopshelf/api/openapi.py`, `scripts/generate-api-types.sh`
- Create: `frontend/src/lib/api/schema.d.ts` (generated), `frontend/src/lib/api/client.ts`
- Modify: `frontend/package.json`, `frontend/src/routes/+page.svelte`
- Test: `backend/tests/api/test_openapi.py`

**Interfaces:**
- Produces: `python -m hoopshelf.api.openapi` prints the OpenAPI document as JSON with sorted keys. It builds the app from a config with temp directories and no frontend.
- Produces: `scripts/generate-api-types.sh [--check]` writes the schema to a temp file with `uv run --project backend python -m hoopshelf.api.openapi` and runs `npm --prefix frontend exec -- openapi-typescript <temp> -o frontend/src/lib/api/schema.d.ts`, passing `--check` through.
- Produces: `api` in `client.ts`, `createClient<paths>({ baseUrl: '' })` from openapi-fetch.
- Rule for all later tasks: every route sets an explicit `operation_id` and a response model, and after any API change the types are regenerated in the same commit.

- [ ] **Step 1: Write the failing test.**

```python
def test_schema_is_stable_and_lists_health():
    first = render_openapi_json()
    assert first == render_openapi_json()
    assert "/api/health" in json.loads(first)["paths"]
```

- [ ] **Step 2: Run it.** Expected: FAIL, `render_openapi_json` does not exist.
- [ ] **Step 3: Implement** `render_openapi_json() -> str` and the `__main__` guard, then the script. `npm install -D openapi-typescript` and `npm install openapi-fetch` in `frontend/`. Generate the types and use `api.GET('/api/health')` on the page.
- [ ] **Step 4: Verify.** `scripts/generate-api-types.sh --check` exits 0. Add a throwaway route, run it again, expect a non-zero exit, remove the route.
- [ ] **Step 5: Commit.** `git commit -m "Generate typed API client from the backend schema"`

### Task 1.5: Image, entrypoint and compose file

**Files:**
- Create: `Dockerfile`, `.dockerignore`, `docker/entrypoint.sh`, `docker-compose.yml`, `scripts/smoke-test.sh`

**Interfaces:**
- Produces: image stages `frontend` (`FROM --platform=$BUILDPLATFORM node:26-slim`, `npm ci`, `npm run build`), `backend` (`python:3.14-slim` with the uv binary copied from `ghcr.io/astral-sh/uv`, `UV_COMPILE_BYTECODE=1`, `UV_LINK_MODE=copy`, `UV_PYTHON_DOWNLOADS=0`, `UV_NO_DEV=1`, first `uv sync --locked --no-install-project`, then `uv sync --locked --no-editable`), `runtime` (`python:3.14-slim` with `/app/.venv` and `/app/frontend`).
- Produces: runtime environment `HOOPSHELF_DATA_DIR=/data`, `HOOPSHELF_LIBRARY_DIR=/library`, `HOOPSHELF_FRONTEND_DIR=/app/frontend`, `PUID=99`, `PGID=100`, `PYTHONUNBUFFERED=1`; build argument `HOOPSHELF_VERSION` (default `0.0.0-dev`) exported as an environment variable; `VOLUME ["/data", "/library"]`; `EXPOSE 8080`; `LABEL org.opencontainers.image.source="https://github.com/JonasDoebertin/hoopshelf"`; a `HEALTHCHECK` that requests `http://127.0.0.1:8080/api/health` with Python's `urllib`; `CMD ["uvicorn", "hoopshelf.main:create_default_app", "--factory", "--host", "0.0.0.0", "--port", "8080"]`.
- Produces: `scripts/smoke-test.sh IMAGE`, used locally and in CI.

- [ ] **Step 1: Write the smoke test first.** It starts `IMAGE` with two temp folders mounted and `PUID=1234 PGID=2345`, waits up to 30 s for `/api/health`, then asserts: health answers `ok`; `GET /` returns HTML containing `Hoopshelf`; `GET /patterns/1` with `Accept: text/html` returns 200; `docker exec <id> id -u` prints `1234` and `id -g` prints `2345`; `/data/hoopshelf.db` does not need to exist yet, but `/data` is owned by `1234:2345`. It always removes the container. A second run starts the image with `--user 1234:2345` and expects the same health answer.
- [ ] **Step 2: Run `scripts/smoke-test.sh hoopshelf:local`.** Expected: FAIL, no such image.
- [ ] **Step 3: Write the entrypoint.**

```sh
#!/bin/sh
set -eu

if [ "$(id -u)" != "0" ]; then
  exec "$@"
fi

PUID="${PUID:-99}"
PGID="${PGID:-100}"

mkdir -p /data /library
chown "$PUID:$PGID" /library
chown -R "$PUID:$PGID" /data

exec setpriv --reuid "$PUID" --regid "$PGID" --clear-groups "$@"
```

`/library` is not walked recursively, so a large library does not slow down every start.

- [ ] **Step 4: Write the `Dockerfile`, `.dockerignore`** (excludes `.git`, `node_modules`, `build`, `.venv`, `docs`, test folders) **and the compose file.**

```yaml
services:
  hoopshelf:
    image: ghcr.io/jonasdoebertin/hoopshelf:latest
    container_name: hoopshelf
    restart: unless-stopped
    ports:
      - "8080:8080"
    environment:
      PUID: "99"
      PGID: "100"
      HOOPSHELF_PASSWORD: ""
    volumes:
      - ./data:/data
      - ./library:/library
```

- [ ] **Step 5: Run `docker build -t hoopshelf:local . && scripts/smoke-test.sh hoopshelf:local`.** Expected: every assertion passes.
- [ ] **Step 6: Commit.** `git commit -m "Package the app as a single image with configurable runtime user"`

### Task 1.6: CI workflow with GHCR publishing

**Files:**
- Create: `.github/workflows/ci.yml`, `.github/dependabot.yml`

**Interfaces:**
- Consumes: every command from the table in "How to read this plan".
- Produces: image tags as in D-53 on `ghcr.io/jonasdoebertin/hoopshelf`.

- [ ] **Step 1: Write the workflow.**

```yaml
name: CI

on:
  pull_request:
  push:
    branches: [main]
    tags: ["v*"]

permissions:
  contents: read

concurrency:
  group: ci-${{ github.ref }}
  cancel-in-progress: ${{ github.event_name == 'pull_request' }}

env:
  IMAGE: ghcr.io/jonasdoebertin/hoopshelf

jobs:
  backend:
    runs-on: ubuntu-latest
    defaults:
      run:
        working-directory: backend
    steps:
      - uses: actions/checkout@v7
      - uses: astral-sh/setup-uv@1db35dd8eee11c5894872e0b383ae6c406cf738d # v10.4.0
        with:
          enable-cache: true
      - run: uv sync --locked
      - run: uv run ruff check .
      - run: uv run ruff format --check .
      - run: uv run pytest

  frontend:
    runs-on: ubuntu-latest
    defaults:
      run:
        working-directory: frontend
    steps:
      - uses: actions/checkout@v7
      - uses: actions/setup-node@v7
        with:
          node-version-file: frontend/.nvmrc
          cache: npm
          cache-dependency-path: frontend/package-lock.json
      - run: npm ci
      - run: npm run lint
      - run: npm run check
      - run: npx playwright install --with-deps chromium
      - run: npm run test:unit -- --run
      - run: npm run build

  api-types:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v7
      - uses: astral-sh/setup-uv@1db35dd8eee11c5894872e0b383ae6c406cf738d # v10.4.0
        with:
          enable-cache: true
      - uses: actions/setup-node@v7
        with:
          node-version-file: frontend/.nvmrc
          cache: npm
          cache-dependency-path: frontend/package-lock.json
      - run: npm ci
        working-directory: frontend
      - run: scripts/generate-api-types.sh --check

  e2e:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v7
      - uses: astral-sh/setup-uv@1db35dd8eee11c5894872e0b383ae6c406cf738d # v10.4.0
        with:
          enable-cache: true
      - uses: actions/setup-node@v7
        with:
          node-version-file: frontend/.nvmrc
          cache: npm
          cache-dependency-path: frontend/package-lock.json
      - run: uv sync --locked
        working-directory: backend
      - run: npm ci
        working-directory: frontend
      - run: npx playwright install --with-deps chromium
        working-directory: frontend
      - run: npm run build
        working-directory: frontend
      - run: npm run test:e2e
        working-directory: frontend

  image:
    needs: [backend, frontend, api-types, e2e]
    runs-on: ubuntu-latest
    permissions:
      contents: read
      packages: write
    steps:
      - uses: actions/checkout@v7
      - uses: docker/setup-qemu-action@v4
      - uses: docker/setup-buildx-action@v4
      - id: meta
        uses: docker/metadata-action@v6
        env:
          DOCKER_METADATA_ANNOTATIONS_LEVELS: manifest,index
        with:
          images: ${{ env.IMAGE }}
          tags: |
            type=semver,pattern={{version}}
            type=semver,pattern={{major}}.{{minor}}
            type=semver,pattern={{major}},enable=${{ !startsWith(github.ref, 'refs/tags/v0.') }}
            type=edge,branch=main
            type=sha,prefix=sha-,enable=${{ github.ref == 'refs/heads/main' }}
            type=ref,event=pr
          labels: |
            org.opencontainers.image.title=Hoopshelf
            org.opencontainers.image.description=Self-hosted library for machine embroidery patterns
      - name: Build the amd64 image for the smoke test
        uses: docker/build-push-action@v7
        with:
          context: .
          load: true
          tags: hoopshelf:ci
          build-args: HOOPSHELF_VERSION=${{ steps.meta.outputs.version }}
          cache-from: type=gha
          cache-to: type=gha,mode=max
      - run: scripts/smoke-test.sh hoopshelf:ci
      - if: github.event_name != 'pull_request'
        uses: docker/login-action@v4
        with:
          registry: ghcr.io
          username: ${{ github.actor }}
          password: ${{ secrets.GITHUB_TOKEN }}
      - name: Build and push amd64 and arm64
        if: github.event_name != 'pull_request'
        uses: docker/build-push-action@v7
        with:
          context: .
          platforms: linux/amd64,linux/arm64
          push: true
          tags: ${{ steps.meta.outputs.tags }}
          labels: ${{ steps.meta.outputs.labels }}
          annotations: ${{ steps.meta.outputs.annotations }}
          build-args: HOOPSHELF_VERSION=${{ steps.meta.outputs.version }}
          cache-from: type=gha
          cache-to: type=gha,mode=max
```

`flavor: latest=auto` is the default of the metadata action: `latest` is set for stable semver tags only. The image name is lowercase because GHCR requires it. The source label and annotation link the package to the repository.

- [ ] **Step 2: Write `dependabot.yml`** with weekly updates for `github-actions` (`/`), `npm` (`/frontend`), `uv` (`/backend`) and `docker` (`/`).
- [ ] **Step 3: Open the milestone pull request.** Expected: jobs `backend`, `frontend`, `api-types`, `e2e` and `image` are green, and `image` shows the smoke test but no push.
- [ ] **Step 4: After the merge to `main`, check the registry.** `docker buildx imagetools inspect ghcr.io/jonasdoebertin/hoopshelf:edge` lists `linux/amd64` and `linux/arm64`, and a `sha-<short>` tag exists for the merge commit. The same command with `--raw` shows `org.opencontainers.image.source` among the annotations of the index; if it is missing, the package page on GitHub does not link to the repository and the annotation setup needs a second look. Then do the manual step "Make the package public".
- [ ] **Step 5: Commit** (part of the pull request). `git commit -m "Build, test and publish the image on every change"`

**M1 verification:** `docker compose up -d` with the published `edge` image, then `curl -s localhost:8080/api/health` answers `{"status":"ok","version":"edge"}` or the commit version, and the browser shows the heading at `http://localhost:8080/` and at `http://localhost:8080/patterns/1`.

---

## M2: Foundations

**Goal:** The backend has its storage, schema and request rules; the frontend has tokens, fonts, translations, base components and the app shell. The running app shows the empty library (flow 1) in English and German on phone, tablet and laptop.

**Settles:** D-03, D-04, D-05, D-08, D-09, D-43, D-45 (request header, CSP), D-46.

### Task 2.1: Paths and startup directories

**Files:**
- Create: `backend/src/hoopshelf/paths.py`; Modify: `backend/src/hoopshelf/main.py`
- Test: `backend/tests/test_paths.py`

**Interfaces:**
- Produces: `Paths(config)` with `db_file`, `previews_dir`, `incoming_dir`, and methods `pattern_dir(folder_name: str) -> Path`, `pattern_files_dir(folder_name)`, `pattern_original_dir(folder_name)`, `pattern_previews_dir(pattern_id: int)`, `incoming_part(job_id: str)`, `incoming_zip(job_id)`, `incoming_unpack_dir(job_id)`, `ensure_directories() -> None`.

- [ ] **Step 1: Write failing tests.** `Paths(config).db_file == data_dir / "hoopshelf.db"`; `incoming_dir == library_dir / ".hoopshelf" / "incoming"`; `pattern_original_dir("Fox (3)") == library_dir / "Fox (3)" / "original"`; `pattern_previews_dir(3) == data_dir / "previews" / "3"`; `ensure_directories()` creates `previews_dir` and `incoming_dir` and can run twice.
- [ ] **Step 2: Run.** Expected: FAIL, module missing.
- [ ] **Step 3: Implement** and call `ensure_directories()` in the app lifespan.
- [ ] **Step 4: Run `uv run pytest`.** Expected: PASS.
- [ ] **Step 5: Commit.** `git commit -m "Define the storage layout of both volumes"`

### Task 2.2: SQLite connection, migrations and schema

**Files:**
- Create: `backend/src/hoopshelf/db/__init__.py`, `db/connection.py`, `db/migrate.py`, `db/migrations/0001_initial.sql` (the DDL from "Data model")
- Test: `backend/tests/db/test_migrate.py`

**Interfaces:**
- Produces: `connect(db_file: Path) -> sqlite3.Connection` (row factory `sqlite3.Row`, `isolation_level=None`, pragmas from D-03), `transaction(conn)` context manager (`BEGIN IMMEDIATE`, commit, rollback on exception), `migrate(conn) -> int` (returns the schema version after applying every pending file in name order).
- Produces: fixture `conn` (migrated database in `tmp_path`), FastAPI dependency `get_db` in `api/deps.py` that opens and closes a connection per request.

- [ ] **Step 1: Write failing tests.** `migrate` on an empty file returns 1 and a second call returns 1 without error; all tables from the DDL exist; `PRAGMA journal_mode` is `wal`; inserting a design for a missing pattern raises `sqlite3.IntegrityError`; an FTS round trip works: insert `rowid=1, title='Autumn Leaves'` into `pattern_search`, then `MATCH '"utumn"'` returns rowid 1 and `MATCH '"blatter"'` finds a row whose title is `Herbstblätter`.
- [ ] **Step 2: Run.** Expected: FAIL.
- [ ] **Step 3: Implement.** The lifespan runs `migrate` once at startup and fails fast with a clear message if FTS5 is unavailable.
- [ ] **Step 4: Run `uv run pytest`.** Expected: PASS.
- [ ] **Step 5: Commit.** `git commit -m "Add SQLite schema with versioned migrations"`

### Task 2.3: Settings store

**Files:**
- Create: `backend/src/hoopshelf/settings/__init__.py`, `settings/store.py`, `settings/formats.py`
- Test: `backend/tests/settings/test_store.py`

**Interfaces:**
- Produces: `Settings` (frozen dataclass: `preferred_format: str = "PES"`, `language: str = "en"`, `password_hash: str | None = None`, `ai_enabled: bool = False`, `ai_endpoint_url: str = ""`, `ai_api_key: str = ""`, `ai_extra_params: dict = {}`), `load_settings(conn) -> Settings`, `save_settings(conn, changes: Mapping[str, object]) -> Settings` (rejects unknown keys with `KeyError`).
- Produces: `PREFERRED_FORMAT_CHOICES`, a tuple of `(code, machines)` in the order of the settings screen: `EXP` "Melco, Bernina", `PES` "Brother, Babylock", `JEF` "Janome", `DST` "Tajima", `VP3` "Pfaff, Husqvarna", `HUS` "Husqvarna Viking", `XXX` "Singer", `VIP` "Pfaff".

- [ ] **Step 1: Write failing tests.** Defaults on an empty table; `save_settings(conn, {"preferred_format": "PES"})` survives a new connection; `ai_extra_params` round-trips `{"model": "gpt-4.1-mini", "temperature": 0.2}`; an unknown key raises.
- [ ] **Step 2: Run.** Expected: FAIL.
- [ ] **Step 3: Implement.**
- [ ] **Step 4: Run.** Expected: PASS.
- [ ] **Step 5: Commit.** `git commit -m "Persist application settings"`

### Task 2.4: API plumbing

**Files:**
- Create: `backend/src/hoopshelf/api/deps.py`, `api/errors.py`, `api/security.py`, `api/schemas.py`, `api/session.py`, `api/library.py`
- Modify: `backend/src/hoopshelf/main.py`
- Test: `backend/tests/api/test_errors.py`, `test_security.py`, `test_session.py`, `test_library_summary.py`

**Interfaces:**
- Produces: `ApiError(status_code: int, code: str, params: dict | None = None)`; handlers that turn `ApiError`, validation errors (422, code `invalid_request`) and unknown exceptions (500, code `internal_error`) into the one error shape.
- Produces: middleware `RequireRequestHeader`: any `/api` request whose method is not GET, HEAD or OPTIONS and lacks `X-Hoopshelf-Request: 1` gets 403 with code `missing_request_header`. Response headers on everything: `X-Content-Type-Options: nosniff`, `Referrer-Policy: same-origin`, `X-Frame-Options: SAMEORIGIN`.
- Produces: `GET /api/session` returning `SessionOut(password_required=False, signed_in=True, language, version)` for now, `GET /api/library/summary` returning `LibrarySummary` with real counts (all zero on an empty database).
- Produces: the test `client` fixture sends the request header by default; `bare_client` does not.

- [ ] **Step 1: Write failing tests.** A POST to any API path without the header is 403 `missing_request_header`; the same POST with it reaches the router; a validation error has code `invalid_request`; `GET /api/session` returns language `en`; `GET /api/library/summary` returns three zeros; every response carries `nosniff`.
- [ ] **Step 2: Run.** Expected: FAIL.
- [ ] **Step 3: Implement,** then regenerate the API types.
- [ ] **Step 4: Run `uv run pytest && scripts/generate-api-types.sh --check`.** Expected: PASS and exit 0.
- [ ] **Step 5: Commit.** `git commit -m "Add shared API error format and request guard"`

### Task 2.5: Frontend foundation

**Files:**
- Create: `frontend/src/lib/styles/tokens.css`, `frontend/src/app.css`
- Create: `frontend/src/lib/i18n/en.json`, `de.json`, `index.svelte.ts`; Test: `frontend/src/lib/i18n/i18n.test.ts`
- Create: `frontend/src/lib/format/format.ts`; Test: `frontend/src/lib/format/format.test.ts`
- Modify: `frontend/src/lib/api/client.ts`, `frontend/vite.config.ts`, `frontend/src/routes/+layout.svelte`
- Create: `frontend/src/lib/stores/session.svelte.ts`

**Interfaces:**
- Produces: CSS variables with the names of the `.pen` variables.

```css
:root {
	--bg: #f7f4f0;
	--surface: #ffffff;
	--surface-sunken: #f1ede7;
	--border: #e6e0d8;
	--border-strong: #cfc6ba;
	--text: #221e1a;
	--text-muted: #635a51;
	--text-inverse: #ffffff;
	--accent: #0f6b5c;
	--accent-hover: #0b5549;
	--accent-soft: #e2f0eb;
	--accent-ink: #0b5549;
	--secondary: #fbebe2;
	--secondary-ink: #8f3a1b;
	--secondary-strong: #e3825a;
	--success: #2e7d4f;
	--success-soft: #e5f3e9;
	--warning: #8a5a00;
	--warning-soft: #fff3d4;
	--warning-border: #ebc45a;
	--danger: #b42318;
	--danger-soft: #fce9e7;
	--info: #2457a6;
	--info-soft: #e7effa;
	--font-heading: 'Hanken Grotesk Variable', sans-serif;
	--font-body: 'Hanken Grotesk Variable', sans-serif;
	--font-mono: 'IBM Plex Mono', monospace;
	--radius-sm: 8px;
	--radius-md: 12px;
	--radius-lg: 16px;
	--radius-xl: 24px;
	--radius-pill: 999px;
	--space-1: 4px;
	--space-2: 8px;
	--space-3: 12px;
	--space-4: 16px;
	--space-6: 24px;
	--space-8: 32px;
	--space-12: 48px;
	--space-16: 64px;
}
```

  Type scale from the "Design Tokens" frame: Display 44/700, H1 32/700, H2 24/700, H3 18/700, Body 15/400, Label 14/600, Caption 13/400, Mono 13/400. The three shadows (`shadow-sm` cards, `shadow-md` menus and panels, `shadow-lg` dialogs and toasts) are read from that frame (node `i2IQn`) with the pencil MCP. Media queries: `(max-width: 639px)` phone, `(min-width: 640px) and (max-width: 1199px)` tablet, `(min-width: 1200px)` laptop.
- Produces: i18n API: `locales: { code: string; name: string }[]`, `setLocale(code: string): void`, `currentLocale(): string`, `t(key: string, params?: Record<string, string | number>): string`. Catalogs are flat objects with dotted keys. A plural entry is an object keyed by plural category (`one`, `other`) and is chosen by `params.count` through `Intl.PluralRules`. `{name}` placeholders are replaced from `params`. `$name` and `$intl` are metadata (`"English"`, `"en-GB"`; `"Deutsch"`, `"de-DE"`).
- Produces: `formatBytes`, `formatNumber`, `formatDimensions(widthMm, heightMm)`, `formatDate(iso)`, all using the active catalog's `$intl`.
- Produces: `api` with a middleware that adds `X-Hoopshelf-Request: 1` to every request and sends the browser to `/sign-in` on a 401. `session` store with `load()` that calls `GET /api/session` and applies the language.
- Produces: Content-Security-Policy through the `csp` option of the `sveltekit()` plugin, `mode: 'hash'`, directives `default-src 'self'`, `script-src 'self'`, `style-src 'self' 'unsafe-inline'`, `img-src 'self' data: blob:`, `font-src 'self'`, `connect-src 'self'`, `frame-src 'self'`, `object-src 'none'`, `base-uri 'self'`.

- [ ] **Step 1: Write failing tests.**

```ts
test('translates and interpolates', () => {
	setLocale('en');
	expect(t('library.title')).toBe('Library');
	expect(t('pattern.designs', { count: 1 })).toBe('1 design');
	expect(t('pattern.designs', { count: 26 })).toBe('26 designs');
});

test('German is available and falls back to English for a missing key', () => {
	setLocale('de');
	expect(t('library.title')).toBe('Bibliothek');
	expect(t('test.only_in_english')).toBe('Only in English');
});

test('an unknown key is returned as is', () => {
	expect(t('no.such.key')).toBe('no.such.key');
});

test('every catalog has the keys and placeholders of the English one', () => {
	expect(catalogProblems()).toEqual([]);
});

test('formats the way the design shows', () => {
	setLocale('en');
	expect(formatBytes(7130316)).toBe('6.8 MB');
	expect(formatBytes(43008)).toBe('42 KB');
	expect(formatNumber(12431)).toBe('12,431');
	expect(formatDimensions(100, 96)).toBe('10.0 x 9.6 cm');
	expect(formatDate('2026-12-18T10:00:00Z')).toBe('18 Dec 2026');
});
```

  `catalogProblems()` is exported for the test and lists missing keys, extra keys, missing plural forms and placeholder mismatches per catalog. The fallback test injects its key through a test-only catalog helper, so `en.json` stays clean.
- [ ] **Step 2: Run `npm run test:unit -- --run`.** Expected: FAIL.
- [ ] **Step 3: Implement.** `npm install @fontsource-variable/hanken-grotesk @fontsource/ibm-plex-mono @lucide/svelte`. Import the fonts in `app.css`.
- [ ] **Step 4: Run tests, `npm run check`, `npm run build`.** Expected: PASS. `grep -R "fonts.googleapis" build` prints nothing.
- [ ] **Step 5: Commit.** `git commit -m "Add design tokens, translations and formatting helpers"`

### Task 2.6: Base components

**Files:**
- Create in `frontend/src/lib/components/`: `Logo.svelte`, `Button.svelte`, `IconButton.svelte`, `Badge.svelte`, `TagChip.svelte`, `FormatPill.svelte`, `Field.svelte`, `Textarea.svelte`, `Toggle.svelte`, `Banner.svelte`, `Toast.svelte`, `Dialog.svelte`, `BottomSheet.svelte`, `ActionMenu.svelte`, `EmptyState.svelte`, `SkeletonCard.svelte`
- Create: `frontend/src/lib/stores/toasts.svelte.ts`, `frontend/src/routes/dev/components/+page.svelte`, `+page.ts`
- Test: `frontend/src/lib/components/Button.svelte.test.ts`, `Dialog.svelte.test.ts`, `ActionMenu.svelte.test.ts`, `Field.svelte.test.ts`

**Interfaces:**
- Produces: props as listed in the component inventory. `Dialog` and `BottomSheet` share one prop set (`open`, `title`, `text`, `confirmLabel`, `cancelLabel`, `tone`, `onconfirm`, `oncancel`), so callers pick by breakpoint through a small `ConfirmPrompt` wrapper in `frontend/src/lib/features/ConfirmPrompt.svelte` (dialog from 640 px, bottom sheet below).
- Produces: `/dev/components`, a gallery of every component, available only when `import.meta.env.DEV` (its `load` throws a 404 otherwise).

- [ ] **Step 1: Write failing component tests.** `Button` with `loading` is disabled and has `aria-busy="true"`; `Dialog` closes on Escape, keeps focus inside and returns focus to the opener; `ActionMenu` opens with Enter, moves with arrow keys and runs the item's handler; `Field` links its label and helper text to the input.
- [ ] **Step 2: Run.** Expected: FAIL.
- [ ] **Step 3: Implement** each component against its frame on the "Design System" page. Read sizes, paddings and states with the pencil MCP (`Get` on the component id, `TakeScreenshot` to compare).
- [ ] **Step 4: Run tests and open `npm run dev` at `/dev/components`.** Expected: tests pass and the gallery matches the "Component Library" frame.
- [ ] **Step 5: Commit.** `git commit -m "Add base UI components"`

### Task 2.7: App shell and the empty library

**Files:**
- Create: `frontend/src/lib/components/TopBar.svelte`, `PhoneHeader.svelte`, `PhoneTabBar.svelte`
- Modify: `frontend/src/routes/+layout.ts`, `+layout.svelte`, `+page.svelte`
- Create stubs: `frontend/src/routes/to-review/+page.svelte`, `upload/+page.svelte`, `settings/[[section]]/+page.svelte`
- Test: `frontend/e2e/empty-library.spec.ts`; Modify: `frontend/playwright.config.ts` (projects `phone` 390x844, `tablet` 834x1194, `laptop` 1440x1024)

**Interfaces:**
- Consumes: `GET /api/session`, `GET /api/library/summary`.
- Produces: the root `load` fetches session and summary. The layout shows `TopBar` from 640 px (logo, "Library", "To review" with a count badge when above zero, "Settings", the search field with placeholder "Search patterns, tags, instructions…", button "Upload") and `PhoneHeader` plus `PhoneTabBar` below 640 px ("Library", "To review", "Upload", "Settings").
- Copy for the empty state, verbatim: "No patterns yet", "Upload a pattern ZIP from a shop. Hoopshelf sorts the files and draws a preview of each design.", "Upload your first pattern", and on laptop "You can also drop a ZIP anywhere in this window."

- [ ] **Step 1: Write the failing end-to-end spec.** On all three projects: the empty state text is visible; the phone project sees the tab bar and no top bar, the others the reverse; clicking "Settings" changes the URL without a document request (assert with `page.on('request')` that no request of resource type `document` follows the first).
- [ ] **Step 2: Run `npm run build && npm run test:e2e`.** Expected: FAIL.
- [ ] **Step 3: Implement.**
- [ ] **Step 4: Run again.** Expected: PASS on `phone`, `tablet`, `laptop`.
- [ ] **Step 5: Commit.** `git commit -m "Add app shell and empty library state"`

**M2 verification:** `docker build -t hoopshelf:local . && docker run --rm -p 8080:8080 hoopshelf:local`, open `http://localhost:8080/`: the empty library appears, the layout switches at 640 px and 1200 px, the browser's network panel shows only requests to `localhost:8080`, and `/dev/components` answers with the app's not-found state.

---

## M3: Safe ZIP ingest

**Goal:** A library layer that unpacks an untrusted ZIP into a folder, safely, and says what kind each file is. It has no web part yet; a command prints the result for any ZIP.

**Settles:** D-07 (builders), D-14, D-15, D-16, D-17, D-18, D-19.

### Task 3.1: Test builders

**Files:**
- Create: `backend/tests/builders/__init__.py`, `zips.py`, `embroidery.py`, `documents.py`, `images.py`, `scenarios.py`, `__main__.py`
- Test: `backend/tests/builders/test_builders.py`

**Interfaces:**
- Produces: `ZipBuilder().add(name: str, data: bytes)`, `.add_raw_name(raw: bytes, data: bytes, utf8_flag: bool = False)`, `.add_nested(name: str, inner: ZipBuilder)`, `.add_symlink(name: str, target: str)`, `.add_encrypted_flag(name: str, data: bytes)`, `.build(path: Path) -> Path`.
- Produces: `embroidery_bytes(fmt: str, *, width_mm: float = 40.0, height_mm: float = 30.0, stitches: int = 200, colors: int = 2) -> bytes` (builds an `EmbPattern` and writes it with pyembroidery).
- Produces: `pdf_bytes(lines: list[tuple[str, float]], *, title: str | None = None, pages: int = 1) -> bytes` (a hand-written minimal PDF with WinAnsi text at the given font sizes), `docx_bytes(paragraphs: list[tuple[str, str]], *, table_cells: list[str] = []) -> bytes` (style name and text), `jpeg_bytes(width: int, height: int, *, orientation: int | None = None) -> bytes`.
- Produces: scenarios that mirror the sample data of the UI brief, each `(path: Path) -> Path`:
  - `autumn_leaves_zip`: `Herbstblaetter_2026.zip`, six designs `HB_eiche_100`, `HB_eiche_130`, `HB_ahorn_100`, `HB_ahorn_130`, `HB_eichel_100`, `HB_eichel_130` in EXP, PES, JEF, DST; `Herbst_Anleitung.pdf` with the heading "Herbstblätter – Autumn Leaves Set"; one photo; `Lizenz_Nutzungsbedingungen.txt`; a `__MACOSX` folder and a `.DS_Store`. That is 27 files, as in the mocks.
  - `school_alphabet_zip(path, misnamed_o: bool = True)`: `Schulalphabet_Applikation.zip`, `Schul_ABC_A` to `Schul_ABC_Z` in EXP, PES, VP3, one photo, two text files; with `misnamed_o` the PES of O is called `ABC_O.pes`.
  - `fox_zip`: `FX_0423_4x4.exp` and `.pes`, nothing else.
  - `christmas_gnome_zip`: two designs in PES, JEF, HUS, `Anleitung.docx`, formats delivered as nested ZIPs `PES.zip`, `JEF.zip`, `HUS.zip`.
- Produces: `python -m tests.builders <scenario> <out.zip>` for manual checks and for the end-to-end tests.

- [ ] **Step 1: Add the libraries.** `uv add pyembroidery pypdf python-docx pillow`.
- [ ] **Step 2: Write failing tests.** `pyembroidery.read` on a file from `embroidery_bytes("pes", stitches=200)` yields a pattern with 200 stitches; `pypdf.PdfReader` opens `pdf_bytes([("Title", 24), ("body", 11)])` and extracts both strings; `ZipBuilder().add_raw_name("Blätter.pes".encode("cp850"), b"x")` produces an archive whose first entry has flag bit 11 unset; `autumn_leaves_zip` holds 24 embroidery files.
- [ ] **Step 3: Run.** Expected: FAIL.
- [ ] **Step 4: Implement.**
- [ ] **Step 5: Run.** Expected: PASS.
- [ ] **Step 6: Commit.** `git commit -m "Add builders for sample pattern archives"`

### Task 3.2: ZIP entry names

**Files:**
- Create: `backend/src/hoopshelf/ingest/__init__.py`, `ingest/zipnames.py`
- Test: `backend/tests/ingest/test_zipnames.py`

**Interfaces:**
- Produces: `class UnsafePath(ValueError)`, `raw_name(info: zipfile.ZipInfo) -> bytes`, `decode_zip_name(raw: bytes, utf8_flag: bool) -> str`, `is_system_file(path: PurePosixPath) -> bool`, `safe_relative_path(name: str) -> PurePosixPath`, `sanitize_component(name: str) -> str`.

- [ ] **Step 1: Write failing tests.**

```python
def test_decodes_windows_umlauts():
    assert decode_zip_name("Herbstblätter.pes".encode("cp850"), False) == "Herbstblätter.pes"


def test_decodes_utf8_without_flag():
    assert decode_zip_name("Blätter.pes".encode("utf-8"), False) == "Blätter.pes"


def test_normalizes_decomposed_names():
    assert decode_zip_name("Bla\u0308tter.exp".encode("utf-8"), True) == "Bl\u00e4tter.exp"


@pytest.mark.parametrize("name", [
    "__MACOSX/._A.pes", ".DS_Store", "sub/Thumbs.db", "THUMBS.DB", "desktop.ini",
    "._A.pes", "~$Anleitung.docx", ".Spotlight-V100/store.db", "ehthumbs.db",
])
def test_system_files(name):
    assert is_system_file(PurePosixPath(name))


def test_ordinary_file_is_not_a_system_file():
    assert not is_system_file(PurePosixPath("PES/A.pes"))


@pytest.mark.parametrize("name", ["../evil.txt", "a/../../etc/passwd", "a\\..\\..\\b", ""])
def test_rejects_paths_that_leave_the_folder(name):
    with pytest.raises(UnsafePath):
        safe_relative_path(name)


@pytest.mark.parametrize(("name", "expected"), [
    ("/abs/A.pes", "abs/A.pes"),
    ("C:\\Users\\x\\A.pes", "Users/x/A.pes"),
    ("./a//b.pes", "a/b.pes"),
    ("a\\b.pes", "a/b.pes"),
])
def test_contains_odd_paths(name, expected):
    assert safe_relative_path(name) == PurePosixPath(expected)


def test_sanitizes_names_for_network_shares():
    assert sanitize_component('a<b>:"|?*.pes') == "a_b_____.pes"
    assert sanitize_component("name. ") == "name"
    assert sanitize_component("CON.txt") == "_CON.txt"
    assert len(sanitize_component("x" * 300 + ".pes").encode()) <= 200
    assert sanitize_component("x" * 300 + ".pes").endswith(".pes")
```

- [ ] **Step 2: Run.** Expected: FAIL.
- [ ] **Step 3: Implement** to D-15, D-16 and D-17. `sanitize_component` replaces each of `< > : " | ? *` and control characters with `_`, strips trailing dots and spaces, prefixes Windows device names with `_`, and shortens to 200 UTF-8 bytes while keeping the extension.
- [ ] **Step 4: Run.** Expected: PASS.
- [ ] **Step 5: Commit.** `git commit -m "Decode and vet archive entry names"`

### Task 3.3: Unpacking with limits

**Files:**
- Create: `backend/src/hoopshelf/ingest/limits.py`, `ingest/errors.py`, `ingest/unpack.py`
- Test: `backend/tests/ingest/test_unpack.py`

**Interfaces:**
- Consumes: everything from Task 3.2.
- Produces:

```python
@dataclass(frozen=True)
class IngestLimits:
    max_entries: int = 10_000
    max_file_bytes: int = 512 * 1024**2
    max_total_bytes: int = 2 * 1024**3
    max_compression_ratio: int = 200
    ratio_check_floor_bytes: int = 1024**2
    max_nested_depth: int = 2
    max_nested_archives: int = 50


class IngestError(Exception):
    code: str
    params: dict


@dataclass(frozen=True)
class UnpackedFile:
    original_path: str
    stored_path: PurePosixPath
    size_bytes: int
    sha256: str


@dataclass(frozen=True)
class UnpackResult:
    files: tuple[UnpackedFile, ...]
    skipped_system_files: int


def unpack_zip(zip_path: Path, target_dir: Path, limits: IngestLimits = IngestLimits()) -> UnpackResult: ...
```

- Error codes: `not_a_zip`, `damaged_zip`, `encrypted_zip`, `unsafe_path`, `too_many_files`, `file_too_large`, `unpacked_too_large`, `suspicious_compression`.
- `original_path` uses `/` and shows nesting as `PES.zip/A.pes`. `stored_path` is the sanitized location under `target_dir`. A name that collides with an existing one, compared without case, gets ` (2)`, ` (3)` before the extension. On any `IngestError`, `target_dir` is removed.

- [ ] **Step 1: Write failing tests,** each with a small archive from `ZipBuilder` and, where needed, tightened `IngestLimits`:
  - `test_unpacks_and_hashes`: two files arrive, sizes and SHA-256 match `hashlib`.
  - `test_path_traversal_rejects_the_archive`: entry `../evil.txt` raises `unsafe_path`; nothing exists outside `target_dir`; `target_dir` is gone.
  - `test_absolute_path_stays_inside`.
  - `test_symlink_entries_are_skipped`.
  - `test_ratio_limit`: 1 MiB of zeros with `max_compression_ratio=10, ratio_check_floor_bytes=1024` raises `suspicious_compression`.
  - `test_total_size_limit`, `test_single_file_limit`, `test_entry_count_limit`: each raises its code.
  - `test_corrupt_entry`: flipped bytes in the data raise `damaged_zip`.
  - `test_encrypted_entry`: raises `encrypted_zip`.
  - `test_not_a_zip`: a text file named `.zip` raises `not_a_zip`.
  - `test_system_files_are_skipped_and_counted`.
  - `test_nested_zip_becomes_a_folder`: `PES.zip` with `A.pes` gives `stored_path == PurePosixPath("PES/A.pes")` and `original_path == "PES.zip/A.pes"`, and no `PES.zip` on disk.
  - `test_third_level_archive_is_kept_as_a_file`.
  - `test_damaged_nested_archive_is_kept_as_a_file`.
  - `test_names_differing_only_in_case_are_both_kept`: `A.pes` and `a.pes` give `A.pes` and `a (2).pes`.
- [ ] **Step 2: Run.** Expected: FAIL.
- [ ] **Step 3: Implement.** Read each entry in 64 KiB chunks from `ZipFile.open`, hash and count while writing, check the limits on the running totals.
- [ ] **Step 4: Run.** Expected: PASS.
- [ ] **Step 5: Commit.** `git commit -m "Unpack untrusted archives within fixed limits"`

### Task 3.4: File kinds

**Files:**
- Create: `backend/src/hoopshelf/ingest/classify.py`
- Test: `backend/tests/ingest/test_classify.py`

**Interfaces:**
- Produces: `FileKind = Literal["embroidery", "image", "instruction", "other"]`, `READABLE_EMBROIDERY_EXTENSIONS: frozenset[str]` (from `pyembroidery.supported_formats()`, category `embroidery` with a reader, minus `dat`), `UNREADABLE_EMBROIDERY_EXTENSIONS = frozenset({"art", "emb", "vip", "vp4", "csd", "jan", "pxf", "ofm"})`, `EMBROIDERY_EXTENSIONS` (their union), `classify_file(name: str) -> tuple[FileKind, str | None]` (kind, and the upper-case format for embroidery files).

- [ ] **Step 1: Write failing tests.** `classify_file("A.PES") == ("embroidery", "PES")`; `"x.art"` gives `("embroidery", "ART")`; `"Foto.JPG"` is an image; `"Anleitung.docx"`, `"alt.doc"`, `"Herbst_Anleitung.pdf"` are instructions; `"Lizenz.txt"`, `"winmail.dat"`, `"logo.svg"`, `"Shop-Link.url"` and a name without extension are `("other", None)`; `{"pes", "dst", "exp", "jef", "vp3", "hus", "xxx"} <= READABLE_EMBROIDERY_EXTENSIONS`; `"art" not in READABLE_EMBROIDERY_EXTENSIONS`.
- [ ] **Step 2: Run.** Expected: FAIL.
- [ ] **Step 3: Implement.**
- [ ] **Step 4: Run.** Expected: PASS.
- [ ] **Step 5: Commit.** `git commit -m "Classify unpacked files by kind"`

### Task 3.5: Inspect command

**Files:**
- Create: `backend/src/hoopshelf/ingest/__main__.py`
- Test: `backend/tests/ingest/test_inspect_command.py`

**Interfaces:**
- Produces: `python -m hoopshelf.ingest <zip> [--out DIR]` unpacks into `DIR` (default: a temp folder that is removed afterwards) and prints JSON: `{"files": [{"original_path", "stored_path", "kind", "format", "size_bytes", "sha256"}], "skipped_system_files": n}`. On `IngestError` it prints `{"error": {"code", "params"}}` and exits with 1. M4 extends the output.

- [ ] **Step 1: Write failing tests** that run `main([...])` on `autumn_leaves_zip` (27 files: 24 embroidery, 1 image, 1 instruction, 1 other; at least 2 system files skipped) and on a traversal archive (exit code 1, code `unsafe_path`).
- [ ] **Step 2: Run.** Expected: FAIL.
- [ ] **Step 3: Implement.**
- [ ] **Step 4: Run.** Expected: PASS.
- [ ] **Step 5: Commit.** `git commit -m "Add a command to inspect an archive"`

**M3 verification:** `uv run python -m tests.builders christmas_gnome /tmp/gnome.zip && uv run python -m hoopshelf.ingest /tmp/gnome.zip` lists the files of the three nested archives under `PES/`, `JEF/` and `HUS/`. Run the command on three real shop ZIPs from the owner's collection and read the output for surprises before M4.

---

## M4: Understanding the content

**Goal:** From the unpacked files the backend derives designs, flags, measurements, previews, searchable text and a title suggestion. The inspect command shows all of it and writes preview images.

**Settles:** D-20, D-21, D-22, D-24, D-25, D-26, D-28, D-29, D-30, D-31.

### Task 4.1: Grouping files into designs

**Files:**
- Create: `backend/src/hoopshelf/ingest/grouping.py`
- Test: `backend/tests/ingest/test_grouping.py`

**Interfaces:**
- Consumes: `EMBROIDERY_EXTENSIONS`.
- Produces:

```python
@dataclass(frozen=True)
class EmbroideryFile:
    stored_path: PurePosixPath
    format: str


@dataclass(frozen=True)
class DesignGroup:
    name: str
    files: tuple[EmbroideryFile, ...]


def folder_key(parent: PurePosixPath) -> str: ...
def stem_key(stored_path: PurePosixPath) -> str: ...
def natural_sort_key(name: str) -> tuple: ...
def group_designs(files: Sequence[EmbroideryFile]) -> list[DesignGroup]: ...
```

- `group_designs` returns groups in natural order of their names.

- [ ] **Step 1: Write failing tests.** `names(paths)` below stands for the group names of `group_designs` and `sizes(paths)` for the file counts.

```python
def test_same_name_different_formats_is_one_design():
    assert names(["A.exp", "A.pes", "A.jef"]) == ["A"]


def test_case_and_spaces_do_not_split_a_design():
    assert sizes(["Leaf.PES", "leaf.exp", "Leaf .jef"]) == [3]


def test_format_folders_do_not_split_a_design():
    assert sizes(["PES/A.pes", "EXP/A.exp", "Set_JEF/a.JEF", "Set DST/A.dst"]) == [4]


def test_brand_folders_do_not_split_a_design():
    assert sizes(["Brother PES/A.pes", "Janome JEF/A.jef"]) == [2]


def test_a_doubled_format_that_folders_do_not_explain_stays_in_one_design():
    assert sizes(["PES/A.pes", "EXP/A.pes", "EXP/A.exp"]) == [3]


def test_size_folders_split_and_names_say_which():
    paths = ["10x10/leaf.pes", "10x10/leaf.exp", "13x18/leaf.pes", "13x18/leaf.exp"]
    assert names(paths) == ["leaf (10x10)", "leaf (13x18)"]


def test_a_misnamed_file_becomes_its_own_design():
    paths = ["Schul_ABC_O.exp", "Schul_ABC_O.vp3", "ABC_O.pes"]
    assert names(paths) == ["ABC_O", "Schul_ABC_O"]


def test_composed_and_decomposed_names_are_one_design():
    assert sizes(["Bl\u00e4tter.pes", "Bla\u0308tter.exp"]) == [2]


def test_designs_come_in_natural_order():
    assert names(["A10.pes", "a2.pes", "A1.pes"]) == ["A1", "a2", "A10"]


def test_the_most_frequent_spelling_names_the_design():
    assert names(["LEAF.pes", "Leaf.exp", "Leaf.jef"]) == ["Leaf"]
```

- [ ] **Step 2: Run.** Expected: FAIL.
- [ ] **Step 3: Implement** to D-20 and D-21.
- [ ] **Step 4: Run.** Expected: PASS.
- [ ] **Step 5: Commit.** `git commit -m "Group embroidery files into designs"`

### Task 4.2: "Needs a look"

**Files:**
- Create: `backend/src/hoopshelf/ingest/needs_look.py`
- Test: `backend/tests/ingest/test_needs_look.py`

**Interfaces:**
- Produces:

```python
@dataclass(frozen=True)
class Assessment:
    missing_formats: tuple[str, ...]
    duplicate_formats: tuple[str, ...]
    likely_match: int | None

    @property
    def needs_look(self) -> bool: ...


def assess_designs(designs: Mapping[int, tuple[str, Sequence[str]]]) -> dict[int, Assessment]: ...
```

- The mapping is design id to `(name, formats)`, where `formats` repeats a format that occurs twice. Format tuples in the result are sorted.

- [ ] **Step 1: Write failing tests.**
  - `test_school_alphabet`: 25 letters with `EXP, PES, VP3`, `Schul_ABC_O` with `EXP, VP3`, `ABC_O` with `PES`. Exactly those two need a look. `Schul_ABC_O.missing_formats == ("PES",)`. `ABC_O.missing_formats == ("EXP", "VP3")`. `ABC_O.likely_match` is the id of `Schul_ABC_O`, and `Schul_ABC_O.likely_match is None`.
  - `test_two_misnamed_files_find_their_own_partners`: O and Q both lack PES, `ABC_O` and `ABC_Q` hold only PES. Each orphan matches the design that shares its name ending.
  - `test_half_the_set_in_fewer_formats_is_quiet`: six designs with `EXP, PES, JEF, DST` and six with `EXP, PES`. Nothing is flagged.
  - `test_a_bonus_format_is_quiet`: one of ten designs also has `XXX`. Nothing is flagged.
  - `test_a_doubled_format_is_flagged`: formats `["PES", "PES", "EXP"]` give `duplicate_formats == ("PES",)`.
  - `test_single_design_is_quiet` and `test_two_designs_are_quiet` (`EXP, PES` and `PES`).
- [ ] **Step 2: Run.** Expected: FAIL.
- [ ] **Step 3: Implement** to D-22.
- [ ] **Step 4: Run.** Expected: PASS.
- [ ] **Step 5: Commit.** `git commit -m "Flag designs with missing or doubled formats"`

### Task 4.3: Reading and drawing embroidery files

**Files:**
- Create: `backend/src/hoopshelf/previews/__init__.py`, `previews/embroidery.py`
- Test: `backend/tests/previews/test_embroidery.py`

**Interfaces:**
- Consumes: `EmbroideryFile`, `READABLE_EMBROIDERY_EXTENSIONS`.
- Produces:

```python
COLOR_FIRST_FORMATS = ("PES", "VP3", "JEF", "HUS", "XXX", "PEC", "SEW", "SHV", "PCS")
FALLBACK_THREAD_COLORS = (0x0F6B5C, 0xE3825A, 0x2457A6, 0x8A5A00, 0xB42318, 0x2E7D4F, 0x221E1A, 0x635A51)


@dataclass(frozen=True)
class DesignInfo:
    width_mm: float
    height_mm: float
    stitch_count: int
    color_count: int
    has_thread_colors: bool


def preview_candidates(files: Sequence[EmbroideryFile], preferred_format: str) -> list[EmbroideryFile]: ...
def load_pattern(path: Path) -> EmbPattern | None: ...
def describe(pattern: EmbPattern) -> DesignInfo: ...
def choose_preview_source(files: Sequence[EmbroideryFile], files_root: Path, preferred_format: str) -> tuple[EmbroideryFile, EmbPattern] | None: ...
def render_stitch_preview(pattern: EmbPattern, target_png: Path, max_side_px: int = 1200) -> None: ...
```

- `load_pattern` returns `None` for an unreadable extension, for any exception from the reader, and for a pattern without stitches. Width and height are rounded to 0.1 mm.

- [ ] **Step 1: Write failing tests.**
  - `preview_candidates` for `EXP, DST, PES` with preferred `EXP` gives the order `PES, EXP, DST`.
  - `choose_preview_source` picks the JEF over the EXP when both read.
  - It falls back to the EXP when the PES holds random bytes.
  - It returns `None` for a lone ART file and for a lone damaged file.
  - `describe` on `embroidery_bytes("pes", width_mm=40, height_mm=30, stitches=200, colors=2)` gives `width_mm == 40.0`, `height_mm == 30.0`, `stitch_count == 200`, `color_count == 2`, `has_thread_colors is True`; the same pattern as EXP has `has_thread_colors is False` and `color_count == 2`.
  - `render_stitch_preview` writes a PNG that Pillow opens, with an alpha channel and a longer side of at most 1200 px, also for a design of 400 x 300 mm.
  - Two renders of the same EXP are byte-identical.
  - `test_render_time_for_20000_stitches`, marked `slow`: prints the seconds taken and fails above 5.
- [ ] **Step 2: Run.** Expected: FAIL.
- [ ] **Step 3: Implement** to D-24 and D-25 with `pyembroidery.write_png(pattern, str(target_png), {"linewidth": 3})`. Scale a copy of the pattern, never the loaded one.
- [ ] **Step 4: Run `uv run pytest -m "slow or not slow" tests/previews`.** Expected: PASS. Note the printed render time in the pull request.
- [ ] **Step 5: Commit.** `git commit -m "Read measurements and draw stitch previews"`

### Task 4.4: Image derivatives

**Files:**
- Create: `backend/src/hoopshelf/previews/images.py`
- Test: `backend/tests/previews/test_images.py`

**Interfaces:**
- Produces: `THUMB_MAX_PX = 480`, `FULL_MAX_PX = 1600`, `MAX_SOURCE_PIXELS = 60_000_000`, `write_derivatives(source: Path, thumb: Path, full: Path) -> bool`. It returns `False` and writes nothing when the source cannot be read or is too large. Output is WebP, quality 82, alpha kept.

- [ ] **Step 1: Write failing tests.** A 3000 x 2000 JPEG gives a thumb with longest side 480 and a full image with longest side 1600; a 300 x 200 image is not enlarged; an image with EXIF orientation 6 comes out upright; random bytes give `False`; a PNG whose header claims 50,000 x 50,000 pixels gives `False`; a transparent PNG keeps its alpha channel; the first frame of an animated GIF is used.
- [ ] **Step 2: Run.** Expected: FAIL.
- [ ] **Step 3: Implement** to D-26. Set `Image.MAX_IMAGE_PIXELS` to `MAX_SOURCE_PIXELS` and treat `DecompressionBombWarning` as an error inside this function.
- [ ] **Step 4: Run.** Expected: PASS.
- [ ] **Step 5: Commit.** `git commit -m "Write web-sized image derivatives"`

### Task 4.5: Text and headings from instructions

**Files:**
- Create: `backend/src/hoopshelf/ingest/documents.py`
- Test: `backend/tests/ingest/test_documents.py`

**Interfaces:**
- Produces: `MAX_DOCUMENT_BYTES = 50 * 1024**2`, `MAX_PAGES = 50`, `MAX_TEXT_CHARS = 200_000`, and

```python
@dataclass(frozen=True)
class DocumentText:
    text: str
    heading: str | None
    page_count: int | None


def read_pdf(path: Path) -> DocumentText | None: ...
def read_docx(path: Path) -> DocumentText | None: ...
def read_document(path: Path) -> DocumentText | None: ...
```

- `read_document` dispatches by extension and returns `None` for `.doc`, for files above the size cap and for anything the parser cannot open. DOCX text is every paragraph and every table cell, one per line; its heading is the first paragraph whose style name starts with `Title` or `Heading`; its page count is `None`.

- [ ] **Step 1: Write failing tests.**
  - `pdf_bytes([("Herbstblätter – Autumn Leaves Set", 24), ("Material: Leinen, Stickvlies", 11), ("www.shop.example", 30)])` gives the heading `"Herbstblätter – Autumn Leaves Set"`, `page_count == 1` and a text that contains `Leinen`.
  - All lines at size 11 and metadata title `"Fox Instructions"` give the heading `"Fox Instructions"`.
  - All lines at size 11 and metadata title `"Microsoft Word - Dokument1.docx"` give no heading.
  - A PDF with 60 pages yields text from the first 50 and `page_count == 60`.
  - Random bytes named `.pdf` give `None`.
  - `docx_bytes([("Heading 1", "Anleitung Wichtel"), ("Normal", "Zuerst den Bart sticken.")], table_cells=["Garn 1321"])` gives the heading `"Anleitung Wichtel"` and a text containing `Bart` and `Garn 1321`.
  - A `.doc` file gives `None`.
- [ ] **Step 2: Run.** Expected: FAIL.
- [ ] **Step 3: Implement** to D-28 and D-29. The effective size of a chunk is `font_size * hypot(tm[0], tm[1]) * hypot(cm[0], cm[1])`, rounded to half a point. Open encrypted PDFs with an empty password, else give up.
- [ ] **Step 4: Run.** Expected: PASS.
- [ ] **Step 5: Commit.** `git commit -m "Extract text and headings from instructions"`

### Task 4.6: Title suggestion

**Files:**
- Create: `backend/src/hoopshelf/ingest/titles.py`; Modify: `backend/src/hoopshelf/ingest/__main__.py`
- Test: `backend/tests/ingest/test_titles.py`

**Interfaces:**
- Produces:

```python
@dataclass(frozen=True)
class TitleSuggestion:
    title: str
    source: Literal["pdf_heading", "zip_name"]
    detail: str


def clean_zip_name(zip_name: str) -> str: ...
def suggest_title(zip_name: str, pdf_headings: Sequence[str | None]) -> TitleSuggestion: ...
```

- Produces: the inspect command now also prints `"designs"` (name, formats, missing and doubled formats, likely match, measurements), `"title"` (the suggestion with source) and, with `--out`, writes `previews/<design name>.png`.

- [ ] **Step 1: Write failing tests.**

```python
@pytest.mark.parametrize(("zip_name", "expected"), [
    ("Herbstblaetter_2026.zip", "Herbstblaetter 2026"),
    ("Autumn-Leaves-Set.zip", "Autumn Leaves Set"),
    ("schulalphabet_applikation (1).zip", "Schulalphabet Applikation"),
    ("Weihnachts+Wichtel.ZIP", "Weihnachts Wichtel"),
    ("gnome.v2.zip", "Gnome V2"),
    ("FX_0423_4x4.zip", "FX 0423 4x4"),
    ("FOX_IN_THE_WOODS.zip", "FOX IN THE WOODS"),
    ("___.zip", "___"),
    (".zip", "Pattern"),
])
def test_clean_zip_name(zip_name, expected):
    assert clean_zip_name(zip_name) == expected


def test_pdf_heading_wins():
    suggestion = suggest_title("Herbstblaetter_2026.zip", [None, "Herbstblätter – Autumn Leaves Set"])
    assert suggestion == TitleSuggestion(
        "Herbstblätter – Autumn Leaves Set", "pdf_heading", "Herbstblätter – Autumn Leaves Set"
    )


def test_zip_name_is_the_fallback():
    assert suggest_title("Herbstblaetter_2026.zip", []) == TitleSuggestion(
        "Herbstblaetter 2026", "zip_name", "Herbstblaetter_2026.zip"
    )
```

- [ ] **Step 2: Run.** Expected: FAIL.
- [ ] **Step 3: Implement** to D-30 and D-31 and extend the command.
- [ ] **Step 4: Run.** Expected: PASS.
- [ ] **Step 5: Commit.** `git commit -m "Suggest a pattern title without outside help"`

**M4 verification:** `uv run python -m tests.builders school_alphabet /tmp/abc.zip && uv run python -m hoopshelf.ingest /tmp/abc.zip --out /tmp/abc` reports 27 designs, flags `ABC_O` and `Schul_ABC_O`, names `Schul_ABC_O` as the likely match, and writes 27 PNG files. Repeat with the real shop ZIPs from M3 and look at the previews and titles.

---

## M5: Upload pipeline end to end

**Goal:** She drops a ZIP in the browser, watches the steps, and the pattern appears in the library marked "To review". The same ZIP a second time shows "You already have this pattern". Works on laptop, tablet and phone.

**Settles:** D-10, D-11, D-12, D-13, D-23, D-27, D-32, D-33, D-34, D-35, D-39 (writing the index), D-57, D-58.

### Task 5.1: Pattern folders

**Files:**
- Create: `backend/src/hoopshelf/ingest/library.py`
- Test: `backend/tests/ingest/test_library.py`

**Interfaces:**
- Consumes: `Paths`.
- Produces:

```python
def pattern_folder_name(title: str, pattern_id: int) -> str: ...
def finalize_pattern_folder(paths: Paths, job_id: str, folder_name: str, zip_name: str) -> None: ...
def rename_pattern_folder(paths: Paths, old_name: str, new_name: str) -> None: ...
def delete_pattern_folder(paths: Paths, folder_name: str, pattern_id: int) -> None: ...
def reconcile_folders(paths: Paths, conn: sqlite3.Connection) -> None: ...
```

- `finalize_pattern_folder` moves `incoming/<job_id>.zip` to `<folder>/original/<zip_name>` (mode `0444`) and `incoming/<job_id>/` to `<folder>/files/`. Each move is skipped when its target exists and its source is gone, so a second call after a crash completes the work.
- `reconcile_folders` runs at startup: a pattern whose `folder_name` is missing on disk is matched to the folder that ends in ` (<id>)` and its row is updated. Staging of a job whose pattern exists is finalized into the pattern folder, not removed. If that move fails, the staging stays for the next start. Other entries in `incoming/` that belong to no queued or running job are removed.

- [ ] **Step 1: Write failing tests.**

```python
@pytest.mark.parametrize(("title", "expected"), [
    ("Autumn Leaves Set", "Autumn Leaves Set (12)"),
    ('A/B: "C"?', "A B C (12)"),
    ("Tree. ", "Tree (12)"),
    ("...", "Pattern (12)"),
    ("x" * 200, "x" * 80 + " (12)"),
])
def test_pattern_folder_name(title, expected):
    assert pattern_folder_name(title, 12) == expected
```

  Further tests: `finalize_pattern_folder` leaves the ZIP with the same SHA-256 and mode `0o444` and the tree under `files/`; calling it twice changes nothing; a run that is interrupted after the first move (simulate by moving the ZIP by hand) is completed by the next call; `rename_pattern_folder` to an existing name raises `FileExistsError`; `delete_pattern_folder` removes the library folder and `/data/previews/<id>`; `reconcile_folders` repairs a row whose folder was renamed on disk and clears a stray `incoming/abc.zip.part`.
- [ ] **Step 2: Run.** Expected: FAIL.
- [ ] **Step 3: Implement** to D-08, D-10 and D-11. Whitespace in the title part is collapsed and trailing dots and spaces are removed.
- [ ] **Step 4: Run.** Expected: PASS.
- [ ] **Step 5: Commit.** `git commit -m "Manage one readable folder per pattern"`

### Task 5.2: Job queue and worker

**Files:**
- Create: `backend/src/hoopshelf/db/jobs.py`, `backend/src/hoopshelf/jobs/__init__.py`, `jobs/worker.py`
- Test: `backend/tests/db/test_jobs.py`, `backend/tests/jobs/test_worker.py`

**Interfaces:**
- Produces in `db/jobs.py`:

```python
STEP_KEYS = ("uploading", "unpacking", "reading_designs", "checking_duplicates", "drawing_previews", "ai_suggestions")


@dataclass(frozen=True)
class Step:
    key: str
    state: str
    detail: dict


@dataclass(frozen=True)
class Job:
    id: str
    kind: str
    state: str
    filename: str | None
    size_bytes: int | None
    zip_sha256: str | None
    steps: tuple[Step, ...]
    pattern_id: int | None
    result: dict | None
    error: dict | None


class JobAbandoned(Exception): ...


def create_job(conn, *, job_id: str, kind: str, step_keys: Sequence[str], filename: str | None = None,
               size_bytes: int | None = None, zip_sha256: str | None = None, pattern_id: int | None = None) -> Job: ...
def get_job(conn, job_id: str) -> Job | None: ...
def list_active_jobs(conn) -> list[Job]: ...
def find_active_job_by_zip(conn, zip_sha256: str) -> Job | None: ...
def claim_next_job(conn) -> Job | None: ...
def ensure_running(conn, job_id: str) -> None: ...
def set_step(conn, job_id: str, key: str, state: str, detail: dict | None = None) -> None: ...
def attach_pattern(conn, job_id: str, pattern_id: int) -> None: ...
def finish_job(conn, job_id: str, result: dict) -> None: ...
def fail_job(conn, job_id: str, code: str, params: dict | None = None) -> None: ...
def requeue_interrupted(conn) -> int: ...
def delete_finished_before(conn, cutoff_iso: str) -> int: ...
```

- Produces in `jobs/worker.py`: `JobHandler = Callable[[sqlite3.Connection, Job], dict]` (returns the job result) and

```python
class Worker:
    def __init__(self, db_file: Path, handlers: Mapping[str, JobHandler], *,
                 poll_seconds: float = 0.5, job_timeout_seconds: float = 900.0) -> None: ...
    def start(self) -> None: ...
    def stop(self) -> None: ...
    def wake(self) -> None: ...
    def run_pending(self) -> int: ...
```

- Rules: `claim_next_job` takes the oldest queued job inside `BEGIN IMMEDIATE`. `set_step`, `attach_pattern` and `finish_job` change a job only while its state is `running`. `ensure_running` raises `JobAbandoned` otherwise; handlers call it inside every write transaction. `fail_job` also marks the active step `failed`. `run_pending` handles all queued jobs in the calling thread and returns how many it ran; tests use it instead of `start`.
- The loop thread runs each job in its own daemon thread and waits `job_timeout_seconds` for it. When the wait runs out it calls `fail_job(..., "timed_out")` and moves on. A handler that raises `IngestError` fails the job with that code and params, `JobAbandoned` is swallowed, anything else fails it with `internal_error` and is logged with its traceback.

- [ ] **Step 1: Write failing tests.** Jobs are claimed oldest first and never twice; `set_step(conn, id, "unpacking", "done", {"file_count": 27})` changes only that step; `requeue_interrupted` turns a `running` job back into `queued` and resets its `active` step to `pending`; `run_pending` stores the handler's return value as `result` and sets `done`; a handler raising `IngestError("damaged_zip")` gives state `failed`, `error == {"code": "damaged_zip", "params": {}}` and the active step `failed`; a handler raising `RuntimeError` gives `internal_error`; with `job_timeout_seconds=0.2` a handler that sleeps one second ends as `timed_out`, the next job still runs, and the late handler's `finish_job` call changes nothing.
- [ ] **Step 2: Run.** Expected: FAIL.
- [ ] **Step 3: Implement** to D-32 and D-35.
- [ ] **Step 4: Run.** Expected: PASS.
- [ ] **Step 5: Commit.** `git commit -m "Add an in-process job queue backed by SQLite"`

### Task 5.3: Ingest pipeline

**Files:**
- Create: `backend/src/hoopshelf/db/patterns.py`, `ingest/duplicates.py`, `ingest/pipeline.py`, `backend/src/hoopshelf/search/__init__.py`, `search/index.py`
- Modify: `backend/tests/builders/scenarios.py` (add `herbst_basics_zip`)
- Test: `backend/tests/ingest/test_pipeline.py`, `test_duplicates.py`, `backend/tests/search/test_index.py`

**Interfaces:**
- Consumes: `unpack_zip`, `classify_file`, `group_designs`, `choose_preview_source`, `describe`, `render_stitch_preview`, `write_derivatives`, `read_document`, `suggest_title`, `finalize_pattern_folder`, the job functions, `load_settings`.
- Produces:

```python
def make_ingest_handler(paths: Paths, limits: IngestLimits) -> JobHandler: ...
def find_pattern_by_zip_sha256(conn, zip_sha256: str) -> int | None: ...


@dataclass(frozen=True)
class MatchingFile:
    file_id: int
    design_id: int | None
    other_pattern_id: int


def find_matching_files(conn, pattern_id: int) -> list[MatchingFile]: ...
def choose_default_cover(conn, pattern_id: int) -> int | None: ...
def reindex_pattern(conn, pattern_id: int) -> None: ...
def remove_from_index(conn, pattern_id: int) -> None: ...
```

- `db/patterns.py` holds the row functions the pipeline and later tasks share: `insert_pattern`, `insert_design`, `insert_file`, `insert_image`, `get_pattern`, `list_designs`, `list_files`, `list_images`, `set_cover`, `delete_pattern_rows`, `touch_pattern`. Each takes `conn` first and returns ids or `sqlite3.Row` objects.
- `herbst_basics_zip` builds `Herbst_Basics.zip` with `HB_eiche_100` in EXP, PES, JEF, DST and one more design. `embroidery_bytes` is deterministic and scenario designs take their shape from the design name, so `HB_eiche_100` has the same bytes in both archives.
- Order of work in the handler, with the step it reports under:
  1. `unpacking`: `unpack_zip` into `paths.incoming_unpack_dir(job.id)`. Detail `{"file_count": n}`.
  2. `reading_designs`: classify, group, read each design's preview source and its measurements, read the instructions, suggest the title. One transaction inserts the pattern (status `to_review`), designs and files and attaches the pattern to the job. Then `finalize_pattern_folder`. Detail `{"design_count": n, "format_count": n}`.
  3. `checking_duplicates`: `find_matching_files`. Detail `{"matching_file_count": n, "pattern_count": n}`.
  4. `drawing_previews`: per design, draw the PNG into a temp file, write the two derivatives, insert the `stitch` image row; per photo, write derivatives and insert the `photo` row. Detail `{"done": i, "total": n}` after every design. Then `choose_default_cover` and `reindex_pattern`.
  5. Return `{"title", "design_count", "format_count", "has_duplicate_files"}`.
- A job that already has a pattern (it was interrupted after step 2) skips to `finalize_pattern_folder`, deletes the pattern's image rows and derivatives, and continues at step 3. A job without a pattern clears its unpack folder and starts at step 1.
- On `IngestError` before the pattern exists, the handler removes the staged ZIP and the unpack folder before re-raising.
- A failure after the pattern exists leaves the pattern in place, marked to review. The job ends `failed` and keeps its `pattern_id`, so the interface can say that the pattern is there but incomplete.
- `find_matching_files` compares `sha256` of files with kind `embroidery` against files of other patterns.
- `reindex_pattern` replaces the pattern's row in `pattern_search`. `tags` and `design_names` hold one name per line; `design_comments` one comment per line; `pdf_text` and `docx_text` the extracted text of the instruction files of that type.

- [ ] **Step 1: Write failing tests.** Each test stages a scenario ZIP as an upload would (helper `stage_upload(paths, conn, zip_path) -> Job` in `tests/conftest.py`), runs the handler through `Worker.run_pending()` and inspects database and disk.
  - `test_autumn_leaves`: title `"Herbstblätter – Autumn Leaves Set"` with source `pdf_heading`; status `to_review`; 6 designs with 4 files each and all four measurements set; 7 images (1 photo, 6 stitch) with both derivative files on disk; the cover is the photo; the PDF row has `extracted_text`, `heading` and `page_count == 1`; one file of kind `other`; `<library>/Herbstblätter – Autumn Leaves Set (1)/original/Herbstblaetter_2026.zip` has the SHA-256 of the upload and mode `0o444`; `incoming/` is empty; step details are `{"file_count": 27}`, `{"design_count": 6, "format_count": 4}` and `{"done": 6, "total": 6}`; the result is `{"title": ..., "design_count": 6, "format_count": 4, "has_duplicate_files": False}`.
  - `test_fox_has_no_photo`: title `"FX 0423 4x4"` with source `zip_name`; the cover is the stitch preview.
  - `test_nested_format_archives`: `christmas_gnome_zip` gives 2 designs with 3 files each.
  - `test_damaged_embroidery_file` (Review Focus 1): `A.pes` holds random bytes, `B.pes` is valid. The job is `done`, design `A` has null measurements and no image, design `B` has both.
  - `test_unreadable_format`: a lone `x.art` gives one design with one file and no image.
  - `test_zip_without_embroidery_files` (Review Focus 3): a PDF and a text file give a pattern with 0 designs, 1 instruction, 1 other file, no cover, job `done`.
  - `test_rejected_archive_leaves_nothing` (Review Focus 4): a traversal archive fails with `unsafe_path`; there is no pattern row and nothing in `incoming/`.
  - `test_restart_before_the_pattern_exists` (Review Focus 4): mark the job `running`, leave a half-filled unpack folder, call `requeue_interrupted` and `run_pending`. One complete pattern.
  - `test_restart_after_the_pattern_exists` (Review Focus 4): let `finalize_pattern_folder` raise after its first move on the first run, then `requeue_interrupted` and `run_pending`. One pattern, files in place, 7 images, job `done`.
  - `test_matching_files_are_found`: ingest `herbst_basics_zip`, then `autumn_leaves_zip`. `checking_duplicates` has `{"matching_file_count": 4, "pattern_count": 1}`, the result has `has_duplicate_files` true, and all four `MatchingFile` rows point at the first pattern.
  - `test_index_row`: after `test_autumn_leaves`, `MATCH '"leinen"*'` and `MATCH '"eiche"*'` both return the pattern id, and a second `reindex_pattern` leaves exactly one row.
- [ ] **Step 2: Run.** Expected: FAIL.
- [ ] **Step 3: Implement.**
- [ ] **Step 4: Run `uv run pytest`.** Expected: PASS.
- [ ] **Step 5: Commit.** `git commit -m "Turn an uploaded archive into a pattern"`

### Task 5.4: Reading the library

**Files:**
- Create: `backend/src/hoopshelf/api/presenters.py`, `api/patterns.py`, `api/images.py`
- Modify: `backend/src/hoopshelf/api/schemas.py`, `api/library.py`, `settings/formats.py`, `main.py`
- Test: `backend/tests/api/test_patterns_list.py`, `test_images.py`, `backend/tests/settings/test_formats.py`

**Interfaces:**
- Produces: `sort_formats(formats: Iterable[str], preferred: str) -> list[str]` (D-57), `present_pattern_summaries(conn, pattern_ids: Sequence[int], settings: Settings) -> list[PatternSummary]`.
- Produces: `GET /api/patterns?status=&limit=&offset=` returning `PatternList {items: [PatternSummary], total}`, newest first, `limit` default 60 and at most 200. `GET /api/images/{id}/thumb` and `/full` return the WebP file with `Cache-Control: private, max-age=31536000, immutable`. Image URLs carry the version: `/api/images/87/thumb?v=1`.
- Produces: fixture `uploaded(scenario) -> int` in `tests/conftest.py`, which posts nothing yet: it stages and ingests a scenario and returns the pattern id. Task 5.5 switches it to the real endpoint.

- [ ] **Step 1: Write failing tests.**

```python
def test_sort_formats_puts_preferred_first_then_tile_order():
    assert sort_formats({"DST", "JEF", "PES", "EXP"}, "EXP") == ["EXP", "PES", "JEF", "DST"]
    assert sort_formats({"HUS", "PES", "JEF"}, "EXP") == ["PES", "JEF", "HUS"]
    assert sort_formats({"SEW", "PCS", "PES"}, "PES") == ["PES", "PCS", "SEW"]
```

  API tests: after `autumn_leaves`, the one list item has `design_count == 6`, `formats == ["EXP", "PES", "JEF", "DST"]`, `preferred_format == "EXP"`, `has_preferred_format is True`, `cover["kind"] == "photo"`, `status == "to_review"`, `match is None`; after `christmas_gnome`, `has_preferred_format is False` and `formats == ["PES", "JEF", "HUS"]`; `status=saved` returns nothing; the thumb URL answers `image/webp` with the immutable cache header; an unknown image id is 404 `image_not_found`; the summary is `{"pattern_count": 1, "design_count": 6, "to_review_count": 1}`.
- [ ] **Step 2: Run.** Expected: FAIL.
- [ ] **Step 3: Implement,** regenerate the API types.
- [ ] **Step 4: Run backend tests and `scripts/generate-api-types.sh --check`.** Expected: PASS.
- [ ] **Step 5: Commit.** `git commit -m "List patterns and serve their images"`

### Task 5.5: Upload API

**Files:**
- Create: `backend/src/hoopshelf/api/uploads.py`
- Modify: `backend/src/hoopshelf/main.py` (worker in the lifespan), `backend/tests/conftest.py`
- Test: `backend/tests/api/test_uploads.py`

**Interfaces:**
- Produces: `create_app(config: Config, *, start_worker: bool = True) -> FastAPI`. The lifespan runs `migrate`, `ensure_directories`, `reconcile_folders`, `requeue_interrupted`, `delete_finished_before` (seven days), builds the `Worker` with `{"ingest": make_ingest_handler(...)}`, stores it in `app.state.worker` and starts it unless `start_worker` is false. Tests pass false and call `app.state.worker.run_pending()`.
- Produces: `POST /api/uploads?filename=<name>` (`async def`), answering 202 `{"outcome": "accepted", "job": JobOut}` or 200 `{"outcome": "duplicate_zip", "existing": PatternSummary}`; `GET /api/uploads` returning `{"jobs": [JobOut]}` for queued and running jobs; `GET /api/uploads/{job_id}`.
- Order of checks in the POST:
  1. `filename` must end in `.zip` without regard to case, else 400 `not_a_zip`. The name is passed through `sanitize_component`.
  2. A `Content-Length` above `config.max_upload_bytes` is 413 `upload_too_large` with params `{"max_mb": n}` before any byte is read.
  3. The body is streamed with `request.stream()` into `paths.incoming_part(job_id)` while hashing and counting. Passing the limit deletes the part file and answers 413. A client that disconnects deletes the part file; no job row exists yet.
  4. Zero bytes is 400 `empty_upload`. A file that `zipfile.is_zipfile` rejects is 400 `not_a_zip`.
  5. A pattern with the same SHA-256 gives `duplicate_zip`; the part file is deleted.
  6. A queued or running job with the same SHA-256 is returned as `accepted` and the part file is deleted, so a double submit does not ingest twice.
  7. Otherwise the part file is renamed to `<job_id>.zip`, the job is created with `uploading` already `done`, and the worker is woken.
- `ai_suggestions` is part of the job's steps only when AI is enabled (from M10).

- [ ] **Step 1: Write failing tests.**
  - `test_accepted_upload_becomes_a_pattern`: 202, the five step keys without `ai_suggestions` in order, `uploading` done; after `run_pending` the job is `done` with a `pattern_id` and `result["design_count"] == 6`.
  - `test_same_zip_again`: 200 `duplicate_zip` with the existing pattern's id and `created_at`; no second job; `incoming/` empty; one folder in the library.
  - `test_same_zip_while_the_first_is_queued`: both answers carry the same job id.
  - `test_wrong_extension`, `test_text_file_named_zip`, `test_empty_body`: 400 with `not_a_zip`, `not_a_zip`, `empty_upload`.
  - `test_declared_size_above_the_limit`: with a 1 MB limit, 413 `upload_too_large` and `params == {"max_mb": 1}`.
  - `test_streamed_size_above_the_limit`: a chunked body without length gives 413 and leaves no part file.
  - `test_broken_upload_leaves_nothing` (Review Focus 4): a body iterator that raises after its first chunk. No job row, nothing in `incoming/`.
  - `test_failed_job_reports_its_code`: a traversal archive, then `run_pending`. State `failed`, `error["code"] == "unsafe_path"`, step `unpacking` is `failed`.
  - `test_unknown_job`: 404 `job_not_found`.
  - `test_active_jobs_are_listed`: `GET /api/uploads` shows the queued job and is empty after `run_pending`.
- [ ] **Step 2: Run.** Expected: FAIL.
- [ ] **Step 3: Implement** to D-12, D-13 and D-23, regenerate the API types.
- [ ] **Step 4: Run backend tests and the API types check.** Expected: PASS.
- [ ] **Step 5: Commit.** `git commit -m "Accept archive uploads and report their progress"`

### Task 5.6: Uploading in the browser on laptop and tablet

**Files:**
- Create: `frontend/src/lib/api/upload.ts`, `frontend/src/lib/stores/upload.svelte.ts`
- Create in `frontend/src/lib/components/`: `Dropzone.svelte`, `ProgressStep.svelte`, `UploadProgressPanel.svelte`, `UploadReadyPanel.svelte`, `PatternLink.svelte`
- Create in `frontend/src/lib/features/upload/`: `WindowDropTarget.svelte`, `UploadCorner.svelte`, `DuplicateZipPanel.svelte`, `UploadFailedBanner.svelte`
- Modify: `frontend/src/routes/+layout.svelte`, `frontend/src/lib/components/TopBar.svelte`, both catalogs
- Test: `frontend/src/lib/stores/upload.test.ts`, `frontend/src/lib/components/UploadProgressPanel.svelte.test.ts`

**Interfaces:**
- Produces: `uploadZip(file: File, onProgress: (sentBytes: number, totalBytes: number) => void, signal?: AbortSignal): Promise<UploadAnswer>`, built on `XMLHttpRequest` with the request header and `Content-Type: application/zip`. A non-2xx answer rejects with `{ code, params }` from the error body.
- Produces: the `upload` store. Phases `idle`, `uploading`, `processing`, `ready`, `duplicate`, `failed`. Fields `filename`, `sentBytes`, `totalBytes`, `secondsLeft`, `job`, `existing`, `error`. Methods `start(files: File[])`, `dismiss()`, `resume()`. `estimateSecondsLeft(samples: { at: number; sent: number }[], total: number): number | null` is exported for its test and uses the last three seconds of samples.
- Behavior: `start` refuses more than one file (`one_zip_at_a_time`) and a name that does not end in `.zip` (`not_a_zip`) without contacting the server. While processing, the store polls `GET /api/uploads/{id}` every 500 ms and stops on `done` or `failed`. `resume` runs once at app start, asks `GET /api/uploads` and adopts the newest active job, so a reload keeps the panel. When a job finishes, the store refreshes the library summary and the open pattern list.
- Copy, verbatim from the design file. Dropzone: "Drop a pattern ZIP here", "One ZIP at a time", "Choose ZIP file". Window overlay: "Drop to add to your library". Step labels: "Uploading", "Unpacking", "Reading designs", "Drawing previews", "Getting AI suggestions", "Checking for duplicates". Step details: "6.8 MB · about 3 seconds left", "27 files found", "6 designs in 4 formats", "4 of 6 designs", "Waiting", "Same ZIP found". Under the steps: "You can keep browsing." Ready panel: "Ready to review", "6 designs · 4 formats", "Later", "Review now", "“Later” keeps it in the library, marked To review." Duplicate dialog: "You already have this pattern", "Herbstblaetter_2026.zip is identical to a ZIP you uploaded on 18 Dec 2026. Nothing new was added.", "Open existing pattern", "Close".
- D-58: nothing navigates on its own. "Review now" goes to `/patterns/{id}/review`, "Later" dismisses the panel.
- The panel has no row for `checking_duplicates` (D-34) and a row for `ai_suggestions` only when the job has that step.
- Failure copy does not exist in the design file. The catalogs get provisional texts for the codes `not_a_zip`, `one_zip_at_a_time`, `upload_too_large`, `empty_upload`, `encrypted_zip`, `damaged_zip`, `unsafe_path`, `too_many_files`, `file_too_large`, `unpacked_too_large`, `suspicious_compression`, `timed_out`, `internal_error` and for a lost connection. See open question 5.

- [ ] **Step 1: Write failing tests.** Store tests with a fake `uploadZip` and fake timers: two files give `failed` with `one_zip_at_a_time` and no request; `photo.jpg` gives `not_a_zip`; an accepted upload moves through `uploading`, `processing`, `ready` and polls every 500 ms; a `duplicate_zip` answer gives phase `duplicate` with `existing`; a failed job gives `failed` with its code; `resume` adopts a running job. `estimateSecondsLeft` returns 3 for 2 MB per second and 6 MB left, and `null` with fewer than two samples. The panel test renders a job with `drawing_previews` active and detail `{done: 4, total: 6}` and expects "4 of 6 designs", two done steps and no "Checking for duplicates" row.
- [ ] **Step 2: Run.** Expected: FAIL.
- [ ] **Step 3: Implement.** The Upload button in `TopBar` opens a hidden file input with `accept=".zip,application/zip"`. `WindowDropTarget` listens on `window` and reacts only to drags that carry files.
- [ ] **Step 4: Run unit tests, `npm run check`, `npm run lint`.** Expected: PASS.
- [ ] **Step 5: Commit.** `git commit -m "Upload archives from the browser with live progress"`

### Task 5.7: Phone upload screen, library grid and end-to-end run

**Files:**
- Create: `frontend/src/lib/components/PatternCard.svelte`, `PhonePageHeader.svelte`; `frontend/src/lib/features/library/PatternGrid.svelte`
- Modify: `frontend/src/routes/upload/+page.svelte`, `frontend/src/routes/+page.svelte`, `frontend/src/routes/+page.ts`
- Create: `frontend/src/routes/patterns/[id]/review/+page.svelte` (stub with the title, replaced in M6)
- Create: `frontend/e2e/fixtures.ts`, `frontend/e2e/upload.spec.ts`; Modify: `scripts/e2e-server.sh`
- Test: `frontend/src/lib/components/PatternCard.svelte.test.ts`

**Interfaces:**
- Produces: `PatternCard` props `pattern: PatternSummary`. It shows the cover or a neutral placeholder, the title, "Seasons · 6 designs" (category omitted when there is none), the preferred format as `FormatPill` with "+ PES, JEF, DST" beside it, or "No EXP" with "PES, JEF, HUS", and the Badge "To review".
- Produces: grid columns 2 on phone, 3 on tablet, 4 from 1200 px, 5 from 1500 px. `SkeletonCard`s fill the grid while the first page loads.
- Produces: the phone route `/upload` with the four states of flow 5. Copy: "Add a pattern", "Pick the ZIP you just downloaded. It’s usually in Files → Downloads.", "Choose ZIP file", "Adding your pattern", "Checking your pattern", "You can leave this screen. The upload keeps going and shows up under To review.", "Ready to review", "Review now", "Later", "Keeps it under To review". In the duplicate case the screen shows the step list of "Duplicate (a): Phone", with "Uploading" done and the row "Checking for duplicates" with "Same ZIP found", and below it the notice with "Open existing pattern" and "Close". On laptop and tablet `/upload` redirects to `/`.
- Produces: `e2e/fixtures.ts` exports `test` with a `sampleZip(name)` fixture, which builds a scenario with `uv run --project ../backend python -m tests.builders <name> <tmp>`, and a `resetLibrary()` fixture. `scripts/e2e-server.sh` sets `HOOPSHELF_E2E=1`, which makes the backend register `POST /api/testing/reset` (drops all patterns, jobs and settings). The route does not exist without that variable; a backend test asserts both cases.

- [ ] **Step 1: Write failing tests.** The card test covers the two format lines and the badge. `upload.spec.ts` on all three projects: choose `autumn_leaves` through the file input; "Unpacking" appears; "Ready to review" with "6 designs · 4 formats" appears; "Later" leaves one card with the Badge "To review" and the navigation count 1; uploading the same file again shows "You already have this pattern", and "Open existing pattern" leads to `/patterns/1/review`. Laptop only: dropping the file on the window shows "Drop to add to your library" and starts the upload. Phone only: the flow runs on `/upload` with the phone texts.
- [ ] **Step 2: Run.** Expected: FAIL.
- [ ] **Step 3: Implement.**
- [ ] **Step 4: Run `npm run build && npm run test:e2e`.** Expected: PASS in `phone`, `tablet`, `laptop`.
- [ ] **Step 5: Commit.** `git commit -m "Show uploaded patterns in the library on every screen size"`

**M5 verification:** After the merge, pull `ghcr.io/jonasdoebertin/hoopshelf:edge` on the NAS with the compose file, upload three real shop ZIPs from the laptop and one from the phone. Check: the steps move, the cards appear, `/library/<title> (<id>)/` holds `original/` and `files/` with owner `99:100`, a second upload of the same ZIP is refused with the notice, and `docker restart hoopshelf` during an upload of a large ZIP ends in a complete pattern or a clear failure. Write down how long "Drawing previews" takes for the largest set; this decides whether the fallback in D-25 is needed.

---

## M6: Review and corrections

**Goal:** The review page shows what Hoopshelf found and lets her fix it: title, category, tags, notes, cover, design names and comments, files moved or deleted. Then she saves, finishes later or discards. It works for six designs and for 27, on laptop, tablet and phone.

**Settles:** D-21 (renaming), D-22 (live flags), D-36, D-37, D-38, D-41, D-59, D-60.

### Task 6.1: Pattern detail and file routes

**Files:**
- Modify: `backend/src/hoopshelf/api/presenters.py`, `api/patterns.py`, `api/schemas.py`
- Create: `backend/src/hoopshelf/api/files.py`, `backend/src/hoopshelf/previews/hoops.py`
- Test: `backend/tests/api/test_pattern_detail.py`, `test_file_routes.py`, `backend/tests/previews/test_hoops.py`

**Interfaces:**
- Consumes: `assess_designs`, `find_matching_files`, `sort_formats`.
- Produces: `present_pattern_detail(conn, pattern_id: int, settings: Settings) -> PatternDetail | None`, `GET /api/patterns/{id}`.
- Produces: `GET /api/files/{id}/download` (attachment under the file's own name, `application/octet-stream`) and `GET /api/files/{id}/view` (PDF instructions only, `application/pdf`, `Content-Disposition: inline`; anything else is 404 `not_viewable`). Both read from the pattern's `files/` folder and refuse a `stored_path` that resolves outside it.
- Produces: `HOOP_SIZES_MM = ((100, 100), (130, 180), (160, 260), (200, 300), (260, 400))` and `hoop_for(width_mm: float, height_mm: float) -> str | None`, the smallest hoop the design fits in either orientation, written like `"10x10"`. `PatternDetail.hoop_sizes` lists the distinct hoops of the designs in ascending order (D-62).
- D-59: a file with a `design_id` is listed in that design. Without one, kind `image` goes to `images`, kind `instruction` to `instructions`, and everything else, including an embroidery file she moved out of its design, to `other_files`.
- Within a design, files are ordered by `sort_formats`. `downloads` lists one entry per format present in any design, in the same order.

- [ ] **Step 1: Write failing tests.**
  - `autumn_leaves`: 6 designs in natural order; the first file of every design is the EXP with `is_preferred` true; `title_suggestion == {"value": "Herbstblätter – Autumn Leaves Set", "source": "pdf_heading", "detail": "Herbstblätter – Autumn Leaves Set"}`; 7 images with exactly one `is_cover`; `instructions[0]` has `document_type == "pdf"`, `page_count == 1` and a `view_url`; one entry in `other_files`; `file_count == 27`; `needs_look_count == 0`; `duplicate_matches == []`; `downloads[0] == {"format": "EXP", "file_count": 6, "total_bytes": <sum>, "is_preferred": True}`; `hoop_sizes == ["10x10", "13x18"]`.
  - `school_alphabet`: 27 designs; `needs_look_count == 2`; `ABC_O` has `missing_formats == ["EXP", "VP3"]`, `needs_look` true and `likely_match_design_id` equal to the id of `Schul_ABC_O`; `Schul_ABC_O` has `missing_formats == ["PES"]`.
  - `herbst_basics` then `autumn_leaves`: `duplicate_matches` has one entry whose pattern title is `"Herbst Basics"` and whose four files name the design `HB_eiche_100` and the formats EXP, PES, JEF, DST.
  - Unknown id: 404 `pattern_not_found`.
  - `hoop_for(94, 98) == "10x10"`, `hoop_for(170, 120) == "13x18"`, `hoop_for(100, 100) == "10x10"`, `hoop_for(500, 500) is None`.
  - File routes: the download has the stored bytes and an attachment header with the file name; `view` on the PDF is `application/pdf` and inline; `view` on a PES is 404 `not_viewable`; every answer carries `nosniff`.
- [ ] **Step 2: Run.** Expected: FAIL.
- [ ] **Step 3: Implement,** regenerate the API types.
- [ ] **Step 4: Run.** Expected: PASS.
- [ ] **Step 5: Commit.** `git commit -m "Describe a pattern with its designs, files and flags"`

### Task 6.2: Categories and tags

**Files:**
- Create: `backend/src/hoopshelf/db/taxonomy.py`, `backend/src/hoopshelf/api/taxonomy.py`
- Test: `backend/tests/api/test_taxonomy.py`

**Interfaces:**
- Produces: `list_categories(conn) -> list[sqlite3.Row]` (id, name, pattern_count, ordered by name), `get_or_create_category(conn, name: str) -> tuple[int, bool]`, `rename_category(conn, category_id: int, name: str) -> None`, `delete_category(conn, category_id: int) -> None`, `set_pattern_tags(conn, pattern_id: int, names: Sequence[str]) -> None`, `suggest_tags(conn, prefix: str, limit: int = 20) -> list[sqlite3.Row]`.
- Produces: `GET /api/categories` (`{"categories": [{id, name, pattern_count}]}`), `POST /api/categories` (201 when created, 200 with the existing one when the name exists without regard to case), `PATCH /api/categories/{id}` (409 `category_exists` on a name clash), `DELETE /api/categories/{id}` (204), `GET /api/tags?q=` (`{"tags": [{name, pattern_count}]}`, most used first, prefix match without regard to case; without `q` the 20 most used).
- Rules: names are trimmed and inner whitespace is collapsed. Category names have 1 to 60 characters, tags 1 to 50. `set_pattern_tags` drops empty names, removes repeats without regard to case, reuses an existing tag with its stored spelling and deletes tags no pattern uses any more. Renaming or deleting a category reindexes its patterns.

- [ ] **Step 1: Write failing tests.** `Kids` then `kids` gives one category and answers 201 then 200; renaming `Kids` to an existing `Fonts` is 409; deleting a category leaves its patterns with `category == None` and a search for its name no longer matches them; after a rename the new name matches in `pattern_search`; `[" Baby ", "baby", "gift", ""]` stores two tags; removing the last use of a tag deletes its row; `GET /api/tags?q=ba` returns `baby` and not `gift`; a 61-character category name is 422 `invalid_request`.
- [ ] **Step 2: Run.** Expected: FAIL.
- [ ] **Step 3: Implement,** regenerate the API types.
- [ ] **Step 4: Run.** Expected: PASS.
- [ ] **Step 5: Commit.** `git commit -m "Manage categories and tags"`

### Task 6.3: Editing, saving and deleting a pattern

**Files:**
- Modify: `backend/src/hoopshelf/api/patterns.py`, `api/schemas.py`, `db/patterns.py`
- Test: `backend/tests/api/test_pattern_edit.py`

**Interfaces:**
- Consumes: `rename_pattern_folder`, `pattern_folder_name`, `delete_pattern_folder`, `set_pattern_tags`, `reindex_pattern`, `remove_from_index`.
- Produces: `PATCH /api/patterns/{id}` with optional `title` (1 to 200 characters after trimming), `category_id` (number or null), `tags` (list), `notes` (up to 20,000 characters), `cover_image_id`, `status` (only `"saved"`). It answers with the full `PatternDetail`.
- Produces: `DELETE /api/patterns/{id}`, 204. It removes rows, index row, library folder, previews and tags left without a pattern.
- A title change renames the folder first and commits the new `folder_name` after. If the process dies in between, `reconcile_folders` repairs the row at the next start.

- [ ] **Step 1: Write failing tests.** A new title renames the folder on disk and in the row, and the original ZIP keeps its SHA-256; a title of spaces is 422; `category_id` of a missing category is 422 `invalid_request`; `cover_image_id` of another pattern is 422 `invalid_cover`; `status: "saved"` lowers `to_review_count` by one; `status: "to_review"` is 422; notes become searchable (`MATCH '"vlies"*'`); deleting removes the folder, `/data/previews/<id>`, the index row and orphaned tags, and the same ZIP can be uploaded again as a new pattern; every PATCH answer is a complete `PatternDetail`.
- [ ] **Step 2: Run.** Expected: FAIL.
- [ ] **Step 3: Implement,** regenerate the API types.
- [ ] **Step 4: Run.** Expected: PASS.
- [ ] **Step 5: Commit.** `git commit -m "Edit, save and delete patterns"`

### Task 6.4: Corrections to designs and files

**Files:**
- Create: `backend/src/hoopshelf/ingest/corrections.py`, `backend/src/hoopshelf/api/designs.py`
- Modify: `backend/src/hoopshelf/api/files.py`
- Test: `backend/tests/ingest/test_corrections.py`, `backend/tests/api/test_corrections_api.py`

**Interfaces:**
- Produces, each returning the pattern id:

```python
def rename_design(conn, design_id: int, name: str) -> int: ...
def set_design_comment(conn, design_id: int, comment: str) -> int: ...
def move_file(conn, paths: Paths, settings: Settings, file_id: int, design_id: int | None) -> int: ...
def delete_file(conn, paths: Paths, settings: Settings, file_id: int) -> int: ...
def refresh_design(conn, paths: Paths, settings: Settings, design_id: int) -> None: ...
```

- Produces: `PATCH /api/designs/{id}` (`name`, `comment`), `PATCH /api/files/{id}` (`design_id`), `DELETE /api/files/{id}`. All answer with `PatternDetail`.
- Rules (D-37):
  - Only files of kind `embroidery` or `other` move, else 422 `file_not_movable`. The target design must belong to the same pattern, else 422 `design_not_in_pattern`.
  - A file of kind `other` that moves into a design gets its upper-case extension as `format`; moving it out clears `format` again. The `kind` never changes.
  - A design left without files is deleted with its stitch image. Source and target design are refreshed: preview source, measurements and preview are computed again and `images.version` goes up, or the image is removed when nothing reads any more. When the cover disappears, `choose_default_cover` picks the next one.
  - `delete_file` works for every kind. It removes the file under `files/`, its row, and for a photo its image row and derivatives.
  - Design names are 1 to 120 characters and unique within the pattern without regard to case, else 409 `design_name_taken`. Comments have up to 2,000 characters.
  - Every correction ends with `reindex_pattern` and `touch_pattern`. Nothing under `original/` is touched, and no file under `files/` is moved or renamed.

- [ ] **Step 1: Write failing tests.**
  - `test_moving_the_misnamed_file_clears_both_flags`: in `school_alphabet`, move `ABC_O.pes` into `Schul_ABC_O`. 26 designs remain, `needs_look_count == 0`, the stitch image of `ABC_O` is gone from table and disk, the file is still at its `stored_path`, and the original ZIP has its old SHA-256.
  - `test_move_to_other_files_and_back`: the file shows up in `other_files`, then in the design again.
  - `test_moving_the_preview_source_redraws`: a design with PES and EXP loses its PES. `preview_source_file_id` is now the EXP, the version is 2 and the `thumb_url` differs.
  - `test_cover_follows_when_its_design_disappears`: in `fox`, moving both files to "Other files" leaves no design and `cover is None`.
  - `test_other_file_can_join_a_design`: a `.xyz` file moved into a design is listed there with format `XYZ` and the design is not flagged.
  - `test_delete_file`: the file is gone from disk and listing, the ZIP is unchanged.
  - `test_deleting_the_last_file_removes_the_design`.
  - `test_images_and_instructions_do_not_move`: 422 `file_not_movable`.
  - `test_target_in_another_pattern_is_rejected`: 422 `design_not_in_pattern`.
  - `test_rename_design`: the new name is in the answer, designs are in natural order of the new names, the name is searchable, a clash is 409 `design_name_taken`.
  - `test_design_comment_is_searchable`.
- [ ] **Step 2: Run.** Expected: FAIL.
- [ ] **Step 3: Implement,** regenerate the API types.
- [ ] **Step 4: Run.** Expected: PASS.
- [ ] **Step 5: Commit.** `git commit -m "Correct how files are grouped into designs"`

### Task 6.5: Review page on laptop and tablet

**Files:**
- Create in `frontend/src/lib/components/`: `Combobox.svelte`, `TagInput.svelte`, `StitchPreview.svelte`, `DesignItem.svelte`, `FileRow.svelte`, `GalleryThumb.svelte`, `GalleryMoreTile.svelte`, `DocumentPreview.svelte`, `StickyActionBar.svelte`
- Create in `frontend/src/lib/features/editor/`: `PatternEditor.svelte`, `DetailsSection.svelte`, `DesignsSection.svelte`, `FilesSection.svelte`, `CoverSection.svelte`, `DuplicateFilesBanner.svelte`
- Create: `frontend/src/lib/stores/editor.svelte.ts`
- Modify: `frontend/src/routes/patterns/[id]/review/+page.svelte`; Create: `+page.ts` there, `frontend/src/routes/patterns/[id]/+page.svelte` and `+page.ts` (title, cover and a link "Edit" for now, replaced in M8)
- Test: `frontend/src/lib/stores/editor.test.ts`, `frontend/src/lib/components/Combobox.svelte.test.ts`, `TagInput.svelte.test.ts`, `DesignItem.svelte.test.ts`

**Interfaces:**
- Consumes: every route from Tasks 6.1 to 6.4.
- Produces: `createEditor(detail: PatternDetail)` with `pattern` (reactive), `saving`, `setTitle`, `setNotes`, `setCategory`, `createCategory(name)`, `setTags`, `setCover(imageId)`, `renameDesign(id, name)`, `setDesignComment(id, text)`, `moveFile(fileId, designId | null)`, `deleteFile(fileId)`, `save()`, `discard()`, `flush()`.
- Saving (D-36): text fields send their PATCH 600 ms after the last keystroke and at once on blur; `flush()` sends what is pending and is awaited before any navigation. Every answer replaces `pattern`, except for a field that has focus and unsent text. A failed request keeps the typed value and raises a danger `Toast`.
- `+page.ts` loads the detail and redirects a saved pattern to `/patterns/{id}`.
- Copy, verbatim. Header: "Review new pattern", "From Herbstblaetter_2026.zip · 27 files", "Discard upload", "Finish later", "Save to library". Details: "Details", "Title", "Suggested from the PDF heading “Herbstblätter – Autumn Leaves Set”" or "Cleaned up from “Schulalphabet_Applikation.zip”", "Category", "Pick one or type to create a new one", "Create category “Christmas”", "Tags", "Add a tag…", "Existing:", "+ baby", "Notes (your own instructions)". Designs: "Designs", "6 designs · 24 files". Menu on a design: "Rename design". Menu on a file: "Move to design…", "Move to other files", "Download file", "Delete file". Files: "Instructions & other files", "Other files", "No instructions found in this ZIP", "Files that aren’t embroidery designs land here. Use ⋯ to move one into a design." Cover: "Cover", "Images in this pattern", "Photo from ZIP", "Stitch preview", "Set as cover", "+22 previews", "Show all". Leaving: "If you leave now, the pattern stays in your library, marked To review."
- Duplicate files (flow 4 b): a warning `Banner` per matching pattern, "4 embroidery files (Oak leaf 10x10 in EXP, PES, JEF, DST) are identical to files in “Herbst Basics”. You can save anyway.", with the action "Open Herbst Basics" as a `PatternLink`. While matches exist, the primary button reads "Save anyway".
- "Save to library" flushes, sends `status: "saved"` and goes to `/patterns/{id}`. "Finish later" flushes and goes to `/`. "Discard upload" asks with the delete texts of flow 8 ("Delete “Autumn Leaves Set”?", "The pattern, its 6 designs, 27 files and the original ZIP are deleted. This can’t be undone.", "Cancel", "Delete pattern"), then deletes and goes to `/`. The design file has no separate discard prompt, see open question 5.
- Tablet uses the same sections in one column with the cover section below the details.

- [ ] **Step 1: Write failing tests.** Editor store with a fake client and fake timers: three `setTitle` calls within 600 ms send one PATCH with the last value; `flush()` sends at once; a failed PATCH keeps the value and reports an error; a `moveFile` answer replaces the designs; an answer does not overwrite a title that is being typed. `Combobox`: typing `Chr` with no match offers "Create category “Chr”" and Enter calls `oncreate`. `TagInput`: Enter and comma add a tag, Backspace in the empty field removes the last one, a suggestion click adds it. `DesignItem` shows "9.4 x 9.8 cm · 4 colors / 11,204 stitches" and lists the preferred file first.
- [ ] **Step 2: Run.** Expected: FAIL.
- [ ] **Step 3: Implement** against the frames "Review: Laptop (no AI)", "Review: Tablet" and "Duplicate (b)".
- [ ] **Step 4: Run unit tests, `npm run check`, `npm run lint`.** Expected: PASS.
- [ ] **Step 5: Commit.** `git commit -m "Review a new pattern on laptop and tablet"`

### Task 6.6: Review on the phone and for large sets

**Files:**
- Create in `frontend/src/lib/components/`: `DesignListRow.svelte`, `FileChip.svelte`, `FilterChip.svelte`, `DesignPicker.svelte`
- Create in `frontend/src/lib/features/editor/`: `LargeSetDesigns.svelte`, `NeedsLookBanner.svelte`, `MoveFileSheet.svelte`
- Modify: `frontend/src/lib/features/editor/PatternEditor.svelte`, `DesignsSection.svelte`
- Create: `frontend/e2e/review.spec.ts`
- Test: `frontend/src/lib/features/editor/LargeSetDesigns.svelte.test.ts`, `frontend/src/lib/components/FileChip.svelte.test.ts`

**Interfaces:**
- D-60: a pattern with more than 12 designs uses the compact layout of "Review: Laptop (26 designs)": one `DesignListRow` per design with a small preview, the name (click to rename) and one `FileChip` per format.
- `FileChip` states: `preferred` for the preferred format, `default` for other present formats, `missing` for an expected format the design lacks (label "PES missing"), `flagged` for the lone file of a design that needs a look, `open` while its menu is open. A design with a single stray format carries the Badge "Only PES".
- Copy, verbatim: "27 designs · 78 files", "Filter, e.g. “Q”", "All 27", "Needs a look · 2", "Click a name to rename · click a file to move or delete it", "Show them", "Showing 2 of 27 designs". Picker: "Move “ABC_O.pes” to…", "current design, removed once empty", "Other files", "not an embroidery design". Phone sheet: "Move to design", "Only file in “ABC_O”. The name points to Letter O.", "Move to Letter O", "Cancel", "Save".
- The banner of the mock reads "2 designs need a look: “ABC_O” has only a PES file, and Letter O has none. The file probably belongs to O." The plan builds it from the same sentence with real names when there is exactly one pair with a `likely_match_design_id`, and shows the count alone otherwise. The wording for the other cases and for a doubled format is provisional, see open question 5.
- `DesignPicker` lists the likely match first, then all designs in natural order with a filter field, then "Other files".
- Phone layout ("Review: Phone (details)", "(designs, file menu)", "(26 designs)", "(26 designs, move file)"): `PhonePageHeader` with back, sections stacked, menus as `BottomSheet`, actions in the `StickyActionBar`. The phone shows "Cleaned up from the ZIP name" under the title and "Keeps it under To review" next to "Finish later". Duplicate files on the phone: "4 files in “Oak leaf 10x10” are identical to files in your pattern “Herbst Basics”.", section title "Designs in this upload", row note "Same files as in Herbst Basics".

- [ ] **Step 1: Write failing tests.** `LargeSetDesigns` with the alphabet detail: 27 rows; the chip "Needs a look · 2" leaves 2 rows and shows "Showing 2 of 27 designs"; typing `Q` in the filter leaves the designs whose name contains `q` without regard to case; `Schul_ABC_O` shows a chip "PES missing"; `ABC_O` shows the Badge "Only PES". `FileChip` renders each of its five states with an accessible name that includes the state.
- [ ] **Step 2: Run.** Expected: FAIL.
- [ ] **Step 3: Implement.**
- [ ] **Step 4: Write and run `review.spec.ts`** on all three projects: upload `autumn_leaves`, open the review, change the title, reload, the title is still there; create the category "Seasons", add the tag "baby", set a stitch preview as cover; "Save to library" lands on `/patterns/1` and the navigation count drops to 0. Upload `school_alphabet`: the banner shows, "Show them" filters to two rows, moving `ABC_O.pes` into the suggested design removes the banner and leaves "26 designs · 78 files". Upload `herbst_basics` then `autumn_leaves`: the duplicate banner shows and the primary button reads "Save anyway". "Discard upload" confirms and the library is empty again. Expected: PASS.
- [ ] **Step 5: Commit.** `git commit -m "Review large sets and review on the phone"`

**M6 verification:** In the running container, upload a real alphabet ZIP and a real ZIP with size folders. Check that the designs are grouped as expected, that a wrongly grouped file can be moved in three clicks on the laptop as frame fXigW draws it (the file's menu, "Move to design…", the target) and through the sheet on the phone, and that `sha256sum "/library/<folder>/original/"*.zip` prints the same value before and after all corrections.

---

## M7: Library, filters and search

**Goal:** She finds a pattern by browsing the grid, filtering by category and tags, sorting, or typing a word that occurs in a title, tag, design name, note, comment or instruction.

**Settles:** D-39 (queries), D-40, D-61.

### Task 7.1: Search queries

**Files:**
- Create: `backend/src/hoopshelf/search/query.py`
- Test: `backend/tests/search/test_query.py`

**Interfaces:**
- Produces:

```python
@dataclass(frozen=True)
class SearchMatch:
    field: Literal["design", "tag", "category", "notes", "design_comment", "pdf", "docx"]
    text: str


@dataclass(frozen=True)
class SearchQuery:
    match_expression: str | None
    short_terms: tuple[str, ...]


def build_search_query(text: str) -> SearchQuery | None: ...
def find_matches(conn, query: SearchQuery, pattern_ids: Sequence[int]) -> dict[int, SearchMatch | None]: ...
```

- `build_search_query` splits the text into words at every character that is not a letter or digit, so `HB_eiche_100` gives `HB`, `eiche` and `100` and `oak-leaf` gives `oak` and `leaf`. Before that the text is normalized to NFKC and soft hyphens are removed, the same way `reindex_pattern` normalizes what it writes into the index; a stored `search_index_version` below the current one rebuilds every index row once at startup. Words of three or more characters become `"word"` terms joined with ` AND ` in `match_expression`; shorter words go to `short_terms` and are matched with `LIKE '%word%'`. No usable word gives `None`, which callers treat as "no search".
- `find_matches` decides what the result row says. A pattern whose title contains every term gets `None`. Otherwise the first column, in the order `design_names`, `tags`, `category`, `notes`, `design_comments`, `pdf_text`, `docx_text`, that contains any term supplies the match: for the name columns the full line holding the most terms, for the text columns at most 80 characters that start at most 20 characters before the first hit, cut at the nearest word boundary inside those limits and otherwise inside the word, with `…` at cut ends. Hits are located in Python with the same folding as the index (NFKD, combining marks removed, casefolded), folding a document chunk by chunk only up to the hit.

- [ ] **Step 1: Write failing tests.**

```python
@pytest.mark.parametrize(("text", "expected"), [
    ("oak leaf", SearchQuery('"oak" AND "leaf"', ())),
    ("  Blätter ", SearchQuery('"Blätter"', ())),
    ('"oak" OR x*', SearchQuery('"oak"', ("OR", "x"))),
    ("10x10", SearchQuery('"10x10"', ())),
    ("ab", SearchQuery(None, ("ab",))),
    ("HB_eiche_100", SearchQuery('"eiche" AND "100"', ("HB",))),
    ("oak-leaf", SearchQuery('"oak" AND "leaf"', ())),
    ("T-Shirt", SearchQuery('"Shirt"', ("T",))),
    ('"*', None),
    ("", None),
])
def test_build_search_query(text, expected):
    assert build_search_query(text) == expected
```

  With the autumn leaves pattern indexed: `eiche` gives `SearchMatch("design", "HB_eiche_100")`; `leinen` gives field `pdf` and a text that contains `Leinen` and has at most 14 words; `herbst` gives `None` because the title matches; a tag `leaf` gives `SearchMatch("tag", "leaf")`. Diacritics and case do not matter and terms match anywhere inside a word: `herbstblatter`, `herbstbl` and `blatter` all find the title `Herbstblätter – Autumn Leaves Set`, and `ich` finds the design `HB_eiche_100`. The two-character term `hb` finds it too, through `short_terms`.
- [ ] **Step 2: Run.** Expected: FAIL.
- [ ] **Step 3: Implement.**
- [ ] **Step 4: Run.** Expected: PASS.
- [ ] **Step 5: Commit.** `git commit -m "Search the library inside words and show where a term matched"`

### Task 7.2: Listing with filters, sort and search

**Files:**
- Modify: `backend/src/hoopshelf/api/patterns.py`, `api/presenters.py`, `api/schemas.py`, `db/patterns.py`
- Test: `backend/tests/api/test_patterns_query.py`

**Interfaces:**
- Produces: `GET /api/patterns` with `q`, `status` (`to_review` or `saved`), `category_id`, `tag` (repeatable, all must match, without regard to case), `sort` (`newest` default, `oldest`, `title_asc`, `title_desc`), `limit`, `offset`. The answer keeps the shape `{items, total}`, and items carry `match` when `q` is set.
- Search results follow the chosen sort (D-61). Title order uses `COLLATE NOCASE` with the id as tie-breaker.
- `present_pattern_summaries` gains the parameter `matches: Mapping[int, SearchMatch | None] | None = None`.
- Produces: fixture `seeded_library` (the four scenarios plus `herbst_basics`, with categories Seasons, Fonts, Animals, Christmas and the tags leaf, baby, gift set through the API).

- [ ] **Step 1: Write failing tests.** `q=eiche` returns two patterns, each with a `design` match; `q=wichtel bart` finds the gnome pattern with a `docx` match; `q=%22*` returns everything; `category_id` filters; `tag=leaf&tag=gift` returns only patterns with both; `status=to_review` works together with `q`; `sort=title_asc` and `title_desc` are mirror images; `limit=2&offset=2` returns the third and fourth item and `total == 5`; an unknown `sort` is 422.
- [ ] **Step 2: Run.** Expected: FAIL.
- [ ] **Step 3: Implement,** regenerate the API types.
- [ ] **Step 4: Run.** Expected: PASS.
- [ ] **Step 5: Commit.** `git commit -m "Filter, sort and search the pattern list"`

### Task 7.3: Library screens

**Files:**
- Create: `frontend/src/lib/components/FilterBar.svelte`, `PatternRow.svelte`; `frontend/src/lib/features/library/LibraryView.svelte`, `PatternList.svelte`, `libraryQuery.ts`
- Modify: `frontend/src/routes/+page.svelte`, `+page.ts`, `frontend/src/routes/to-review/+page.svelte`, `frontend/src/lib/components/TopBar.svelte`, `PhoneHeader.svelte`
- Test: `frontend/src/lib/features/library/libraryQuery.test.ts`, `frontend/src/lib/components/PatternRow.svelte.test.ts`; Create: `frontend/e2e/library.spec.ts`

**Interfaces:**
- Produces: `parseLibraryQuery(url: URL): LibraryQuery` and `toSearchParams(query: LibraryQuery): URLSearchParams` for `q`, `status`, `category`, `tag[]`, `sort`, `view`. Defaults are left out of the URL. The URL is the only state: controls call `goto` with `replaceState`, `keepFocus` and `noScroll`, and the back button restores the previous view.
- `LibraryView` serves `/` and `/to-review` (status fixed). It loads pages of 60 and appends the next page when a sentinel below the list scrolls into view.
- Search field: debounced 250 ms; placeholder "Search patterns, tags, instructions…" in the `TopBar`, "Search patterns…" on the phone.
- With a query and no `view` in the URL the list view is used (D-61). `PatternRow` shows the match line: "found in design “Maple leaf”", "found in tag “leaf”", "found in PDF: “…stitch the oak leaf before the cap…”". The lines for category, notes, design comment and DOCX follow the same pattern and are provisional, see open question 5.
- Copy, verbatim: "Library", "24 patterns · 118 designs", "All patterns", "To review · 3", "Category", "Tags", "All", "Newest first", "Title A to Z", "Sort", "Results for “leaf”", "4 patterns". "Oldest first" and "Title Z to A" are not in the design file (open question 5). An empty result has no drawn state; it shows an `EmptyState` with provisional text.
- View switch with the icons `layout-grid` and `list`.

- [ ] **Step 1: Write failing tests.** `parseLibraryQuery(new URL('http://x/?q=leaf&tag=a&tag=b&sort=title_asc'))` gives the matching object and `toSearchParams` of the defaults is empty. `PatternRow` renders the three verbatim match lines for the fields `design`, `tag` and `pdf`. `library.spec.ts` with a seeded library on all three projects: the header counts are right; typing `eiche` shows "Results for “eiche”" and a row with "found in design “HB_eiche_100”"; choosing the category "Fonts" leaves one card; "Title A to Z" reorders; the URL holds the state and a reload shows the same view; the back button returns to the unfiltered library; `/to-review` lists only patterns with the Badge "To review"; no step triggers a document request.
- [ ] **Step 2: Run.** Expected: FAIL.
- [ ] **Step 3: Implement** against "Library: Laptop / Tablet / Phone" and "Search Results: Laptop, list".
- [ ] **Step 4: Run unit tests, checks and `npm run test:e2e`.** Expected: PASS.
- [ ] **Step 5: Commit.** `git commit -m "Browse, filter and search the library"`

**M7 verification:** With at least 20 real patterns in the container: find one by a word from its PDF, one by a design name, one by a tag. Each search shows results while typing, without a page load, and the result row says where the word was found.

---

## M8: Pattern detail and downloads

**Goal:** From a pattern she gets files onto the machine in one or two clicks: all designs in her format as one ZIP, a single file, or the original ZIP. She can read the instructions in the browser, edit the pattern and delete it.

**Settles:** D-42, D-62, D-63, D-64.

### Task 8.1: Download routes

**Files:**
- Create: `backend/src/hoopshelf/api/downloads.py`, `backend/src/hoopshelf/ingest/export.py`
- Modify: `backend/src/hoopshelf/paths.py` (`outgoing_dir`), `main.py`
- Test: `backend/tests/api/test_downloads.py`, `backend/tests/ingest/test_export.py`

**Interfaces:**
- Produces: `download_file_name(title: str, fmt: str) -> str`, `write_format_archive(files: Sequence[tuple[str, Path]], target: Path) -> int` (names inside the archive and source paths; returns the entry count).
- Produces: `GET /api/patterns/{id}/original` (the stored ZIP under its uploaded name) and `GET /api/patterns/{id}/download?format=EXP`.
- D-64: the archive holds every file of that format that belongs to a design, flat, under the file's own name. Equal names get ` (2)` before the extension. A design that holds the format twice contributes both files. The archive is written to `/library/.hoopshelf/outgoing/<random>.zip`, sent, and removed by a background task; leftovers are removed at startup. A format no design has is 404 `format_not_in_pattern`.
- `download_file_name`: the title is split at every character that is not a letter or digit, the parts are joined with `-`, an empty result becomes `Pattern`, then `_<FORMAT>.zip`.

- [ ] **Step 1: Write failing tests.**

```python
@pytest.mark.parametrize(("title", "expected"), [
    ("Autumn Leaves Set", "Autumn-Leaves-Set_EXP.zip"),
    ("Herbstblätter – Autumn Leaves Set", "Herbstblätter-Autumn-Leaves-Set_EXP.zip"),
    ("  ", "Pattern_EXP.zip"),
])
def test_download_file_name(title, expected):
    assert download_file_name(title, "EXP") == expected
```

  Route tests: the original download has the SHA-256 of the upload and an attachment header with `Herbstblaetter_2026.zip`; `format=EXP` for autumn leaves is a ZIP with six `.exp` entries whose bytes equal the stored files, and `outgoing/` is empty afterwards; `format=exp` works too; `format=HUS` is 404 `format_not_in_pattern`; a file moved to "Other files" is not in the archive; two files named `A.exp` from different folders arrive as `A.exp` and `A (2).exp`.
- [ ] **Step 2: Run.** Expected: FAIL.
- [ ] **Step 3: Implement,** regenerate the API types.
- [ ] **Step 4: Run.** Expected: PASS.
- [ ] **Step 5: Commit.** `git commit -m "Download patterns as original or per-format archives"`

### Task 8.2: Detail page on laptop and tablet

**Files:**
- Create in `frontend/src/lib/features/detail/`: `PatternDetailView.svelte`, `Gallery.svelte`, `DownloadActions.svelte`, `DesignsPanel.svelte`, `InstructionsPanel.svelte`, `DeletePatternPrompt.svelte`
- Modify: `frontend/src/routes/patterns/[id]/+page.svelte`, `+page.ts`
- Test: `frontend/src/lib/features/detail/DownloadActions.svelte.test.ts`, `DesignsPanel.svelte.test.ts`

**Interfaces:**
- Consumes: `PatternDetail` including `downloads` and `hoop_sizes`, the file routes, the download routes.
- `+page.ts` redirects a pattern with status `to_review` to its review page.
- Copy, verbatim: "1 photo from the ZIP · 6 stitch previews", "6 designs in 10x10 and 13x18 cm · added 18 Dec 2026", "Download all as EXP", "6 files · 254 KB", "Other format", "Edit", "Original ZIP", "Delete", "My notes", "PDF · 4 pages", "9.4 x 9.8 cm · 4 colors / 11,204 stitches", "Filter designs, e.g. “M”", "Tiles", "Details". Toast after "Download all": "Autumn-Leaves-Set_EXP.zip · 6 files".
- Downloads are plain links with the `download` attribute, so nothing navigates. "Other format" opens an `ActionMenu` with the remaining entries of `downloads`.
- A pattern without the preferred format shows the Badge "No EXP" and offers the first available format as primary button with the same wording, for example "Download all as PES".
- The header line leaves out the hoop part when `hoop_sizes` is empty.
- Designs: up to 12 designs open in "Details" (`DesignItem` with measurements, comment and one `FileRow` per file, preferred first), larger sets open in "Tiles" (preview and name, files in a popover). The choice is remembered in `localStorage` (D-60). The filter field shows above 12 designs.
- Instructions: `DocumentPreview` shows a page placeholder with the document's heading and "PDF · 4 pages". A PDF opens through its `view_url` in a new tab; DOCX and DOC download.
- "Delete" opens the dialog: "Delete “Autumn Leaves Set”?", "The pattern, its 6 designs, 27 files and the original ZIP are deleted. This can’t be undone.", "Cancel", "Delete pattern". After deleting, the app goes to `/`.

- [ ] **Step 1: Write failing tests.** `DownloadActions` with EXP present renders a link to `/api/patterns/1/download?format=EXP` labeled "Download all as EXP" with "6 files · 254 KB", and the menu lists PES, JEF, DST; without EXP it renders "No EXP" and "Download all as PES". `DesignsPanel` with 27 designs starts in "Tiles", filters by `m` and switches to "Details"; with 6 designs it has no filter field.
- [ ] **Step 2: Run.** Expected: FAIL.
- [ ] **Step 3: Implement** against "Detail: Laptop (Autumn Leaves Set)", "Detail: Laptop (School Alphabet, 26 designs)", "Detail: Tablet" and "Delete: Laptop dialog".
- [ ] **Step 4: Run unit tests and checks.** Expected: PASS.
- [ ] **Step 5: Commit.** `git commit -m "Show a pattern with its designs and downloads"`

### Task 8.3: Detail on the phone, editing and end-to-end run

**Files:**
- Create: `frontend/src/lib/features/detail/PhoneDetailView.svelte`, `PhoneGallery.svelte`
- Create: `frontend/src/routes/patterns/[id]/edit/+page.svelte`, `+page.ts`
- Modify: `frontend/src/lib/features/editor/PatternEditor.svelte` (prop `mode: 'review' | 'edit'`), both catalogs
- Create: `frontend/e2e/detail.spec.ts`

**Interfaces:**
- Phone ("Detail: Phone", "Delete: Phone sheet"): swipeable gallery with the counter "1 / 7", tabs "Designs · 6", "Notes", "Instructions", the abbreviation "st." for stitches, "Download all as EXP" in the `StickyActionBar`, the other actions in a `BottomSheet`. Delete sheet: "Delete “Autumn Leaves Set”?", "6 designs, 27 files and the original ZIP are deleted. This can’t be undone.", "Confirm".
- D-63: `/patterns/{id}/edit` shows the editor in mode `edit`. It saves like the review page. It has no "Discard upload" and no "Finish later"; one button returns to the pattern. Heading and button text are provisional ("Edit pattern", "Done"), see open question 3. A pattern still to review redirects to its review page.

- [ ] **Step 1: Write the failing spec `detail.spec.ts`** on all three projects with a saved autumn leaves pattern: "Download all as EXP" yields a download named `Herbstblätter-Autumn-Leaves-Set_EXP.zip` and the toast; a click on a single file downloads it under its own name; "Original ZIP" downloads `Herbstblaetter_2026.zip`; the PDF's `view_url` answers with `application/pdf`; "Edit" opens the editor, a changed title shows on the detail page after "Done"; "Delete" with confirmation returns to an empty library. Phone only: the three tabs switch and the gallery counter moves from "1 / 7" to "2 / 7" after a swipe.
- [ ] **Step 2: Run.** Expected: FAIL.
- [ ] **Step 3: Implement.**
- [ ] **Step 4: Run `npm run build && npm run test:e2e`.** Expected: PASS.
- [ ] **Step 5: Commit.** `git commit -m "Use pattern details on the phone and edit saved patterns"`

**M8 verification:** On the NAS build, open a saved pattern on the laptop, click "Download all as EXP", unzip the download and load one file into the embroidery machine or its software. Repeat on the phone: download a single file and open the PDF.

---

## M9: Settings and access

**Goal:** She picks her machine's format and the language, tidies categories, and can protect the library with one shared password that she enters once per device.

**Settles:** D-43, D-44, D-46, D-65.

### Task 9.1: Settings API

**Files:**
- Create: `backend/src/hoopshelf/api/settings.py`
- Modify: `backend/src/hoopshelf/api/schemas.py`
- Test: `backend/tests/api/test_settings.py`

**Interfaces:**
- Consumes: `load_settings`, `save_settings`, `PREFERRED_FORMAT_CHOICES`.
- Produces: `GET /api/settings` returning `SettingsOut`: `preferred_format`, `preferred_format_choices [{code, machines}]`, `language`, `password {set, locked_by_env}`, `ai {enabled, endpoint_url, api_key_set, api_key_last4, extra_params}`. `PATCH /api/settings` accepts `preferred_format` (one of the eight choices) and `language` (pattern `^[a-z]{2}(-[A-Z]{2})?$`) and answers with `SettingsOut`. The `ai` part of the PATCH arrives in M10.
- A new preferred format changes what lists and details report from the next request on. Stored previews are not redrawn.

- [ ] **Step 1: Write failing tests.** Defaults are `PES`, `en`, password not set and not locked, AI disabled; `PATCH {"preferred_format": "EXP"}` makes the autumn leaves summary report `preferred_format == "EXP"` and `formats[0] == "EXP"`; `"ZZZ"` is 422; `PATCH {"language": "de"}` shows in `GET /api/session`; `"german"` is 422; with `HOOPSHELF_PASSWORD` set, `password == {"set": True, "locked_by_env": True}`.
- [ ] **Step 2: Run.** Expected: FAIL.
- [ ] **Step 3: Implement,** regenerate the API types.
- [ ] **Step 4: Run.** Expected: PASS.
- [ ] **Step 5: Commit.** `git commit -m "Read and change settings over the API"`

### Task 9.2: Password and sessions

**Files:**
- Create: `backend/src/hoopshelf/settings/password.py`, `backend/src/hoopshelf/db/sessions.py`
- Modify: `backend/src/hoopshelf/api/security.py`, `api/session.py`, `api/settings.py`, `main.py`
- Test: `backend/tests/settings/test_password.py`, `backend/tests/api/test_access.py`

**Interfaces:**
- Produces:

```python
def hash_password(password: str) -> str: ...
def verify_password(password: str, stored: str) -> bool: ...
def password_source(config: Config, settings: Settings) -> Literal["env", "settings"] | None: ...
def check_password(config: Config, settings: Settings, candidate: str) -> bool: ...
def password_fingerprint(config: Config, settings: Settings) -> str: ...

def create_session(conn, now: datetime) -> str: ...
def touch_session(conn, token: str, now: datetime) -> bool: ...
def delete_other_sessions(conn, keep_token: str | None) -> None: ...
def delete_expired_sessions(conn, now: datetime) -> None: ...
```

- Hash format: `scrypt$15$8$1$<salt>$<hash>` with `hashlib.scrypt` (n 2^15, r 8, p 1, 16-byte salt, 32-byte key, base64). Comparisons use `hmac.compare_digest`; the environment password is compared through SHA-256 digests of both sides.
- Sessions: the token is `secrets.token_urlsafe(32)`, stored as its SHA-256. `touch_session` accepts an unexpired token and moves `expires_at` to 365 days from now, writing at most once per hour.
- Cookie `hoopshelf_session`: `HttpOnly`, `SameSite=Lax`, `Path=/`, `Max-Age` 365 days, `Secure` when the request scheme or `X-Forwarded-Proto` is `https`.
- Access rule: while a password is active, every `/api` route answers 401 `sign_in_required` without a valid session, except `GET /api/health`, `GET /api/session` and `POST /api/session`. Frontend files stay open; they hold no data.
- Routes: `POST /api/session` with `{password}` answers 204 and sets the cookie, or 401 `wrong_password`. After five wrong attempts within 60 seconds, counted in memory for the whole instance, it answers 429 `too_many_attempts` with `params.retry_after_seconds`. `GET /api/session` now reports real values and adds `password_source`. `PUT /api/settings/password` with `{password}` (1 to 200 characters, not only spaces) stores the hash, ends all other sessions and signs this browser in. `DELETE /api/settings/password` removes the hash and all sessions. Both are 409 `password_locked` when `HOOPSHELF_PASSWORD` is set.
- D-65: at startup the app compares `password_fingerprint` with the value stored under the settings key `password_fingerprint`. If it differs (the environment password was added, changed or removed), all sessions are deleted and the new value is stored.

- [ ] **Step 1: Write failing tests.**
  - `verify_password("hoop", hash_password("hoop"))` is true, a wrong password is false, two hashes of one password differ, a malformed stored value is false.
  - No password: `GET /api/patterns` is 200 and the session says `password_required: False`.
  - Environment password: `GET /api/patterns`, `GET /api/images/1/thumb` and `POST /api/uploads` are 401 `sign_in_required`; health and session are 200; a wrong password is 401 `wrong_password`; the right one sets a cookie with `HttpOnly` and `SameSite=lax`, and the list is then 200.
  - With `X-Forwarded-Proto: https` the cookie has `Secure`.
  - The sixth wrong attempt within a minute is 429, and a correct password is also refused until the window has passed (clock injected).
  - A session 366 days old is rejected; one used after 300 days is valid at day 600.
  - Settings password: `PUT` then a fresh client is 401; the client that set it stays signed in; a second signed-in client is signed out by a password change; `DELETE` opens the app again.
  - With the environment password, `PUT` and `DELETE` are 409 `password_locked`.
  - Restarting the app with a different environment password invalidates the old cookie.
- [ ] **Step 2: Run.** Expected: FAIL.
- [ ] **Step 3: Implement,** regenerate the API types.
- [ ] **Step 4: Run.** Expected: PASS.
- [ ] **Step 5: Commit.** `git commit -m "Protect the library with an optional shared password"`

### Task 9.3: Settings screens

**Files:**
- Create: `frontend/src/lib/components/CategoryRow.svelte`
- Create in `frontend/src/lib/features/settings/`: `SettingsPage.svelte`, `PreferredFormatCard.svelte`, `CategoriesCard.svelte`, `PasswordCard.svelte`, `LanguageCard.svelte`, `PhoneSettingsMenu.svelte`
- Modify: `frontend/src/routes/settings/[[section]]/+page.svelte`, create `+page.ts` there; both catalogs
- Test: `frontend/src/lib/features/settings/CategoriesCard.svelte.test.ts`, `PasswordCard.svelte.test.ts`; Create: `frontend/e2e/settings.spec.ts`

**Interfaces:**
- Sections and their URL names: `preferred-format`, `categories`, `password`, `ai` (M10), `language`. Laptop and tablet show all cards on one page and scroll to the named one. The phone shows `PhoneSettingsMenu` at `/settings` with the groups "Downloads", "Library" and "Security" and one section per page below it.
- Copy, verbatim. Preferred format: "Preferred format", "Shown first on every pattern and used by “Download all”. Pick the one your machine reads.", tiles EXP "Melco, Bernina", PES "Brother, Babylock", JEF "Janome", DST "Tajima", VP3 "Pfaff, Husqvarna", HUS "Husqvarna Viking", XXX "Singer", VIP "Pfaff". Categories: "Categories", "Each pattern has exactly one. Create new ones while reviewing.", "5 patterns", "Patterns in a deleted category stay in the library without a category.", dialog "Delete category “Christmas”?", "Christmas has 3 patterns. Patterns in a deleted category stay in the library without a category.", "Delete category". Phone rename sheet: "Rename “Kids”", "All 6 patterns in this category move with it.", "Category name", "Save name". Phone menu line: "Settings · 5 categories". Password: "Password", "Optional. When set, Hoopshelf asks for it before showing your library.", "Set by HOOPSHELF_PASSWORD in your Docker setup. Change it there.", phone short form "Set via Docker". Language: "Language", "English", "Deutsch" (the names come from the catalogs' `$name`).
- A tile click and a language click save at once. On laptop and tablet a category is renamed in place (Enter saves, Escape cancels); on the phone through the sheet.
- The password card for the unlocked case is not drawn. The plan uses the `Field` "Password" with the buttons "Save" and "Remove password"; the second label is provisional (open question 5).

- [ ] **Step 1: Write failing tests.** `CategoriesCard` lists rows with "5 patterns", renames on Enter and shows the delete dialog with the pattern count; a 409 answer shows the field error and keeps the row in edit state. `PasswordCard` with `locked_by_env` shows the locked text and no field. `settings.spec.ts` on all three projects: choosing PES changes a card in the library to show PES first; switching to "Deutsch" changes the navigation label to "Bibliothek" without a document request and survives a reload; deleting a category leaves its patterns in the library without one. Phone: the menu and the category rename sheet work.
- [ ] **Step 2: Run.** Expected: FAIL.
- [ ] **Step 3: Implement** against "Settings: Laptop", "Settings: Phone" and the four category frames.
- [ ] **Step 4: Run unit tests, checks, `npm run test:e2e`.** Expected: PASS.
- [ ] **Step 5: Commit.** `git commit -m "Add settings for format, categories, password and language"`

### Task 9.4: Sign-in screen

**Files:**
- Create: `frontend/src/routes/sign-in/+page.svelte`, `+page.ts`
- Modify: `frontend/src/routes/+layout.ts`, `frontend/src/lib/api/client.ts`, `frontend/playwright.config.ts`, `scripts/e2e-server.sh`
- Create: `frontend/e2e/sign-in.spec.ts`
- Test: `frontend/src/lib/api/client.test.ts`

**Interfaces:**
- The root `load` sends a visitor who must sign in to `/sign-in?next=<path>`. After signing in, the app goes to `next` when it starts with a single `/`, else to `/`. `/sign-in` without an active password redirects to `/`. A 401 from any later request takes the same path.
- Copy, verbatim: "Enter the password.", "Password", "Open library", "That password didn’t match. Try again.", and, only when `password_source` is `env`, "Forgot it? The password is set in your Docker setup (HOOPSHELF_PASSWORD)." The texts for a settings password and for 429 are provisional (open question 5).
- The sign-in page shows neither top bar nor tab bar.
- Playwright gets a project `password` with its own `webServer` (`scripts/e2e-server.sh 8097` with `HOOPSHELF_PASSWORD=test-password`), its own `baseURL` and a `testMatch` for `sign-in.spec.ts`. The other projects ignore that spec.

- [ ] **Step 1: Write failing tests.** Client test: a 401 `sign_in_required` answer calls the redirect with the current path. `sign-in.spec.ts`: opening `/` shows the sign-in page; a wrong password shows the error text and keeps the field focused; the right password opens the library; a reload stays signed in; opening `/patterns/1/review` signed out and signing in lands on that path; `next=//evil.example` lands on `/`.
- [ ] **Step 2: Run.** Expected: FAIL.
- [ ] **Step 3: Implement** against "Sign in: Laptop / Tablet / Phone (wrong password)".
- [ ] **Step 4: Run.** Expected: PASS.
- [ ] **Step 5: Commit.** `git commit -m "Ask for the shared password before showing the library"`

**M9 verification:** Start the container with `HOOPSHELF_PASSWORD=secret`. A private browser window gets the sign-in page, `curl -i localhost:8080/api/patterns` answers 401, and after signing in on the phone the session survives closing the browser. Remove the variable, restart, and the app opens without asking.

---

## M10: AI suggestions

**Goal:** With an endpoint configured, an upload also asks an OpenAI-compatible service for a title, a category and tags, and she accepts or dismisses each one. Without a configuration, or when the service fails, everything works as before and nothing leaves the network.

**Settles:** D-47, D-48, D-49, D-50.

### Task 10.1: Request building

**Files:**
- Create: `backend/src/hoopshelf/ai/__init__.py`, `ai/prompt.py`
- Test: `backend/tests/ai/test_prompt.py`

**Interfaces:**
- Produces:

```python
MAX_FILE_NAMES = 200
MAX_INSTRUCTION_CHARS = 6_000
MAX_IMAGES = 4


@dataclass(frozen=True)
class SuggestionRequest:
    zip_name: str
    current_title: str
    file_names: tuple[str, ...]
    instruction_text: str
    categories: tuple[str, ...]
    tags: tuple[str, ...]
    images_jpeg: tuple[bytes, ...]
    language: str


def build_messages(request: SuggestionRequest, *, include_images: bool = True) -> list[dict]: ...
def build_body(extra_params: Mapping[str, object], messages: list[dict]) -> dict: ...
```

- The system message, with `{language_name}` filled from the language code (`en` English, `de` German, otherwise the code):

```text
You name and sort machine embroidery patterns for a personal library.
Answer with one JSON object and nothing else:
{"title": string, "category": string, "tags": [string]}
Rules:
- title: short and descriptive, no file extensions, no shop or order numbers.
- category: use one of the existing categories when one fits, otherwise propose a new one.
- tags: at most 6, lowercase. Prefer the existing tags when they fit.
- Write the title, a new category and new tags in {language_name}.
```

- The user message lists, in this order and each under its own label: `ZIP file`, `Current title`, `Existing categories`, `Existing tags`, `Files` (one per line), `Instructions`. With images it is a content list of one `text` part followed by `image_url` parts with `data:image/jpeg;base64,` URLs; without images it is a plain string.
- `build_body` copies the extra parameters, then sets `messages` and `stream: False`, so the settings can add `model` or `temperature` but cannot replace the conversation.

- [ ] **Step 1: Write failing tests.** 500 file names are cut to 200; 10,000 characters of text are cut to 6,000; six images become four; `include_images=False` gives a string content; language `de` puts "German" into the system message; `build_body({"model": "m", "messages": [], "stream": True}, messages)` keeps `model`, uses the given `messages` and has `stream` false.
- [ ] **Step 2: Run.** Expected: FAIL.
- [ ] **Step 3: Implement.**
- [ ] **Step 4: Run.** Expected: PASS.
- [ ] **Step 5: Commit.** `git commit -m "Build the suggestion request for an AI service"`

### Task 10.2: Client with graceful failure

**Files:**
- Create: `backend/src/hoopshelf/ai/client.py`
- Test: `backend/tests/ai/test_client.py`

**Interfaces:**
- Produces:

```python
@dataclass(frozen=True)
class AiConfig:
    endpoint_url: str
    api_key: str
    extra_params: Mapping[str, object]


@dataclass(frozen=True)
class Suggestion:
    title: str | None
    category: str | None
    tags: tuple[str, ...]


@dataclass(frozen=True)
class ConnectionTest:
    ok: bool
    latency_ms: int | None
    error_code: str | None
    status: int | None = None  # the HTTP status of an error answer


class AiError(Exception):
    code: Literal["unreachable", "timeout", "http_error", "invalid_response"]
    params: dict


def request_suggestions(config: AiConfig, request: SuggestionRequest, *,
                        transport: httpx2.BaseTransport | None = None) -> Suggestion: ...
def parse_reply(body: object) -> Suggestion: ...
def test_connection(config: AiConfig, *, transport: httpx2.BaseTransport | None = None) -> ConnectionTest: ...
```

- Shipped with `httpx2` instead of httpx (see "Libraries"): `uv add httpx2` moves it from the dev group to the runtime dependencies.
- One `httpx2.Client` per call with `timeout=httpx2.Timeout(60.0, connect=10.0)`, `follow_redirects=False`, `trust_env=False`. The POST goes to `endpoint_url` as entered. `Authorization: Bearer <key>` is sent only with a non-empty key; a key that cannot be a header value ends as `unreachable` without a request.
- The answer is read as a stream: after 70 s in all it ends as `timeout`, beyond 1 MiB as `invalid_response` (D-48).
- `test_connection` reports the HTTP status of an error answer in `ConnectionTest.status`, so the settings can tell a rejected key (401, 403) and a limit (429) from other errors.
- `parse_reply` reads `choices[0].message.content`, takes the text from the first `{` to the last `}`, and parses it as JSON. `title` and `category` are trimmed strings or `None` (cut at 200 and 60 characters). `tags` are trimmed strings without repeats, at most 10, each cut at 50 characters. A missing key gives an empty value. Anything else raises `invalid_response`.
- `test_connection` sends the messages `[{"role": "user", "content": "Reply with OK."}]` through `build_body` and reports the round-trip time. Any answer with status 200 and a `choices` list counts as connected.

- [ ] **Step 1: Write failing tests** with `httpx.MockTransport`: a normal answer yields the suggestion; the bearer header is present with a key and absent without; `model` and `temperature` from the extra parameters are in the body; a 400 answer to a request with images is followed by one request without images that succeeds; a 400 to a request without images raises `http_error` with `params == {"status": 400}`; 401 and 429 raise without a second request; `httpx2.ConnectError` raises `unreachable`; `httpx2.ReadTimeout` raises `timeout`; a reply wrapped in prose and a code fence is parsed; `"I cannot help"` raises `invalid_response`; a 302 raises `http_error`; `test_connection` returns `ok` with a latency, and `ConnectionTest(False, None, "unreachable")` for a dead host.
- [ ] **Step 2: Run.** Expected: FAIL.
- [ ] **Step 3: Implement** to D-47 and D-48.
- [ ] **Step 4: Run.** Expected: PASS.
- [ ] **Step 5: Commit.** `git commit -m "Call an OpenAI-compatible endpoint and survive its failures"`

### Task 10.3: Suggestion state and its routes

**Files:**
- Create: `backend/src/hoopshelf/ai/suggestions.py`, `backend/src/hoopshelf/api/suggestions.py`
- Modify: `backend/src/hoopshelf/api/presenters.py`, `api/schemas.py`
- Test: `backend/tests/ai/test_suggestions.py`, `backend/tests/api/test_suggestions_api.py`

**Interfaces:**
- Produces:

```python
def store_suggestion(conn, pattern_id: int, suggestion: Suggestion) -> None: ...
def store_failure(conn, pattern_id: int, error_code: str) -> None: ...
def set_title_state(conn, paths: Paths, pattern_id: int, state: str) -> None: ...
def set_category_state(conn, pattern_id: int, state: str) -> None: ...
def set_tag_state(conn, pattern_id: int, tag: str, state: str) -> None: ...
def dismiss_pending_tags(conn, pattern_id: int) -> None: ...
```

- `patterns.ai_state` holds `{"status": "ready" | "failed", "error_code", "title": {"value", "state", "previous"} | null, "category": {...} | null, "tags": [{"value", "state"}]}`. `PatternDetail.ai` mirrors it and is `null` when nothing is stored.
- `store_suggestion` drops a title or category equal to the current one and tags the pattern already has, all without regard to case.
- `store_failure` stores `status: "failed"` only when no suggestions are stored; otherwise it keeps them and records the `error_code` next to them (D-49).
- States: `accepted` applies the value and remembers the previous one (title: the folder is renamed as in Task 6.3; category: an existing one is reused, a new one is created; tag: added). `pending` after `accepted` is the undo and restores the previous value; an undone new category is deleted again when no pattern uses it. `dismissed` hides the suggestion.
- Routes, all answering with `PatternDetail`: `PUT /api/patterns/{id}/suggestions/title` and `/category` with `{state}`, and `PUT /api/patterns/{id}/suggestions/tags` with `{tag, state}` for one tag (the tag is in the body, so it never has to survive a URL) or `{"state": "dismissed"}` alone for "Dismiss all". A missing suggestion is 404 `suggestion_not_found`.

- [ ] **Step 1: Write failing tests.** A suggestion with the current title is dropped; accepting the title changes title and folder, undo restores both; accepting the category "Seasons" when "seasons" exists reuses it; accepting a new category creates it and undo removes it again; accepting a tag adds it and updates the search index; "Dismiss all" leaves accepted tags accepted; every route answers with the full detail.
- [ ] **Step 2: Run.** Expected: FAIL.
- [ ] **Step 3: Implement,** regenerate the API types.
- [ ] **Step 4: Run.** Expected: PASS.
- [ ] **Step 5: Commit.** `git commit -m "Keep AI suggestions until each is accepted or dismissed"`

### Task 10.4: AI step in the pipeline, "ask again" and settings

**Files:**
- Create: `backend/src/hoopshelf/ai/job.py`
- Modify: `backend/src/hoopshelf/ingest/pipeline.py`, `api/uploads.py`, `api/settings.py`, `api/suggestions.py`, `api/schemas.py`, `main.py`
- Test: `backend/tests/ai/test_job.py`, `backend/tests/api/test_ai_settings.py`, `backend/tests/ingest/test_offline.py`

**Interfaces:**
- Produces: `ai_config_from(settings: Settings) -> AiConfig | None` (`None` unless AI is enabled and an endpoint is set), `collect_request(conn, paths: Paths, settings: Settings, pattern_id: int) -> SuggestionRequest`, `run_suggestion_step(conn, paths, settings, job: Job, pattern_id: int, *, transport=None) -> None`, `make_ai_handler(paths: Paths) -> JobHandler`.
- `collect_request` takes up to four images, photos first, then stitch previews in design order. Each `full` derivative is flattened on white, scaled to a longest side of 768 px and encoded as JPEG.
- `run_suggestion_step` sets the step `active`, calls the service and stores the suggestion, or on `AiError` sets the step `failed` and calls `store_failure`. It never raises, so the job still ends `done`.
- `make_ingest_handler(paths, limits)` does not ask the service itself. After `drawing_previews`, when `ai_config_from` is not `None`, it creates a job of kind `ai_suggest` for the pattern and marks its own `ai_suggestions` step `done` in the same transaction, so a restart can never queue a second request; without a configuration the step is `skipped`. The upload ends there, and the `ai_suggest` job, handled by `make_ai_handler(paths)`, asks the service and stores the answer or the failure. The worker claims queued uploads before `ai_suggest` jobs, so a slow service delays only the suggestions, never the next upload. A run resumed after a restart keeps the steps it had finished: with the previews done it neither redraws them nor checks duplicates again, and it hands the request over only while the AI step is `pending` or `active`. A queued ingest whose previews are done does not make the pattern busy. `POST /api/uploads` includes `ai_suggestions` in the steps under the same condition.
- `POST /api/patterns/{id}/suggestions` creates a job of kind `ai_suggest` with the single step `ai_suggestions` and answers 202 with `JobOut`; without a configuration it is 409 `ai_not_configured`.
- `PATCH /api/settings` now accepts `ai: {enabled, endpoint_url, api_key, extra_params}`, every key optional. An omitted `api_key` keeps the stored one, `""` clears it. `endpoint_url` must be an `http` or `https` URL (422 `invalid_endpoint_url`), `extra_params` a JSON object (422 `invalid_extra_params`), and `enabled: true` needs an endpoint (422 `ai_endpoint_required`). An `api_key` that cannot be sent as a header value is 422 `invalid_api_key`. The stored key is bound to the origin (scheme, host, port) of the stored endpoint: a new endpoint on another origin without a new key clears the stored key, so it never reaches a host it was not entered for. `POST /api/settings/ai/test` takes the same optional fields, so unsaved values can be tried, follows the same key rule, and answers `{ok, latency_ms, error_code, status}`.
- `GET /api/settings` never contains the key: `api_key_set` and `api_key_last4` only.

- [ ] **Step 1: Write failing tests.**
  - With AI enabled and a mock transport, an ingest ends with step `ai_suggestions` `done` and queues an `ai_suggest` job; once that job has run, the pattern has `ai.status == "ready"`.
  - A transport that fails gives step `failed` on the `ai_suggest` job, the upload job stays `done`, `ai == {"status": "failed", "error_code": "unreachable", ...}`, and the pattern is complete.
  - With AI disabled the job has five steps and no `ai` object.
  - `test_ingest_opens_no_connection`: a fixture replaces `socket.socket.connect` and `httpx2.Client.__init__` with functions that fail the test; all four scenarios ingest with AI disabled.
  - "Ask again" replaces earlier pending suggestions and keeps accepted values on the pattern.
  - Settings: the key round-trips as `api_key_set` and last four characters only; `extra_params: "[1]"` or a list is 422 `invalid_extra_params`; `ftp://x` is 422 `invalid_endpoint_url`; enabling without an endpoint is 422; the test route reports `ok` against a mock and `error_code == "unreachable"` against a closed port.
- [ ] **Step 2: Run.** Expected: FAIL.
- [ ] **Step 3: Implement,** regenerate the API types.
- [ ] **Step 4: Run.** Expected: PASS.
- [ ] **Step 5: Commit.** `git commit -m "Ask the AI service during ingest and on request"`

### Task 10.5: AI in the interface

**Files:**
- Create: `frontend/src/lib/components/SuggestionField.svelte`, `frontend/src/lib/features/settings/AiCard.svelte`, `frontend/src/lib/features/editor/AiSuggestions.svelte`
- Modify: `frontend/src/lib/features/editor/DetailsSection.svelte`, `frontend/src/lib/stores/editor.svelte.ts`, `frontend/src/lib/features/settings/SettingsPage.svelte`, `PhoneSettingsMenu.svelte`, both catalogs
- Test: `frontend/src/lib/components/SuggestionField.svelte.test.ts`, `frontend/src/lib/features/settings/AiCard.svelte.test.ts`; Create: `frontend/e2e/ai.spec.ts`

**Interfaces:**
- Editor store additions: `acceptTitle()`, `dismissTitle()`, `undoTitle()`, the same three for the category, `acceptTag(tag)`, `dismissTag(tag)`, `dismissAllTags()`, `askAgain()`.
- Copy, verbatim. Review: "Your AI service suggested a title, a category and tags. Accept the ones you want.", "Suggested", "Dismiss", "Accept", "Suggestion accepted · Undo", "Suggested tags", "Dismiss all". Settings: "AI suggestions", "Optional. Suggests a title, category and tags while you review. Without it, Hoopshelf sends nothing to the internet.", "Use an AI service for suggestions" (phone: "Use an AI service"), "Endpoint URL", "API key", "Extra request parameters (JSON)", "Test connection", "Connected · answered in 0.8 s".
- The info `Banner` shows while at least one suggestion is pending. A suggested tag is a chip with a plus; a click accepts it.
- When `ai.status` is `failed`, the review shows one warning `Banner` and no suggestion fields. Its text, the texts for a failed connection test and the button "Ask AI again" are not in the design file and are provisional (open questions 4 and 5). The button sits in the header of the "Details" section, only when AI is enabled, shows the loading state while its job runs, and the page reloads the detail when the job ends.
- The key field shows `••••1234` as placeholder when a key is stored and sends a value only when she typed one. The JSON field is checked in the browser before saving.

- [ ] **Step 1: Write failing tests.** `SuggestionField` shows "Suggested", the value and both buttons, calls `onaccept`, and in the accepted state shows "Suggestion accepted · Undo". `AiCard` hides the three fields while the toggle is off, marks invalid JSON at the field, and shows "Connected · answered in 0.8 s" for `{ok: true, latency_ms: 800}`. `ai.spec.ts` (laptop project) starts a small HTTP server inside the test that answers like a chat completion with the title "Autumn Leaves Set", the category "Seasons" and the tags "leaf" and "autumn"; it configures the endpoint through the settings page, uploads `autumn_leaves`, sees the step "Getting AI suggestions", opens the review, accepts the title (the field changes), clicks "Undo" (the old title returns), accepts the tag "leaf" and uses "Dismiss all". A second test stops the server, uploads `fox`, and the review opens without suggestions and with the warning.
- [ ] **Step 2: Run.** Expected: FAIL.
- [ ] **Step 3: Implement** against "Review: Laptop (AI suggestions on)" and the AI card of "Settings: Laptop".
- [ ] **Step 4: Run unit tests, checks, `npm run test:e2e`.** Expected: PASS.
- [ ] **Step 5: Commit.** `git commit -m "Offer AI suggestions in review and configure them in settings"`

**M10 verification:** In the container, enter a real endpoint and key in the settings, run "Test connection", upload a ZIP and accept a suggestion. Then enter an unreachable URL and upload again: the upload finishes and the review opens. Last, switch AI off, disconnect the router from the internet and upload a ZIP from the laptop: upload, previews, search and downloads work as before.

---

## M11: Responsive behavior, accessibility and end-to-end hardening

**Goal:** Every flow of the design file works on phone, tablet and laptop without a full page load, is usable with keyboard and screen reader, and reads well in German.

**Settles:** nothing new. It verifies the Global Constraints across the whole app.

### Task 11.1: Suite-wide guards

**Files:**
- Modify: `frontend/e2e/fixtures.ts`, every spec to import `test` from it
- Create: `frontend/e2e/screens.spec.ts`, `docs/ui/screen-checklist.md`

**Interfaces:**
- The shared `test` fixture fails a test when the page requests a second document (specs that reload on purpose call `allowReload()` first), when any request leaves the page's origin, or when the console logs an error.
- `screens.spec.ts` opens each route with seeded data in the three projects and asserts no horizontal scrolling (`scrollWidth <= clientWidth`), the right navigation for the viewport, and the column counts 2, 3 and 4.
- `screen-checklist.md` lists every frame of the "Flows" page with its route and state, to be ticked off by comparing the running app with a screenshot of the frame taken through the pencil MCP.

- [ ] **Step 1: Add the guards and the spec; run.** Expected: FAIL where a screen overflows or a link reloads.
- [ ] **Step 2: Fix each finding** in the component that causes it.
- [ ] **Step 3: Run `npm run test:e2e`.** Expected: PASS in all projects.
- [ ] **Step 4: Walk through the checklist** and fix visible differences in spacing, type and color.
- [ ] **Step 5: Commit.** `git commit -m "Guard every flow against reloads, overflow and foreign requests"`

### Task 11.2: Accessibility

**Files:**
- Create: `frontend/e2e/accessibility.spec.ts`, `frontend/src/lib/styles/contrast.test.ts`
- Modify: components as the findings require

**Interfaces:**
- `npm install -D @axe-core/playwright`.
- `contrast.test.ts` reads `tokens.css` and asserts a contrast ratio of at least 4.5 for the text pairs in use: `text` and `text-muted` on `bg`, `surface` and `surface-sunken`; `text-inverse` on `accent` and `danger`; `accent-ink` on `accent-soft`; `secondary-ink` on `secondary`; `success`, `warning`, `danger`, `info` on their soft backgrounds.
- `accessibility.spec.ts`: an axe scan with the tags `wcag2a` and `wcag2aa` on every route and on each open overlay (dialog, bottom sheet, action menu, combobox, design picker) with zero violations; a keyboard-only run of upload, review, save, search, download and delete; on the phone and tablet projects every visible button, link and form control measures at least 44 by 44 px, except links inside running text.
- All motion sits behind `@media (prefers-reduced-motion: no-preference)`. Progress and toasts are announced through `aria-live="polite"`, the step list exposes its states as text, and images carry the design or pattern name as alternative text.

- [ ] **Step 1: Write the tests; run.** Expected: FAIL with a list of findings.
- [ ] **Step 2: Fix the findings.** A token that fails the contrast test is not changed silently: report it under "Open questions" in the pull request and use the next darker token of the same family.
- [ ] **Step 3: Run unit and end-to-end tests.** Expected: PASS.
- [ ] **Step 4: Commit.** `git commit -m "Meet WCAG AA and keyboard access on all screens"`

### Task 11.3: German, loading and failure states

**Files:**
- Modify: `frontend/src/lib/i18n/de.json`, `en.json`; Create: `frontend/src/routes/+error.svelte`
- Create: `frontend/e2e/german.spec.ts`, `frontend/e2e/states.spec.ts`

**Interfaces:**
- `german.spec.ts` sets the language to `de`, runs upload, review, save, search and download on phone and laptop, and asserts German texts on each screen plus no horizontal scrolling. The German texts keep the plain tone of the English ones, and the owner reads them once before the release.
- `states.spec.ts`: with responses delayed by a second, the library shows `SkeletonCard`s and the detail page a skeleton, never a blank screen; a failing list request shows a danger `Banner` with a retry button; an unknown pattern id shows the not-found state with a link back to the library; each upload error code shows its own text in the panel; losing the connection during processing keeps the panel and resumes polling.

- [ ] **Step 1: Write the specs; run.** Expected: FAIL.
- [ ] **Step 2: Implement** the missing states and translations.
- [ ] **Step 3: Run.** Expected: PASS, and `catalogProblems()` is still empty.
- [ ] **Step 4: Commit.** `git commit -m "Cover German, loading and failure states"`

### Task 11.4: Speed with a large library

**Files:**
- Create: `backend/tests/builders/library.py`, `backend/tests/api/test_speed.py`
- Modify: frontend image elements as needed

**Interfaces:**
- `seed_patterns(conn, count: int) -> None` inserts patterns with eight designs and 24 files each, without files on disk, and indexes them.
- `test_speed.py`, marked `slow`: with 500 patterns, `GET /api/patterns?limit=60` and the same with `q=leaf` each answer in under 300 ms; the detail of a pattern with 60 designs answers in under 300 ms.
- Images below the fold load with `loading="lazy"` and carry `width` and `height`, so the grid does not jump.

- [ ] **Step 1: Write the tests; run `uv run pytest -m slow`.** Expected: PASS or a clear number to fix.
- [ ] **Step 2: Add indexes or batch queries** where a test fails. A list request must not run one query per pattern.
- [ ] **Step 3: Run all tests.** Expected: PASS.
- [ ] **Step 4: Commit.** `git commit -m "Keep the library fast with hundreds of patterns"`

**M11 verification:** Use the `edge` build for a day on the phone, the tablet and the MacBook with the real library. Every item in `docs/ui/screen-checklist.md` is ticked.

---

## M12: Release

**Goal:** Version 0.1.0 is published on GHCR, installable on Unraid from a template and with Docker Compose, and documented.

**Settles:** the release side of D-53 and D-55.

### Task 12.1: Unraid template

**Files:**
- Create: `docker/unraid/hoopshelf.xml`, `docker/unraid/hoopshelf.png`, `scripts/check-release-files.sh`
- Modify: `.github/workflows/ci.yml`

**Interfaces:**
- `scripts/check-release-files.sh` parses the template as XML and fails unless `docker-compose.yml` and the template both name `ghcr.io/jonasdoebertin/hoopshelf`, the template maps `/data`, `/library` and port 8080, and it offers `PUID`, `PGID` and `HOOPSHELF_PASSWORD`. CI runs it in the `image` job before the build.
- The icon is the `Logo` component exported as a 512 px PNG.

```xml
<?xml version="1.0"?>
<Container version="2">
  <Name>hoopshelf</Name>
  <Repository>ghcr.io/jonasdoebertin/hoopshelf:latest</Repository>
  <Registry>https://github.com/JonasDoebertin/hoopshelf/pkgs/container/hoopshelf</Registry>
  <Network>bridge</Network>
  <Privileged>false</Privileged>
  <Support>https://github.com/JonasDoebertin/hoopshelf/issues</Support>
  <Project>https://github.com/JonasDoebertin/hoopshelf</Project>
  <Overview>Self-hosted library for machine embroidery patterns. Upload a pattern ZIP; Hoopshelf sorts the files and draws a preview of each design.</Overview>
  <Category>Productivity: MediaApp:Other</Category>
  <WebUI>http://[IP]:[PORT:8080]/</WebUI>
  <TemplateURL>https://raw.githubusercontent.com/JonasDoebertin/hoopshelf/main/docker/unraid/hoopshelf.xml</TemplateURL>
  <Icon>https://raw.githubusercontent.com/JonasDoebertin/hoopshelf/main/docker/unraid/hoopshelf.png</Icon>
  <Config Name="Web UI" Target="8080" Default="8080" Mode="tcp" Description="Port of the web interface" Type="Port" Display="always" Required="true" Mask="false">8080</Config>
  <Config Name="Data" Target="/data" Default="/mnt/user/appdata/hoopshelf" Mode="rw" Description="Database, previews and settings" Type="Path" Display="always" Required="true" Mask="false">/mnt/user/appdata/hoopshelf</Config>
  <Config Name="Library" Target="/library" Default="/mnt/user/hoopshelf" Mode="rw" Description="Original ZIPs and unpacked pattern files" Type="Path" Display="always" Required="true" Mask="false">/mnt/user/hoopshelf</Config>
  <Config Name="Password" Target="HOOPSHELF_PASSWORD" Default="" Mode="" Description="Optional shared password. Leave empty for none." Type="Variable" Display="always" Required="false" Mask="true"></Config>
  <Config Name="PUID" Target="PUID" Default="99" Mode="" Description="User id that owns the files" Type="Variable" Display="advanced" Required="false" Mask="false">99</Config>
  <Config Name="PGID" Target="PGID" Default="100" Mode="" Description="Group id that owns the files" Type="Variable" Display="advanced" Required="false" Mask="false">100</Config>
  <Config Name="Upload limit (MB)" Target="HOOPSHELF_MAX_UPLOAD_MB" Default="512" Mode="" Description="Largest ZIP the app accepts" Type="Variable" Display="advanced" Required="false" Mask="false">512</Config>
</Container>
```

  The template format was written from memory of existing templates, not from a schema. Compare it with a current Community Applications template before relying on it.

- [ ] **Step 1: Write the check script and run it.** Expected: FAIL, the template is missing.
- [ ] **Step 2: Add the template and the icon; run again.** Expected: exit 0.
- [ ] **Step 3: Install from the template on the NAS** (Docker tab, "Add Container", template URL). Expected: the container starts, the web UI link opens the library, files on both shares belong to `nobody:users`.
- [ ] **Step 4: Commit.** `git commit -m "Add an Unraid template that installs the published image"`

### Task 12.2: Documentation

**Files:**
- Modify: `README.md`
- Create: `docs/self-hosting.md`, `docs/development.md`

**Interfaces:**
- `README.md`: what Hoopshelf does in five lines, one screenshot of the library, the compose quick start, links to both guides. The status line changes from "planning" to the released version.
- `docs/self-hosting.md` covers: the compose file; Unraid by template; the two volumes and that a backup is a copy of both, taken while the container is stopped or with the SQLite file copied together with its `-wal` file; `PUID` and `PGID`; the optional password and that the variable wins over the setting; running behind a reverse proxy (request body limit at least as large as `HOOPSHELF_MAX_UPLOAD_MB`, HTTPS so the session cookie is marked secure); the image tags `latest`, `<version>`, `edge` and `sha-<short>` and how to update; AI suggestions, what is sent to the endpoint, and the statement that nothing is sent anywhere while they are off; every environment variable in one table.
- `docs/development.md` covers: Node 26 (LTS) and uv as prerequisites; running `uvicorn` and `npm run dev` side by side with the `/api` proxy; the command table from this plan; regenerating API types; the test builders and `python -m hoopshelf.ingest`; building the image locally; adding a language by adding `<code>.json` next to `en.json`.

- [ ] **Step 1: Write the three documents.**
- [ ] **Step 2: Follow `docs/self-hosting.md` on a clean machine** using only its text. Expected: a running instance without consulting the source.
- [ ] **Step 3: Commit.** `git commit -m "Document self-hosting and development"`

### Task 12.3: Version 0.1.0

**Files:**
- Modify: `backend/pyproject.toml` (version `0.1.0`), `frontend/package.json` (version `0.1.0`)

- [ ] **Step 1: Run everything on `main`:** all commands of the table in "How to read this plan". Expected: green.
- [ ] **Step 2: Run the release checks on the NAS with the `edge` image:** upload from laptop and phone, review, search, download, restart the container, restore a copy of both volumes into a fresh container and find the library intact.
- [ ] **Step 3: Tag.** `git tag v0.1.0 && git push origin v0.1.0`
- [ ] **Step 4: Check the registry.** `docker buildx imagetools inspect ghcr.io/jonasdoebertin/hoopshelf:0.1.0` lists `linux/amd64` and `linux/arm64`; the tags `0.1`, `latest`, `0.1.0` exist and `0` does not; `docker run --rm ghcr.io/jonasdoebertin/hoopshelf:0.1.0 python -c "import hoopshelf; print(hoopshelf.__version__)"` prints `0.1.0`.
- [ ] **Step 5: Check the public pull.** `docker logout ghcr.io && docker pull ghcr.io/jonasdoebertin/hoopshelf:latest` succeeds.
- [ ] **Step 6: Create the GitHub release** for `v0.1.0` with the changes since the start and the compose snippet.

**M12 verification:** A person who has never seen the repository installs Hoopshelf on Unraid from the template URL and uploads a pattern.

---

## Spec coverage

| Requirement in the design doc | Where |
| --- | --- |
| Upload a ZIP, unpack it, sort files into embroidery, images, instructions, other; nested ZIPs | Tasks 3.3, 3.4, 5.3, 5.5 |
| Checksums for the ZIP and each file; same ZIP gives a notice with a link; matching files warn and allow | Tasks 3.3, 5.3, 5.5, 5.6, 6.1, 6.5 |
| Review page after upload, status "To review" | Tasks 5.7, 6.5, 6.6, 7.3 |
| One ZIP is one pattern; a design is the files with one name and different extensions | Tasks 4.1, 5.3 |
| Per design: preview, size, stitch count, color count, comment | Tasks 4.3, 5.3, 6.4, 8.2 |
| Corrections: move a file, rename a design, move to and from "Other files", delete a file; empty design disappears; original ZIP unchanged | Tasks 5.1, 6.4, 6.5, 6.6 |
| "Needs a look" for a missing or doubled format | Tasks 4.2, 6.1, 6.6 |
| Delete a pattern after confirmation | Tasks 6.3, 8.2, 8.3 |
| Cover from a ZIP image, else stitch preview; colorless formats use a colored sibling; unreadable formats stay without preview | Tasks 4.3, 5.3, 6.5 |
| Preferred format, shown on the card; download original ZIP, single file, all designs in the preferred format | Tasks 5.4, 5.7, 6.1, 8.1, 8.2, 9.1 |
| Grid and list, filter by category and tags, sort by date and title, search over title, notes, comments, tags, category, design names, PDF and DOCX text | Tasks 5.3, 7.1, 7.2, 7.3 |
| DOC as download only; PDFs viewable in the browser | Tasks 4.5, 6.1, 8.2 |
| Flat categories, renamed and deleted in settings; free tags with suggestions | Tasks 6.2, 6.5, 9.3 |
| Title without AI from the cleaned ZIP name or the PDF heading | Tasks 4.5, 4.6 |
| Optional OpenAI-compatible service with endpoint, key and extra JSON; suggestions accepted one by one; runs on upload; ask again later | Tasks 10.1 to 10.5 |
| No accounts; optional shared password from settings or environment, environment wins; long sign-in | Tasks 9.2, 9.3, 9.4 |
| English by default, German from the start, more languages without code changes | Tasks 2.5, 9.3, 11.3 |
| MacBook as main device, phone for upload and review, visible progress | Tasks 5.6, 5.7, 6.6, 8.3, 11.1 |
| One container, one process, SQLite, two volumes, `PUID` and `PGID`, compose file, Unraid template, amd64 and arm64 | Tasks 1.5, 1.6, 5.2, 12.1 |
| Works offline without AI | Tasks 2.5, 10.4, 11.1 |
| Untrusted ZIPs | Tasks 3.2, 3.3, 5.5 |

Points the design doc leaves to the builder and the decisions that answer them: data model and API (D-03, sections "Data model" and "API"); grouping with case and format folders (D-20, D-21); layout of `/library` (D-08, D-11); PDF heading and ZIP name cleanup (D-29, D-30, D-31); full-text search (D-39); system files and name encoding (D-16, D-17); behavior when the AI fails (D-48); upload limit, background work and progress (D-13, D-32, D-33, D-34, D-35); tests, CI and publishing (D-07, D-52, D-53, D-54, D-55).

## Manual steps

1. **Make the package public.** After the first push from `main` the package is private. On GitHub: profile, "Packages", `hoopshelf`, "Package settings", "Change visibility", "Public". Check with `docker logout ghcr.io && docker pull ghcr.io/jonasdoebertin/hoopshelf:edge`. This is needed once.
2. **Protect `main`.** Require the checks `backend`, `frontend`, `api-types`, `e2e` and `image` before merging.
3. **Choose a license** and add `LICENSE` before the release ([issue #2](https://github.com/JonasDoebertin/hoopshelf/issues/2)).
4. **Release** by pushing a tag `vX.Y.Z` (Task 12.3).
5. **Unraid.** Until the app is listed in Community Applications, install by template URL. A listing needs a support thread and a license and is outside this plan.

## Provisional copy

Texts the screens need and the design file does not contain. They go into `en.json` as written here, with German counterparts in `de.json`, until open question 5 is answered.

| Where | English text |
| --- | --- |
| Upload, `not_a_zip` | This file is not a ZIP. |
| Upload, `one_zip_at_a_time` | One ZIP at a time (already in the design file) |
| Upload, `upload_too_large` | This ZIP is larger than {max_mb} MB. |
| Upload, `empty_upload` | This file is empty. |
| Upload, `encrypted_zip` | This ZIP is password-protected. Hoopshelf can’t open it. |
| Upload, `damaged_zip` | This ZIP is damaged and can’t be unpacked. |
| Upload, `unsafe_path` | This ZIP contains file paths that point outside the archive. Nothing was added. |
| Upload, `too_many_files`, `file_too_large`, `unpacked_too_large`, `suspicious_compression` | This ZIP is too large to unpack safely. Nothing was added. |
| Upload, `timed_out` or `internal_error` without a pattern | Something went wrong while processing this ZIP. Nothing was added. |
| Upload, the same codes with a pattern | Processing stopped early. The pattern is under To review; some previews may be missing. |
| Upload, connection lost while sending | The upload was interrupted. Try again. |
| Review and edit, AI failed (edit: only while AI is on) | Your AI service could not make suggestions this time. Everything else works as usual. |
| Review and edit, AI button | Ask AI again |
| Review and edit, AI still working | Your AI service is still working on suggestions. You can keep editing meanwhile. |
| Review and edit, suggested tag (screen reader label) | Add the suggested tag {tag} |
| Review, doubled format on a design | 2 × PES |
| Review, banner without a likely partner | 1 design needs a look. / {count} designs need a look. |
| Edit page | Edit pattern, Done |
| Library, sort options | Oldest first, Title Z to A |
| Library, nothing found | No patterns found. Try another word or remove a filter. |
| Search, match lines | found in category “{text}” / found in your notes: “{text}” / found in a design comment: “{text}” / found in DOCX: “{text}” |
| Settings, password card | Save, Remove password |
| Settings, AI card heading of the connection fields | Connection |
| Settings, AI card summary when nothing is set up | Not set up |
| Settings, connection test failed | Could not reach the endpoint. Check the URL. / The endpoint did not answer in time. / The endpoint answered with error {status}. / The endpoint answered, but not like an OpenAI-compatible service. |
| Settings, connection test, 401 or 403 | The endpoint rejected the API key. |
| Settings, connection test, 429 | Limit reached or too many requests. Try again later. |
| Settings, extra parameters not a JSON object | This is not a JSON object. Check the brackets, quotes and commas. |
| Settings, endpoint on another server than the stored key | This endpoint is on another server. Enter its API key again. |
| Settings, endpoint with plain `http://` beyond the home network | This address sends your API key and pattern details unencrypted. Use https:// unless the service runs in your home network. |
| Settings, AI key | Remove key |
| Error `ai_endpoint_required` | Enter an endpoint URL to use an AI service. |
| Error `ai_not_configured` | Set up an AI service in the settings first. |
| Error `invalid_api_key` | This API key contains characters that can’t be sent. Check that you copied it completely and nothing else. |
| Error `invalid_endpoint_url` | Enter a URL that starts with http:// or https://. |
| Error `invalid_extra_params` | The extra request parameters must be a JSON object. |
| Error `suggestion_not_found` | This suggestion is no longer available. Reload the page. |
| Sign-in, too many attempts | Too many attempts. Wait a minute and try again. |
| Any page, loading failed | Couldn’t load this. Check the connection to your server. Button: Try again |
| Unknown pattern | This pattern doesn’t exist any more. Link: Back to the library |

## Open questions for the product owner

None of these blocks M1 to M4. The milestone in brackets is where an answer is needed at the latest.

1. **Default preferred format (M9). Decided:** new installs start with PES (D-43). The owner's install switches to EXP in the settings.
2. **Design names (M6).** The mocks show friendly names such as "Letter A" and "Oak leaf 10x10". The app can only know the file names, such as `Schul_ABC_A` and `HB_eiche_100`. The plan shows file names and lets her rename. Is that acceptable, or should names be cleaned up automatically?
3. **Edit screen (M8).** It is not drawn. The plan reuses the review layout with the heading "Edit pattern" and one button "Done". Confirm or draw it.
4. **"Ask AI again" (M10).** The design doc asks for it, the design file does not show it. The plan puts a button with that label into the "Details" section of the editor. Confirm label and place.
5. **Missing copy.** The design file has no text for: upload errors (wrong file type, too large, damaged or encrypted ZIP, limits, timeout); the notice that AI suggestions failed; a failed connection test; a discard prompt (the plan reuses the delete prompt); a doubled format on a design; the "Needs a look" banner beyond the one drawn sentence; "Oldest first" and "Title Z to A"; an empty search result; match lines for category, notes, design comment and DOCX; the password card when the password is not set by Docker; the sign-in hint for a password set in the app; too many sign-in attempts; the not-found page. The plan ships provisional English and German texts in the same tone. Should the texts be reviewed in one pass before M11?
6. **More than one PDF (M6).** The mock lists a color chart PDF under "Other files". The plan lists every PDF, DOCX and DOC under instructions and makes all of them searchable. Which is wanted?
7. **Hoop sizes (M8). Decided:** the MVP keeps the fixed list 10x10, 13x18, 16x26, 20x30 and 26x40 cm. Research on common hoop sizes is tracked in [issue #1](https://github.com/JonasDoebertin/hoopshelf/issues/1).
8. **Search inside words (M7). Decided:** search matches anywhere inside a word from the MVP on. D-39 and Task 7.1 use the FTS5 trigram tokenizer.
9. **Corrections that are not specified (M6).** There is no way to split a design or to turn a file into a new design, and a "Needs a look" flag cannot be dismissed when the set is fine as it is. The plan leaves both out.
10. **Sign-out.** Not in the design. The plan has none; removing or changing the password ends sessions.
11. **License (M12). Deferred:** to be weighed later, tracked in [issue #2](https://github.com/JonasDoebertin/hoopshelf/issues/2). Needed before the package is made public.
12. **Previews (M5). Decided:** the plain previews are enough for the MVP. Improvements are tracked in [issue #3](https://github.com/JonasDoebertin/hoopshelf/issues/3).
13. **Language of AI suggestions (M10).** The plan asks for the interface language. Should it follow the language of the instructions instead?
14. **Limits (M5).** Uploads up to 512 MB, 2 GB unpacked, 10,000 files per ZIP. Are real shop ZIPs ever larger? A parser that hangs is abandoned after 15 minutes inside the one process; a short-lived child process would allow a hard stop. Is that allowed under the one-process rule?
15. **DOCX headings (M4).** Only PDF headings feed the title. Should the first heading of a DOCX count too when there is no PDF?
