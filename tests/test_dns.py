"""tdld_dns: lookups that survive NXDOMAIN for one address family (musl)."""
import importlib.util
import os
import socket
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
MODULE_PY = os.path.join(HERE, "..", "root", "usr", "local", "lib", "tdld", "python", "tdld_dns.py")

V4 = [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("10.0.0.5", 443))]
V6 = [(socket.AF_INET6, socket.SOCK_STREAM, 6, "", ("fd00::5", 443, 0, 0))]
NONAME = socket.gaierror(socket.EAI_NONAME, "Name does not resolve")


def load():
    spec = importlib.util.spec_from_file_location("tdld_dns", MODULE_PY)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class DnsFallbackTest(unittest.TestCase):
    def setUp(self):
        self.addCleanup(setattr, socket, "getaddrinfo", socket.getaddrinfo)
        self.dns = load()
        self.calls = []

    def answer(self, answers):
        def fake(host, port, family=0, type=0, proto=0, flags=0):
            self.calls.append(family)
            result = answers[family]
            if isinstance(result, Exception):
                raise result
            return result

        patcher = mock.patch.object(self.dns, "_original", fake)
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_nxdomain_for_ipv6_falls_back_to_ipv4(self):
        # Cloudflare Gateway override: A answers, AAAA says NXDOMAIN, musl fails AF_UNSPEC.
        self.answer({socket.AF_UNSPEC: NONAME, socket.AF_INET: V4, socket.AF_INET6: NONAME})
        self.assertEqual(self.dns.getaddrinfo("media.example", 443), V4)
        self.assertEqual(self.calls, [socket.AF_UNSPEC, socket.AF_INET])

    def test_ipv6_only_name_falls_back_to_ipv6(self):
        self.answer({socket.AF_UNSPEC: NONAME, socket.AF_INET: NONAME, socket.AF_INET6: V6})
        self.assertEqual(self.dns.getaddrinfo("v6.example", 443), V6)

    def test_unknown_name_still_fails_with_the_first_error(self):
        self.answer({socket.AF_UNSPEC: NONAME, socket.AF_INET: NONAME, socket.AF_INET6: NONAME})
        with self.assertRaises(socket.gaierror) as caught:
            self.dns.getaddrinfo("nowhere.example", 443)
        self.assertIs(caught.exception, NONAME)

    def test_other_errors_and_explicit_families_are_untouched(self):
        again = socket.gaierror(socket.EAI_AGAIN, "Try again")
        self.answer({socket.AF_UNSPEC: again, socket.AF_INET: NONAME})
        with self.assertRaises(socket.gaierror):
            self.dns.getaddrinfo("busy.example", 443)
        with self.assertRaises(socket.gaierror):
            self.dns.getaddrinfo("v4.example", 443, socket.AF_INET)
        self.assertEqual(self.calls, [socket.AF_UNSPEC, socket.AF_INET])

    def test_loading_installs_it_once(self):
        load()
        self.assertTrue(socket.getaddrinfo.__module__ == "tdld_dns")
        self.assertFalse(hasattr(socket.getaddrinfo.original, "original"))


if __name__ == "__main__":
    unittest.main()
