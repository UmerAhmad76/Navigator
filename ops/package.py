"""Create a source-only archive from an explicit allowlist."""
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED
import hashlib

root = Path(__file__).resolve().parent.parent
paths = set()
for item in [
    ".github/workflows", ".coveragerc", ".dockerignore", ".gitignore",
    ".env.example", "agent", "docs", "migrations", "ops", "portal", "tests",
    "web/src", "web/index.html", "web/package.json", "web/package-lock.json",
    "web/tsconfig.json", "web/postcss.config.js", "Dockerfile", "Makefile",
    "alembic.ini", "compose.yaml", "requirements.txt", "setup.sh",
    "DESIGN.md", "PRODUCT.md", "README.md", "START-HERE.md",
]:
    source = root / item
    if not source.exists():
        raise FileNotFoundError(source)
    for path in source.rglob("*") if source.is_dir() else [source]:
        if not path.is_file() or "__pycache__" in path.parts or path.is_symlink():
            continue
        if path.name.startswith(".env") and path.name != ".env.example":
            raise RuntimeError(path)
        if path.suffix in {".dump", ".joblib", ".candidates", ".pyc", ".log", ".pem", ".key"}:
            raise RuntimeError(path)
        paths.add(path.relative_to(root))
out = root / "Navigator.zip"
with ZipFile(out, "w", ZIP_DEFLATED, compresslevel=9) as archive:
    for path in sorted(paths):
        archive.write(root / path, Path("Navigator") / path)
with ZipFile(out) as archive:
    assert archive.testzip() is None
    assert len(archive.namelist()) == len(paths)
    assert "Navigator/.env" not in archive.namelist()
print(len(paths), "files", hashlib.sha256(out.read_bytes()).hexdigest(), out)
