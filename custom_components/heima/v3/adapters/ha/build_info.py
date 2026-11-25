"""Package identity captured at load and checked only by the Info slow path."""

import hashlib
import json
import re
from dataclasses import dataclass
from pathlib import Path

_BUNDLE_ID = re.compile(rb"HEIMA_BUNDLE_ID:([0-9a-f]{16})")


def package_fingerprint(package: Path) -> str:
    """Hash relative names and content, independently of install location or cache files."""
    digest = hashlib.sha256()
    for path in sorted(package.rglob("*")):
        if not path.is_file() or any(part == "__pycache__" for part in path.parts):
            continue
        if path.suffix in (".pyc", ".pyo") or path.name == ".DS_Store":
            continue
        relative = path.relative_to(package).as_posix().encode()
        digest.update(len(relative).to_bytes(4, "big"))
        digest.update(relative)
        content = path.read_bytes()
        digest.update(len(content).to_bytes(8, "big"))
        digest.update(content)
    return digest.hexdigest()


@dataclass(frozen=True, slots=True)
class BuildIdentity:
    package: Path
    build_fingerprint: str
    panel_bundle_id: str | None
    source_revision: str | None
    core_version: str | None

    def restart_required(self) -> bool:
        return package_fingerprint(self.package) != self.build_fingerprint


def load_build_identity(package: Path) -> BuildIdentity:
    bundle = package / "frontend" / "heima-panel-v3.js"
    match = _BUNDLE_ID.search(bundle.read_bytes()) if bundle.is_file() else None
    bundle_id = match.group(1).decode() if match else None
    source_revision = None
    record = package / "frontend" / "build-record.json"
    if record.is_file():
        data = json.loads(record.read_text(encoding="utf-8"))
        if data.get("panel_bundle_id") == bundle_id:
            source_revision = data.get("source_revision")
    try:
        core_version = json.loads((package / "manifest.json").read_text(encoding="utf-8"))[
            "version"
        ]
    except OSError, ValueError, KeyError:
        core_version = None
    return BuildIdentity(
        package, package_fingerprint(package), bundle_id, source_revision, core_version
    )
