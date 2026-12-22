#!/usr/bin/env python3
import contextlib
import fcntl
import hashlib
import ipaddress
import os
import re
import subprocess
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

LISTS_DIR = os.environ.get("LISTS_DIR", "/config/lists")
CONFIG_DIR = os.environ.get("YTDLP_CONFIG_DIR", "/config/ytdlpconfig")
LOGS_DIR = os.environ.get("LOGS_DIR", "/config/logs")
LISTS = {
    "audioonly": "Audio Only",
    "channels": "Channels",
    "playlists": "Playlists",
}
MAX_BODY_SIZE = 1024 * 1024  # 1 MiB, more than enough for a list of URLs
# The two logs of a list: file name suffix and kind of run.
LOG_KINDS = (("", "Scheduled"), ("-manual", "Manual"))
# Log file -> (list, kind of run).
LOG_FILES = {
    f"{key}{suffix}.log": (label, kind) for key, label in LISTS.items() for suffix, kind in LOG_KINDS
}
LOG_TAIL_LINES = 500
# The end of a log is read in blocks of this size until those lines are found,
# at most LOG_TAIL_MAX_BYTES in all.
LOG_TAIL_BYTES = 1024 * 1024
LOG_TAIL_MAX_BYTES = 64 * 1024 * 1024
# A manual log is moved to <name>.log.1 (replacing the older one) when a new
# download starts and it has grown past this size.
MANUAL_LOG_MAX_BYTES = 5 * 1024 * 1024
# One lock file per profile, shared with the download script (ytdl.sh).
LOCKS_DIR = os.environ.get("LOCKS_DIR", "/config/locks")
# Runs yt-dlp on a copy of cookies.txt, shared with the download script.
YTDLP_SH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "lib", "ytdlp.sh")
# A client that stays silent for this long is dropped, so it can't hold a thread.
REQUEST_TIMEOUT = 30

# The page's look: tokens.css and base.css (the design), app.css (this
# page). Served under /static/ with the version in the address, so an update
# of the image reaches the browser at once.
STATIC_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "static")
STATIC_TYPES = {".css": "text/css; charset=utf-8", ".woff2": "font/woff2"}
VERSION = os.environ.get("TDLD_VERSION", "dev")

HEAD_TEMPLATE = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="theme-color" content="#16130d">
<title>{title}</title>
<link rel="stylesheet" href="/static/css/tokens.css?v={version}">
<link rel="stylesheet" href="/static/css/base.css?v={version}">
<link rel="stylesheet" href="/static/css/app.css?v={version}">
</head>
<body>
<header class="bar">
  <div class="container">
    <a class="wordmark" href="/">TDLD<span class="stop">.</span></a>
    {nav}
  </div>
</header>
"""

PAGE_TEMPLATE = """{head}
<main>
<section class="section">
  <div class="container">
{notices}
    <p class="eyebrow">One link · Now</p>
    <h2>Download</h2>
    <form class="download" method="post" action="/download">
      <label>
        <span class="label">Link</span>
        <input type="url" name="url" placeholder="https://..." required>
      </label>
      <label>
        <span class="label">Profile</span>
        <select name="profile">
          {profile_options}
        </select>
      </label>
      <button class="btn btn--secondary" type="submit">Download now</button>
    </form>
  </div>
</section>
<section class="section">
  <div class="container">
    <p class="eyebrow">On the timer · One link per line</p>
    <h2>Lists</h2>
    <form method="post" action="/save">
      <div class="lists">
{fields}
      </div>
      <button class="btn btn--primary" type="submit">Save lists</button>
    </form>
  </div>
</section>
<section class="section">
  <div class="container">
    <p class="eyebrow">Last {tail_lines} lines</p>
    <h2>Logs</h2>
    <ul class="logs">
{log_rows}
    </ul>
  </div>
</section>
</main>
</body>
</html>
"""

NOTICES_TEMPLATE = """    <div class="notices">
{notices}
    </div>"""

NOTICE_TEMPLATE = (
    '<p class="notice notice--{kind}" role="status"><span class="label">{word}</span>'
    "<span>{text}</span></p>"
)

LOG_ROW_TEMPLATE = """      <li>
        <span class="label">{label}</span>
{links}
      </li>"""

LOG_LINK_TEMPLATE = '        <a class="nav" href="/log?name={key}{suffix}.log">{kind} →</a>'

LOG_PAGE_TEMPLATE = """{head}
<main class="section">
  <div class="container">
    <p class="eyebrow">{kind} · Last {tail_lines} lines · <span class="file">{name}</span></p>
    <h2>{label}</h2>
    <pre>{content}</pre>
  </div>
