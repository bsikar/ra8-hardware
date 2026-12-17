"""ctypes wrapper for scripts/astar_pf_native.dll (C11 + Win32 parallel PathFinder A*)."""

from __future__ import annotations

import array
import ctypes
import math
import os
import pathlib
import subprocess
from typing import Sequence

REPO = pathlib.Path(__file__).resolve().parents[1]
C_SRC = pathlib.Path(__file__).resolve().parent / "astar_pf_native.c"
DLL_PATH = pathlib.Path(__file__).resolve().parent / "astar_pf_native.dll"
ZIG_EXE = pathlib.Path.home() / "AppData/Local/Programs/Zig/0.17.0/zig.exe"

PY_VIA_CB_TYPE = ctypes.CFUNCTYPE(ctypes.c_int, ctypes.c_int32, ctypes.c_int32, ctypes.c_int32)


class CPad(ctypes.Structure):
    _fields_ = [
        ("x", ctypes.c_float),
        ("y", ctypes.c_float),
        ("hx", ctypes.c_float),
        ("hy", ctypes.c_float),
        ("cos_a", ctypes.c_float),
        ("sin_a", ctypes.c_float),
        ("drill_r", ctypes.c_float),
        ("clr", ctypes.c_float),
        ("net_id", ctypes.c_int32),
        ("is_circle", ctypes.c_int32),
        ("is_npth", ctypes.c_int32),
    ]


class CVia(ctypes.Structure):
    _fields_ = [
        ("x", ctypes.c_float),
        ("y", ctypes.c_float),
        ("diam", ctypes.c_float),
        ("drill", ctypes.c_float),
        ("clr", ctypes.c_float),
        ("net_id", ctypes.c_int32),
    ]


class CSeg(ctypes.Structure):
    _fields_ = [
        ("x0", ctypes.c_float),
        ("y0", ctypes.c_float),
        ("x1", ctypes.c_float),
        ("y1", ctypes.c_float),
        ("width", ctypes.c_float),
        ("clr", ctypes.c_float),
        ("net_id", ctypes.c_int32),
        ("layer", ctypes.c_int32),
    ]


class SharedGrids(ctypes.Structure):
    _fields_ = [
        ("nx", ctypes.c_int32),
        ("ny", ctypes.c_int32),
        ("nl", ctypes.c_int32),
        ("grid", ctypes.c_float),
        ("spn_narrow", ctypes.POINTER(ctypes.c_int32)),
        ("spn_wide", ctypes.POINTER(ctypes.c_int32)),
        ("svn", ctypes.POINTER(ctypes.c_int32)),
        ("ln", ctypes.POINTER(ctypes.c_int32)),
        ("lvn", ctypes.POINTER(ctypes.c_int32)),
        ("dn", ctypes.POINTER(ctypes.c_int32)),
        ("dc", ctypes.POINTER(ctypes.c_uint16)),
        ("dvn", ctypes.POINTER(ctypes.c_int32)),
        ("dvc", ctypes.POINTER(ctypes.c_uint16)),
        ("pf_hist", ctypes.POINTER(ctypes.c_float)),
        ("pf_via_hist", ctypes.POINTER(ctypes.c_float)),
        ("in6_mask", ctypes.POINTER(ctypes.c_uint8)),
        ("global_vcache", ctypes.POINTER(ctypes.c_uint8)),
        ("scene", ctypes.c_void_p),
        ("strict_via_cb", ctypes.c_void_p),
    ]


class AStarJob(ctypes.Structure):
    _fields_ = [
        ("net_id", ctypes.c_int32),
        ("sl", ctypes.c_int32),
        ("sx", ctypes.c_int32),
        ("sy", ctypes.c_int32),
        ("tl", ctypes.c_int32),
        ("tx", ctypes.c_int32),
        ("ty", ctypes.c_int32),
        ("allowed_mask", ctypes.c_int32),
        ("pres_fac", ctypes.c_float),
        ("my_clr", ctypes.c_float),
        ("vdiam", ctypes.c_float),
        ("vdrill", ctypes.c_float),
        ("allow_sharing", ctypes.c_int32),
        ("stride", ctypes.c_int32),
        ("enforce_domain", ctypes.c_int32),
        ("max_exp", ctypes.c_int32),
        ("use_wide", ctypes.c_int32),
        ("is_aud", ctypes.c_int32),
        ("touches_u100", ctypes.c_int32),
        ("touches_bga", ctypes.c_int32),
        ("is_in6_pwr", ctypes.c_int32),
        ("extra_blocked", ctypes.POINTER(ctypes.c_int32)),
        ("n_extra_blocked", ctypes.c_int32),
    ]


