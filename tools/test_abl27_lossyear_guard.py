"""Prove the #27 build guard actually blocks label reads, including under a mistaken call.

Three properties, each independently checkable:
  P1  in-process: rasterio.open(<...lossyear...>) raises PermissionError
  P2  subprocess: the same call in a child process is blocked too (sitecustomize shim)
  P3  no over-blocking: an ordinary raster path still reaches rasterio (and fails for the
      ordinary reason, not because of the guard)

If any of these fail, the build must not start: "no labels were read" would be an assertion
rather than a property.
"""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(r"C:\Users\赵航\Desktop\forest")
SCR = ROOT / "data" / "scratch" / "ablation_freeze_20261206"
REP = ROOT / "data" / "reports_v2" / "ablation_freeze_20261206"

sys.path.insert(0, str(SCR))

import build_27_inputs as B  # noqa: E402


def test_p1_in_process_blocks_lossyear():
    info = B.install_guard()
    assert info["probe_blocked"] is True

    import rasterio
    with pytest.raises(PermissionError) as ei:
        rasterio.open("anything/gx_reserved_27_lossyear.tif")
    assert "lossyear" in str(ei.value).lower()


def test_p2_subprocess_blocks_lossyear():
    B.install_guard()
    guard_dir = str(REP / "build" / "_guard")
    code = (
        "import rasterio\n"
        "try:\n"
        "    rasterio.open('x/gx_reserved_27_lossyear.tif')\n"
        "except PermissionError:\n"
        "    print('BLOCKED')\n"
        "else:\n"
        "    print('LEAKED')\n"
    )
    env = os.environ.copy()
    env["PYTHONPATH"] = guard_dir + os.pathsep + env.get("PYTHONPATH", "")
    out = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, env=env)
    assert "BLOCKED" in out.stdout, out.stdout + out.stderr


def test_p3_does_not_over_block():
    B.install_guard()
    import rasterio
    from rasterio.errors import RasterioIOError

    with pytest.raises(RasterioIOError):
        rasterio.open("anything/ordinary_reflectance.tif")


def test_p5_negative_control_without_shim_leaks():
    """P2 must be attributable to the shim, not to something ambient.

    Same child process, same call, but the guard directory is removed from
    PYTHONPATH.  The call must now fail for the ordinary reason (no such file),
    i.e. it must NOT be a PermissionError.  If this ever reports BLOCKED, the
    guard is being installed by something other than this script and P2 proves
    nothing.
    """
    B.install_guard()
    guard_dir = str(REP / "build" / "_guard")
    code = (
        "import rasterio\n"
        "try:\n"
        "    rasterio.open('x/gx_reserved_27_lossyear.tif')\n"
        "except PermissionError:\n"
        "    print('BLOCKED')\n"
        "except Exception as e:\n"
        "    print('LEAKED:' + type(e).__name__)\n"
        "else:\n"
        "    print('LEAKED:opened')\n"
    )
    env = os.environ.copy()
    parts = [p for p in env.get("PYTHONPATH", "").split(os.pathsep)
             if p and os.path.normcase(os.path.normpath(p)) != os.path.normcase(os.path.normpath(guard_dir))]
    if parts:
        env["PYTHONPATH"] = os.pathsep.join(parts)
    else:
        env.pop("PYTHONPATH", None)
    env.pop("ABL27_GUARD_STATE", None)
    out = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, env=env)
    assert "LEAKED" in out.stdout, out.stdout + out.stderr
    assert "BLOCKED" not in out.stdout


def test_p4_attempts_are_logged():
    B.install_guard()
    import rasterio
    try:
        rasterio.open("probe/gx_reserved_27_lossyear_2019.tif")
    except PermissionError:
        pass
    attempts = B.guard_attempts()
    assert any("lossyear" in a["path"].lower() for a in attempts)
    assert all("pid" in a for a in attempts)
