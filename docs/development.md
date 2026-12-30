# Developing Hoopshelf

Hoopshelf has two parts: a FastAPI backend in `backend/` and a SvelteKit single-page app in `frontend/`. In the image, the backend serves the built frontend from the same origin. During development they run side by side.

- [Prerequisites](#prerequisites)
- [Run it locally](#run-it-locally)
- [Commands](#commands)
- [End-to-end tests](#end-to-end-tests)
- [API types](#api-types)
- [Test builders and the ingest command](#test-builders-and-the-ingest-command)
- [Build the image](#build-the-image)
- [Add a language](#add-a-language)

## Prerequisites

- **Node 26 (LTS)**, as pinned in `frontend/.nvmrc`.
- **[uv](https://docs.astral.sh/uv/)**. It installs Python 3.14 (pinned in `backend/.python-version`) and the backend dependencies on first use.
- **Docker**, only to build and test the image.

Install the dependencies once:

```sh
cd backend && uv sync
cd ../frontend && npm ci && npx playwright install chromium
```

The component tests and the end-to-end tests run in Chromium through Playwright, which is why the last step installs it.

## Run it locally

Start the backend in one terminal, from the repository root:

```sh
scripts/dev-backend.sh
```

It runs `uvicorn` on `http://127.0.0.1:8000` and reloads on every change. Its data lives in the git-ignored `.dev/` folder (`.dev/data` and `.dev/library`). Delete that folder to start with an empty library.

Start the frontend in a second terminal:

```sh
cd frontend
npm run dev
```

Open the address Vite prints, usually `http://localhost:5173`. The Vite dev server forwards every request to `/api` to the backend on port 8000, so the browser sees one origin, as it does in the image.

## Commands

Backend commands run in `backend/`, frontend commands in `frontend/`, scripts from the repository root. CI runs all of them on every pull request.

| Purpose | Command |
| --- | --- |
| Backend tests | `uv run pytest` |
| Backend lint | `uv run ruff check . && uv run ruff format --check .` |
| Frontend unit and component tests | `npm run test:unit -- --run` |
| Frontend type check and lint | `npm run check && npm run lint` |
| End-to-end tests | `npm run test:e2e` |
| API types up to date | `scripts/generate-api-types.sh --check` |
| Image smoke test | `scripts/smoke-test.sh hoopshelf:local` |

`uv run ruff format .` and `npm run format` fix the formatting.

## End-to-end tests

The end-to-end tests run against the built frontend, not the dev server. **Build first**, every time the frontend changed:

```sh
cd frontend
npm run build
npm run test:e2e
```

Playwright starts the backend through `scripts/e2e-server.sh`, which serves whatever is in `frontend/build`. A stale build means you test old code. The script stops with a message if there is no build at all.

Each server gets a fresh temporary data and library folder, which it removes when it stops. One server on port 8099 runs without a password for the phone, tablet and laptop projects; a second one on port 8097 runs with a password for the sign-in tests. Both set `HOOPSHELF_E2E=1`, which adds routes under `/api/testing` that reset the library between tests.

## API types

The frontend's types for the API, `frontend/src/lib/api/schema.d.ts`, are generated from the backend's OpenAPI schema. After every change to a route, a request or a response model, regenerate them and commit the result:

```sh
scripts/generate-api-types.sh
```

CI runs `scripts/generate-api-types.sh --check`, which fails if the committed file is out of date.

## Test builders and the ingest command

The backend tests never use real shop downloads. They build their files in code, with the builders in `backend/tests/builders/`:

| Module | Builds |
| --- | --- |
| `zips.py` | ZIP archives, including odd ones: raw file name bytes, nested ZIPs, symlinks, entries flagged as encrypted |
| `embroidery.py` | embroidery files in any format pyembroidery can write |
| `images.py` | images, including rotated, animated and broken ones |
| `documents.py` | PDF and Word instructions |
| `rows.py`, `library.py` | rows straight in the database, from one pattern up to a library of hundreds, without files on disk |
| `scenarios.py` | complete pattern ZIPs modelled on real shops |

To get one of the scenario ZIPs as a file, for example to upload it in the browser, run from `backend/`:

```sh
uv run python -m tests.builders fox /tmp/fox.zip
```

The scenarios are `autumn_leaves`, `herbst_basics`, `school_alphabet`, `fox`, `christmas_gnome`, `bernina` and `fruit_minis`.

To see what Hoopshelf makes of any ZIP without uploading it, run the ingest command from `backend/`:

```sh
uv run python -m hoopshelf.ingest /tmp/fox.zip
```

It unpacks the ZIP with the same limits as an upload and prints JSON: every file with its kind, format and checksum, the designs with their formats, companion files, instructions, size and stitch count, the motifs it finds in them, and the suggested title. Two options:

- `--out DIR` keeps the unpacked files in `DIR/files` and draws the stitch previews into `DIR/previews`. `DIR` must be empty or not exist.
- `--preferred-format EXP` picks the format to prefer for previews. The default is PES.

## Build the image

From the repository root:

```sh
docker build -t hoopshelf:local .
scripts/smoke-test.sh hoopshelf:local
```

The smoke test starts the image in several ways and checks the health endpoint, the user the app runs as, the folder owners and the refused folder settings. The image reports the version `0.0.0-dev` unless you pass one with `--build-arg HOOPSHELF_VERSION=0.1.0`. CI passes the version from the Git tag for releases. Images built from the main branch report `edge`, and pull request images report `pr-<number>`.

To run your build like a real installation, use the compose file from the [self-hosting guide](self-hosting.md#install-with-docker-compose) with `image: hoopshelf:local`.

## Add a language

The interface texts live in `frontend/src/lib/i18n/`, one JSON file per language. The app finds every file in that folder on its own, and the language list in the settings shows each one. To add a language:

1. Copy `en.json` to `<code>.json` in the same folder, for example `fr.json`. The code is two lowercase letters, optionally followed by a region such as `pt-BR`.
2. Set `$name` to the name of the language in that language, such as `Français`. The language list shows it.
3. Set `$intl` to the locale for numbers, dates and plural rules, such as `fr-FR`.
4. Translate every value. Keep placeholders such as `{count}` as they are. An entry with `one` and `other` holds plural forms; add the forms your language needs, such as `few` or `many`.
5. Run `npm run test:unit -- --run`. A test checks that the new file has every key and every placeholder of `en.json`.

AI suggestions name the language in their instruction. `backend/src/hoopshelf/ai/prompt.py` knows the names of English and German; for any other language it sends the code instead, which most models understand.
