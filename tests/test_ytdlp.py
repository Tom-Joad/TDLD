"""Tests for the yt-dlp wrapper (root/app/lib/ytdlp.sh), with a stand-in yt-dlp."""
import os
import subprocess
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
YTDLP_SH = os.path.join(HERE, "..", "root", "app", "lib", "ytdlp.sh")

# Prints its arguments, runs $DURING as a shell command and renews the
# cookies file it was given, as yt-dlp does when it ends.
FAKE = """#!/bin/bash
printf '%s\\n' "$@"
eval "${DURING:-}"
while [ $# -gt 0 ]; do
    if [ "$1" = --cookies ]; then echo renewed >> "$2"; fi
    shift
done
[ -z "${KILLED:-}" ] || kill -9 $$
exit "${CODE:-0}"
"""


class CookiesTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = tmp.name
        self.cookies = os.path.join(self.dir, "cookies.txt")
        self.config = os.path.join(self.dir, "channels.config")
        self.write(self.cookies, "session 1\n")
        self.write(self.config, f'--verbose\n--cookies "{self.cookies}"\n--js-runtimes quickjs')
        os.mkdir(os.path.join(self.dir, "bin"))
        fake = os.path.join(self.dir, "bin", "yt-dlp")
        self.write(fake, FAKE)
        os.chmod(fake, 0o755)

    @staticmethod
    def write(path, content):
        with open(path, "w") as f:
            f.write(content)

    @staticmethod
    def read(path):
        with open(path) as f:
            return f.read()

    def run_wrapper(self, *args, **env):
        path = os.path.join(self.dir, "bin") + os.pathsep + os.environ["PATH"]
        result = subprocess.run(["bash", YTDLP_SH, self.config, *args], capture_output=True, text=True,
                                env={**os.environ, "PATH": path, **env})
        self.args = result.stdout.splitlines()
        if "--cookies" in self.args:
            copy = self.args[self.args.index("--cookies") + 1]
            self.assertNotEqual(copy, self.cookies)
            self.assertFalse(os.path.exists(os.path.dirname(copy)), "copy left behind")
        return result

    def test_renewed_cookies_are_written_back(self):
        os.chmod(self.cookies, 0o640)
        self.run_wrapper()
        self.assertEqual(self.read(self.cookies), "session 1\nrenewed\n")
        self.assertEqual(os.stat(self.cookies).st_mode & 0o777, 0o640)
        self.assertEqual(sorted(os.listdir(self.dir)), ["bin", "channels.config", "cookies.txt"])

    def test_a_file_replaced_during_the_run_is_kept(self):
        result = self.run_wrapper(DURING=f"echo session 2 > '{self.cookies}'")
        self.assertEqual(self.read(self.cookies), "session 2\n")
        self.assertIn("the new file is kept", result.stdout)

    def test_a_killed_run_writes_nothing_back(self):
        self.assertEqual(self.run_wrapper(KILLED="1").returncode, 137)
        self.assertEqual(self.read(self.cookies), "session 1\n")

    def test_arguments_and_exit_code_are_passed_on(self):
        result = self.run_wrapper("--batch-file", "/dev/null", "--", "https://example.com/a b", CODE="3")
        self.assertEqual(result.returncode, 3)
        self.assertEqual(self.args[:3], ["--config-locations", self.config, "--cookies"])
        self.assertEqual(self.args[4:8], ["--batch-file", "/dev/null", "--", "https://example.com/a b"])

    def test_a_config_without_cookies_runs_as_it_is(self):
        for line in ("", '# --cookies "x"', '--cookies "/nowhere/cookies.txt"', '--cookies-from-browser "firefox"'):
            self.write(self.config, f"--verbose\n{line}\n")
            self.run_wrapper()
            self.assertEqual(self.args, ["--config-locations", self.config], line)

    def test_a_symlink_stays_a_symlink(self):
        target = os.path.join(self.dir, "real.txt")
        os.rename(self.cookies, target)
        os.symlink(target, self.cookies)
        self.run_wrapper()
        self.assertTrue(os.path.islink(self.cookies))
        self.assertEqual(self.read(target), "session 1\nrenewed\n")


if __name__ == "__main__":
    unittest.main()
