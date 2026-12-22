# Hoopshelf

A self-hosted library for machine embroidery patterns. Upload the ZIP you downloaded from a shop, and Hoopshelf unpacks it, sorts the stitch files, images and instructions, suggests a title and adds the pattern to a catalogue you can browse by picture, category and tag.

Status: walking skeleton. The backend (FastAPI), the frontend (SvelteKit), the Docker image and a compose file at the repository root exist and run together, but the pattern features below are not built yet. The design (in German) is in [docs/superpowers/specs/2026-12-18-hoopshelf-design.md](docs/superpowers/specs/2026-12-18-hoopshelf-design.md).

## Planned features

- One entry per ZIP. A set such as a 26-letter alphabet becomes one entry with 26 designs, and each design keeps all the formats that came with it.
- Stitch previews drawn from the embroidery files themselves, next to any images from the ZIP. Any image can be the cover.
- A preferred format, for example EXP, shown first for every design. All other formats stay available for the next machine.
- Download the original ZIP unchanged, or any single file.
- Duplicate uploads detected by checksum.
- Categories, tags, notes, a comment per design, and search that includes the text of PDF instructions.
- Optional title, category and tag suggestions from any OpenAI-compatible API. It is off by default, and without it Hoopshelf works fully offline.
- An optional shared password instead of user accounts.
- English interface with a German translation, ready for more languages.

## Self-hosting

Hoopshelf ships as a single container with two volumes that you can place independently:

| Volume | Holds | Good place for it |
| --- | --- | --- |
| `/data` | SQLite database, previews, settings | SSD |
| `/library` | original ZIPs and extracted files | any disk |

The `docker-compose.yml` at the repository root is a ready-to-use example.

The `latest` tag appears with the first release, v0.1.0. Until then, use `ghcr.io/jonasdoebertin/hoopshelf:edge`, which is built from the main branch.

## Development

Run `scripts/dev-backend.sh` for the backend on port 8000 and `npm run dev` in `frontend/` for the UI. The Vite dev server proxies `/api` to the backend, and the data lives in the git-ignored `.dev/` folder.

## Built with

Python and FastAPI, [pyembroidery](https://github.com/embroidepy/pyembroidery) for reading embroidery files, SQLite, and Svelte.
