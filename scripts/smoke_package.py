import importlib
import logging
import sys
import tempfile
import types
import zipfile
from pathlib import Path, PurePosixPath

ROOT = Path(__file__).resolve().parents[1]
PLUGIN_NAME = "heroic-gog-achievements"
ARCHIVE = ROOT / "out" / f"{PLUGIN_NAME}.zip"
REQUIRED_ENTRIES = {
    f"{PLUGIN_NAME}/main.py",
    f"{PLUGIN_NAME}/plugin.json",
    f"{PLUGIN_NAME}/package.json",
    f"{PLUGIN_NAME}/README.md",
    f"{PLUGIN_NAME}/LICENSE",
    f"{PLUGIN_NAME}/assets/icon.png",
    f"{PLUGIN_NAME}/dist/index.js",
    f"{PLUGIN_NAME}/py_modules/plugin_backend/__init__.py",
    f"{PLUGIN_NAME}/py_modules/plugin_backend/comet.py",
    f"{PLUGIN_NAME}/py_modules/plugin_backend/gog_api.py",
    f"{PLUGIN_NAME}/py_modules/plugin_backend/models.py",
    f"{PLUGIN_NAME}/py_modules/plugin_backend/plugin.py",
}


def main() -> None:
    if not ARCHIVE.is_file():
        raise SystemExit("Plugin archive not found; run `pnpm run package` first.")

    with zipfile.ZipFile(ARCHIVE) as plugin_zip:
        entries = set(plugin_zip.namelist())
        missing_entries = REQUIRED_ENTRIES - entries
        if missing_entries:
            raise SystemExit(f"Archive is missing entries: {sorted(missing_entries)}")

        unsafe_entries = [
            name
            for name in entries
            if PurePosixPath(name).is_absolute() or ".." in PurePosixPath(name).parts
        ]
        if unsafe_entries:
            raise SystemExit(f"Archive contains unsafe paths: {sorted(unsafe_entries)}")

        with tempfile.TemporaryDirectory() as temp_dir:
            plugin_zip.extractall(temp_dir)
            plugin_path = Path(temp_dir) / PLUGIN_NAME
            sys.path[:0] = [str(plugin_path), str(plugin_path / "py_modules")]
            decky_stub = types.ModuleType("decky")
            setattr(decky_stub, "logger", logging.getLogger("package-smoke"))
            sys.modules["decky"] = decky_stub
            plugin_module = importlib.import_module("main")

    plugin_class = getattr(plugin_module, "Plugin", None)
    if getattr(plugin_class, "__module__", None) != "plugin_backend.plugin":
        raise AssertionError("The archive entry point does not export Plugin.")

    print("Plugin archive layout and Decky entry-point import passed.")


if __name__ == "__main__":
    main()