</main>
</body>
</html>
"""

FIELD_TEMPLATE = """        <label>
          <span class="label">{label} · <span class="file">{filename}</span></span>
          <textarea name="{key}" placeholder="One URL per line" spellcheck="false">
{content}</textarea>
          <input type="hidden" name="{key}-version" value="{version}">{saved}
        </label>"""

# Below a list that was not saved, because the file changed in the meantime.
SAVED_LIST_TEMPLATE = """
          <span class="label saved">Saved now</span>
          <textarea readonly aria-label="{label}, saved now" spellcheck="false">
{content}</textarea>"""

PROFILE_OPTION_TEMPLATE = '<option value="{key}">{label}</option>'

CONFLICT_TEXT = (
    "{names} changed since you opened the page. Your text is still in the field, the saved list is "
    "below it: carry over what is missing, then save again."
)

# What the page says after a redirect: query flag -> (status, word, text).
REDIRECT_NOTICES = {
    "saved": ("positive", "Saved", "The lists are saved."),
    "downloading": ("positive", "Started", "Download started, the log shows its progress."),
    "busy": ("warning", "Busy", "Not started: a download is already running for this profile."),
    "invalid": ("negative", "Not started", "Enter one web address starting with http:// or https://."),
}

# A manual download takes one web address, nothing else: a value starting
# with "-" would reach yt-dlp as an option (--exec runs shell commands).
# Control characters are refused too: a NUL byte can't go on a command line.
URL_RE = re.compile(r"^https?://[^\s\x00-\x1f\x7f]+$", re.IGNORECASE)

# No sniffing a page into something else, no framing by other sites (a
# hidden button under someone else's page), no paths in the Referer.
# Host names a web site can't point at this server (DNS rebinding: a page
# whose own name suddenly resolves to the LAN address would otherwise count
# as same-origin and pass the cross-site check). IP addresses, localhost,
# single-label names such as "tower" and the local suffixes below can't be
# registered on the internet. Any other name, e.g. behind a reverse proxy,
# has to be listed in TDLD_ALLOWED_HOSTS.
LOCAL_SUFFIXES = (".local", ".lan", ".home.arpa", ".internal")
ALLOWED_HOSTS = {
    h.strip().lower().rstrip(".") for h in os.environ.get("TDLD_ALLOWED_HOSTS", "").split(",") if h.strip()
}

SECURITY_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    # Styles come only from /static/: no inline style, no script at all.
    "Content-Security-Policy": (
        "default-src 'self'; script-src 'none'; object-src 'none'; base-uri 'none'; "
        "form-action 'self'; frame-ancestors 'none'"
    ),
    "Referrer-Policy": "same-origin",
}


def same_origin(headers):
    """True unless a browser says the request comes from another site.

    The web UI has no login, so without this check any page open in the
    same browser could rewrite the lists or start downloads. Browsers send
    Sec-Fetch-Site (or, older ones, Origin); scripts such as curl send
    neither and pass.
    """
    site = headers.get("Sec-Fetch-Site", "")
    if site:
        return site in ("same-origin", "none")
    origin = headers.get("Origin", "")
    if not origin:
        return True
    netloc = urlsplit(origin).netloc.lower()
    hosts = {headers.get("Host", ""), headers.get("X-Forwarded-Host", "")}
    return netloc in {h.lower() for h in hosts if h}


def host_name(host):
    """The name part of a Host header, without port and brackets."""
    host = host.strip().lower()
    if host.startswith("["):
        return host[1:host.find("]")] if "]" in host else host[1:]
    if host.count(":") == 1:
        host = host.rsplit(":", 1)[0]
    return host.rstrip(".")


def host_allowed(host):
    name = host_name(host)
    if not name:
        # No Host header at all: an HTTP/1.0 script, never a browser.
        return True
    if name in ALLOWED_HOSTS or name == "localhost" or "." not in name or name.endswith(LOCAL_SUFFIXES):
        return True
    try:
        ipaddress.ip_address(name)
    except ValueError:
        return False
    return True


def list_path(key):
    return os.path.join(LISTS_DIR, f"{key}.list")


def read_list(key):
    path = list_path(key)
    if not os.path.exists(path):
        return ""
    # A byte that isn't UTF-8 (a comment saved by an old editor) is shown as a
    # replacement character; it must not keep the page from opening.
    with open(path, "r", encoding="utf-8", errors="replace") as f:
        return f.read()


def list_lines(content):
    """A list's lines as they are saved: no trailing blanks or blank lines at the end."""
    lines = [line.rstrip() for line in content.replace("\r\n", "\n").split("\n")]
    while lines and lines[-1] == "":
        lines.pop()
    return lines


