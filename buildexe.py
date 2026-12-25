"""Stage the EDCA runtime as an unfrozen deployment and archive it.

This replaces the Nuitka build. EDCA now ships the way it runs: a plain
interpreter, the runtime dependencies as they come from their wheels and the
application as readable Python. Nothing is compiled.

The reason is measured rather than theoretical. Malwarebytes' heuristic
quarantined the Nuitka-compiled program on sight, wherever it sat, under
Malware.AI.1329201734; the identical application shipped unfrozen scanned clean
across 6,399 files. An application that a security product deletes cannot be
given to anybody; a workaround that asks every user to add an exclusion is not a
product.

The front end is built here, first, because this is the script that copies it
into the archive. It used to be built by buildinstaller.py, which runs after
the archive is sealed, so every release carried the front end of the build
before it.

Produces:

- build/runtime/               the staged deployment tree
- dist-runtime/edca-runtime.zip the same tree as one archive, which is what the
                                setup program embeds and extracts

Nuitka strips loose executables and .py files out of an included data
directory, so the tree travels as an archive rather than as files.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent

APP_SHORT_NAME = "EDColonisationAsst"
LAUNCH_SCRIPT_NAME = "edca_launch.py"
RUNTIME_ARCHIVE_NAME = "edca-runtime.zip"

BUILD_DIR = PROJECT_ROOT / "build"
RUNTIME_DIR = BUILD_DIR / "runtime"
DIST_DIR = PROJECT_ROOT / "dist-runtime"
REQUIREMENTS_FILE = PROJECT_ROOT / "backend" / "requirements.txt"
VERSION_FILE = PROJECT_ROOT / "VERSION"
BUILD_ID_FILE = PROJECT_ROOT / "BUILD_ID"
LICENSE_FILE = PROJECT_ROOT / "LICENSE"

VERSION_FALLBACK = "0.0.0-dev"
BYTES_PER_MB = 1024 * 1024

# Parts of the interpreter an installed EDCA never uses. The test suite and the
# Tk stack are the bulk of them; shipping a compiler's worth of test data to
# every commander helps nobody. The package installer and virtual environment
# support go too: an installed EDCA never installs anything.
INTERPRETER_SKIP_DIRS = (
    "test",
    "tests",
    "idlelib",
    "tkinter",
    "turtledemo",
    "ensurepip",
    "venv",
    "pydoc_data",
    "Doc",
    "site-packages",
    "__pycache__",
)
# Scripts is the developer's own: every command line tool installed into the
# base interpreter lives there, so copying it shipped those tools to every
# install. include and libs are for compiling extensions; share holds manual
# pages. LICENSE.txt is not here: the interpreter's licence travels with it.
INTERPRETER_SKIP_TOP = (
    "tcl",
    "Tools",
    "Scripts",
    "include",
    "libs",
    "share",
    "NEWS.txt",
)
# Extension modules in DLLs that nothing in EDCA imports: CPython's own test
# modules and the Tk stack, whose Python half is already left out above.
INTERPRETER_DLLS_DIR = "DLLs"
INTERPRETER_SKIP_DLL_PREFIXES = (
    "_test",
    "_ctypes_test",
    "_tkinter",
    "tcl",
    "tk",
)

# pip writes a console launcher for every installed project here. Nothing in an
# installed EDCA runs one.
PIP_SCRIPTS_DIR = "bin"

# The only Qt EDCA loads, measured by listing the modules Windows had mapped
# after the tray, its menus, the splash, every dialog and the icons were
# exercised: Core, Gui and Widgets with their bindings, the C++ runtime they
# need, the Windows platform plugin, the icon reader and the Windows style.
# Everything else in the wheel is removed rather than listed, so a new Qt
# release cannot add weight here unnoticed. PNG reading is built into QtGui.
QT_KEEP_BINARIES = (
    "Qt6Core",
    "Qt6Gui",
    "Qt6Widgets",
    "QtCore",
    "QtGui",
    "QtWidgets",
    "pyside6.abi3",
    "MSVCP140_1",
    "MSVCP140_2",
)
QT_BINARY_SUFFIXES = (".dll", ".pyd", ".exe")
QT_PLUGINS_DIR = "plugins"
QT_KEEP_PLUGINS = (
    "platforms/qwindows.dll",
    "imageformats/qico.dll",
    "styles/qmodernwindowsstyle.dll",
)
QT_STUB_SUFFIX = ".pyi"

APP_SOURCE_DIRS = (
    ("backend/src", "backend/src"),
    ("frontend/dist", "frontend/dist"),
)
APP_FILES = (
    "VERSION",
    "BUILD_ID",
    "LICENSE",
    "LICENSE-GPL-3.0.txt",
    f"{APP_SHORT_NAME}.ico",
    f"{APP_SHORT_NAME}.png",
    LAUNCH_SCRIPT_NAME,
)


def read_version() -> str:
    """Return the canonical version; the development sentinel when absent."""
    try:
        text = VERSION_FILE.read_text(encoding="utf-8").strip()
    except OSError:
        return VERSION_FALLBACK
    return text or VERSION_FALLBACK


def write_build_id() -> str:
    """Write a build identifier (UTC timestamp plus short git SHA)."""
    from datetime import UTC, datetime

    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    sha = "nogit"
    try:
        result = subprocess.run(
            ["git", "rev-parse", "--short", "HEAD"],
            cwd=PROJECT_ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        if result.returncode == 0 and result.stdout.strip():
            sha = result.stdout.strip()
    except OSError:
        pass

    build_id = f"{stamp}-{sha}"
    try:
        BUILD_ID_FILE.write_text(build_id + "\n", encoding="utf-8")
    except OSError:
        pass
    return build_id


def _build_frontend() -> None:
    """Build frontend/dist from the current sources with `npm run build`.

    Node.js/npm are developer-machine dependencies only; end users never need
    them. Without npm on PATH an existing frontend/dist is accepted with a
    warning, since it may predate the sources; a missing one is a hard error.
    """
    frontend_dir = PROJECT_ROOT / "frontend"
    dist_dir = frontend_dir / "dist"
    npm_exe = shutil.which("npm")
    if not npm_exe:
        if dist_dir.is_dir() and any(dist_dir.iterdir()):
            print(
                "[buildexe] WARNING: npm not found on PATH; staging the existing "
                f"front end at {dist_dir}, which may be older than its sources."
            )
            return
        raise RuntimeError(
            "npm was not found on PATH and frontend/dist is missing. Install "
            "Node.js/npm, else build the front end on a machine that has it."
        )

    print("[buildexe] Building the front end (npm run build)")
    result = subprocess.run(
        [npm_exe, "--prefix", str(frontend_dir), "run", "build"],
        check=False,
    )
    if result.returncode != 0:
        raise RuntimeError(
            f"npm run build failed with exit code {result.returncode}; nothing "
            "was staged."
        )
    if not dist_dir.is_dir() or not any(dist_dir.iterdir()):
        raise RuntimeError("npm run build succeeded but frontend/dist is empty.")


def _interpreter_source() -> Path:
    """Return the interpreter installation this build copies from."""
    base = Path(sys.base_prefix)
    if not (base / "python.exe").is_file():
        raise RuntimeError(
            f"No python.exe under {base}. Run this from a virtual environment "
            "whose base interpreter is a normal Windows installation."
        )
    return base


def _copy_interpreter(target: Path) -> None:
    """Copy the interpreter, leaving out what an installed EDCA never runs."""
    source = _interpreter_source()
    print(f"[buildexe] Interpreter: {source}")

    def ignore(directory: str, names: list[str]) -> set[str]:
        skipped = {name for name in names if name in INTERPRETER_SKIP_DIRS}
        if Path(directory) == source:
            skipped |= {name for name in names if name in INTERPRETER_SKIP_TOP}
        if Path(directory) == source / INTERPRETER_DLLS_DIR:
            skipped |= {
                name for name in names if name.startswith(INTERPRETER_SKIP_DLL_PREFIXES)
            }
        return skipped

    shutil.copytree(source, target, ignore=ignore, dirs_exist_ok=True)


def _runtime_requirements() -> list[str]:
    """Return the requirement lines an installed EDCA needs.

    The file holds runtime requirements only; build tools such as Nuitka live
    in requirements-dev.txt, so nothing here needs filtering out.
    """
    lines = REQUIREMENTS_FILE.read_text(encoding="utf-8").splitlines()
    return [
        line.strip()
        for line in lines
        if line.strip() and not line.strip().startswith("#")
    ]


def _install_dependencies(target: Path) -> None:
    """Install the runtime dependencies into the staged tree."""
    requirements = _runtime_requirements()
    print(f"[buildexe] Installing {len(requirements)} requirement(s)")
    site_packages = target / "Lib" / "site-packages"
    site_packages.mkdir(parents=True, exist_ok=True)
    # --no-warn-conflicts because a --target install is not an environment
    # install: pip still checks what it writes against the packages of the
    # interpreter it happens to be running from, so unrelated tools installed
    # there are reported as conflicting with pins that never went near them.
    # The report is alarming, names projects with nothing to do with EDCA and
    # says nothing about whether the staged tree is correct. pip's exit code,
    # checked below, is what actually settles that.
    command = [
        sys.executable,
        "-m",
        "pip",
        "install",
        "--disable-pip-version-check",
        "--no-warn-conflicts",
        "--no-compile",
        "--target",
        str(site_packages),
        *requirements,
    ]
    result = subprocess.run(command, cwd=PROJECT_ROOT, check=False)
    if result.returncode != 0:
        raise RuntimeError(
            f"pip install failed with exit code {result.returncode}. The staged "
            "runtime is incomplete."
        )


def _remove(path: Path) -> int:
    """Delete a file or a directory tree. Returns the bytes it held."""
    if path.is_dir():
        size = _directory_bytes(path)
        shutil.rmtree(path)
        return size
    size = path.stat().st_size
    path.unlink()
    return size


def _qt_unwanted(path: Path) -> bool:
    """Whether a top-level entry of the PySide6 package is left out."""
    if path.is_dir():
        return path.name != QT_PLUGINS_DIR
    if path.suffix in QT_BINARY_SUFFIXES:
        return path.stem not in QT_KEEP_BINARIES
    return path.suffix == QT_STUB_SUFFIX


def _prune_qt(target: Path) -> int:
    """Keep only the Qt EDCA loads. Returns megabytes saved.

    Every directory of the wheel goes except the plugins, which are cut down to
    the three EDCA loads; every binary goes unless it is named in
    QT_KEEP_BINARIES; the type stubs go. The package's own Python files stay.
    """
    pyside = target / "Lib" / "site-packages" / "PySide6"
    if not pyside.is_dir():
        return 0

    removed = sum(
        _remove(path) for path in list(pyside.iterdir()) if _qt_unwanted(path)
    )

    plugins = pyside / QT_PLUGINS_DIR
    keep = {plugins / name for name in QT_KEEP_PLUGINS}
    for family in list(plugins.iterdir()):
        if not any(kept.parent == family for kept in keep):
            removed += _remove(family)
            continue
        for path in list(family.iterdir()):
            if path not in keep:
                removed += _remove(path)
    return removed // BYTES_PER_MB


def _prune_pip_scripts(target: Path) -> int:
    """Remove pip's console launchers. Returns megabytes saved."""
    scripts = target / "Lib" / "site-packages" / PIP_SCRIPTS_DIR
    if not scripts.is_dir():
        return 0
    return _remove(scripts) // BYTES_PER_MB


