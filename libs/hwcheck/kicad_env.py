# SPDX-License-Identifier: MIT
"""Cross-platform KiCad CLI, system library discovery, and footprint resolution."""

from __future__ import annotations

import os
import shutil
import sys
from collections.abc import Sequence
from pathlib import Path

_KICAD_VERSIONS = ("10.0", "9.0", "8.0")


def _windows_kicad_roots() -> list[Path]:
    roots: list[Path] = []
    seen: set[str] = set()
    for base in (
        os.environ.get("LOCALAPPDATA", ""),
        str(Path.home() / "AppData" / "Local"),
        os.environ.get("PROGRAMFILES", ""),
        r"C:\Program Files",
    ):
        if not base:
            continue
        for ver in _KICAD_VERSIONS:
            for cand in (
                Path(base) / "Programs" / "KiCad" / ver,
                Path(base) / "KiCad" / ver,
            ):
                key = str(cand).lower()
                if key not in seen:
                    seen.add(key)
                    roots.append(cand)
    return roots


def find_kicad_cli(explicit: str | Path | None = None) -> Path | None:
    """Locate ``kicad-cli`` across env vars, PATH, and OS-specific install paths."""
    if explicit:
        p = Path(explicit)
        if p.is_file():
            return p

    env_cli = os.environ.get("KICAD_CLI")
    if env_cli:
        p = Path(env_cli)
        if p.is_file():
            return p
        resolved = shutil.which(env_cli)
        if resolved:
            return Path(resolved)

    for name in ("kicad-cli", "kicad-cli.exe"):
        resolved = shutil.which(name)
        if resolved:
            return Path(resolved)

    candidates: list[Path] = []
    if os.name == "nt":
        candidates.extend(root / "bin" / "kicad-cli.exe" for root in _windows_kicad_roots())
    elif sys.platform == "darwin":
        candidates.append(Path("/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli"))
    else:
        candidates.extend((Path("/usr/bin/kicad-cli"), Path("/usr/local/bin/kicad-cli")))

    for cand in candidates:
        if cand.is_file():
            return cand
    return None


def find_kicad_sys_fp_dir() -> Path | None:
    """Locate the KiCad system footprint directory (``*.pretty`` parent)."""
    for env_key in ("KICAD_SYS_FP_DIR", "KICAD10_FOOTPRINT_DIR"):
        env_dir = os.environ.get(env_key)
        if env_dir and Path(env_dir).is_dir():
            return Path(env_dir)

    candidates: list[Path] = []
    if os.name == "nt":
        candidates.extend(
            root / "share" / "kicad" / "footprints" for root in _windows_kicad_roots()
        )
    elif sys.platform == "darwin":
        candidates.append(
            Path("/Applications/KiCad/KiCad.app/Contents/SharedSupport/footprints")
        )
    else:
        candidates.extend(
            (Path("/usr/share/kicad/footprints"), Path("/usr/local/share/kicad/footprints"))
        )

    for cand in candidates:
        if cand.is_dir():
            return cand
    return None


def find_kicad_sys_sym_dir() -> Path | None:
    """Locate the KiCad system symbol directory (``*.kicad_sym`` parent)."""
    for env_key in ("KICAD_SYS_SYM_DIR", "KICAD10_SYMBOL_DIR"):
        env_dir = os.environ.get(env_key)
        if env_dir and Path(env_dir).is_dir():
            return Path(env_dir)

    candidates: list[Path] = []
    if os.name == "nt":
        candidates.extend(root / "share" / "kicad" / "symbols" for root in _windows_kicad_roots())
    elif sys.platform == "darwin":
        candidates.append(Path("/Applications/KiCad/KiCad.app/Contents/SharedSupport/symbols"))
    else:
        candidates.extend(
            (Path("/usr/share/kicad/symbols"), Path("/usr/local/share/kicad/symbols"))
        )

    for cand in candidates:
        if cand.is_dir():
            return cand
    return None


def find_repo_libs_dir(device_root: Path) -> Path:
    """Return the shared ``libs/`` directory for a device root."""
    parent_libs = device_root.parent / "libs"
    if parent_libs.is_dir():
        return parent_libs
    return device_root / "libs"


def resolve_footprint(
    lib_fp: str,
    local_fp_dirs: Path | Sequence[Path],
    sys_fp_dir: Path | None = None,
) -> tuple[bool, Path | None, str]:
    """Resolve ``Lib:Footprint`` against local ``.pretty`` dirs and optional KiCad sys libs.

    Returns ``(ok, resolved_path_or_none, detail)``.
    Local libraries present on disk are always validated strictly; system libraries are
    validated strictly when ``sys_fp_dir`` exists and deferred in headless CI otherwise.
    """
    if ":" not in lib_fp or lib_fp.strip() != lib_fp:
        return False, None, f"invalid footprint format: {lib_fp!r}"

    lib, name = lib_fp.split(":", 1)
    if not lib or not name:
        return False, None, f"invalid footprint format: {lib_fp!r}"

    dirs = (local_fp_dirs,) if isinstance(local_fp_dirs, Path) else tuple(local_fp_dirs)
    local_lib_exists = False
    for base in dirs:
        if base.name == f"{lib}.pretty" and base.is_dir():
            local_lib_exists = True
            cand = base / f"{name}.kicad_mod"
            if cand.is_file():
                return True, cand, str(cand)
        pretty = base / f"{lib}.pretty"
        if pretty.is_dir():
            local_lib_exists = True
            cand = pretty / f"{name}.kicad_mod"
            if cand.is_file():
                return True, cand, str(cand)

    if local_lib_exists:
        return False, None, f"missing local .kicad_mod in {lib}.pretty: {name}"

    if sys_fp_dir is not None:
        sys_mod = sys_fp_dir / f"{lib}.pretty" / f"{name}.kicad_mod"
        if sys_mod.is_file():
            return True, sys_mod, str(sys_mod)
        return False, None, f"missing .kicad_mod in local libs and {sys_fp_dir}: {lib_fp}"

    return True, None, f"system footprint deferred (no local KiCad footprint dir): {lib_fp}"