def list_version(content):
    """Identifies a list's content, to notice a change since the page was opened."""
    return hashlib.sha256("\n".join(list_lines(content)).encode("utf-8")).hexdigest()


# One lock per list: the server is threaded, and two saves at once must not mix.
_list_locks = {key: threading.Lock() for key in LISTS}


def write_list(key, content, version=""):
    """Save a list. False if it changed since the page with this version was opened.

    Without a version (a script such as curl) the list is always written.
    """
    lines = list_lines(content)
    path = list_path(key)
    # Write a hidden temporary file next to the list and rename it over the
    # list: the download script and yt-dlp never see an empty or half-written
    # list, and a full disk or a crash leaves the old list in place.
    # Under the lock nothing else writes this name; 0o666 lets the umask
    # (UMASK) decide the mode of a new list.
    tmp = os.path.join(os.path.dirname(path), f".{key}.list.tmp")
    with _list_locks[key]:
        if version:
            sent = list_version(content)
            if sent == version:
                # Not edited on the page: whatever the file has now stays.
                return True
            if list_version(read_list(key)) not in (version, sent):
                return False
        try:
            fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o666)
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                for line in lines:
                    f.write(line + "\n")
                f.flush()
                os.fsync(f.fileno())
            try:
                os.chmod(tmp, os.stat(path).st_mode & 0o777)
            except FileNotFoundError:
                pass
            os.replace(tmp, path)
        finally:
            # Gone after a successful rename; left over only after a failure.
            with contextlib.suppress(FileNotFoundError):
                os.unlink(tmp)
    return True


def escape(s):
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def static_files():
    """Address -> (content, content type) for every file of the page's look,
    read once at start (about 120 KB).

    Only these addresses are served, so a path such as /static/../server.py
    never reaches the disk.
    """
    files = {}
    for folder, _, names in os.walk(STATIC_DIR):
        for name in names:
            content_type = STATIC_TYPES.get(os.path.splitext(name)[1])
            if content_type:
                full = os.path.join(folder, name)
                address = "/static/" + os.path.relpath(full, STATIC_DIR).replace(os.sep, "/")
                with open(full, "rb") as f:
                    files[address] = (f.read(), content_type)
    return files


STATIC_FILES = static_files()


def head(title, nav=""):
    """The top of every page: styles, header with the wordmark."""
    return HEAD_TEMPLATE.format(title=title, version=VERSION, nav=nav)


# The parts of the main page that never change, built once.
MAIN_HEAD = head("TDLD")
PROFILE_OPTIONS = "".join(PROFILE_OPTION_TEMPLATE.format(key=key, label=label) for key, label in LISTS.items())
LOG_ROWS = "\n".join(
    LOG_ROW_TEMPLATE.format(label=label, links="\n".join(
        LOG_LINK_TEMPLATE.format(key=key, suffix=suffix, kind=kind) for suffix, kind in LOG_KINDS
    ))
    for key, label in LISTS.items()
)


def stamp(message):
    """A log line: "[YYYY-MM-DD HH:MM:SS] [webui] message"."""
    return f"{time.strftime('[%Y-%m-%d %H:%M:%S]')} [webui] {message}"


def log(message):
    """One line in the container log.

    Flushed at once: under s6 stdout is a pipe, and buffered lines would show
    up late or be lost when the container stops.
    """
    print(stamp(message), flush=True)


def drop_overwritten(data):
    """Each line from its last carriage return on.

    yt-dlp and ffmpeg overwrite their progress line: on a terminal, what
    stands before the carriage return is gone. One at the very end belongs to
    the line ending (\\r\\n).
    """
    return b"\n".join(line[max(0, line.rfind(b"\r", 0, max(0, len(line) - 1))):] for line in data.split(b"\n"))


def read_log_tail(name):
    path = os.path.join(LOGS_DIR, name)
    try:
        # Only the end of the file is read, however large the log is. Without
        # the overwritten progress, or one download would fill the page and
        # push the errors before it off.
        with open(path, "rb") as f:
            pos = size = f.seek(0, os.SEEK_END)
            data = b""
            while pos > 0 and size - pos < LOG_TAIL_MAX_BYTES and data.count(b"\n") <= LOG_TAIL_LINES:
                step = min(pos, LOG_TAIL_BYTES)
                pos -= step
                f.seek(pos)
                data = drop_overwritten(f.read(step) + data)
    except FileNotFoundError:
        return "(no log yet)"
    lines = [line.removeprefix("\r") for line in data.decode("utf-8", errors="replace").split("\n")]
    if pos > 0 and len(lines) > 1:
        lines = lines[1:]  # the first line is cut off
    if lines[-1] == "":
        lines.pop()
    return "\n".join(lines[-LOG_TAIL_LINES:])