def _directory_bytes(path: Path) -> int:
    """Return the total size of a directory tree."""
    return sum(item.stat().st_size for item in path.rglob("*") if item.is_file())


def _name_the_executable(target: Path) -> Path:
    """Give the windowed interpreter the application's own name.

    The file is a copy of the signed pythonw.exe. Renaming does not disturb its
    signature, which covers the contents rather than the filename. It is also
    what puts the application's own name in the task list, on the taskbar
    button and in the shortcut, exactly as the compiled build did.
    """
    source = target / "pythonw.exe"
    if not source.is_file():
        raise RuntimeError(f"No pythonw.exe in the staged tree at {target}.")
    destination = target / f"{APP_SHORT_NAME}.exe"
    shutil.copy2(source, destination)
    return destination


def _copy_application(target: Path) -> None:
    """Copy the application itself into the staged tree."""
    for source_name, target_name in APP_SOURCE_DIRS:
        source = PROJECT_ROOT / source_name
        if not source.is_dir():
            raise RuntimeError(
                f"{source} is missing; the runtime cannot be staged without it."
            )
        shutil.copytree(
            source,
            target / target_name,
            dirs_exist_ok=True,
            ignore=shutil.ignore_patterns("__pycache__", "*.pyc"),
        )
        print(f"[buildexe] Staged {source_name}")

    # backend is a package in the installed layout, as it is in a checkout.
    (target / "backend" / "__init__.py").touch()
    shutil.copy2(
        PROJECT_ROOT / "backend" / "config.yaml",
        target / "backend" / "config.yaml",
    )

    for name in APP_FILES:
        source = PROJECT_ROOT / name
        if source.is_file():
            shutil.copy2(source, target / name)