def _ptr(arr, ctype):
    if arr is None:
        return ctypes.POINTER(ctype)()
    if isinstance(arr, bytearray):
        return (ctype * len(arr)).from_buffer(arr)
    addr, _ = arr.buffer_info()
    return ctypes.cast(addr, ctypes.POINTER(ctype))


def load_native_lib():
    if os.environ.get("ROUTE_USE_NATIVE", "1") == "0":
        return None
    if not DLL_PATH.is_file() or (C_SRC.is_file() and C_SRC.stat().st_mtime > DLL_PATH.stat().st_mtime):
        if ZIG_EXE.is_file() and C_SRC.is_file():
            res = subprocess.run(
                [str(ZIG_EXE), "cc", "-O3", "-shared", "-target", "x86_64-windows-gnu", str(C_SRC), "-o", str(DLL_PATH)],
                capture_output=True,
                text=True,
            )
            if res.returncode != 0:
                print(f"[native-astar] zig compile failed: {res.stderr[:300]}")
                return None
    if not DLL_PATH.is_file():
        return None
    lib = ctypes.CDLL(str(DLL_PATH))

    lib.create_locked_scene.argtypes = [
        ctypes.c_int32, ctypes.c_int32,
        ctypes.c_float, ctypes.c_float, ctypes.c_float,
        ctypes.c_float, ctypes.c_float, ctypes.c_float, ctypes.c_float,
        ctypes.POINTER(ctypes.c_float),
        ctypes.POINTER(CPad), ctypes.c_int32,
        ctypes.POINTER(CVia), ctypes.c_int32,
        ctypes.POINTER(CSeg), ctypes.c_int32,
    ]
    lib.create_locked_scene.restype = ctypes.c_void_p
    lib.free_locked_scene.argtypes = [ctypes.c_void_p]
    lib.free_locked_scene.restype = None

    lib.create_scratch.argtypes = [ctypes.c_int32, ctypes.c_int32, ctypes.c_int32]
    lib.create_scratch.restype = ctypes.c_void_p
    lib.free_scratch.argtypes = [ctypes.c_void_p]
    lib.free_scratch.restype = None

    lib.precompute_global_vcache_parallel.argtypes = [
        ctypes.c_void_p, ctypes.POINTER(ctypes.c_uint8),
        ctypes.c_int32, ctypes.c_int32,
        ctypes.c_float, ctypes.c_float, ctypes.c_float, ctypes.c_float,
        ctypes.c_int32,
    ]
    lib.precompute_global_vcache_parallel.restype = None

    lib.astar_pf_single_c.argtypes = [
        ctypes.POINTER(SharedGrids), ctypes.c_void_p, ctypes.POINTER(AStarJob),
        ctypes.POINTER(ctypes.c_int32), ctypes.c_int32,
    ]
    lib.astar_pf_single_c.restype = ctypes.c_int32

    lib.astar_pf_multi_c.argtypes = [
        ctypes.POINTER(SharedGrids), ctypes.c_void_p, ctypes.POINTER(AStarJob),
        ctypes.POINTER(ctypes.c_int32), ctypes.c_int32,
        ctypes.POINTER(ctypes.c_int32), ctypes.c_int32,
        ctypes.POINTER(ctypes.c_int32), ctypes.c_int32,
    ]
    lib.astar_pf_multi_c.restype = ctypes.c_int32

    lib.astar_pf_batch_parallel.argtypes = [
        ctypes.POINTER(SharedGrids), ctypes.POINTER(ctypes.c_void_p), ctypes.c_int32,
        ctypes.POINTER(AStarJob), ctypes.c_int32,
        ctypes.POINTER(ctypes.c_int32), ctypes.POINTER(ctypes.c_int32), ctypes.c_int32,
    ]
    lib.astar_pf_batch_parallel.restype = ctypes.c_int32
    return lib