# Manual downloads that are running now, by profile.
_running = {}
# Also held while the status check takes a profile's lock for a moment to
# see whether it is free, so a download started in that moment isn't
# refused as busy.
_running_lock = threading.Lock()


def lock_path(profile):
    return os.path.join(LOCKS_DIR, f"{profile}.lock")


def try_lock(profile):
    """The profile's lock file, locked, or None if yt-dlp already runs on it."""
    os.makedirs(LOCKS_DIR, exist_ok=True)
    fd = os.open(lock_path(profile), os.O_RDWR | os.O_CREAT, 0o666)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        os.close(fd)
        return None
    return fd


def running_profiles():
    """Profiles with a download in progress: {profile: "manual" or "scheduled"}."""
    state = {}
    for profile in LISTS:
        with _running_lock:
            if profile in _running:
                state[profile] = "manual"
                continue
            fd = try_lock(profile)
            if fd is None:
                state[profile] = "scheduled"
            else:
                os.close(fd)
    return state


def _reap(profile, proc):
    code = proc.wait()
    with _running_lock:
        _running.pop(profile, None)
    log(f"manual download for {profile} finished with exit code {code}")


def start_download(profile, url):
    """Start yt-dlp for one link. False if one already runs on this profile.

    The lock is the one ytdl.sh takes for its scheduled run. The child
    inherits it and keeps it until it exits.
    """
    config_path = os.path.join(CONFIG_DIR, f"{profile}.config")
    log_path = os.path.join(LOGS_DIR, f"{profile}-manual.log")
    os.makedirs(LOGS_DIR, exist_ok=True)
    with _running_lock:
        lock_fd = try_lock(profile)
    if lock_fd is None:
        return False
    try:
        try:
            if os.path.getsize(log_path) > MANUAL_LOG_MAX_BYTES:
                os.replace(log_path, log_path + ".1")
        except FileNotFoundError:
            pass
        with open(log_path, "a") as logfile:
            logfile.write(stamp(f"Manual download requested: {url}") + "\n")
            logfile.flush()
            proc = subprocess.Popen(
                [
                    "bash", YTDLP_SH, config_path,
                    "--batch-file", "/dev/null",
                    # Everything after "--" is a URL, never an option.
                    "--",
                    url,
                ],
                stdout=logfile,
                stderr=subprocess.STDOUT,
                start_new_session=True,
                pass_fds=(lock_fd,),
            )
    finally:
        os.close(lock_fd)
    with _running_lock:
        _running[profile] = proc
    # Waiting for the process reaps it; no zombies stay behind.
    threading.Thread(target=_reap, args=(profile, proc), daemon=True).start()
    return True


