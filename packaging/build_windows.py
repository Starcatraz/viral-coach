"""Build in an isolated output folder. Requires the packages in windows.txt and NSIS."""

import argparse
import shutil
import subprocess
import sys
from importlib.metadata import distribution
from pathlib import Path

from PIL import Image, ImageDraw

SOURCE = Path(__file__).resolve().parents[1]


def icon(path):
    img = Image.new("RGBA", (512, 512))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((8, 8, 504, 504), radius=118, fill="#0e0f18")
    d.arc((70, 70, 442, 442), start=9, end=351, fill="#f7c557", width=26)
    d.polygon(((208, 158), (208, 354), (356, 256)), fill="#f7c557")
    d.ellipse((411, 234, 455, 278), fill="#b9a0e8")
    img.save(path, sizes=[(n, n) for n in (16, 24, 32, 48, 64, 128, 256)])


def licenses(destination):
    base = Path(sys.base_prefix)
    destination.mkdir(exist_ok=True)
    shutil.copyfile(SOURCE / "LICENSE", destination / "Viral-Coach.txt")
    shutil.copyfile(base / "LICENSE.txt", destination / "Python.txt")
    shutil.copyfile(base / "tcl/tk8.6/license.terms", destination / "Tk.txt")
    for pkg in ("Pillow", "tzdata", "PyInstaller"):
        dist = distribution(pkg)
        for f in dist.files:
            if "license" in f.name.lower() or "copying" in f.name.lower():
                shutil.copyfile(dist.locate_file(f), destination / (pkg + "-" + f.name))


def main():
    p = argparse.ArgumentParser()
    p.add_argument("out", type=Path)
    p.add_argument("makensis", type=Path)
    args = p.parse_args()
    folder = args.out.resolve()
    folder.mkdir(parents=True, exist_ok=True)
    icon(folder / "coach.ico")
    resources = []
    for item in ("settings.toml", "channels.toml", "README.md", "AI-INSTRUCTIONS.md", "PRIVACY.md"):
        resources += ["--add-data", str(SOURCE / item) + ";."]
    subprocess.run(
        [
            sys.executable,
            "-m",
            "PyInstaller",
            "--log-level",
            "WARN",
            "--noconfirm",
            "--windowed",
            "--onedir",
            "--noupx",
            "--name",
            "Viral Coach",
            "--icon",
            "coach.ico",
            "--add-data",
            "coach.ico;.",
            "--collect-data",
            "tzdata",
            *resources,
            str(SOURCE / "desktop.py"),
        ],
        cwd=folder,
        check=True,
    )
    root = folder / "dist" / "Viral Coach"
    licenses(root / "Licenses")
    paths = sorted(root.rglob("*"), key=lambda f: len(f.parts), reverse=True)
    with (folder / "filelist.nsh").open("w", encoding="utf-8-sig") as f:
        for file in paths:
            name = str(file.relative_to(root))
            if '"' in name or "$" in name:
                raise ValueError(name)
            command = "RMDir" if file.is_dir() else "Delete"
            print(f'{command} "$INSTDIR\\{name}"', file=f)
    shutil.copyfile(SOURCE / "packaging/windows.nsi", folder / "windows.nsi")
    subprocess.run([args.makensis.resolve(), "/V2", "windows.nsi"], cwd=folder, check=True)


if __name__ == "__main__":
    main()
