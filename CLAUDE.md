# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

Hoopshelf is a self-hosted library for machine embroidery patterns: people upload the ZIPs they buy, and the app unpacks them, draws stitch previews, makes them searchable and serves the files for download. It ships as one Docker image, `ghcr.io/jonasdoebertin/hoopshelf`, with a FastAPI backend (`backend/`) that also serves the built SvelteKit single-page app (`frontend/`).

`docs/development.md` is the full developer guide, `docs/self-hosting.md` the operator guide, `docs/superpowers/specs/2026-12-18-hoopshelf-design.md` the product design (German).

## Commands

Backend commands run in `backend/` (uv, Python 3.14), frontend commands in `frontend/` (Node 26, see `.nvmrc`), scripts from the repository root.

| Purpose | Command |
| --- | --- |
| Run locally | `scripts/dev-backend.sh` (port 8000, data in `.dev/`) and `npm run dev` |
| Backend tests | `uv run pytest`; one test: `uv run pytest tests/ai/test_client.py::test_name` |
| Backend lint | `uv run ruff check . && uv run ruff format --check .` |
| Frontend unit tests | `npm run test:unit -- --run`; one file: `npm run test:unit -- --run src/lib/stores/editor.test.ts` |
| Frontend types and lint | `npm run check && npm run lint` (`npm run format` fixes formatting) |
| End-to-end tests | `npm run build && npm run test:e2e`; one spec: `npx playwright test e2e/upload.spec.ts --project=laptop` |
| API types | `scripts/generate-api-types.sh` (CI runs it with `--check`) |
| Image | `docker build -t hoopshelf:local . && scripts/smoke-test.sh hoopshelf:local` |
| Release files | `scripts/check-release-files.sh` |

- End-to-end tests run against `frontend/build`, never the dev server: rebuild after every frontend change, or the tests run old code.
- After any change to a route, request or response model, regenerate `frontend/src/lib/api/schema.d.ts` and commit it.
- `uv run python -m hoopshelf.ingest some.zip` shows what the ingest makes of a ZIP; `uv run python -m tests.builders fox /tmp/fox.zip` writes a test ZIP.

## Architecture

**Two folders, set by `HOOPSHELF_DATA_DIR` and `HOOPSHELF_LIBRARY_DIR`** (`config.py`, `paths.py`):
- The data folder holds the SQLite database `hoopshelf.db` (WAL mode: back it up with its `-wal` file) and the generated `previews/`.
- The library folder holds one folder per pattern with the original files under `files/`, readable without the app. `.hoopshelf/incoming` and `.hoopshelf/outgoing` are the app's internal staging folders.
- `docker/entrypoint.sh` runs as root, refuses dangerous folder settings, hands the internal folders to `PUID:PGID` and then drops privileges.

**Database** (`db/`): stdlib `sqlite3` in autocommit mode, no ORM.
- Writes go through `transaction(conn)` (BEGIN IMMEDIATE), consistent reads through `read_snapshot(conn)`.
- Schema changes are numbered SQL files in `db/migrations/`, applied by `user_version`. Add a new file; never edit an applied one.
- A new library starts with the categories in `db/default_categories.py`. They keep a `default_key`, and their `name` is rewritten when the app language changes, so everything else reads `name` alone. Renaming a default clears its key.
- Tag names are unique without regard to case, and a tag no pattern uses is deleted. Renaming one to a name that exists is refused; the settings merge the two instead (`merge_tags`).
- Search is an FTS5 table with the trigram tokenizer, so it matches inside words; `search/folding.py` folds umlauts and case on both sides.