class Handler(BaseHTTPRequestHandler):
    timeout = REQUEST_TIMEOUT

    def end_headers(self):
        for name, value in SECURITY_HEADERS.items():
            self.send_header(name, value)
        super().end_headers()

    def _render(self, flags, conflicts=None):
        """The main page. conflicts: {list: text that was sent but not saved}."""
        conflicts = conflicts or {}
        notices = [NOTICE_TEMPLATE.format(kind=kind, word=word, text=text)
                   for flag, (kind, word, text) in REDIRECT_NOTICES.items() if flag in flags]
        running = running_profiles()
        if running:
            names = ", ".join(f"{LISTS[key]} ({kind})" for key, kind in running.items())
            notices.append(NOTICE_TEMPLATE.format(
                kind="neutral", word="Running", text=f"Download running now: {names}."))
        if conflicts:
            names = ", ".join(LISTS[key] for key in conflicts)
            notices.append(NOTICE_TEMPLATE.format(
                kind="warning", word="Not saved", text=CONFLICT_TEXT.format(names=names)))
        fields = []
        for key, label in LISTS.items():
            content = read_list(key)
            saved = ""
            if key in conflicts:
                saved = SAVED_LIST_TEMPLATE.format(label=label, content=escape(content))
            fields.append(FIELD_TEMPLATE.format(
                label=label, filename=f"{key}.list", key=key, content=escape(conflicts.get(key, content)),
                version=list_version(content), saved=saved))
        return PAGE_TEMPLATE.format(
            head=MAIN_HEAD,
            notices=NOTICES_TEMPLATE.format(notices="\n".join(notices)) if notices else "",
            fields="\n".join(fields), profile_options=PROFILE_OPTIONS, log_rows=LOG_ROWS,
            tail_lines=LOG_TAIL_LINES,
        ).encode("utf-8")

    def _send(self, data, content_type="text/html; charset=utf-8", cache=None, status=200):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        if cache:
            self.send_header("Cache-Control", cache)
        self.end_headers()
        self.wfile.write(data)

    def _refuse(self, status, message):
        self.send_response(status)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.end_headers()
        self.wfile.write(message.encode("utf-8") + b"\n")

    def _fail(self, what, error):
        """500 with a short reason, for an error before anything was sent."""
        log(f"ERROR: could not {what}: {error}")
        self._refuse(500, f"could not {what}: {error.strerror or error}")

    def _host_ok(self):
        if host_allowed(self.headers.get("Host", "")):
            return True
        self._refuse(403, "unknown host name: add it to TDLD_ALLOWED_HOSTS")
        return False

    def do_GET(self):
        if not self._host_ok():
            return
        path = urlsplit(self.path)
        if path.path == "/log":
            self._handle_log_view(parse_qs(path.query))
            return

        if path.path.startswith("/static/"):
            static = STATIC_FILES.get(path.path)
            if static is None:
                self._refuse(404, "not found")
            else:
                self._send(*static, cache="max-age=86400")
            return
        flags = {flag for flag, values in parse_qs(path.query).items() if "1" in values}
        try:
            page = self._render(flags)
        except OSError as e:
            self._fail("show the page", e)
            return
        self._send(page)

    def _handle_log_view(self, query):
        name = query.get("name", [""])[0]
        if name not in LOG_FILES:
            self._refuse(404, "not found")
            return
        try:
            content = escape(read_log_tail(name))
        except OSError as e:
            self._fail("read the log", e)
            return
        label, kind = LOG_FILES[name]
        page = LOG_PAGE_TEMPLATE.format(
            head=head(f"{label} · {kind} log · TDLD", '<a class="nav" href="/">Back to the lists</a>'),
            kind=kind, label=label, name=name, content=content, tail_lines=LOG_TAIL_LINES,
        ).encode("utf-8")
        self._send(page)

    def do_POST(self):
        if not self._host_ok():
            return
        if not same_origin(self.headers):
            self._refuse(403, "cross-site request refused")
            return
        route = {
            "/save": (self._handle_save, "save the lists"),
            "/download": (self._handle_download, "start the download"),
        }.get(urlsplit(self.path).path)
        if route is None:
            self._refuse(404, "not found")
            return
        # A missing, negative or non-numeric length used to hang the request
        # thread or end in a traceback.
        # isdigit() also accepts characters such as "²", which int() rejects.
        raw_length = self.headers.get("Content-Length", "0").strip()
        if not re.fullmatch(r"[0-9]+", raw_length):
            self._refuse(400, "bad Content-Length")
            return
        length = int(raw_length)
        if length > MAX_BODY_SIZE:
            self._refuse(413, "request body too large")
            return
        try:
            raw_body = self.rfile.read(length)
        except OSError:
            # The client stalled (timeout) or went away: drop the connection.
            self.close_connection = True
            return
        if len(raw_body) < length:
            self._refuse(400, "request body shorter than Content-Length")
            return
        body = raw_body.decode("utf-8", errors="replace")
        data = parse_qs(body, keep_blank_values=True)

        # A full disk or a read-only /config: say so instead of dropping the
        # connection with a traceback.
        handler, what = route
        try:
            handler(data)
        except OSError as e:
            self._fail(what, e)

    def _handle_save(self, data):
        conflicts = {}
        for key in LISTS:
            if key in data:
                content = data[key][0]
                if not write_list(key, content, data.get(f"{key}-version", [""])[0]):
                    conflicts[key] = content
        if conflicts:
            self._send(self._render(set(), conflicts), status=409)
            return
        self.send_response(303)
        self.send_header("Location", "/?saved=1")
        self.end_headers()

    def _handle_download(self, data):
        url = data.get("url", [""])[0].strip()
        profile = data.get("profile", [""])[0].strip()
        if not URL_RE.match(url) or profile not in LISTS:
            self.send_response(303)
            self.send_header("Location", "/?invalid=1")
            self.end_headers()
            return
        started = start_download(profile, url)
        self.send_response(303)
        self.send_header("Location", "/?downloading=1" if started else "/?busy=1")
        self.end_headers()

    def log_message(self, format, *args):
        log(format % args)


if __name__ == "__main__":
    os.makedirs(LISTS_DIR, exist_ok=True)
    port = int(os.environ.get("WEBUI_PORT", "8083"))
    server = ThreadingHTTPServer(("0.0.0.0", port), Handler)
    log(f"listening on 0.0.0.0:{port}, editing lists in {LISTS_DIR}")
    server.serve_forever()
