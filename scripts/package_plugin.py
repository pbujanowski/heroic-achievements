import os
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

ROOT = Path(__file__).resolve().parents[1]
PLUGIN_NAME = "heroic-gog-achievements"
OUTPUT_DIR = ROOT / "out"
ARCHIVE_PATH = OUTPUT_DIR / f"{PLUGIN_NAME}.zip"
STAGING_ARCHIVE_PATH = OUTPUT_DIR / f"{PLUGIN_NAME}.zip.tmp"
ROOT_FILES = ("main.py", "plugin.json", "package.json", "README.md", "LICENSE")
ZIP_COMPRESSION_LEVEL = 9


def main() -> None:
    dist_dir = ROOT / "dist"
    backend_dir = ROOT / "py_modules" / "plugin_backend"
    icon_path = ROOT / "assets" / "icon.png"

    for relative_path in ROOT_FILES:
        if not (ROOT / relative_path).is_file():
            raise FileNotFoundError(f"Required package file not found: {relative_path}")
    if not dist_dir.is_dir():
        raise FileNotFoundError(f"Build output directory not found: {dist_dir}")
    if not backend_dir.is_dir():
        raise FileNotFoundError(f"Backend directory not found: {backend_dir}")
    if not icon_path.is_file():
        raise FileNotFoundError(f"Plugin icon not found: {icon_path}")

    backend_files = sorted(backend_dir.glob("*.py"))
    if not backend_files:
        raise FileNotFoundError(f"No Python modules found in {backend_dir}")

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    try:
        with ZipFile(
            STAGING_ARCHIVE_PATH,
            "w",
            compression=ZIP_DEFLATED,
            compresslevel=ZIP_COMPRESSION_LEVEL,
        ) as plugin_zip:
            for relative_path in ROOT_FILES:
                plugin_zip.write(
                    ROOT / relative_path,
                    arcname=f"{PLUGIN_NAME}/{relative_path}",
                )

            plugin_zip.write(
                icon_path,
                arcname=f"{PLUGIN_NAME}/assets/icon.png",
            )

            for file_path in sorted(
                path for path in dist_dir.rglob("*") if path.is_file()
            ):
                archive_path = Path("dist") / file_path.relative_to(dist_dir)
                plugin_zip.write(
                    file_path,
                    arcname=f"{PLUGIN_NAME}/{archive_path.as_posix()}",
                )

            for file_path in backend_files:
                plugin_zip.write(
                    file_path,
                    arcname=f"{PLUGIN_NAME}/py_modules/plugin_backend/{file_path.name}",
                )

        os.replace(STAGING_ARCHIVE_PATH, ARCHIVE_PATH)
    finally:
        STAGING_ARCHIVE_PATH.unlink(missing_ok=True)

    print(f"Created {ARCHIVE_PATH.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