**Jobs** (`db/jobs.py`, `jobs/worker.py`): a job table in SQLite and one worker thread started in the app's lifespan (`main.py`).
- An upload lands in `incoming/` and becomes an `ingest` job: unpack with limits, classify files, group designs, read them with pyembroidery, draw previews, write the pattern folder, index it (`ingest/pipeline.py`).
- A pattern has one or more original ZIPs (table `pattern_zips`), and patterns split from one set share theirs. A checksum in that table is what refuses a second upload. A merge stores the title each ZIP had as a pattern there, so a split by ZIP can bring it back.
- Designs that show the same picture in several sizes are one motif (`ingest/motifs.py`). Splitting and merging (`ingest/sets.py`) write new pattern folders with hard links to the old files, swap the database rows in one transaction and only then delete the old folders (`ingest/deletion.py`).
- After a change to the stitch drawing (`previews/embroidery.py`), raise `STITCH_DRAWING_VERSION`: the next start redraws every older preview in the background (`ingest/redrawing.py`). `PAGE_DRAWING_VERSION` (`previews/pdf_page.py`) does the same for the first pages of PDFs.
- An INF or BMP next to an EXP of the same name is its companion for BERNINA machines (`ingest/companions.py`): a file of kind `other` in the design of the EXP, downloaded, moved and deleted with it, and never a format of its own.
- An instruction with the name of a design, or in a folder that holds only that design, belongs to it (`ingest/instructions.py`). A pattern with a single design lists its instructions as those of the pattern (`instructions_of_pattern`), so a split or merge needs no sorting.
- Photos and files someone adds to a pattern (`ingest/pattern_files.py`) have no `zip_sha256`: no ZIP has a copy, so they are deleted for good, while a photo of a ZIP is only hidden (`images.is_hidden`). `files.original_path` keeps the name from the ZIP when a file is renamed. On a pattern whose ZIP was split, added photos and files stay out of the AI request as well.
- After a change to the rules that sort files into designs, raise `FILE_SORTING_VERSION` (`ingest/sorting.py`) and add the new rule as a step of its own: the next start applies it to the files without a design of every older pattern, before it redraws previews (`ingest/background.py`).
- PDF pages are drawn by PDFium in a process of its own with a time and memory limit (`previews/pdf_renderer.py`). Never load PDFium in the app: it is not thread-safe, and a broken file could take the app down.
- AI suggestions are a separate `ai_suggest` job queued at the end of an ingest and for every new pattern of a split. After a split, `pattern_zips.is_partial` keeps the photos and instructions of the shared ZIP out of the request. `claim_next_job` runs uploads before these, but a request someone made with "Ask AI again" before both.
- The AI client (`ai/client.py`) speaks the OpenAI chat-completions format with a whole-request deadline (`ai/deadline.py`) and a size cap. Any failure leaves the upload complete, just without suggestions.

**API errors** (`api/errors.py`): raise `ApiError(status, code, params)`.
- The frontend shows `error.<code>` from `frontend/src/lib/i18n/<lang>.json`, so every new code needs an entry in `en.json` and `de.json`.
- A unit test (`catalogProblems()`) fails when a language misses a key or a placeholder.
- German texts address the person informally ("du").

**Frontend**: SvelteKit in SPA mode with Svelte 5 runes.
- Routes in `src/routes`, screens in `src/lib/features/<area>`, shared parts in `src/lib/components`, state in `src/lib/stores/*.svelte.ts`.
- API calls go through `src/lib/api/` on the generated types.
- The library at `/` lists and counts only saved patterns, `/to-review` only the others. Both use `LibraryView.svelte`; a search of the library links to its matches among the patterns to review.
- Photos and files added to a pattern go one by one through `stores/pattern-additions.svelte.ts`, apart from the edits of the editor store. Leaving the editor waits for them.
- Uploads are a queue (`stores/upload.svelte.ts`): the browser sends one ZIP at a time and polls only the job the server works on. A single ZIP keeps its own panels, several share the queue panels in `features/upload/`.
- Colors, radii and spacing come only from `src/lib/styles/tokens.css`. `contrast.test.ts` checks the WCAG ratios of the token pairs.

**End-to-end tests**: Playwright projects `phone`, `tablet` and `laptop` against a server on port 8099, and `password` on port 8097.
- `HOOPSHELF_E2E=1` adds `/api/testing` routes that reset the library.
- The fixtures in `e2e/fixtures.ts` fail a test on console errors, requests to other origins and unexpected full page reloads (call `allowReload()` where one is intended).

## Rules

- **UI changes go to pen.dev first.** `docs/ui/hoopshelf.pen` (frames, component library, tokens) is the source of truth for the interface. For any change to layout, tokens, colors, screen texts or components, first write a pen.dev prompt for the owner, wait for the updated `.pen`, then implement against it. Open `.pen` files only through the pencil MCP tools, read-only.
- `docs/ui/screen-checklist.md` maps screens to frames and lists the differences the app keeps on purpose.
- Images are tagged from Git: `v*` tags publish `X.Y.Z`, `X.Y` and `latest`; the main branch publishes `edge` and `sha-<short>`. Keep the version in `backend/pyproject.toml` and `frontend/package.json` in step with the tag.
- `scripts/check-release-files.sh` checks the Unraid template and icon (`docker/unraid/`), `docker-compose.yml` and the compose copy in the self-hosting guide; it runs in CI.
