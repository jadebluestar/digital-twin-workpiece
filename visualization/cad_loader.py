"""
visualization/cad_loader.py
===========================
Dependency-free STL (ASCII + binary) and OBJ reader for the OPTIONAL CAD
visualisation.  The geometry is NEVER used in the stability calculation.
Any failure raises CADError so the GUI can fall back to the generated scene.
"""
from __future__ import annotations

import struct
import numpy as np

MAX_FACES = 150_000


class CADError(Exception):
    pass


def _dedupe(tri: np.ndarray):
    """tri: (n, 3, 3) triangle vertices -> (vertices, faces)."""
    flat = tri.reshape(-1, 3)
    v, inv = np.unique(np.round(flat, 6), axis=0, return_inverse=True)
    return v, inv.reshape(-1, 3)


def _read_stl(data: bytes):
    if len(data) >= 84:
        n = struct.unpack("<I", data[80:84])[0]
        if 84 + 50 * n == len(data) and n > 0:
            rec = np.frombuffer(data, dtype=np.dtype([("n", "<f4", 3), ("v", "<f4", (3, 3)),
                                                      ("a", "<u2")]), count=n, offset=84)
            return _dedupe(rec["v"].astype(float))
    text = data.decode("utf-8", errors="ignore")
    if "vertex" not in text:
        raise CADError("Not a valid STL file.")
    verts = [list(map(float, ln.split()[1:4])) for ln in text.splitlines()
             if ln.strip().startswith("vertex")]
    if len(verts) < 3 or len(verts) % 3:
        raise CADError("Malformed ASCII STL.")
    return _dedupe(np.array(verts).reshape(-1, 3, 3))


def _read_obj(data: bytes):
    v, f = [], []
    for ln in data.decode("utf-8", errors="ignore").splitlines():
        p = ln.split()
        if not p:
            continue
        if p[0] == "v" and len(p) >= 4:
            v.append([float(p[1]), float(p[2]), float(p[3])])
        elif p[0] == "f" and len(p) >= 4:
            idx = []
            for tok in p[1:]:
                i = int(tok.split("/")[0])
                idx.append(i - 1 if i > 0 else len(v) + i)
            for kk in range(1, len(idx) - 1):          # fan triangulation
                f.append([idx[0], idx[kk], idx[kk + 1]])
    if not v or not f:
        raise CADError("OBJ file contains no vertices/faces.")
    return np.array(v, float), np.array(f, int)


def load_mesh(name: str, data: bytes):
    """Return (vertices (n,3), faces (m,3)) or raise CADError."""
    ext = name.lower().rsplit(".", 1)[-1]
    try:
        if ext == "stl":
            v, f = _read_stl(data)
        elif ext == "obj":
            v, f = _read_obj(data)
        else:
            raise CADError(f"Unsupported format '.{ext}'. Use STL or OBJ "
                           "(STEP/IGES not supported to avoid heavy CAD kernels).")
    except CADError:
        raise
    except Exception as exc:  # noqa: BLE001 - any parser failure -> fallback
        raise CADError(f"Could not read {name}: {exc}") from exc
    if f.size == 0 or f.max() >= len(v) or f.min() < 0:
        raise CADError("Mesh has invalid face indices.")
    if len(f) > MAX_FACES:                               # decimate for the browser
        f = f[np.linspace(0, len(f) - 1, MAX_FACES).astype(int)]
    return v, f
