#!/usr/bin/env bash
# shellcheck shell=bash

# Prepares /config: lists, yt-dlp configs, archives, logs and the download
# script. Run by init-tdld-config as abc, never as root: abc owns /config
# and could otherwise point a symlink there at a system file for root to
# overwrite.

set -euo pipefail

# shellcheck source=/dev/null
source /app/lib/log.sh

# The base image applies UMASK to the services only, not to this step.
mask=${UMASK:-022}
[[ ${mask} =~ ^[0-7]{1,4}$ ]] || mask=022
umask "${mask}"
# Files are copied with cat, not cp: cp would add the source's mode to it.

LISTS=(audioonly channels playlists)
LEGACY=/app/data

mkdir -p /config/locks /config/lists /config/ytdlpconfig /config/archives /config/logs /config/scripts \
    /config/cache

# Up to 1.x everything lived in /app/data. If that is still mounted and
# /config is new, take over the lists, the yt-dlp configs (with their paths
# rewritten) and the download archives, so nothing is downloaded twice. The
# marker is there while this runs: a start that was cut off half way does it
# again, instead of taking the lists that are already there for a finished
# migration and downloading everything anew without the archives.
MIGRATING=/config/.migrating
if [[ -d ${LEGACY}/config/lists && ( ! -f /config/lists/channels.list || -f ${MIGRATING} ) ]]; then
    log init "migrating ${LEGACY} to /config"
    touch "${MIGRATING}"
    cp -R "${LEGACY}/config/lists/." /config/lists/
    if [[ -d ${LEGACY}/archives ]]; then
        cp -R "${LEGACY}/archives/." /config/archives/
    fi
    for file in "${LEGACY}"/config/ytdlpconfig/*; do
        [[ -f ${file} ]] || continue
        sed -e 's#/app/data/output#/downloads#g' \
            -e 's#/app/data/config/#/config/#g' \
            -e 's#/app/data/#/config/#g' \
            "${file}" > "/config/ytdlpconfig/$(basename "${file}")"
    done
    if [[ -f ${LEGACY}/scripts/ytdl.sh ]]; then
        log_warn init "${LEGACY}/scripts/ytdl.sh is not migrated, it uses the old paths. If you" \
            "changed it, carry your changes over to /config/scripts/ytdl.sh"
    fi
    if ! grep -qs ' /downloads ' /proc/mounts; then
        log_warn init "/downloads is not mapped: new downloads stay inside the container." \
            "Map your download folder (before: ${LEGACY}/output) to /downloads"
    fi
    # The old image made everything world-writable (777).
    find /config/lists /config/archives /config/ytdlpconfig -type f \
        -exec chmod "$(printf '%o' $(( 0666 & ~0${mask} )))" {} +
fi
rm -f "${MIGRATING}"

for name in "${LISTS[@]}"; do
    if [[ ! -f /config/lists/${name}.list ]]; then
        touch "/config/lists/${name}.list"
    fi
    if [[ ! -f /config/ytdlpconfig/${name}.config ]]; then
        cat "/defaults/ytdlpconfig/${name}.config" > "/config/ytdlpconfig/${name}.config"
    fi
done

if [[ ! -f /config/ytdlpconfig/cookies.txt ]]; then
    cat > /config/ytdlpconfig/cookies.txt <<'COOKIES'
# Netscape HTTP Cookie File
# Placeholder file. yt-dlp is configured to read cookies from this file
# (see the --cookies line in the *.config files) to avoid YouTube's
# "Sign in to confirm you're not a bot" errors. Replace this file with
# cookies exported from a logged-in YouTube session, e.g. via the
# "Get cookies.txt LOCALLY" browser extension. See the README for details.
COOKIES
fi
# It holds a logged-in session: whatever UMASK says, only the user and the
# group may read it. Also for a file an earlier version created or the user
# copied here. A link is left alone, its target isn't ours.
if [[ ! -L /config/ytdlpconfig/cookies.txt ]]; then
    chmod o-rwx /config/ytdlpconfig/cookies.txt \
        || log_warn init "could not restrict the permissions of /config/ytdlpconfig/cookies.txt"
fi

# Copies of cookies.txt that a download left behind when the container stopped
# (see ytdlp.sh).
rm -rf /tmp/tdld-cookies.*

# The copy is the user's to edit, so it is only replaced while it is still a
# script an earlier release copied, unchanged. Without that, installations
# would keep running the old loop forever. When a release changes
# root/defaults/ytdl.sh, add the sha256 of the version it replaces here.
OLD_YTDL_SHA256S=(
    a8b90768b428dee03ed8f4c3f00dbcd3a935da7d5ffaf48dd7ed00192d06643e # 2.0.0 to 3.1.1
    7c82c6c8d6180aa359933f7d238a264a4cffd5ce5fdee1736a57fedbc36a4b14 # 3.2.0 to 3.4.19
)
if [[ ! -f /config/scripts/ytdl.sh ]]; then
    cat /defaults/ytdl.sh > /config/scripts/ytdl.sh
elif ! cmp -s /defaults/ytdl.sh /config/scripts/ytdl.sh; then
    current=$(sha256sum < /config/scripts/ytdl.sh)
    if [[ " ${OLD_YTDL_SHA256S[*]} " == *" ${current%% *} "* ]]; then
        cp /defaults/ytdl.sh /config/scripts/ytdl.sh
        log init "/config/scripts/ytdl.sh updated to this version's script"
    else
        log_warn init "/config/scripts/ytdl.sh differs from this version's script (/defaults/ytdl.sh)." \
            "Without its changes the scheduled run may not log time stamps, wait for a manual download" \
            "or keep a cookies.txt that is replaced while it runs"
    fi
fi