class NativePFSolver:
    """Manages native C scene, multi-thread scratch pools, and zero-copy grid bindings."""

    MAX_PATH = 16384

    def __init__(
        self,
        lib,
        engine,
        board_w: float,
        board_h: float,
        corner_r: float,
        min_space: float,
        min_h2c: float,
        min_h2h: float,
        min_edge: float,
        rf_keepouts: Sequence[tuple[float, float, float, float]],
        nx: int,
        ny: int,
        nl: int,
        grid: float,
        locked_net: array.array,
        locked_via_net: array.array,
        pf_hist: array.array,
        pf_via_hist: array.array,
        in6_is_pwr_nids: set[int],
        n_threads: int = 8,
    ):
        self.lib = lib
        self.engine = engine
        self.nx = nx
        self.ny = ny
        self.nl = nl
        self.nxy = nx * ny
        self.in6_is_pwr_nids = in6_is_pwr_nids
        self.n_threads = max(1, min(12, n_threads))

        nx_b = int(math.ceil(board_w)) + 2
        ny_b = int(math.ceil(board_h)) + 2

        rf_arr = (ctypes.c_float * 8)(
            rf_keepouts[0][0], rf_keepouts[0][1], rf_keepouts[0][2], rf_keepouts[0][3],
            rf_keepouts[1][0], rf_keepouts[1][1], rf_keepouts[1][2], rf_keepouts[1][3],
        )

        pads = engine.pads
        c_pads = (CPad * max(1, len(pads)))()
        for i, p in enumerate(pads):
            c_pads[i] = CPad(
                p.x, p.y, p.hx, p.hy, p.cos_a, p.sin_a, p.drill_r,
                engine.net_clr.get(p.net_id, min_space),
                p.net_id, 1 if p.is_circle else 0, 1 if p.is_npth else 0,
            )

        locked_vias = [v for v in engine.vias.values() if v.fixed]
        c_vias = (CVia * max(1, len(locked_vias)))()
        for i, v in enumerate(locked_vias):
            c_vias[i] = CVia(
                v.x, v.y, v.diam, v.drill,
                engine.net_clr.get(v.net_id, min_space), v.net_id,
            )

        locked_segs = [s for s in engine.segs.values() if s.fixed]
        c_segs = (CSeg * max(1, len(locked_segs)))()
        for i, s in enumerate(locked_segs):
            c_segs[i] = CSeg(
                s.x0, s.y0, s.x1, s.y1, s.width,
                engine.net_clr.get(s.net_id, min_space), s.net_id, s.layer,
            )

        self.scene = lib.create_locked_scene(
            nx_b, ny_b, board_w, board_h, corner_r,
            min_space, min_h2c, min_h2h, min_edge,
            rf_arr,
            c_pads, len(pads),
            c_vias, len(locked_vias),
            c_segs, len(locked_segs),
        )
        self.scratches = [lib.create_scratch(nx, ny, nl) for _ in range(self.n_threads)]
        self.scratch_ptrs = (ctypes.c_void_p * self.n_threads)(*self.scratches)
        self.out_buf = (ctypes.c_int32 * self.MAX_PATH)()

        # Precompute default 0.25mm/0.15mm locked via cache across threads
        self.vcache_025_std = bytearray(self.nxy)
        lib.precompute_global_vcache_parallel(
            self.scene, _ptr(self.vcache_025_std, ctypes.c_uint8),
            nx, ny, grid, 0.25, 0.15, min_space, self.n_threads,
        )
        self.vcache_by_key: dict[tuple[float, float], bytearray] = {
            (0.25, min_space): self.vcache_025_std
        }

        self._locked_net = locked_net
        self._locked_via_net = locked_via_net
        self._pf_hist = pf_hist
        self._pf_via_hist = pf_via_hist
        self._strict_cb_fn = None
        self._strict_cb_ctx: tuple[float, float] = (0.25, 0.15)

        def _py_strict_via(gx: int, gy: int, nid: int) -> int:
            vd, vdr = self._strict_cb_ctx
            return 1 if self.engine.exact_via_ok(gx * grid, gy * grid, vd, vdr, nid, locked_only=False) else 0

        self._strict_cb_fn = PY_VIA_CB_TYPE(_py_strict_via)

        self.grids = SharedGrids(
            nx=nx, ny=ny, nl=nl, grid=grid,
            spn_narrow=_ptr(engine.static_pad_net, ctypes.c_int32),
            spn_wide=_ptr(engine.static_pad_wide, ctypes.c_int32),
            svn=_ptr(engine.static_via_net, ctypes.c_int32),
            ln=_ptr(locked_net, ctypes.c_int32),
            lvn=_ptr(locked_via_net, ctypes.c_int32),
            dn=_ptr(engine.dyn_net, ctypes.c_int32),
            dc=_ptr(engine.dyn_cnt, ctypes.c_uint16),
            dvn=_ptr(engine.dyn_via_net, ctypes.c_int32),
            dvc=_ptr(engine.dyn_via_cnt, ctypes.c_uint16),
            pf_hist=_ptr(pf_hist, ctypes.c_float),
            pf_via_hist=_ptr(pf_via_hist, ctypes.c_float),
            in6_mask=_ptr(engine.in6_island_mask, ctypes.c_uint8),
            global_vcache=_ptr(self.vcache_025_std, ctypes.c_uint8),
            scene=self.scene,
            strict_via_cb=ctypes.cast(self._strict_cb_fn, ctypes.c_void_p).value,
        )

    def get_vcache(self, vdiam: float, vdrill: float, clr: float) -> bytearray:
        key = (vdiam, clr)
        arr = self.vcache_by_key.get(key)
        if arr is None:
            arr = bytearray(self.nxy)
            self.lib.precompute_global_vcache_parallel(
                self.scene, _ptr(arr, ctypes.c_uint8),
                self.nx, self.ny, self.grids.grid, vdiam, vdrill, clr, self.n_threads,
            )
            self.vcache_by_key[key] = arr
        return arr

    def _decode_path(self, buf, plen: int) -> list[tuple[int, int, int]]:
        nx = self.nx
        nxy = self.nxy
        out: list[tuple[int, int, int]] = []
        append = out.append
        for k in range(plen):
            node = buf[k]
            l = node // nxy
            rem = node - l * nxy
            y = rem // nx
            x = rem - y * nx
            append((l, x, y))
        return out

    def make_job(
        self,
        net_id: int,
        src: tuple[int, int, int],
        dst: tuple[int, int, int],
        allowed_layers: tuple[int, ...],
        pres_fac: float,
        allow_sharing: bool,
        stride: int,
        enforce_domain: bool,
        max_exp: int,
        vdiam: float,
        vdrill: float,
        use_wide: bool,
        extra_blocked: set[int] | None = None,
    ) -> tuple[AStarJob, object]:
        eng = self.engine
        amask = (1 << src[0]) | (1 << dst[0])
        for l in allowed_layers:
            amask |= (1 << l)
        eb_arr = None
        n_eb = 0
        if extra_blocked:
            n_eb = len(extra_blocked)
            eb_arr = (ctypes.c_int32 * n_eb)(*extra_blocked)
        job = AStarJob(
            net_id=net_id,
            sl=src[0], sx=src[1], sy=src[2],
            tl=dst[0], tx=dst[1], ty=dst[2],
            allowed_mask=amask,
            pres_fac=pres_fac,
            my_clr=eng.net_clr.get(net_id, 0.106),
            vdiam=vdiam, vdrill=vdrill,
            allow_sharing=1 if allow_sharing else 0,
            stride=stride,
            enforce_domain=1 if enforce_domain else 0,
            max_exp=max_exp,
            use_wide=1 if use_wide else 0,
            is_aud=1 if eng.net_is_audio.get(net_id, False) else 0,
            touches_u100=1 if eng.net_touches_u100.get(net_id, False) else 0,
            touches_bga=1 if eng.net_touches_bga.get(net_id, False) else 0,
            is_in6_pwr=1 if net_id in self.in6_is_pwr_nids else 0,
            extra_blocked=eb_arr if eb_arr is not None else ctypes.POINTER(ctypes.c_int32)(),
            n_extra_blocked=n_eb,
        )
        return job, eb_arr

    def solve_single(self, net_id, src, dst, allowed_layers, pres_fac, allow_sharing,
                     stride, enforce_domain, max_exp, vdiam, vdrill, use_wide, extra_blocked=None):
        vc = self.get_vcache(vdiam, vdrill, self.engine.net_clr.get(net_id, 0.106))
        self._vcache_keep = (vc, (ctypes.c_uint8 * len(vc)).from_buffer(vc))
        self.grids.global_vcache = ctypes.cast(self._vcache_keep[1], ctypes.POINTER(ctypes.c_uint8))
        self._strict_cb_ctx = (vdiam, vdrill)
        job, _keep = self.make_job(
            net_id, src, dst, allowed_layers, pres_fac, allow_sharing,
            stride, enforce_domain, max_exp, vdiam, vdrill, use_wide, extra_blocked,
        )
        plen = self.lib.astar_pf_single_c(
            ctypes.byref(self.grids), self.scratches[0], ctypes.byref(job),
            self.out_buf, self.MAX_PATH,
        )
        if plen <= 0:
            return None
        return self._decode_path(self.out_buf, plen)

    def solve_multi(self, net_id, src_cells, dst_cells, allowed_layers, pres_fac, allow_sharing,
                    stride, enforce_domain, max_exp, vdiam, vdrill, use_wide,
                    target_hint=None, extra_blocked=None):
        if not src_cells or not dst_cells:
            return None
        vc = self.get_vcache(vdiam, vdrill, self.engine.net_clr.get(net_id, 0.106))
        self._vcache_keep = (vc, (ctypes.c_uint8 * len(vc)).from_buffer(vc))
        self.grids.global_vcache = ctypes.cast(self._vcache_keep[1], ctypes.POINTER(ctypes.c_uint8))
        self._strict_cb_ctx = (vdiam, vdrill)
        nx, nxy = self.nx, self.nxy
        s0 = src_cells[0]
        sl = s0 // nxy
        srem = s0 - sl * nxy
        sx, sy = srem % nx, srem // nx
        if target_hint is not None:
            tl, tx, ty = allowed_layers[0], target_hint[0], target_hint[1]
        else:
            d0 = next(iter(dst_cells))
            tl = d0 // nxy
            drem = d0 - tl * nxy
            tx, ty = drem % nx, drem // nx
        src_arr = (ctypes.c_int32 * len(src_cells))(*src_cells)
        dst_list = list(dst_cells)
        dst_arr = (ctypes.c_int32 * len(dst_list))(*dst_list)
        job, _keep = self.make_job(
            net_id, (sl, sx, sy), (tl, tx, ty), allowed_layers, pres_fac, allow_sharing,
            stride, enforce_domain, max_exp, vdiam, vdrill, use_wide, extra_blocked,
        )
        plen = self.lib.astar_pf_multi_c(
            ctypes.byref(self.grids), self.scratches[0], ctypes.byref(job),
            src_arr, len(src_cells), dst_arr, len(dst_list),
            self.out_buf, self.MAX_PATH,
        )
        if plen <= 0:
            return None
        return self._decode_path(self.out_buf, plen)

    def solve_batch(self, job_specs: list[dict], vdiam: float = 0.25, vdrill: float = 0.15, clr: float = 0.106):
        n = len(job_specs)
        if n == 0:
            return []
        vc = self.get_vcache(vdiam, vdrill, clr)
        self._vcache_keep = (vc, (ctypes.c_uint8 * len(vc)).from_buffer(vc))
        self.grids.global_vcache = ctypes.cast(self._vcache_keep[1], ctypes.POINTER(ctypes.c_uint8))
        jobs = (AStarJob * n)()
        keeps = []
        for idx, sp in enumerate(job_specs):
            j, k = self.make_job(**sp)
            jobs[idx] = j
            if k is not None:
                keeps.append(k)
        out_paths = (ctypes.c_int32 * (n * self.MAX_PATH))()
        out_lens = (ctypes.c_int32 * n)()
        self.lib.astar_pf_batch_parallel(
            ctypes.byref(self.grids), self.scratch_ptrs, self.n_threads,
            jobs, n, out_paths, out_lens, self.MAX_PATH,
        )
        results: list[list[tuple[int, int, int]] | None] = []
        for idx in range(n):
            plen = out_lens[idx]
            if plen <= 0:
                results.append(None)
            else:
                off = idx * self.MAX_PATH
                nx = self.nx
                nxy = self.nxy
                path = []
                for k in range(plen):
                    node = out_paths[off + k]
                    l = node // nxy
                    rem = node - l * nxy
                    y = rem // nx
                    x = rem - y * nx
                    path.append((l, x, y))
                results.append(path)
        return results

    def close(self) -> None:
        if getattr(self, "scratches", None):
            for s in self.scratches:
                if s:
                    self.lib.free_scratch(s)
            self.scratches = []
        if getattr(self, "scene", None):
            self.lib.free_locked_scene(self.scene)
            self.scene = None
