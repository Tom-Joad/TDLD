#!/usr/bin/env bash
# Starts the image with empty bind mounts and checks that the setup ran, the
# files belong to PUID/PGID and all three services are up.
# Usage: tests/smoke.sh <image>
set -euo pipefail

IMAGE=${1:?usage: tests/smoke.sh <image>}
NAME=tdld-smoke-$$
DIR=$(mktemp -d)
# The caller's IDs, so the test can read and remove what the container
# writes; abc must not be root.
PUID=$(id -u); PGID=$(id -g)
[[ $PUID != 0 ]] || { PUID=1000; PGID=1000; }

# shellcheck disable=SC2317,SC2329 # called by the trap below (code differs by shellcheck version)
cleanup() {
    docker rm -fv "$NAME" "$NAME-bad" "$NAME-link" "$NAME-mode" "$NAME-legacy" >/dev/null 2>&1 || true
    # Some files are written as root; remove them through a container.
    docker run --rm --entrypoint sh -v "$DIR:/w" "$IMAGE" -c 'rm -rf /w/*' >/dev/null 2>&1 || true
    rm -rf "$DIR"
}
trap cleanup EXIT

# Create the mounted folders first: Docker Desktop creates missing ones in
# its VM, not on the host, so the checks below would find nothing.
mkdir -p "$DIR/config" "$DIR/downloads" "$DIR/hotfolder"

docker run -d --name "$NAME" -e PUID="$PUID" -e PGID="$PGID" -e UMASK=002 \
    -v "$DIR/config:/config" -v "$DIR/downloads:/downloads" -v "$DIR/hotfolder:/hotfolder" \
    "$IMAGE" >/dev/null

for _ in $(seq 60); do
    status=$(docker inspect -f '{{.State.Health.Status}}' "$NAME")
    [[ $status == healthy ]] && break
    sleep 2
done
docker logs "$NAME"
[[ $status == healthy ]] || { echo "container is $status, not healthy"; exit 1; }

fail=0
check() { if "$@" >/dev/null; then echo "ok: $*"; else echo "FAILED: $*"; fail=1; fi; }
banner=$(docker logs "$NAME" 2>&1)
if grep -q 'BASED ON IMAGES FROM LINUXSERVER\.IO' <<<"$banner" && ! grep -q 'Based on images from linuxserver\.io' <<<"$banner"; then
    echo "ok: TomJoad Images start banner"
else
    echo "FAILED: TomJoad Images start banner"; fail=1
fi
# Every service logs time stamps, and the first line names the version.
for pattern in '^\[[0-9-]+ [0-9:]+\] \[init\] TDLD [^ ]+ starting' \
               '^\[[0-9-]+ [0-9:]+\] \[ytdl\] Sleeping' \
               '^\[[0-9-]+ [0-9:]+\] \[hotfolder\] checking' \
               '^\[[0-9-]+ [0-9:]+\] \[webui\] listening'; do
    if grep -qE -- "$pattern" <<<"$banner"; then echo "ok: log line $pattern"; else echo "FAILED: log line $pattern"; fail=1; fi
done
for f in lists/audioonly.list lists/channels.list lists/playlists.list \
         ytdlpconfig/audioonly.config ytdlpconfig/cookies.txt scripts/ytdl.sh; do
    check test -f "$DIR/config/$f"
done
for d in config config/lists downloads hotfolder hotfolder/input hotfolder/output hotfolder/processed; do
    owner=$(stat -c %u:%g "$DIR/$d")
    if [[ $owner == "$PUID:$PGID" ]]; then echo "ok: $d owned by $owner"; else echo "FAILED: $d owned by $owner"; fail=1; fi
done
# UMASK=002 also applies to what the init step creates; the cookies are never
# readable for everyone.
for want in "lists/channels.list:664" "ytdlpconfig/channels.config:664" "ytdlpconfig/cookies.txt:660"; do
    got=$(docker exec "$NAME" stat -c %a "/config/${want%:*}")
    if [[ $got == "${want#*:}" ]]; then echo "ok: ${want%:*} has mode $got"; else echo "FAILED: ${want%:*} has mode $got, not ${want#*:}"; fail=1; fi
done
for p in ytdl.sh server.py watch.sh; do
    check docker exec "$NAME" pgrep -u "$PUID" -f "$p"
