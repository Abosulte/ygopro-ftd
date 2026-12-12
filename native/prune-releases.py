"""Prune releases while deploy-source holds both the build and state locks."""
import re
import shutil
import sys
from pathlib import Path

root = Path(sys.argv[1]).resolve()
keep = int(sys.argv[2])
protected = {(root / name).resolve() for name in ("current", "running")}
if sys.argv[3]:
    protected.add(Path(sys.argv[3]).resolve())
if (root / "previous").is_file():
    protected.add(Path((root / "previous").read_text().strip()).resolve())

releases = [
    p for p in root.iterdir() if not p.is_symlink() and p.is_dir()
    and re.fullmatch(r"release-[A-Za-z0-9]{8}", p.name)
]
completed = [p for p in releases if (p / "upstream.lock").is_file()]
completed.sort(key=lambda p: (p / "upstream.lock").stat().st_mtime_ns, reverse=True)
protected.update(completed[:keep])
for release in releases:
    if release not in protected:
        shutil.rmtree(release)
