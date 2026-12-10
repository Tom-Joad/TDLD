# syntax=docker/dockerfile:1
# linuxserver.io's Alpine base: s6-overlay, PUID/PGID/UMASK/TZ, the abc
# user and docker mods, as in every linuxserver.io container.
# Pinned by digest (a multi-arch index); Dependabot proposes new digests.
FROM ghcr.io/linuxserver/baseimage-alpine:3.24@sha256:9422d2bfe642ec27ee974bf58add50e4b3b9b5d15eeb41af0844e3cbc3e8f3e3

# VERSION and BUILD_DATE are passed in by the build workflow.
ARG BUILD_DATE
ARG VERSION
LABEL build_version="TDLD version: ${VERSION} Build-date: ${BUILD_DATE}"
LABEL maintainer="TomJoad"
LABEL org.opencontainers.image.source="https://github.com/Tom-Joad/TDLD" \
      org.opencontainers.image.title="TDLD" \
      org.opencontainers.image.description="yt-dlp on a timer, with a web UI for the download lists and a video-to-mp3 hotfolder" \
      org.opencontainers.image.licenses="MIT"

# A failing init step stops the container instead of leaving it up but
# broken.
ENV S6_BEHAVIOUR_IF_STAGE2_FAILS=2

# The services' stdout is a pipe under s6, so Python would buffer the web
# UI's log lines in 8 KiB blocks and lose them when the container restarts.
# TDLD_VERSION is read by the init step for the "starting" line.
ENV PYTHONUNBUFFERED=1 \
    TDLD_VERSION=${VERSION:-unknown}

# pip also runs in the container (AUTO_UPDATE_YTDLP), so this is an ENV, not an
# ARG: no update ping from pip at build time or at start.
ENV PIP_DISABLE_PIP_VERSION_CHECK=1

# Unlike other images, pip stays and yt-dlp lives in the system Python, not in
# a /lsiopy venv: AUTO_UPDATE_YTDLP updates yt-dlp with pip at container
# start, which a removed pip couldn't do.
# The upgrade picks up Alpine fixes newer than the pinned base image; apk add
# alone leaves the packages the base image ships at its state.
RUN \
 apk upgrade --no-cache \
 && apk add --no-cache \
	bash \
	curl \
	py3-pip \
	ffmpeg \
	quickjs

# gcc/g++/make/python3-dev are only needed to build yt-dlp's pip dependencies;
# install them in a virtual apk package so they can be dropped afterwards.
# yt-dlp is pinned in requirements.txt, so a new release arrives as a
# Dependabot pull request; AUTO_UPDATE_YTDLP still updates it at start.
COPY requirements.txt /tmp/requirements.txt
RUN \
 apk add --no-cache --virtual .build-deps \
	gcc \
	g++ \
	make \
	python3-dev \
 && python3 -m pip install --break-system-packages --no-cache-dir -r /tmp/requirements.txt \
 && apk del .build-deps \
 && rm /tmp/requirements.txt

# s6 services (init-tdld-config, svc-ytdl, svc-webui, svc-hotfolder), the
# web UI and hotfolder scripts, and the defaults copied to /config. tdld_dns
# goes into the system site-packages, so every Python process (yt-dlp too)
# loads it at start.
COPY root/ /
RUN \
 chmod +x /etc/s6-overlay/s6-rc.d/*/run /defaults/ytdl.sh /app/hotfolder/watch.sh \
 && mv /usr/local/lib/tdld/python/tdld_dns.py /usr/local/lib/tdld/python/tdld_dns.pth \
	"$(python3 -c 'import sysconfig; print(sysconfig.get_path("purelib"))')" \
 && rmdir /usr/local/lib/tdld/python /usr/local/lib/tdld \
 && mkdir -p /config /downloads /hotfolder \
 && printf 'TDLD version: %s\nBuild-date: %s\n' "${VERSION:-unknown}" "${BUILD_DATE:-unknown}" > /build_version

EXPOSE 8083

# Lists, yt-dlp configs, archives, logs and the download script; the
# downloads; the hotfolder's input, output and processed folders.
VOLUME /config /downloads /hotfolder

HEALTHCHECK --interval=30s --timeout=5s --start-period=30s \
    CMD curl -fs http://127.0.0.1:${WEBUI_PORT:-8083}/ || exit 1

# The entrypoint stays the base image's /init (s6-overlay), which must run as
# PID 1: don't add `--init` to `docker run`.
