"""Stage the license texts alongside the native desktop app."""
from pathlib import Path
import shutil
import subprocess
import sys
import sysconfig

ROOT = Path(__file__).resolve().parents[1]
NOTICES = ("LICENSE", "COPYING.GPL", "THIRD_PARTY_NOTICES.md")


def copy_notices(target: Path) -> None:
    """Include the notice index and every local license it references."""
    for name in NOTICES:
        shutil.copyfile(ROOT / name, target / name)
    shutil.copytree(ROOT / "licenses", target / "licenses", dirs_exist_ok=True)


def linux_package(name: str, multiarch: str) -> str:
    # Runners can have both 32- and 64-bit libraries with the same filename.
    suffix = f"/{multiarch}/{name}"
    owners = subprocess.check_output(["dpkg-query", "-S", "*" + suffix], text=True)
    packages = {line.split(": ")[0] for line in owners.splitlines() if line.endswith(suffix)}
    if len(packages) != 1:
        raise ValueError(f"Cannot establish one package for {suffix}: {sorted(packages)}")
    return packages.pop()


def linux_notices(bundle: Path) -> None:
    """Collect distribution notices for the libraries PyInstaller actually copied."""
    libraries = bundle / "OpenMobileController" / "_internal"
    names = sorted(p.name for p in libraries.glob("lib*.so*") if not p.name.startswith("libpython"))
    if not names:
        raise ValueError("No packaged Linux libraries found")
    target = bundle / "licenses" / "linux"
    target.mkdir()
    inventory = []
    multiarch = sysconfig.get_config_var("MULTIARCH")
    if not multiarch:
        raise ValueError("Python did not report a Linux multiarch directory")
    for name in names:
        package = linux_package(name, multiarch)
        version = subprocess.check_output(["dpkg-query", "-W", "-f=${Version}", package], text=True)
        stem = package.split(":")[0]
        copyright_file = Path("/usr/share/doc") / stem / "copyright"
        shutil.copyfile(copyright_file, target / (stem + ".txt"))
        inventory.append(f"{name}\t{package}\t{version}")
    (target / "inventory.tsv").write_text("\n".join(inventory) + "\n", encoding="utf-8")
    # Debian copyright files may refer to standard texts by absolute path.
    shutil.copytree("/usr/share/common-licenses", target / "common-licenses")


if __name__ == "__main__":
    bundle = Path(sys.argv[1])
    copy_notices(bundle)
    for parent in (Path(sys.base_prefix), Path(sysconfig.get_path("stdlib"))):
        source = parent / "LICENSE.txt"
        if source.is_file() and "PYTHON SOFTWARE FOUNDATION" in source.read_text(encoding="utf-8"):
            shutil.copyfile(source, bundle / "licenses" / "Python-runtime.txt")
            break
    if sys.platform == "linux":
        linux_notices(bundle)
