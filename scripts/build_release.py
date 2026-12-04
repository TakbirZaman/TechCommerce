"""
Build a clean commercial release archive for TechCommerce.

Excludes secrets, machine state and build artifacts. Fails loudly if anything
suspicious (an .env file, a database, node_modules, .git) would be packaged.

Usage:
    python scripts/build_release.py                 # writes dist/TechCommerce-<version>.zip
    python scripts/build_release.py --version 1.0.1
    python scripts/build_release.py --out D:/releases
"""
from __future__ import annotations

import argparse
import re
import sys
import zipfile
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]

# Files and directories that must never enter a release archive.
EXCLUDE_DIR_NAMES = {
    ".git",
    ".github",
    ".venv",
    "venv",
    "node_modules",
    ".next",
    "out",
    "__pycache__",
    ".pytest_cache",
    ".ruff_cache",
    ".mypy_cache",
    ".scrape_cache",
    ".vercel",
    ".idea",
    ".vscode",
    "dist",
}

EXCLUDE_FILE_NAMES = {
    "techcommerce.db",
    "test.db",
    ".env",
    ".env.local",
    "package-lock.json.bak",
    "tsconfig.tsbuildinfo",
    ".DS_Store",
    "Thumbs.db",
    "Procfile",
}

EXCLUDE_SUFFIXES = (
    ".pyc",
    ".pyo",
    ".db",
    ".sql",
    ".dump",
    ".log",
    ".sqlite",
    ".sqlite3",
    ".zip",
)

# Always include, even though they live in an excluded-looking directory name.
ALWAYS_INCLUDE = {
    "frontend/package-lock.json",
}

# Runtime uploads: keep only the shipped category placeholder art. User uploads
# and generated invoice PDFs are runtime state, not part of the product.
UPLOADS_KEEP_PATTERN = re.compile(r"^uploads/products/(cat-[a-z0-9-]+\.svg|catalog/[0-9a-f]{20}\.webp)$")

# Needed to run; must be present or the build aborts.
REQUIRED = [
    "main.py",
    "core/database.py",
    "requirements.txt",
    ".env.example",
    "README.md",
    "CHANGELOG.md",
    "LICENSE",
    "docker-compose.yml",
    "Dockerfile",
    "alembic.ini",
    "pyproject.toml",
    "pytest.ini",
    "docs/commercial/INSTALLATION.md",
    "docs/commercial/DEPLOYMENT.md",
    "docs/commercial/USER-MANUAL.md",
    "docs/commercial/FAQ.md",
    "frontend/package.json",
    "frontend/src/lib/api.ts",
    "scripts/seed.py",
    "scripts/seed_real_catalog.py",
    "data/catalog.json",
    "data/legacy_demo_skus.json",
]

# A packaged file matching these is a hard failure.
SECRET_PATTERNS = [
    re.compile(r"(^|/)\.env$"),
    re.compile(r"(^|/)\.env\.local$"),
]


def detect_version() -> str:
    changelog = (PROJECT_ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
    match = re.search(r"^## \[(\d+\.\d+\.\d+)\]", changelog, re.MULTILINE)
    return match.group(1) if match else "0.0.0"


def should_include(rel: Path) -> bool:
    posix = rel.as_posix()
    if posix in ALWAYS_INCLUDE:
        return True
    if rel.name in EXCLUDE_FILE_NAMES:
        return False
    if rel.suffix.lower() in EXCLUDE_SUFFIXES:
        return False
    for part in rel.parts[:-1]:
        if part in EXCLUDE_DIR_NAMES:
            return False
    if rel.name in EXCLUDE_DIR_NAMES:
        return False
    # Runtime uploads: only the shipped category placeholder SVGs.
    if posix.startswith("uploads/") and not UPLOADS_KEEP_PATTERN.search(posix):
        return False
    return True


def collect_files() -> list[Path]:
    files: list[Path] = []
    for path in PROJECT_ROOT.rglob("*"):
        if not path.is_file():
            continue
        rel = path.relative_to(PROJECT_ROOT)
        if should_include(rel):
            files.append(rel)
    return sorted(files)


def main() -> int:
    parser = argparse.ArgumentParser(description="Build the TechCommerce release ZIP")
    parser.add_argument("--version", default=None, help="Override the version taken from CHANGELOG.md")
    parser.add_argument("--out", default=str(PROJECT_ROOT / "dist"), help="Output directory")
    parser.add_argument("--name", default="TechCommerce", help="Archive base name")
    args = parser.parse_args()

    version = args.version or detect_version()

    missing = [rel for rel in REQUIRED if not (PROJECT_ROOT / rel).is_file()]
    if missing:
        print("[FAIL] Required files missing from the package:")
        for rel in missing:
            print(f"       - {rel}")
        return 1

    files = collect_files()
    if not files:
        print("[FAIL] No files selected — refusing to build an empty archive.")
        return 1

    leaks = [f for f in files if any(p.search(f.as_posix()) for p in SECRET_PATTERNS)]
    if leaks:
        print("[FAIL] Secret-bearing files would be packaged:")
        for rel in leaks:
            print(f"       - {rel}")
        return 1

    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    archive_path = out_dir / f"{args.name}-{version}.zip"
    root_prefix = f"{args.name}-{version}"

    with zipfile.ZipFile(archive_path, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as zf:
        for rel in files:
            zf.write(PROJECT_ROOT / rel, f"{root_prefix}/{rel.as_posix()}")

    size_mb = archive_path.stat().st_size / (1024 * 1024)
    print(f"[OK] {archive_path}")
    print(f"     {len(files)} files, {size_mb:.2f} MB")

    # Post-write guard: re-read the archive and confirm no excluded entry slipped in.
    with zipfile.ZipFile(archive_path) as zf:
        names = zf.namelist()
    bad = [
        n for n in names
        if any(part in EXCLUDE_DIR_NAMES for part in Path(n).parts)
        or Path(n).suffix.lower() in EXCLUDE_SUFFIXES
    ]
    if bad:
        print("[FAIL] Archive contains excluded entries:")
        for n in bad[:20]:
            print(f"       - {n}")
        return 1

    print(f"[OK] archive verified: {len(names)} entries, no excluded paths")
    return 0


if __name__ == "__main__":
    sys.exit(main())