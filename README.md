# TDLD

TDLD is a self-contained [yt-dlp](https://github.com/yt-dlp/yt-dlp) container, built on the
[linuxserver.io](https://www.linuxserver.io/) Alpine base image, that:

* polls three link lists (audio-only, channels, playlists) on a timer and downloads new content with `yt-dlp` + `ffmpeg`
* serves a small web UI for editing those link lists, starting a single download and reading the logs
* watches a "hotfolder" and converts dropped video files to `.mp3` on a timer

## Table of contents

* [Application setup](#application-setup)
* [YouTube "Sign in to confirm you're not a bot"](#youtube-sign-in-to-confirm-youre-not-a-bot)
* [Web UI](#web-ui)
* [Hotfolder (video → mp3)](#hotfolder-video--mp3)
* [Supported architectures](#supported-architectures)
* [Usage](#usage)
* [Parameters](#parameters)
* [User / group identifiers](#user--group-identifiers)
* [Upgrading](#upgrading)
* [Support info](#support-info)
* [Building locally and running the tests](#building-locally-and-running-the-tests)

## Application setup

Map a folder to `/config` for the settings and one to `/downloads` for the media; the
container creates everything it needs on first start:

| Path | Contents |
| --- | --- |
| `/config/lists/*.list` | Download lists, one URL per line: `audioonly`, `channels`, `playlists` |
| `/config/ytdlpconfig/*.config` | yt-dlp config per list: quality, output naming, etc. |
| `/config/ytdlpconfig/cookies.txt` | YouTube cookies, see [bot-detection](#youtube-sign-in-to-confirm-youre-not-a-bot) |
| `/config/archives` | yt-dlp download archives, so nothing is downloaded twice |
| `/config/logs` | Per-list download logs (also shown in the web UI) |
| `/config/scripts/ytdl.sh` | The download loop, copied on first start and updated while unchanged; edit it here to customise it (an edited copy is never replaced) |
| `/downloads` | Downloaded media, in `audioonly/`, `channels/` and `playlists/` |
| `/hotfolder` | `input/`, `output/` and `processed/` of the [hotfolder](#hotfolder-video--mp3) |

Edit the lists by hand or via the [web UI](#web-ui) on port `8083`. Files in `/config` that you
changed or deleted are not overwritten; a deleted list or config file is recreated with the
defaults on the next start.

The download loop logs to the container log (`docker logs`) and to `/config/logs/*.log`. Lines
in the container log start with the time (`[2026-11-10 12:00:00] [ytdl] …`); the first line,
`TDLD <version> starting`, names the version and the settings, so include it in a bug report.

Only one download runs per profile at a time: a scheduled run and "Download Now" share a lock, a
manual download that finds the profile busy is refused, and the web UI shows what is running.

## YouTube "Sign in to confirm you're not a bot"

YouTube increasingly blocks unauthenticated download requests with errors like
`Sign in to confirm you're not a bot` or `LOGIN_REQUIRED`. The image ships two mitigations, but
one of them needs a one-time manual step from you:

* **JS runtime (automatic):** the image includes `quickjs` so `yt-dlp` can solve YouTube's JS
  challenges and generate PO tokens itself; there is nothing to configure.
* **Cookies (manual, and the important one):** every `*.config` file references
  `/config/ytdlpconfig/cookies.txt`. On first start a placeholder (comment-only) file is
  created there so `yt-dlp` doesn't error out, but it contains no cookies yet. To get past
  bot detection, export cookies from a browser that's logged into YouTube (e.g. with the
  ["Get cookies.txt LOCALLY"](https://chromewebstore.google.com/detail/get-cookiestxt-locally/cclelndahbckbenkjhflpdbgdldlbecc)
  extension) and overwrite `/config/ytdlpconfig/cookies.txt` with the exported file.
  Re-export it whenever YouTube invalidates the session (you'll see the bot-detection error return).
  You can replace the file at any time: a running download works on a copy and only writes renewed
  cookies back while `cookies.txt` is still the file it started with. (An edited
  `/config/scripts/ytdl.sh` has to call `bash /app/lib/ytdlp.sh <config file>` instead of
  `yt-dlp --config-locations <config file>` for that.)
  The file holds your YouTube session: at every start the container takes away the permissions of
  users other than `PUID` and the group `PGID`.

## Web UI

A small web UI is served on port `8083`. Open `http://<host>:8083/` in a browser to start a single
download with one of the three profiles, edit the three lists (**Save lists** writes straight to
the `.list` files the download loop reads; a list that was changed elsewhere since you opened the
page is not overwritten, the page then shows both versions) and read the last 500 lines of each
log. It works on a phone as well, and brings its own fonts: the page loads nothing from other
servers.

The web UI has no login. Don't expose it to the internet; put it behind a reverse proxy with
authentication if you need access from outside your network. It protects itself against web
pages open in the same browser:

* It refuses changes that a browser sends from another web site, so such a page can't edit the
  lists or start downloads.
* It only answers to host names a web site can't take over: IP addresses, `localhost`, single
  words such as `tower`, and names ending in `.local`, `.lan`, `.home.arpa` or `.internal`.
  Without this, a page whose own name suddenly points at your server (DNS rebinding) would count
  as the web UI itself. To open it under another name, e.g. behind a reverse proxy, list that
  name in `TDLD_ALLOWED_HOSTS`; other names get `403 unknown host name`.
* A manual download takes only one `http://` or `https://` address.
* Its pages run no script and load styles and fonts only from the web UI itself
  (`Content-Security-Policy`).

## Hotfolder (video → mp3)

Drop a video file into `/hotfolder/input` and the container extracts the audio to
`/hotfolder/output/<filename>.mp3` on its next check (every `HOTFOLDER_INTERVAL` seconds,
default 5 minutes), then moves the original into `/hotfolder/processed`.

Supported source extensions: `.mp4`, `.mkv`, `.avi`, `.mov`, `.webm`, `.flv`, `.wmv`, `.m4v`
(case-insensitive). The output filename includes the original extension (e.g. `clip.mp4.mp3`,
`clip.mkv.mp3`) so two files that only differ by extension never overwrite each other. A file
whose name is still taken in `output` or `processed` by an earlier one becomes `clip (2).mp4.mp3`
and `processed/clip (2).mp4`; very long names are shortened to fit.

A file counts as complete when it hasn't changed for one check and for `SETTLE_SECONDS`. A file
that ffmpeg can't convert, or whose original can't be moved to `processed`, stays where it is
with an `ERROR:` line in the log and is only tried again when it changes or the container
restarts. `HOTFOLDER_IN` and `HOTFOLDER_PROCESSED` must be different folders; otherwise the
hotfolder stays off, with an `ERROR:` line in the log.

## Supported architectures

Pulling `ghcr.io/tom-joad/tdld:latest` retrieves the correct image for your architecture.

| Architecture | Available | Tag |
| :----: | :----: | ---- |
| x86-64 | yes | latest / 3 / 3.x / 3.x.y |
| arm64 | yes | latest / 3 / 3.x / 3.x.y |

Images are built from releases only. `latest` is the newest release; `3` stays on 3.x and never
brings a change that needs action when upgrading; a minor tag such as `3.2` takes only fixes; a full version such as `3.2.0` never changes. Releases with upgrade notes are listed under
[Releases](https://github.com/Tom-Joad/TDLD/releases).

## Usage

### docker-compose (recommended)

```yaml
---
services:
  tdld:
    image: ghcr.io/tom-joad/tdld:latest
    container_name: tdld
    environment:
      - PUID=1000
      - PGID=1000
      - UMASK=022
      - TZ=Europe/Berlin
    ports:
      - 8083:8083
    volumes:
      - /path/to/tdld/config:/config
      - /path/to/downloads:/downloads
      - /path/to/hotfolder:/hotfolder #optional
    security_opt:
      - no-new-privileges:true
    logging:
      driver: json-file
      options:
        max-size: "10m"
        max-file: "3"
    restart: unless-stopped
```

The repository's [`docker-compose.yml`](docker-compose.yml) does the same with variables you can set in a
`.env` file next to it: copy [`.env.example`](.env.example) and adjust `TDLD_PORT`, `DOWNLOADS_PATH`,
`HOTFOLDER_PATH` and `TDLD_ALLOWED_HOSTS`.

### docker cli

```bash
docker run -d \
  --name=tdld \
  -e PUID=1000 \
  -e PGID=1000 \
  -e UMASK=022 \
  -e TZ=Europe/Berlin \
  -p 8083:8083 \
  -v /path/to/tdld/config:/config \
  -v /path/to/downloads:/downloads \
  -v /path/to/hotfolder:/hotfolder `#optional` \
  --restart unless-stopped \
  ghcr.io/tom-joad/tdld:latest
```

### Unraid

Install it from **Community Applications** (search for `tdld`). Alternatively, save
[`unraid/tdld.xml`](unraid/tdld.xml) as
`/boot/config/plugins/dockerMan/templates-user/my-tdld.xml` on the flash drive and pick `tdld`
under **Docker** → **Add Container**.

The template is set up with `PUID=99`, `PGID=100` (Unraid's `nobody:users`) and `UMASK=002`, so new
files are writable for the `users` group, e.g. over SMB. Point **Downloads** at a media share
rather than appdata. Step-by-step instructions are in
[`unraid/README-UNRAID.md`](unraid/README-UNRAID.md).

### Synology (Container Manager)

The image is hosted on GitHub Container Registry (`ghcr.io`), not Docker Hub. In **Container
Manager** → **Registry** → **Settings** → **Add**, add `https://ghcr.io`, or use **Image** →
**Add** → **Add From URL** with `ghcr.io/tom-joad/tdld:latest`. Then create the container
with the ports, folders and variables from [Parameters](#parameters); `PUID`/`PGID` are the
IDs of your DSM user (`id <user>` over SSH).

## Parameters

| Parameter | Function |
| :----: | --- |
| `-p 8083` | Web UI |
| `-e PUID=1000` | User ID that owns new files, see [below](#user--group-identifiers) |
| `-e PGID=1000` | Group ID that owns new files |
| `-e UMASK=022` | Permissions of new files; `002` makes them writable for the group |
| `-e TZ=Europe/Berlin` | Timezone, [list](https://en.wikipedia.org/wiki/List_of_tz_database_time_zones#List) |
| `-e SLEEP_INTERVAL=3600` | Seconds between download-list runs, or with a unit (`30m`, `6h`, `1d`) |
| `-e AUTO_UPDATE_YTDLP=false` | `true`: update yt-dlp and the packages it pins (such as `yt-dlp-ejs`) with pip once at every container start, instead of waiting for a new image; see [SECURITY.md](SECURITY.md) |
| `-e HOTFOLDER_INTERVAL=300` | Seconds between hotfolder checks, or with a unit (`5m`) |
| `-e SETTLE_SECONDS=60` | How long a hotfolder file must stay unchanged before it is converted |
| `-e WEBUI_PORT=8083` | Port the web UI listens on inside the container |
| `-e TDLD_ALLOWED_HOSTS=` | Further host names for the web UI, comma-separated (e.g. `tdld.example.com` behind a reverse proxy); see [Web UI](#web-ui) |
| `-e HOTFOLDER_IN=/hotfolder/input` | Folder watched for new video files |
| `-e HOTFOLDER_OUT=/hotfolder/output` | Where converted `.mp3` files are written |
| `-e HOTFOLDER_PROCESSED=/hotfolder/processed` | Where source files are moved after conversion |
| `-v /config` | Lists, yt-dlp configs, archives, logs and the download script |
| `-v /downloads` | Downloaded media |
| `-v /hotfolder` | Hotfolder input, output and processed files (optional) |

An interval, `SETTLE_SECONDS` or `WEBUI_PORT` that can't be used (`abc`, `0`) stops the
container with an `ERROR:` line in its log that names the setting.

## User / group identifiers

The services run as the user `abc`, whose IDs are set with `PUID` and `PGID`, so files in
mapped folders belong to a user on the host instead of root. Use the IDs of the host user that
owns those folders; `id <user>` shows them:

```bash
$ id youruser
uid=1000(youruser) gid=1000(youruser) groups=1000(youruser)
```

`/config` is handed to that user on every start. `/downloads`, `/hotfolder` and the three
hotfolder folders are only taken over when Docker created them (they belong to root), and then
get the mode `UMASK` asks for (`775` with `UMASK=002`); folders that already belong to someone
else keep their owner and mode.

## Upgrading

### yt-dlp configs of an existing installation

The configs in `/config/ytdlpconfig` are yours and are never replaced, so changes to the
[defaults](root/defaults/ytdlpconfig) only reach new installations. To take these over, edit the
files by hand; they apply from the next run on:

* `channels.config` and `playlists.config`: replace `--all-subs` with
  `--sub-langs "all,-live_chat"`. Otherwise the whole chat of a past livestream is downloaded as a
  subtitle, which can take longer than the video.
* All three, in the `--output` line: `%(title).120B` instead of `%(title)s` and `%(uploader).50B`
  instead of `%(uploader)s` in the file name, `%(uploader).200B` or `%(playlist).200B` for the
  folder. This shortens names to that many bytes. Without it, long Japanese, Chinese or Korean
  titles exceed the 255 bytes a file name may have, and the video is never downloaded.

### From 2.x

3.0 only answers to host names a web site can't take over (see [Web UI](#web-ui)). Opening it by
IP address, as `tower` or as `tower.local` works as before. If you open it under another name,
for example through a reverse proxy, add that name to `TDLD_ALLOWED_HOSTS` before updating.
The image tag `2` stays on 2.0.4; `latest` and `3` move on.

### From 1.x

2.0 moves everything out of `/app/data`, and `UID`/`GID` are replaced by `PUID`/`PGID` (the old
variables never had an effect). To upgrade an existing container:

1. Keep the old `/app/data` mapping for the first start and add the new mappings: an empty
   folder for `/config`, and your download folder (before `/app/data/output`) for `/downloads`.
2. On the first start the lists, the yt-dlp configs (with their paths rewritten) and the download
   archives are copied to `/config`; the log shows `migrating /app/data to /config`. A customised
   `ytdl.sh` is not copied, because it still uses the old paths: carry your changes over to
   `/config/scripts/ytdl.sh`.
3. Check the lists in the web UI, then remove the `/app/data` mapping. Set `PUID`/`PGID`
   instead of `UID`/`GID`.

## Support info

* Shell access whilst the container is running: `docker exec -it tdld /bin/bash`
* To monitor the logs of the container in realtime: `docker logs -f tdld`
* Container version: `docker inspect -f '{{ index .Config.Labels "build_version" }}' tdld`
* Image version: `docker inspect -f '{{ index .Config.Labels "build_version" }}' ghcr.io/tom-joad/tdld:latest`

Changes are listed in the [changelog](CHANGELOG.md). Security problems: see [SECURITY.md](SECURITY.md).

## Building locally and running the tests

```bash
git clone https://github.com/Tom-Joad/TDLD.git
cd TDLD
docker build \
  --no-cache \
  --pull \
  --build-arg VERSION=local \
  --build-arg BUILD_DATE="$(date -u +%Y-%m-%d)" \
  -t tdld:test .
tests/smoke.sh tdld:test
```

The image keeps pip and installs yt-dlp into the system Python instead of a separate
environment, unlike other linuxserver.io-based images: `AUTO_UPDATE_YTDLP` needs pip to update
yt-dlp at container start.

## License

[MIT](LICENSE)