done
# Every Python process (yt-dlp too) loads the lookup fallback for musl.
check docker exec "$NAME" python3 -c 'import socket, tdld_dns; assert socket.getaddrinfo is tdld_dns.getaddrinfo'
# The web UI: requests from other sites are refused, a value that isn't a
# web address never reaches yt-dlp (it would be read as an option).
post() { docker exec "$NAME" curl -s -o /dev/null -w '%{http_code} %{redirect_url}' -X POST "$@"; }
r=$(post -H 'Sec-Fetch-Site: cross-site' --data 'channels=x' http://127.0.0.1:8083/save)
if [[ $r == 403* ]]; then echo "ok: cross-site save refused"; else echo "FAILED: cross-site save: $r"; fail=1; fi
r=$(post -H 'Origin: https://evil.example' --data 'url=https://example.com&profile=channels' http://127.0.0.1:8083/download)
if [[ $r == 403* ]]; then echo "ok: foreign Origin refused"; else echo "FAILED: foreign Origin: $r"; fail=1; fi
r=$(post --data 'url=--version&profile=channels' http://127.0.0.1:8083/download)
if [[ $r == *invalid=1* ]]; then echo "ok: option as URL refused"; else echo "FAILED: option as URL: $r"; fail=1; fi
if docker exec "$NAME" test -e /config/logs/channels-manual.log; then
    echo "FAILED: a refused download reached yt-dlp"; fail=1
fi
r=$(post -H 'Sec-Fetch-Site: same-origin' --data-urlencode 'channels=https://example.com/a' --data 'audioonly=&playlists=' http://127.0.0.1:8083/save)
if [[ $r == 303* ]] && grep -q 'example.com/a' "$DIR/config/lists/channels.list"; then
    echo "ok: the UI's own save works"
else
    echo "FAILED: own save: $r"; fail=1
fi
# A download that is running for a profile (here: a stand-in holding the
# profile's lock, as ytdl.sh does) refuses a second one.
docker exec -d --user abc "$NAME" flock /config/locks/playlists.lock sleep 20
sleep 1
r=$(post --data-urlencode 'url=https://example.com/v' --data 'profile=playlists' http://127.0.0.1:8083/download)
if [[ $r == *busy=1* ]]; then echo "ok: download refused while one runs"; else echo "FAILED: download while one runs: $r"; fail=1; fi
if docker exec "$NAME" test -e /config/logs/playlists-manual.log; then
    echo "FAILED: a refused download reached yt-dlp"; fail=1
fi
if docker exec "$NAME" curl -s http://127.0.0.1:8083/ | grep -q 'Download running now: Playlists (scheduled)'; then
    echo "ok: the page shows the running download"
else
    echo "FAILED: the page doesn't show the running download"; fail=1
fi
# The default configs keep the longest title and channel name YouTube allows
# (100 characters, 3 bytes each in Japanese) within the 255 bytes of a file
# name, with room for what yt-dlp appends while it downloads.
info=$(python3 -c 'import json; print(json.dumps(dict(id="abcdefghijk", ext="mp4", url="http://127.0.0.1/v",
    title="\u6f22" * 100, uploader="\u8a9e" * 100, playlist="\u6b4c" * 150, upload_date="20260101",
    extractor="x", extractor_key="X", webpage_url="http://127.0.0.1/v")))')
for profile in audioonly channels playlists; do
    path=$(docker exec -i --user abc "$NAME" yt-dlp --config-locations "/config/ytdlpconfig/$profile.config" --batch-file /dev/null \
        --no-check-formats --quiet --simulate --print filename --load-info-json - 2>/dev/null <<<"$info") || true
    longest=$(python3 -c 'import sys; print(max(len(p.encode()) for p in sys.argv[1].split("/")))' "$path")
    if [[ $path == *abcdefghijk* ]] && (( longest <= 220 )); then echo "ok: $profile: long names fit"; else echo "FAILED: $profile: long name: $longest bytes ($path)"; fail=1; fi
done
# The page's look comes from the image itself: stylesheets and fonts.
for f in css/tokens.css:text/css css/base.css:text/css css/app.css:text/css \
         css/fonts/Anton-Regular-latin.woff2:font/woff2 css/fonts/Archivo-Variable-latin-ext.woff2:font/woff2; do
    r=$(docker exec "$NAME" curl -s -o /dev/null -w '%{http_code} %{content_type}' "http://127.0.0.1:8083/static/${f%%:*}")
    if [[ $r == "200 ${f#*:}"* ]]; then echo "ok: /static/${f%%:*} served"; else echo "FAILED: /static/${f%%:*}: $r"; fail=1; fi
done
# DNS rebinding: a foreign host name is refused even as "same-origin"; the
# names a LAN uses pass.
r=$(post -H 'Host: attacker.example:8083' -H 'Sec-Fetch-Site: same-origin' --data 'channels=x' http://127.0.0.1:8083/save)
if [[ $r == 403* ]]; then echo "ok: foreign host name refused"; else echo "FAILED: foreign host name: $r"; fail=1; fi
r=$(docker exec "$NAME" curl -s -o /dev/null -w '%{http_code}' -H 'Host: attacker.example:8083' http://127.0.0.1:8083/)
if [[ $r == 403 ]]; then echo "ok: foreign host name can't read the page"; else echo "FAILED: foreign host read: $r"; fail=1; fi
for host in tower:8083 tower.local:8083 192.168.1.5:8083; do
    r=$(docker exec "$NAME" curl -s -o /dev/null -w '%{http_code}' -H "Host: $host" http://127.0.0.1:8083/)
    if [[ $r == 200 ]]; then echo "ok: host $host passes"; else echo "FAILED: host $host: $r"; fail=1; fi
done
# A broken body length is answered at once instead of holding the thread.
r=$(post -H 'Content-Length: -1' --max-time 5 http://127.0.0.1:8083/save)
if [[ $r == 400* ]]; then echo "ok: negative Content-Length refused"; else echo "FAILED: negative Content-Length: $r"; fail=1; fi
r=$(post -H 'Content-Length: ²' --max-time 5 http://127.0.0.1:8083/save)
if [[ $r == 400* ]]; then echo "ok: Unicode digit in Content-Length refused"; else echo "FAILED: Unicode digit in Content-Length: $r"; fail=1; fi
# GET, not HEAD: the server has no HEAD handler, and its 501 answer must not
# be what passes this check.
headers=$(docker exec "$NAME" curl -s -D - -o /dev/null http://127.0.0.1:8083/)
if grep -q '^HTTP/[0-9.]* 200' <<<"$headers" && grep -qi "frame-ancestors 'none'" <<<"$headers"; then
    echo "ok: security headers"
else
    echo "FAILED: security headers"; fail=1
fi
# The services run with HOME=/config, not root's /root. Read as abc: root
# lacks the ptrace right for another user's environ.
for p in ytdl.sh server.py watch.sh; do
    pid=$(docker exec "$NAME" pgrep -o -u "$PUID" -f "$p")
    env=$(docker exec --user abc "$NAME" cat "/proc/$pid/environ" | tr '\0' '\n')
    if grep -qx 'HOME=/config' <<<"$env"; then echo "ok: $p has HOME=/config"; else echo "FAILED: $p HOME"; fail=1; fi
done

# Lists survive a restart and a new container on the same /config.
wait_for() { # tries command...
    local n=$1; shift
    for _ in $(seq "$n"); do
        "$@" && return 0
        sleep 1
    done
    return 1
}
# The image's own health check command, instead of Docker's 30 s interval.
# shellcheck disable=SC2317,SC2329 # called through wait_for
healthy() { docker exec "$1" sh -c "$(docker inspect -f '{{index .Config.Healthcheck.Test 1}}' "$1")" >/dev/null 2>&1; }
# shellcheck disable=SC2317,SC2329 # called through wait_for
not_running() { [[ $(docker inspect -f '{{.State.Status}}' "$1") != running ]]; }
up() { wait_for 60 healthy "$NAME"; }
saved() { grep -q 'example.com/a' "$DIR/config/lists/channels.list"; }
docker restart "$NAME" >/dev/null
if up && saved; then echo "ok: list kept after a restart"; else echo "FAILED: list after a restart"; fail=1; fi
docker rm -fv "$NAME" >/dev/null
docker run -d --name "$NAME" -e PUID="$PUID" -e PGID="$PGID" -e UMASK=002 \
    -v "$DIR/config:/config" -v "$DIR/downloads:/downloads" -v "$DIR/hotfolder:/hotfolder" \
    "$IMAGE" >/dev/null
if up && saved && docker exec "$NAME" curl -s http://127.0.0.1:8083/ | grep -q 'example.com/a'; then
    echo "ok: list kept in a new container"
else
    echo "FAILED: list in a new container"; fail=1
fi

# A setting the services can't use stops the container with an ERROR line
# instead of a download loop without pause or a web UI that never starts.
docker run -d --name "$NAME-bad" -e PUID="$PUID" -e PGID="$PGID" -e SLEEP_INTERVAL=abc -e WEBUI_PORT=0 \
    -e HOTFOLDER_INTERVAL=0 -e SETTLE_SECONDS=1m "$IMAGE" >/dev/null
if wait_for 30 not_running "$NAME-bad"; then echo "ok: bad settings stop the container"; else echo "FAILED: bad settings: still running"; fail=1; fi
bad_log=$(docker logs "$NAME-bad" 2>&1)
for setting in SLEEP_INTERVAL=abc WEBUI_PORT=0 HOTFOLDER_INTERVAL=0 SETTLE_SECONDS=1m; do
    if grep -q "ERROR: $setting " <<<"$bad_log"; then echo "ok: ERROR for $setting"; else echo "FAILED: no ERROR for $setting"; fail=1; fi
done
if grep -q '\[ytdl\]' <<<"$bad_log"; then echo "FAILED: the download loop started"; fail=1; fi

# The root init step writes nothing through a symlink abc placed in /config.
LINKDIR=$(mktemp -d -p "$DIR")
mkdir -p "$LINKDIR/ytdlpconfig"
ln -s /etc/tdld-smoke-link "$LINKDIR/ytdlpconfig/cookies.txt"
docker run -d --name "$NAME-link" -e PUID="$PUID" -e PGID="$PGID" -v "$LINKDIR:/config" "$IMAGE" >/dev/null
# Done once the services are up or the init step gave up.
# shellcheck disable=SC2317,SC2329 # called through wait_for
settled() { healthy "$1" || not_running "$1"; }
wait_for 60 settled "$NAME-link" || true
if docker diff "$NAME-link" | grep -q tdld-smoke-link; then
    echo "FAILED: init wrote through a symlink in /config"; fail=1
else
    echo "ok: init doesn't write through a symlink in /config"
fi

# A data folder Docker created (root-owned) is handed to abc with the mode
# UMASK asks for, so the group can delete what the app saves; one that
# belongs to someone else keeps its owner and its mode. The hotfolder
# subfolders get the mode as well, whether the init step creates them or
# Docker did (output, mapped on its own here).
MODEDIR=$(mktemp -d -p "$DIR")
mkdir "$MODEDIR/config" "$MODEDIR/downloads" "$MODEDIR/hotfolder" "$MODEDIR/output"
docker run --rm -v "$MODEDIR:/d" --entrypoint sh "$IMAGE" -c \
    'chown 0:0 /d/downloads /d/output && chmod 755 /d/downloads /d/output && chown 12345:12345 /d/hotfolder && chmod 750 /d/hotfolder'
docker run -d --name "$NAME-mode" -e PUID="$PUID" -e PGID="$PGID" -e UMASK=002 \
    -v "$MODEDIR/config:/config" -v "$MODEDIR/downloads:/downloads" -v "$MODEDIR/hotfolder:/hotfolder" \
    -v "$MODEDIR/output:/hotfolder/output" \
    "$IMAGE" >/dev/null
wait_for 60 healthy "$NAME-mode" || true
for want in "/downloads:$PUID 775" "/hotfolder:12345 750" "/hotfolder/input:$PUID 775" "/hotfolder/output:$PUID 775"; do
    path=${want%%:*}; expected=${want#*:}
    got=$(docker exec "$NAME-mode" stat -c '%u %a' "$path")
    if [[ $got == "$expected" ]]; then echo "ok: $path has owner and mode $got"; else echo "FAILED: $path has '$got', not '$expected'"; fail=1; fi
done

# A migration from 1.x that was cut off after the first list is done again
# from the start; a finished one never touches the lists again.
OLDDIR=$(mktemp -d -p "$DIR")
mkdir -p "$OLDDIR/config/lists" "$OLDDIR/data/config/lists" "$OLDDIR/data/config/ytdlpconfig" "$OLDDIR/data/archives"
echo 'https://example.com/old' | tee "$OLDDIR/data/config/lists/channels.list" > "$OLDDIR/data/config/lists/playlists.list"
echo 'youtube abc' > "$OLDDIR/data/archives/channels.archive"
echo 'https://example.com/old' > "$OLDDIR/config/lists/channels.list"
touch "$OLDDIR/config/.migrating"
docker run -d --name "$NAME-legacy" -e PUID="$PUID" -e PGID="$PGID" \
    -v "$OLDDIR/config:/config" -v "$OLDDIR/data:/app/data" "$IMAGE" >/dev/null
wait_for 60 healthy "$NAME-legacy" || true
if grep -q old "$OLDDIR/config/lists/playlists.list" && grep -q abc "$OLDDIR/config/archives/channels.archive" \
    && [[ ! -e $OLDDIR/config/.migrating ]]; then
    echo "ok: an interrupted migration is completed"
else
    echo "FAILED: an interrupted migration is not completed"; fail=1
fi
docker exec --user abc "$NAME-legacy" sh -c 'echo https://example.com/new > /config/lists/channels.list'
docker restart "$NAME-legacy" >/dev/null
wait_for 60 healthy "$NAME-legacy" || true
if grep -q new "$OLDDIR/config/lists/channels.list"; then echo "ok: a finished migration is not repeated"; else echo "FAILED: the migration ran again"; fail=1; fi

if docker logs "$NAME" 2>&1 | grep -E 'Permission denied|No such file|fatal'; then
    echo "FAILED: errors in the log"; fail=1
fi
exit $fail
