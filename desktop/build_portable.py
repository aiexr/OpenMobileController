"""Build dependency-free Python archives for the receiver and monitor."""
import argparse
from pathlib import Path
import shutil
import tempfile
import zipapp

from package_notices import copy_notices


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path("dist"))
    args = parser.parse_args()
    source = Path(__file__).resolve().parent
    args.output.mkdir(parents=True, exist_ok=True)
    for title, entry, modules in (
        ("open-mobile-controller", "open_controller", ("open_controller.py", "tablet_filters.py")),
        ("open-mobile-controller-monitor", "open_controller_gui",
         ("open_controller.py", "tablet_filters.py", "air_bar.py", "orbit.py", "display_area.py", "open_controller_gamepad.py",
          "rhythm_profile.py", "otd_profile.py", "open_controller_gui.py")),
    ):
        with tempfile.TemporaryDirectory() as temp:
            staging = Path(temp)
            copy_notices(staging)
            for module in modules:
                shutil.copyfile(source / module, staging / module)
            artifact = args.output / f"{title}.pyz"
            (staging / "__main__.py").write_text(
                f"from {entry} import main\nraise SystemExit(main())\n", encoding="utf-8"
            )
            zipapp.create_archive(staging, artifact, interpreter="/usr/bin/env python3")
            print(artifact)


if __name__ == "__main__":
    main()
