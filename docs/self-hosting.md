# Self-hosting Hoopshelf

Hoopshelf runs as one container from the image `ghcr.io/jonasdoebertin/hoopshelf`, for `linux/amd64` and `linux/arm64`. It listens on port 8080 and keeps everything in two folders that you map from the host. It needs no database server and no other container.

- [Install with Docker Compose](#install-with-docker-compose)
- [Install on Unraid](#install-on-unraid)
- [Folders and backups](#folders-and-backups)
- [User and group: PUID and PGID](#user-and-group-puid-and-pgid)
- [Password](#password)
- [Upload size](#upload-size)
- [Behind a reverse proxy](#behind-a-reverse-proxy)
- [Image tags and updates](#image-tags-and-updates)
- [AI suggestions](#ai-suggestions)
- [Startup messages](#startup-messages)
- [Environment variables](#environment-variables)

## Install with Docker Compose

1. Create a folder for Hoopshelf and change into it:

   ```sh
   mkdir hoopshelf && cd hoopshelf
   ```

2. Save this as `docker-compose.yml` in that folder. It is the same file as [`docker-compose.yml`](../docker-compose.yml) in the repository.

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

3. Set `PUID` and `PGID` to the user that should own the files. On most Linux machines that is your own account: run `id -u` and `id -g` and put the two numbers in. See [User and group](#user-and-group-puid-and-pgid).

4. Start it:

   ```sh
   docker compose up -d
   ```

5. Open `http://<your-server>:8080` in a browser. The library is empty, and you can upload your first ZIP.

Docker creates `data` and `library` next to the compose file on the first start. To use another port on the host, change the left number, for example `"8090:8080"`.

To see what Hoopshelf logs, run `docker compose logs hoopshelf`. A healthy start logs no line that begins with `WARNING:` or `ERROR:`. See [Startup messages](#startup-messages) for what they mean.

### Fewer privileges (optional)

The container starts as root only to hand the two folders to `PUID`:`PGID`, then runs the app as that user. It needs three capabilities for that. To drop all others, add this to the service:

```yaml
    cap_drop:
      - ALL
    cap_add:
      - CHOWN
      - SETUID
      - SETGID
```

If you start the container with `user: "1000:1000"` instead, it skips the hand-over, runs as that user from the start and needs no capabilities at all (`cap_drop: [ALL]`). The host folders must then already belong to that user, and `PUID` and `PGID` have no effect.

## Install on Unraid

The template lives in the repository at [`docker/unraid/hoopshelf.xml`](../docker/unraid/hoopshelf.xml).

1. Open a terminal on the Unraid server (the `>_` icon in the top bar) and save the template as a user template:

   ```sh
   curl -fsSL -o /boot/config/plugins/dockerMan/templates-user/my-hoopshelf.xml \
     https://raw.githubusercontent.com/JonasDoebertin/hoopshelf/main/docker/unraid/hoopshelf.xml
   ```

2. Go to **Docker**, click **Add Container** and pick **hoopshelf** in the **Template** list.
3. Check the fields:
   - **Web UI**: the port on the server, 8080 by default.
   - **Data**: `/mnt/user/appdata/hoopshelf` by default. Database, previews and settings.
   - **Library**: `/mnt/user/hoopshelf` by default. Original ZIPs and the unpacked pattern files.
   - **Password**: optional. Leave it empty to set a password in the app later, or to use none.
   - Under **Show more settings**: `PUID` (99), `PGID` (100) and the upload limit in MB (512). The defaults are the Unraid user `nobody` and the group `users`, which fit a normal share.
4. Click **Apply**. Unraid pulls the image and starts the container.
5. Open the web UI from the container's menu on the Docker page.

## Folders and backups

Hoopshelf stores everything in two folders inside the container. Map each one to a folder on the host. They can sit on different disks.

| Folder | Holds | Good place |
| --- | --- | --- |
| `/data` | the SQLite database `hoopshelf.db`, previews, settings, sessions and the AI API key | a fast disk, such as an SSD or the Unraid appdata share |
| `/library` | each original ZIP, byte for byte, its unpacked files, and the photos and files added in the app, one folder per pattern | any disk with enough space |

The database and the library belong together. A backup is a copy of both folders, taken at the same moment, and a restore puts both back from the same backup. Photos and files added in the app exist only in the library folder: no original ZIP has a copy of them.

**Back up while the container is stopped.** This is the safe way:

```sh
docker compose stop
sudo cp -a data library /path/to/backup/
docker compose start
```

Patterns that were split from one set share their common files, such as the original ZIP, as hard links, so they take up space only once. `cp -a` keeps the links. With `rsync`, add `-H`. A copy without them works too, it is only larger. Editing such a file in place in the library folder changes it in every pattern that shares it, so work on a downloaded copy instead.

On Unraid, stop the container on the Docker page, copy both shares (for example with a backup plugin), then start it again.

**Back up while it runs.** Copy `hoopshelf.db` together with `hoopshelf.db-wal` from the data folder, at a time when no upload or edit is running. The database works in WAL mode, and recent changes can sit in the `-wal` file until SQLite moves them into the main file. A copy of `hoopshelf.db` alone can miss them. Copy the rest of both folders as usual, with `sudo cp -a` so the copy keeps the owners.

**Restore.** Stop the container, replace both host folders with the copies from one backup, and start the container again. The restored files must belong to `PUID`:`PGID` again. If the copy was made without `sudo`, run `sudo chown -R PUID:PGID data library` on the restored folders, with your two numbers. Otherwise uploads fail.

## User and group: PUID and PGID

The app runs as the user `PUID` and the group `PGID`. The defaults are 99 and 100, the Unraid user `nobody` and group `users`.

On each start, while it still runs as root, the container:

- hands the data folder and everything in it to `PUID`:`PGID`,
- hands the top level of the library folder and its internal `.hoopshelf` folder to `PUID`:`PGID`, but not the pattern folders inside it,
- checks that `PUID`:`PGID` can write to both folders and to the places the app writes uploads and previews, and logs a warning if not,
- counts the pattern folders in the library that belong to another user and logs one warning with the `chown` command that fixes it. It never changes them itself.

If you change `PUID` or `PGID` later, the existing pattern folders keep their old owner. Hand them to the new user yourself from the host, for example `sudo chown -R 1000:1000 library`, or the app cannot edit, rename or delete those patterns. The container logs a warning with this command at every start until you do. Uploads keep working, because the internal folder is handed over on every start.

## Password

Without a password, anyone who can reach port 8080 can use the library. There are two ways to set one, and the environment variable wins:

- **In the app:** Settings, Security. You can change or remove it there at any time. Other browsers are signed out when it changes.
- **With `HOOPSHELF_PASSWORD`:** set it in the compose file or the Unraid template and recreate the container (`docker compose up -d`). The settings page then shows the password as set in Docker and does not let you change it.

What happens when you set the variable:

- On the next start, Hoopshelf deletes a password that was set in the app. It does not come back.
- If you remove the variable later, the library has **no password** until you set one in the app again.
- Every change of the variable signs out all browsers on the next start.

A browser stays signed in for a year, and each visit extends that. After five wrong passwords within a minute, from any browser, Hoopshelf refuses further attempts until the minute is over.

## Upload size

Hoopshelf accepts ZIPs, and photos and files you add to a pattern, up to 512 MB each. To change that, set `HOOPSHELF_MAX_UPLOAD_MB` to a whole number of megabytes above zero. Any other value stops the container at startup with a message that names the variable.

## Behind a reverse proxy

You can put Hoopshelf behind a reverse proxy such as nginx, Caddy, Traefik or Nginx Proxy Manager. Check two things.

**The request body limit.** The proxy must accept request bodies at least as large as `HOOPSHELF_MAX_UPLOAD_MB`, or uploads of large ZIPs fail at the proxy. nginx accepts 1 MB by default. For the default of 512 MB:

```nginx
client_max_body_size 512m;
```

**HTTPS and `X-Forwarded-Proto`.** When the browser reaches Hoopshelf over HTTPS, Hoopshelf marks its session cookie as secure, so the browser never sends it over plain HTTP. Hoopshelf itself speaks plain HTTP, so it learns about HTTPS from the `X-Forwarded-Proto` header. If the proxy does not send it, the cookie is not marked secure. Caddy, Traefik and Nginx Proxy Manager send it on their own. In a plain nginx configuration, add:

```nginx
proxy_set_header X-Forwarded-Proto $scheme;
```

A complete nginx example:

```nginx
server {
    listen 443 ssl;
    server_name hoopshelf.example.com;
    # ssl_certificate and ssl_certificate_key as usual

    client_max_body_size 512m;

    location / {
        proxy_pass http://127.0.0.1:8080;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
```

Give Hoopshelf a host name of its own, such as `hoopshelf.example.com`. It does not work under a sub-path such as `example.com/hoopshelf`.

## Image tags and updates

| Tag | What it is | Published |
| --- | --- | --- |
| `latest` | the newest release | with every release, from 0.1.0 on |
| `<version>`, for example `0.3.0` | exactly that release | with that release |
| `<major>.<minor>`, for example `0.3` | the newest release of that line | with every release of that line |
| `<major>`, for example `1` | the newest release of that major version | from 1.0.0 on |
| `edge` | the current state of the main branch, not a release | with every change to the main branch |
| `sha-<short>`, for example `sha-1a2b3c4` | one commit of the main branch | with every change to the main branch |

`latest` suits most installations. Pin a version such as `0.3.0` if you want to decide when to update.

Hoopshelf updates its database on the first start of a new version. It cannot go back: an older image refuses to start on a database that a newer one has updated, and says so in the log. Take a [backup](#folders-and-backups) before you update, so you can return to the old version together with its data.

**Update with Docker Compose:**

```sh
docker compose pull
docker compose up -d
```

**Update on Unraid:** on the Docker page, click **Check for Updates**, then **apply update** next to Hoopshelf.

## Update check

The settings page can tell you when a newer release exists. For that, Hoopshelf sends one GET request to GitHub for the latest release of the project. The request carries only the running version in its `User-Agent` header (`Hoopshelf/0.3.0`); nothing about your library is sent.

Hoopshelf checks about once a day, and only while someone looks at the settings. After a failed check it tries again an hour later. **Try again** in the About section works once a minute. A restart starts fresh, so the first view after it checks again. Hoopshelf does not check in the background.

To switch the check off, turn it off in **Settings → About**. Nothing is sent to GitHub then.

## AI suggestions

Hoopshelf can ask an AI service for a title, a category and tags for each new pattern. You accept or dismiss each suggestion while you review the pattern. The feature is off by default.

**While it is off, Hoopshelf sends nothing to an AI service.** Apart from the [update check](#update-check), which you can switch off, the app makes no outbound network request, and the interface loads no fonts, icons or scripts from the internet.

### Set it up

Go to Settings, AI suggestions, and fill in:

- **Endpoint URL**: the full URL of the chat completions endpoint of an OpenAI-compatible service, for example `https://api.example.com/v1/chat/completions`. A service in your home network works too.
- **API key**: sent as `Authorization: Bearer <key>`. Leave it empty for a service without a key. Hoopshelf stores the key in its database in `/data` and never shows it again. When you change the endpoint to another server, Hoopshelf forgets the stored key, and you enter the key for the new server.
- **Extra request parameters (JSON)**: a JSON object that Hoopshelf adds to every request. Put the model name here; most services refuse a request without one.

**Test connection** sends one short request ("Reply with OK.") and shows whether the service answered. Then switch on **Use an AI service for suggestions**.

A configuration that works well and costs little, with the Hetzner Inference API:

- Endpoint URL: `https://inference.hetzner.com/v1/chat/completions`
- Extra request parameters:

  ```json
  {
    "model": "zai-org/GLM-5.3-Flash",
    "reasoning_effort": "low",
    "response_format": {"type": "json_object"}
  }
  ```

Keep `reasoning_effort` in there. Without it, this model thinks at its highest level before it answers, which costs about three times as much per pattern and can run past the time limit. `response_format` makes the service return valid JSON.

`Qwen/Qwen4-35B-A3B` with `"reasoning_effort": "none"` costs about half as much, but its titles, categories and tags are right a little less often. Pick a model that can read images. You can add `"max_tokens"` to the same object to cap the length of each answer.

### What is sent

Hoopshelf asks after each upload, once for each new pattern after you split a set, and again when you click **Ask AI again** while you review or edit a pattern. Each request goes only to the endpoint you entered and contains:

- an instruction to answer with a title, a category and up to six tags as JSON, in the language of the interface,
- the name of the uploaded ZIP, and the title of the pattern once you have changed it,
- the names of your existing categories (up to 100) and tags (up to 200); if you have more, the least used ones are left out. The default categories come with a short description,
- the names of the folders in the ZIP (up to 20),
- the designs (up to 100), each with its name, size, stitch count and number of colors,
- the names of the files that belong to no design (up to 200),
- the text of the PDF and Word instructions (up to 6,000 characters), without those about a single design of a set,
- up to four images, each as a JPEG of at most 768 pixels: photos and stitch previews, two of each when there are enough. Photos you have hidden are not sent,
- your extra request parameters.

This includes the photos, instructions and other files you have added to the pattern yourself.

When a split has spread the designs of a ZIP over several patterns, its name, photos, instructions and other files describe all of them. Hoopshelf then leaves these out, along with the photos and files you have added, and sends only the designs of the one pattern.

If the service refuses the images (any 4xx answer other than 401, 403 or 429), Hoopshelf asks once more without them. A request ends after 70 seconds at the latest. If the service fails, the upload still finishes, just without suggestions.

## Startup messages

The container checks the two folders before the app starts. It refuses to start, with a line that begins with `ERROR:`, when:

- `HOOPSHELF_DATA_DIR` or `HOOPSHELF_LIBRARY_DIR` is not an absolute path,
- one of them is a folder that holds more than Hoopshelf's files, such as `/`, `/mnt` or `/tmp`, or a system folder such as `/usr`,
- both are the same folder, or one lies inside the other.

It starts but logs a line that begins with `WARNING:` when:

- a folder is not mapped to the host, or is an anonymous Docker volume. Your patterns could be lost when the container is recreated. Map the folder to a host folder.
- the app user cannot write to a folder. Give `PUID`:`PGID` write access to the host folder, or set `PUID` and `PGID` to its owner.

An invalid `HOOPSHELF_MAX_UPLOAD_MB` stops the app with `Configuration error:` and the value it got.

## Environment variables

| Variable | Default | Meaning |
| --- | --- | --- |
| `PUID` | `99` | User ID the app runs as and that owns the files. |
| `PGID` | `100` | Group ID the app runs as and that owns the files. |
| `HOOPSHELF_PASSWORD` | empty | Shared password for the library. Empty means no password from the environment; a password can still be set in the app. When set, it replaces the one from the app. See [Password](#password). |
| `HOOPSHELF_MAX_UPLOAD_MB` | `512` | Largest ZIP, photo or file that Hoopshelf accepts, in MB. A whole number above zero. |
| `HOOPSHELF_DATA_DIR` | `/data` | Folder inside the container for the database, previews and settings. Change it only to use a subfolder of the mapped volume, such as `/data/hoopshelf`. |
| `HOOPSHELF_LIBRARY_DIR` | `/library` | Folder inside the container for the ZIPs and pattern files. Same rules as `HOOPSHELF_DATA_DIR`. |
| `HOOPSHELF_FRONTEND_DIR` | `/app/frontend` | Where the image keeps the web interface. Leave it as it is. |
| `HOOPSHELF_VERSION` | the image's version | Set when the image is built; `/api/health` reports it. Leave it as it is. |
| `HOOPSHELF_REVISION` | the image's commit | Set when the image is built; the About section shows its first seven characters. Leave it as it is. |
| `HOOPSHELF_E2E` | not set | For the project's automated tests only. Never set it: it adds routes that delete the whole library. |