def _archive(target: Path, version: str) -> Path:
    """Write the staged tree out as one archive and return its path."""
    DIST_DIR.mkdir(parents=True, exist_ok=True)
    archive = DIST_DIR / RUNTIME_ARCHIVE_NAME
    if archive.exists():
        archive.unlink()

    files = [path for path in target.rglob("*") if path.is_file()]
    print(f"[buildexe] Archiving {len(files)} files for {version}")
    with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as bundle:
        for path in files:
            bundle.write(path, path.relative_to(target).as_posix())
    return archive


def build_runtime() -> None:
    """Stage the deployment and archive it."""
    if os.name != "nt":
        raise RuntimeError("The Windows deployment is staged on Windows.")

    # Before anything slow: a front end that does not build stops the run here
    # rather than after the interpreter has been copied.
    _build_frontend()

    version = read_version()
    build_id = write_build_id()
    subprocess.run([sys.executable, str(PROJECT_ROOT / "stamp_assets.py")], check=True)
    print(f"[buildexe] Staging {APP_SHORT_NAME} v{version} ({build_id})")

    if RUNTIME_DIR.exists():
        shutil.rmtree(RUNTIME_DIR)
    RUNTIME_DIR.mkdir(parents=True, exist_ok=True)

    _copy_interpreter(RUNTIME_DIR)
    _install_dependencies(RUNTIME_DIR)
    saved = _prune_qt(RUNTIME_DIR)
    print(f"[buildexe] Pruned unused Qt modules, saving {saved} MB")
    saved = _prune_pip_scripts(RUNTIME_DIR)
    print(f"[buildexe] Removed pip's console launchers, saving {saved} MB")
    exe = _name_the_executable(RUNTIME_DIR)
    print(f"[buildexe] Application executable: {exe.name}")
    _copy_application(RUNTIME_DIR)

    archive = _archive(RUNTIME_DIR, version)
    tree_mb = _directory_bytes(RUNTIME_DIR) / BYTES_PER_MB
    archive_mb = archive.stat().st_size / BYTES_PER_MB
    print(
        f"[buildexe] Staged tree: {tree_mb:.0f} MB, "
        f"archive: {archive_mb:.0f} MB at {archive}"
    )


def main() -> int:
    try:
        build_runtime()
        return 0
    except Exception as exc:  # noqa: BLE001
        print(f"[buildexe] ERROR: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
