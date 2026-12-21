import re
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile

import build_portable
from package_notices import ROOT, NOTICES, copy_notices


class PackageNoticesTests(unittest.TestCase):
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
