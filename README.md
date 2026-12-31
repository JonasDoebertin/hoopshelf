# Hoopshelf

A self-hosted library for machine embroidery patterns. Upload the ZIP you downloaded from a shop, and Hoopshelf unpacks it, sorts the stitch files, images and instructions, draws a preview of every design and suggests a title. You check the result, add a category and tags, and the pattern joins a library you can browse by picture, filter and search. Download the original ZIP or the file for your machine whenever you need it. Hoopshelf runs as one Docker container on your NAS or server and works fully offline.

Status: version 0.3.0.

![The library with five patterns, shown as tiles with their previews](docs/images/library.png)

## Features

- One entry per ZIP. A set such as a 26-letter alphabet becomes one entry with 26 designs, and each design keeps all the formats that came with it.
- Sets can be split and merged. Hoopshelf notices when a ZIP holds several motifs and offers one entry per motif, with the sizes of a motif kept together. You can also take single designs out of a set, or merge several entries into one. A merged set can be split back into the entries it was made from.
- Stitch previews drawn from the embroidery files themselves, next to the images from the ZIP. Any image can be the cover.
- Add your own photos, instructions and other files to a pattern, hide photos from the ZIP you don't need, and rename instructions and other files.
- The first page of PDF instructions as a preview; one click opens the whole PDF. In a set, an instruction about one design stands with that design.
- A preferred format, for example EXP, shown first for every design and downloadable for a whole set as one ZIP. All other formats stay available. The INF and BMP files that BERNINA machines read with an EXP come along with it.
- Stitch files download under the name of their design, for example `Autumn leaf.pes` instead of `A1234_v2.pes`. Rename the design, and the download follows. In the library folder, they keep their original names.
- The original ZIP is kept unchanged and can be downloaded at any time, as can every single file. That stays true after a split or a merge.
- Several ZIPs can be dropped at once. They are added one after another, and a duplicate or damaged ZIP does not stop the rest.
- Uploading the same ZIP twice is detected by checksum.
- Categories (a first set comes with the app, in your language), tags, notes, a comment per design, and search that includes the text of PDF and Word instructions.
- The settings list every tag. Rename, merge or delete one there, and it changes on all its patterns.
- Optional title, category and tag suggestions from any OpenAI-compatible API. They are off by default, and without them Hoopshelf sends nothing to an AI service. Its only other request is the [update check](docs/self-hosting.md#update-check), which you can switch off.
- An optional shared password instead of user accounts.
- English interface with a German translation, ready for more languages.

## Quick start

With Docker Compose:

```sh
mkdir hoopshelf && cd hoopshelf
curl -fsSLO https://raw.githubusercontent.com/JonasDoebertin/hoopshelf/main/docker-compose.yml
docker compose up -d
```

Then open `http://<your-server>:8080`. The library lives in the `data` and `library` folders next to the compose file. On Unraid, install it from the template instead.

## Documentation

- [Self-hosting](docs/self-hosting.md): Docker Compose, Unraid, folders and backups, password, reverse proxy, updates, AI suggestions and all settings.
- [Development](docs/development.md): running it locally, tests, API types and adding a language.

The design (in German) is in [docs/superpowers/specs/2026-12-18-hoopshelf-design.md](docs/superpowers/specs/2026-12-18-hoopshelf-design.md).

## Built with

Python and FastAPI, [pyembroidery](https://github.com/embroidepy/pyembroidery) for reading embroidery files, SQLite, and Svelte.

## License

[MIT](LICENSE)
