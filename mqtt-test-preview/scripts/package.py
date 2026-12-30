"""Build the source-only zip from the preview root."""
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

root = Path(__file__).resolve().parents[1]
excluded = {".runtime", ".venv", ".git", ".env", "node_modules", "secrets.h",
            ".ruff_cache", ".pytest_cache", "__pycache__", ".expo", "android", "ios", "dist", ".env.local"}
with ZipFile(root.parent/"mqtt-test-preview.zip", "w", ZIP_DEFLATED) as out:
    for folder, dirs, files in root.walk():
        dirs[:] = sorted(set(dirs)-excluded)
        for name in sorted(set(files)-excluded):
            path = folder/name
            if path.is_symlink() or path.suffix in (".pyc", ".log", ".zip"):
                continue
            out.write(path, Path("mqtt-test-preview") / path.relative_to(root))
