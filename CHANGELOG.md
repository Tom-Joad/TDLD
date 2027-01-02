# Changelog

All notable changes to this project are listed here. Versions follow
[semantic versioning](https://semver.org/). A change that needs action when
upgrading (a renamed or removed setting, a different folder layout) only
comes with a new major version.

## [3.5.3] - 2027-01-02

### Changed
- Updated dependencies:
  - linuxserver/baseimage-alpine from `3f24289` to `3f1d597`

### Security
- Security updates of the distribution packages, picked up by rebuilding the image:
  - `sqlite-libs` 3.54.1-r2 (CVE-2026-154739, CVE-2026-154740)

## [3.5.2] - 2026-12-30

### Changed
- Updated distribution packages, picked up by rebuilding the image:
  - `musl` 1.2.6-r9

## [3.5.1] - 2026-12-27

### Changed
- Updated dependencies:
  - yt-dlp from 2026.12.6 to 2026.12.12
  - urllib3 from 2.8.0 to 2.8.1
  - linuxserver/baseimage-alpine from `75fb495` to `3f24289`

## [3.5.0] - 2026-12-22

### Security
- `cookies.txt` is no longer readable for every user on the host. Existing
  files are corrected at the next start.

### Fixed
- A `cookies.txt` that is replaced while a download is running is no longer
  overwritten with the old session. An edited `/config/scripts/ytdl.sh` needs
  one changed line for this; see *Upgrading* in the README.
- A migration from 1.x that was cut off is done again at the next start,
  instead of downloading everything anew.
- The hotfolder no longer converts the same file endlessly when `HOTFOLDER_IN`
  and `HOTFOLDER_PROCESSED` are the same folder. It stays off with an `ERROR:`
  line.
- Hotfolder folders that Docker created as root are handed to `PUID`/`PGID`,
  so conversions can write there.
- Files created at start follow `UMASK`.
- Web UI: saving a page that was opened a while ago no longer removes list
  entries added in the meantime. A list that changed on both sides is not
  saved, and the page shows both versions.
- Web UI: a list with a byte that isn't UTF-8 no longer keeps the page from
  opening.
- Log page: overwritten progress lines no longer push errors out of view.

### Changed
- Default yt-dlp configs, new installations only: long titles and channel
  names are shortened to fit a file name, and the chat of past livestreams is
  no longer downloaded. *Upgrading* in the README says how to take this over.

## [3.4.19] - 2026-12-20

### Changed
- Updated dependencies:
  - yt-dlp from 2026.11.23 to 2026.12.6
  - idna from 3.21 to 3.22
  - yt-dlp-ejs from 0.8.0 to 0.9.0
  - linuxserver/baseimage-alpine from `76d4271` to `75fb495`

## [3.4.18] - 2026-12-18

### Security
- Security updates of the distribution packages, picked up by rebuilding the image:
  - `busybox-binsh` 1.38.0-r12 (CVE-2026-124747)
  - `busybox` 1.38.0-r13 (CVE-2025-60876, CVE-2026-124747, CVE-2026-38755)
  - `ssl_client` 1.38.0-r12 (CVE-2026-124747)

## [3.4.17] - 2026-12-17

### Security
- Security updates of the distribution packages, picked up by rebuilding the image:
  - `busybox` 1.38.0-r10 (CVE-2026-38753)
  - `sqlite-libs` 3.54.1-r1 (CVE-2026-119586)

## [3.4.16] - 2026-12-16

### Security
- Security updates of the distribution packages, picked up by rebuilding the image:
  - `libcurl` 8.24.0-r0 (CVE-2026-111480, CVE-2026-111481, CVE-2026-111484, CVE-2026-111878, CVE-2026-111950, CVE-2026-111951, CVE-2026-111952, CVE-2026-111954, CVE-2026-124333, CVE-2026-124334, CVE-2026-125700, CVE-2026-125701)

## [3.4.15] - 2026-12-13

### Changed
- The services are defined in `/etc/s6-overlay/user-bundles.d`, where the
  linuxserver.io base image on Alpine 3.25 reads them. In the old place
  (`s6-rc.d/user`) the base image skipped its own list of start-up steps
  and no longer logged `[ls.io-init] done.`

## [3.4.14] - 2026-12-12

### Changed
- Updated dependencies:
  - idna from 3.20 to 3.21
  - linuxserver/baseimage-alpine from 3.24 to 3.25 in the docker group across 1 directory

## [3.4.13] - 2026-12-10

### Fixed
- yt-dlp reaches download addresses with local names whose DNS server answers
  NXDOMAIN for the IPv6 address, as a Cloudflare Gateway override with only
  an IPv4 address does. The image's C library (musl) failed the whole lookup
  with `Name does not resolve`; every Python process of the image now retries
  it for IPv4 and IPv6 alone.

## [3.4.12] - 2026-12-10

### Security
- Security updates of the distribution packages, picked up by rebuilding the image:
  - `pyc` 3.14.11-r0 (CVE-2026-115791)
  - `python3-pyc` 3.14.11-r0 (CVE-2026-115791)
  - `python3-pycache-pyc0` 3.14.11-r0 (CVE-2026-115791)
  - `python3` 3.14.11-r0 (CVE-2026-115791)

## [3.4.11] - 2026-12-09

### Security
- Security updates of the distribution packages, picked up by rebuilding the image:
  - `sqlite-libs` 3.54.1-r0 (CVE-2026-119373, CVE-2026-119374, CVE-2026-119379)

## [3.4.10] - 2026-12-06

### Docs
- Plainer wording in the README.

## [3.4.9] - 2026-12-04

### Changed
- The container image no longer lets pip check for a newer pip version, during
  the build or when `AUTO_UPDATE_YTDLP` runs pip at start (no update ping).
- Dependabot waits 7 days after a release before it proposes it and opens
  one grouped pull request per ecosystem.
- The Trivy scan runs in a job of its own with read-only access and a pinned
  Trivy version; a manual run on `main` publishes `sha-<commit>` and no
  longer `latest`, which comes with release tags only.
- `.env.example` and `docker-compose.yml` offer `SLEEP_INTERVAL`,
  `AUTO_UPDATE_YTDLP`, `SETTLE_SECONDS` and the three `HOTFOLDER_*` folders.
- Web UI: design tokens updated to the current design system (no visible change).

## [3.4.8] - 2026-12-03

### Security
- Security updates of the distribution packages, picked up by rebuilding the image:
  - `ffmpeg-libavcodec` 8.1.4-r0 (CVE-2026-125202, CVE-2026-125204, CVE-2026-125213, CVE-2026-125229, CVE-2026-125233, CVE-2026-125250, CVE-2026-125259, CVE-2026-135722, CVE-2026-135723, CVE-2026-135725, CVE-2026-135734, CVE-2026-135736, CVE-2026-135737, CVE-2026-135738, CVE-2026-135739, CVE-2026-135740, CVE-2026-135743)
  - `ffmpeg-libavdevice` 8.1.4-r0 (CVE-2026-125202, CVE-2026-125204, CVE-2026-125213, CVE-2026-125229, CVE-2026-125233, CVE-2026-125250, CVE-2026-125259, CVE-2026-135722, CVE-2026-135723, CVE-2026-135725, CVE-2026-135734, CVE-2026-135736, CVE-2026-135737, CVE-2026-135738, CVE-2026-135739, CVE-2026-135740, CVE-2026-135743)
  - `ffmpeg-libavfilter` 8.1.4-r0 (CVE-2026-125202, CVE-2026-125204, CVE-2026-125213, CVE-2026-125229, CVE-2026-125233, CVE-2026-125250, CVE-2026-125259, CVE-2026-135722, CVE-2026-135723, CVE-2026-135725, CVE-2026-135734, CVE-2026-135736, CVE-2026-135737, CVE-2026-135738, CVE-2026-135739, CVE-2026-135740, CVE-2026-135743)
  - `ffmpeg-libavformat` 8.1.4-r0 (CVE-2026-125202, CVE-2026-125204, CVE-2026-125213, CVE-2026-125229, CVE-2026-125233, CVE-2026-125250, CVE-2026-125259, CVE-2026-135722, CVE-2026-135723, CVE-2026-135725, CVE-2026-135734, CVE-2026-135736, CVE-2026-135737, CVE-2026-135738, CVE-2026-135739, CVE-2026-135740, CVE-2026-135743)
  - `ffmpeg-libavutil` 8.1.4-r0 (CVE-2026-125202, CVE-2026-125204, CVE-2026-125213, CVE-2026-125229, CVE-2026-125233, CVE-2026-125250, CVE-2026-125259, CVE-2026-135722, CVE-2026-135723, CVE-2026-135725, CVE-2026-135734, CVE-2026-135736, CVE-2026-135737, CVE-2026-135738, CVE-2026-135739, CVE-2026-135740, CVE-2026-135743)
  - `ffmpeg-libswresample` 8.1.4-r0 (CVE-2026-125202, CVE-2026-125204, CVE-2026-125213, CVE-2026-125229, CVE-2026-125233, CVE-2026-125250, CVE-2026-125259, CVE-2026-135722, CVE-2026-135723, CVE-2026-135725, CVE-2026-135734, CVE-2026-135736, CVE-2026-135737, CVE-2026-135738, CVE-2026-135739, CVE-2026-135740, CVE-2026-135743)
  - `ffmpeg-libswscale` 8.1.4-r0 (CVE-2026-125202, CVE-2026-125204, CVE-2026-125213, CVE-2026-125229, CVE-2026-125233, CVE-2026-125250, CVE-2026-125259, CVE-2026-135722, CVE-2026-135723, CVE-2026-135725, CVE-2026-135734, CVE-2026-135736, CVE-2026-135737, CVE-2026-135738, CVE-2026-135739, CVE-2026-135740, CVE-2026-135743)
  - `ffmpeg` 8.1.4-r0 (CVE-2026-125202, CVE-2026-125204, CVE-2026-125213, CVE-2026-125229, CVE-2026-125233, CVE-2026-125250, CVE-2026-125259, CVE-2026-135722, CVE-2026-135723, CVE-2026-135725, CVE-2026-135734, CVE-2026-135736, CVE-2026-135737, CVE-2026-135738, CVE-2026-135739, CVE-2026-135740, CVE-2026-135743)

## [3.4.7] - 2026-12-01

### Security
- Security updates of the distribution packages, picked up by rebuilding the image:
  - `busybox` 1.37.0-r32 (CVE-2026-140044)
  - `libcrypto3` 3.5.9-r2 (CVE-2026-124709)
  - `libssl3` 3.5.10-r0 (CVE-2026-107494, CVE-2026-120666, CVE-2026-121482, CVE-2026-84785, CVE-2026-84786)
  - `libssl3` 3.5.9-r2 (CVE-2026-124709)

## [3.4.6] - 2026-11-30

### Changed
- Updated dependencies:
  - certifi from 2026.10.23 to 2026.11.20
  - yt-dlp from 2026.10.26 to 2026.11.23
  - charset-normalizer from 3.5.2 to 3.5.3
  - linuxserver/baseimage-alpine from `9c6e385` to `9422d2b`

## [3.4.5] - 2026-11-27

### Security
- Security updates of the distribution packages, picked up by rebuilding the image:
  - `libxml2` 2.13.9-r5 (CVE-2026-11979, CVE-2026-86138, CVE-2026-86139, CVE-2026-86140, CVE-2026-86142, CVE-2026-86143)

## [3.4.4] - 2026-11-24

### Security
- Security updates of the distribution packages, picked up by rebuilding the image:
  - `python3` 3.14.10-r2

## [3.4.3] - 2026-11-22

### Fixed
- Files the app saved in a folder that Docker had created (`/downloads`,
  `/hotfolder` and the hotfolder subfolders) could not be deleted or moved
  by the group, for example over SMB, although `UMASK=002` makes the files
  group-writable. Those folders now get the mode `UMASK` asks for (`775`
  with `UMASK=002`). This only affects folders created from now on; for an
  existing folder run `chmod 775 <folder>` or use Unraid's New Permissions.

## [3.4.2] - 2026-11-21

### Changed
- Updated dependencies:
  - linuxserver/baseimage-alpine from `7315b19` to `9c6e385`

### Security
- Security updates of the distribution packages, picked up by rebuilding the image:
  - `libxml2` 2.13.9-r3 (CVE-2026-86144)

## [3.4.1] - 2026-11-19

### Security
- Security updates of the distribution packages, picked up by rebuilding the image:
  - `libssl3` 3.5.9-r1 (CVE-2026-107496, CVE-2026-88822, CVE-2026-88823, CVE-2026-95691, CVE-2026-95692)

## [3.4.0] - 2026-11-14

### Changed
- The web UI has a new look: the dark Tom Joad Media design with its own
  fonts (Anton, Archivo), the three lists side by side on wide screens, a
  row per list for its scheduled and manual log, and notices that say
  what happened with a word. Logs open in the same tab, with a way back to
  the lists.

### Fixed
- The web UI fits phones: it has a viewport, so a phone no longer lays it
  out 980px wide and shrinks it (#63).

### Security
- The web UI's pages allow no script and load styles and fonts only from
  the web UI itself (`Content-Security-Policy`).

## [3.3.1] - 2026-11-13

### Changed
- The Unraid template's support link points to the repository, like the
  other Tom-Joad templates. New guide `unraid/README-UNRAID.md` for
  installing and updating on Unraid.

## [3.3.0] - 2026-11-12

### Changed
- `AUTO_UPDATE_YTDLP=true` now also updates the packages yt-dlp pins exactly
  with each release, such as `yt-dlp-ejs` (YouTube's JavaScript challenges).
  Before, a new yt-dlp ran with the old `yt-dlp-ejs`. SECURITY.md says what
  the update trades off.
- The hotfolder no longer overwrites an earlier file of the same name: the
  mp3 and the processed original become `clip (2).mp4.mp3` and
  `processed/clip (2).mp4`.
- A hotfolder file that ffmpeg can't convert is tried again only when it
  changes or the container restarts, not every round.
- The web UI only saves the lists on `POST /save`, the address its form
  uses. Other addresses answer `404` instead of saving whatever list fields
  the request carries.
- Updated the base image (linuxserver/baseimage-alpine 3.24 from `d07ad0e`
  to `7315b19`).
- `/downloads` and `/hotfolder` are declared as volumes like `/config`, so
  their content no longer ends up in the container if one isn't mapped.

### Fixed
- An interval that can't be used (`SLEEP_INTERVAL`, `HOTFOLDER_INTERVAL`,
  e.g. `abc` or `0`), a bad `SETTLE_SECONDS` or a bad `WEBUI_PORT` now stops
  the container with an `ERROR:` line naming the setting. Before, the
  download loop ran yt-dlp against the sites without any pause, the
  hotfolder checked nonstop, or the web UI restarted forever, while the
  container looked healthy.
- The hotfolder no longer converts a file again every round when the
  original can't be moved to `processed`; it logs an `ERROR:` instead of
  `done:`.
- The hotfolder converts files whose names are too long for the
  `.mp3.partial` name, by shortening the output name, instead of failing
  every round.
- A step of the start-up setup that fails now stops the container instead
  of starting the services on a half-prepared `/config`.
- When the lists can't be saved (full disk, read-only `/config`), a
  download can't be started, or the page or a log can't be read, the web UI
  answers with an error message and
  logs an `ERROR:` line, instead of dropping the connection with a
  traceback in the log.
- A manual download whose address contains a control character (such as an
  encoded NUL byte) is refused as invalid instead of ending in a traceback.
- A manual download started while the page was checking which downloads
  run is no longer refused as busy now and then.

### Security
- The start-up setup, which runs as root, writes into `/config` as `abc`,
  never through a symlink placed there, and hands over ownership without
  following symlinks. It now only walks `/config` when something in it
  belongs to another user.

### Docs
- `SETTLE_SECONDS` is listed under Parameters.
- The README's tag table no longer names an old version.
- SECURITY.md describes how images are built, pinned and scanned.
- Changelog links for 2.0.2 to 2.0.4; the 3.0.0 link compares against 2.0.4.

## [3.2.0] - 2026-11-10

### Added
- Every log line has a time stamp (`[2026-11-10 12:00:00] [ytdl] …`), errors
  and warnings start with `ERROR:` and `WARNING:`, and the log opens with a
  `TDLD <version> starting` line with the settings that matter. The bug report
  template asks for it.
- The web UI shows which profile has a download running, scheduled or manual.

### Changed
- Only one yt-dlp works on a profile at a time: "Download Now" and the
  scheduled run share a lock per profile (`/config/locks`). A manual download
  while one is running is refused with a message; a scheduled run waits for a
  manual one to finish. Finished manual downloads are reaped. The scheduled
  script `/config/scripts/ytdl.sh` is replaced by the new one when it is the
  unchanged copy of an earlier version; a copy you changed is kept, and the
  start log says that it differs.
- A manual log is moved to `<name>-manual.log.1` when it has grown past 5 MiB,
  and the web UI reads only the end of a log instead of the whole file.
- All of yt-dlp's dependencies (`brotli`, `certifi`, `requests`, `urllib3`,
  `websockets` and the others the `default` extra pulls in) are pinned in
  `requirements.txt`, so builds of the same tag install the same versions and
  updates arrive as Dependabot pull requests. `AUTO_UPDATE_YTDLP` updates
  yt-dlp at start as before.

### Fixed
- Saving a download list no longer empties it first. The list is written to a
  temporary file and renamed over the old one, one save at a time per list, so
  a download run, a crash or a full disk can't see or leave an empty or cut-off
  list.
- The hotfolder no longer converts a file that is still being copied when the
  copy tool kept the source's old modification time. A file counts as ready
  when its size and modification time are the same as one round ago and its
  status change time is older than the settle time.
- The hotfolder writes each mp3 under a hidden temporary name and renames it
  when ffmpeg succeeds, so a failed or interrupted conversion no longer leaves
  a half-written mp3 that looks finished. A file that disappears between
  listing and reading is skipped.
- The web UI drops a client that stops sending its request body after 30
  seconds instead of holding a thread for good, and answers a `Content-Length`
  with characters such as `²` with `400` instead of a traceback.
- The web UI's log lines are no longer buffered, so they appear at once in
  `docker logs` and aren't lost when the container stops.
- The Docker Compose comment and the Unraid template now list all host names
  the web UI answers to without `TDLD_ALLOWED_HOSTS` (`localhost`, single
  words, `*.local`, `*.lan`, `*.home.arpa`, `*.internal`), as the README does.

## [3.1.1] - 2026-11-07

### Changed
- Updated dependencies:
  - linuxserver/baseimage-alpine from `52106d1` to `d07ad0e`

## [3.1.0] - 2026-11-06

### Added
- A `3.1`-style tag (major and minor version) next to `3`, `latest` and the
  full version.

### Changed
- Images are built from releases only, no longer from every change on the
  main branch. `latest` and `3` now move with each release, and a full
  version tag such as `3.1.0` always names exactly that release.

## [3.0.6] - 2026-11-03

### Security
- Security updates of the distribution packages, picked up by rebuilding the image:
  - `libexpat` 2.10.0-r0 (CVE-2026-117610, CVE-2026-118370)

## [3.0.5] - 2026-10-31

### Changed
- Updated dependencies:
  - linuxserver/baseimage-alpine from `7a59ee7` to `52106d1`
  - yt-dlp from 2026.8.19 to 2026.10.26

## [3.0.4] - 2026-10-28

### Security
- Security updates of the distribution packages, picked up by rebuilding the image:
  - `python3` 3.14.10-r1

## [3.0.3] - 2026-10-27

### Security
- Security updates of the distribution packages, picked up by rebuilding the image:
  - `python3` 3.14.10-r0 (CVE-2026-114583, CVE-2026-115557, CVE-2026-12345)

## [3.0.2] - 2026-10-26

### Security
- Security updates of the distribution packages, picked up by rebuilding the image:
  - `curl` 8.23.0-r0 (CVE-2026-92392)
  - `ffmpeg-libavcodec` 8.1.3-r0
  - `libcurl` 8.23.0-r0 (CVE-2026-92392)

## [3.0.1] - 2026-10-24

### Changed
- Updated dependencies:
  - linuxserver/baseimage-alpine from `b661ece` to `7a59ee7`
- The build upgrades the Alpine packages before installing anything, so
  every image has the current fixes, not only those of the pinned base
  image. Before, packages the base image ships (such as musl, brotli,
  c-ares and ca-certificates) stayed at its state until the next base
  image update.

## [3.0.0] - 2026-10-20

**Needs action when upgrading** if you open the web UI under a host name
other than an IP address, a single word (`tower`) or a `.local`, `.lan`,
`.home.arpa` or `.internal` name: add it to `TDLD_ALLOWED_HOSTS`. The image
tag `2` stays on 2.0.4.

### Security
- **The web UI only answers to host names a web site can't take over.** A
  page whose own name was made to point at your server (DNS rebinding)
  counted as the web UI itself and passed the cross-site check: it could
  read the lists and logs, change the lists and start downloads. Other names
  now get `403 unknown host name`; `TDLD_ALLOWED_HOSTS` adds names, e.g. for
  a reverse proxy.

### Fixed
- A request with a negative or non-numeric `Content-Length` is answered with
  `400` at once; it used to hold a web UI thread until the client gave up,
  or ended in a traceback.
- A failing start-up step stops the container instead of leaving it running
  without its setup.
- The services run with `HOME=/config` instead of root's home, which they
  can't read.
- The hotfolder's ffmpeg no longer reads from standard input.

### Docs
- The README no longer calls this repository an export of a private one,
  points Unraid users to Community Applications, explains why pip stays in
  the image, and shows how to run the smoke test.

## [2.0.4] - 2026-10-19

### Security
- **The web UI refuses requests from other web sites.** It has no login, so
  any page open in the same browser could rewrite the lists and start
  downloads. Scripts such as `curl` still work.
- **A manual download takes only one `http://` or `https://` address.** A
  value starting with `-` reached yt-dlp as an option; together with a list
  that yt-dlp could be told to read as its configuration, a web page could
  have made it run commands. Every page also says `nosniff` and can't be
  framed by other sites.

### Fixed
- The hotfolder waits until a video hasn't changed for a minute, so a file
  that is still being copied in is no longer converted half-way and moved.

### Changed
- New base image digest (`linuxserver/baseimage-alpine:3.24`).
- A `docker-compose.yml` is in the repository.

## [2.0.3] - 2026-10-17

### Changed
- Images are built and signed in this repository. To verify an image built
  from 2.0.3 on, see the new `cosign verify` command in `SECURITY.md`.
- New base image digest (`linuxserver/baseimage-alpine:3.24`).

## [2.0.2] - 2026-10-04

### Changed
- The container log starts with a TomJoad Images banner instead of the
  base image's "custom build" one.

## [2.0.1] - 2026-10-03

### Changed
- yt-dlp is pinned (`requirements.txt`, now 2026.8.19), so a new release
  arrives as a reviewable Dependabot pull request. `AUTO_UPDATE_YTDLP` still
  updates it at container start.
- The base image is pinned by digest.

### Added
- Images carry an SBOM and provenance, are scanned with Trivy, and the
  repository is scanned with `gitleaks` on every push.

## [2.0.0] - 2026-10-03

Follows the linuxserver.io container conventions. **Needs action when
upgrading**, see "Upgrading from 1.x" in the README.

### Changed
- **Folders:** settings, lists, yt-dlp configs, archives, logs and the
  download script live in `/config`; downloads in `/downloads`; the hotfolder
  in `/hotfolder`. On the first start with the old `/app/data` still mapped,
  lists, yt-dlp configs (paths rewritten) and download archives are copied
  over.
- **User:** `PUID`, `PGID` and `UMASK` set the owner and permissions of new
  files. The documented `UID`/`GID` never had an effect.
- Files are no longer made world-writable: the `chown nobody` and
  `chmod -R 777` on every start are gone, and `/config` belongs to `PUID`.
- Image setup and the services run as s6-rc units (`init-tdld-config`,
  `svc-ytdl`, `svc-webui`, `svc-hotfolder`) instead of `/custom-cont-init.d`
  and `/etc/services.d`, so `/custom-cont-init.d` is free for your own scripts.
- `AUTO_UPDATE_YTDLP` updates yt-dlp once per container start, no longer
  each time the download service restarts.
- The image version comes from the build instead of a hard-coded label.

### Fixed
- Starting without a mapped `/app/data` stopped the setup, and the web UI and
  the download loop failed with `Permission denied` / `No such file`.

### Added
- Image tags `2` and `2.0.0` next to `latest`; images are published only
  from master, branch builds are no longer pushed.
- Unraid template (`unraid/tdld.xml`), security policy, issue templates,
  this changelog and the MIT license file.

## 15.08.2026
- Added `quickjs` JS runtime and a `cookies.txt` placeholder/config wiring to
  work around YouTube's bot-detection ("Sign in to confirm you're not a bot")
  errors.

## 04.07.2026
- Added web UI, hotfolder (multi-format video → mp3 on a timer),
  `AUTO_UPDATE_YTDLP`/`SLEEP_INTERVAL` env vars, and documentation for
  Unraid/Synology.

## 07.05.2022
- Initial release.

[3.5.3]: https://github.com/Tom-Joad/TDLD/compare/v3.5.2...v3.5.3
[3.5.2]: https://github.com/Tom-Joad/TDLD/compare/v3.5.1...v3.5.2
[3.5.1]: https://github.com/Tom-Joad/TDLD/compare/v3.5.0...v3.5.1
[3.5.0]: https://github.com/Tom-Joad/TDLD/compare/v3.4.19...v3.5.0
[3.4.19]: https://github.com/Tom-Joad/TDLD/compare/v3.4.18...v3.4.19
[3.4.18]: https://github.com/Tom-Joad/TDLD/compare/v3.4.17...v3.4.18
[3.4.17]: https://github.com/Tom-Joad/TDLD/compare/v3.4.16...v3.4.17
[3.4.16]: https://github.com/Tom-Joad/TDLD/compare/v3.4.15...v3.4.16
[3.4.15]: https://github.com/Tom-Joad/TDLD/compare/v3.4.14...v3.4.15
[3.4.14]: https://github.com/Tom-Joad/TDLD/compare/v3.4.13...v3.4.14
[3.4.13]: https://github.com/Tom-Joad/TDLD/compare/v3.4.12...v3.4.13
[3.4.12]: https://github.com/Tom-Joad/TDLD/compare/v3.4.11...v3.4.12
[3.4.11]: https://github.com/Tom-Joad/TDLD/compare/v3.4.10...v3.4.11
[3.4.10]: https://github.com/Tom-Joad/TDLD/compare/v3.4.9...v3.4.10
[3.4.9]: https://github.com/Tom-Joad/TDLD/compare/v3.4.8...v3.4.9
[3.4.8]: https://github.com/Tom-Joad/TDLD/compare/v3.4.7...v3.4.8
[3.4.7]: https://github.com/Tom-Joad/TDLD/compare/v3.4.6...v3.4.7
[3.4.6]: https://github.com/Tom-Joad/TDLD/compare/v3.4.5...v3.4.6
[3.4.5]: https://github.com/Tom-Joad/TDLD/compare/v3.4.4...v3.4.5
[3.4.4]: https://github.com/Tom-Joad/TDLD/compare/v3.4.3...v3.4.4
[3.4.3]: https://github.com/Tom-Joad/TDLD/compare/v3.4.2...v3.4.3
[3.4.2]: https://github.com/Tom-Joad/TDLD/compare/v3.4.1...v3.4.2
[3.4.1]: https://github.com/Tom-Joad/TDLD/compare/v3.4.0...v3.4.1
[3.4.0]: https://github.com/Tom-Joad/TDLD/compare/v3.3.1...v3.4.0
[3.3.1]: https://github.com/Tom-Joad/TDLD/compare/v3.3.0...v3.3.1
[3.3.0]: https://github.com/Tom-Joad/TDLD/compare/v3.2.0...v3.3.0
[3.2.0]: https://github.com/Tom-Joad/TDLD/compare/v3.1.1...v3.2.0
[3.1.1]: https://github.com/Tom-Joad/TDLD/compare/v3.1.0...v3.1.1
[3.1.0]: https://github.com/Tom-Joad/TDLD/compare/v3.0.6...v3.1.0
[3.0.6]: https://github.com/Tom-Joad/TDLD/compare/v3.0.5...v3.0.6
[3.0.5]: https://github.com/Tom-Joad/TDLD/compare/v3.0.4...v3.0.5
[3.0.4]: https://github.com/Tom-Joad/TDLD/compare/v3.0.3...v3.0.4
[3.0.3]: https://github.com/Tom-Joad/TDLD/compare/v3.0.2...v3.0.3
[3.0.2]: https://github.com/Tom-Joad/TDLD/compare/v3.0.1...v3.0.2
[3.0.1]: https://github.com/Tom-Joad/TDLD/compare/v3.0.0...v3.0.1
[3.0.0]: https://github.com/Tom-Joad/TDLD/compare/f51e227...v3.0.0
[2.0.4]: https://github.com/Tom-Joad/TDLD/compare/e457420...f51e227
[2.0.3]: https://github.com/Tom-Joad/TDLD/compare/b21c71f...e457420
[2.0.2]: https://github.com/Tom-Joad/TDLD/tree/b21c71f
[2.0.0]: https://github.com/Tom-Joad/TDLD/releases/tag/v2.0.0
