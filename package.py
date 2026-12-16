"""Build an identical, explicitly allowlisted release from any clean checkout."""

import hashlib
from pathlib import Path
from zipfile import ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parent
MEMBERS = (
    "aegis/__init__.py",
    "aegis/__main__.py",
    "aegis/engine.py",
    "aegis/evidence.py",
    "aegis/repairs.py",
    "aegis/report.py",
    "aegis/review.py",
    "aegis/report.js",
    "aegis/report.css",
    "fixtures/__init__.py",
    "fixtures/harbor.json",
    "fixtures/relay.json",
)


def build(output):
    with ZipFile(output, "x") as archive:
        archive.writestr(
            ZipInfo("__main__.py"), "from aegis.__main__ import main\nraise SystemExit(main())\n"
        )
        for member in MEMBERS:
            path = ROOT / member
            if not path.is_file() or path.is_symlink():
                raise ValueError("Expected a regular release file")
            archive.writestr(ZipInfo(member), path.read_bytes())
    return hashlib.sha256(output.read_bytes()).hexdigest()


if __name__ == "__main__":
    destination = ROOT / "build" / "aegis.pyz"
    destination.parent.mkdir(exist_ok=True)
    print(build(destination), destination.name)
