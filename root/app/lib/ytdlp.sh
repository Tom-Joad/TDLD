#!/usr/bin/env bash
# Runs yt-dlp with a profile's config, for the download script and the web UI.
# Usage: ytdlp.sh <config file> [further yt-dlp arguments...]
#
# yt-dlp reads the cookies file at its start and writes it back at its end,
# with what YouTube renewed. A file exported while a download was running was
# overwritten with the old session that way. So yt-dlp works on a copy, and
# the copy only goes back while cookies.txt is still what the run started with.
set -uo pipefail

config=$1
shift

# The file the config's (last) --cookies line names.
cookies=$(sed -n -E "s/^[[:space:]]*--cookies[[:space:]=]+[\"']?([^\"']*[^\"'[:space:]])[\"']?[[:space:]]*\$/\1/p" \
    "$config" | tail -n 1)
# A symlink stays one: its target is replaced.
[[ -z $cookies ]] || cookies=$(readlink -f "$cookies")

if [[ ! -f $cookies ]] || ! run=$(mktemp -d /tmp/tdld-cookies.XXXXXX); then
    exec yt-dlp --config-locations "$config" "$@"
fi
trap 'rm -rf "$run"' EXIT
if ! cp "$cookies" "$run/before" || ! cp "$run/before" "$run/cookies.txt"; then
    rm -rf "$run"
    exec yt-dlp --config-locations "$config" "$@"
fi

code=0
yt-dlp --config-locations "$config" --cookies "$run/cookies.txt" "$@" || code=$?

# 128 and up: killed, maybe while it wrote the file.
if (( code < 128 )) && [[ -s $run/cookies.txt ]] && ! cmp -s "$run/cookies.txt" "$run/before"; then
    if ! cmp -s "$cookies" "$run/before"; then
        echo "$cookies was changed during this download, the new file is kept"
    # cp -p: owner and mode stay; renamed, so no other run reads half a file.
    elif ! { cp -p "$cookies" "$cookies.tmp" && cat "$run/cookies.txt" > "$cookies.tmp" \
        && mv -f "$cookies.tmp" "$cookies"; }; then
        rm -f "$cookies.tmp"
        echo "WARNING: could not write renewed cookies to $cookies"
    fi
fi
exit "$code"
