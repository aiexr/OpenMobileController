import re
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile

import build_portable
from package_notices import ROOT, NOTICES, copy_notices, linux_package


class PackageNoticesTests(unittest.TestCase):
    def test_linux_notices_select_host_architecture(self):
        owners = ("lib32z1: /usr/lib32/libz.so.1\n"
                  "zlib1g:amd64: /lib/x86_64-linux-gnu/libz.so.1\n")
        with patch("package_notices.subprocess.check_output", return_value=owners):
            self.assertEqual(linux_package("libz.so.1", "x86_64-linux-gnu"), "zlib1g:amd64")
            with self.assertRaises(ValueError):
                linux_package("libz.so.1", "aarch64-linux-gnu")

    def test_index_and_portable_packages_have_all_texts(self):
        index = (ROOT / "THIRD_PARTY_NOTICES.md").read_text(encoding="utf-8")
        linked = set(re.findall(r"\]\((licenses/[^)]+)\)", index))
        self.assertTrue({"licenses/evdev.txt", "licenses/Python.txt", "licenses/Tcl.txt",
                         "licenses/Tk.txt", "licenses/OpenSSL.txt"} <= linked)
        self.assertEqual(linked, {"licenses/" + p.name for p in (ROOT / "licenses").glob("*.txt")})
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp)
            copy_notices(target)
            with patch("sys.argv", ["build_portable.py", "--output", tmp]):
                build_portable.main()
            packages = list(target.glob("*.pyz"))
            self.assertEqual(len(packages), 2)
            for package in packages:
                with ZipFile(package) as archive:
                    for path in (*NOTICES, *linked):
                        expected = (ROOT / path).read_bytes()
                        self.assertTrue(expected.strip())
                        self.assertEqual((target / path).read_bytes(), expected)
                        self.assertEqual(archive.read(path), expected)
