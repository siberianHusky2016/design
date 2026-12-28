"""Small, synchronous binary payload for the Poppy CAD viewer.

The source GLB uses identity transforms and tightly packed, indexed triangles.
Coordinates stay on one global micrometre grid. Per-mesh integer origins let
parts extend beyond ±32.767 mm as long as each axis spans at most 65.535 mm.
The first little-endian uint32 gives the padded JSON length in bytes. All
accessor offsets in the header are relative to the start of the binary body.
"""

import json
import struct
import sys
from array import array


def _le(values):
    if sys.byteorder != "little":
        values.byteswap()
    return values


def compact(glb_bytes: bytes, skip=()) -> bytes:
    """Pack a checked, untextured Poppy GLB for the inspection renderer."""
    magic, version, length, header_size, kind = struct.unpack_from(
        "<4sIII4s", glb_bytes
    )
    if (magic, version, length, kind) != (b"glTF", 2, len(glb_bytes), b"JSON"):
        raise ValueError("Expected a GLB 2.0 file with a JSON header")
    doc = json.loads(glb_bytes[20 : 20 + header_size])
    size, kind = struct.unpack_from("<I4s", glb_bytes, 20 + header_size)
    data = memoryview(glb_bytes)[28 + header_size :]
    if kind != b"BIN\0" or len(data) != size:
        raise ValueError("Expected one embedded binary buffer")

    header = {
        "materials": doc["materials"],
        "meshes": [p for p in doc["meshes"] if p["name"] not in skip],
    }
    header["accessors"] = []
    body = bytearray()
    roles = {}
    for mesh in header["meshes"]:
        (p,) = mesh["primitives"]
        if p.get("mode", 4) != 4:
            raise ValueError("Expected triangles")
        roles[p["indices"]] = "INDEX"
        for role in ("POSITION", "NORMAL"):
            roles[p["attributes"][role]] = role

    for i, a in enumerate(doc["accessors"]):
        if i not in roles:
            header["accessors"].append(None)
            continue
        role = roles[i]
        v = doc["bufferViews"][a["bufferView"]]
        count = a["count"] * (1 if role == "INDEX" else 3)
        code = {5125: "I", 5123: "H", 5126: "f"}[a["componentType"]]
        if (
            v.get("buffer", 0)
            or "sparse" in a
            or "byteStride" in v
            or (role == "INDEX") != (a["type"] == "SCALAR")
            or (role == "INDEX") == (code == "f")
        ):
            raise ValueError("Unsupported geometry layout")
        src = v.get("byteOffset", 0) + a.get("byteOffset", 0)
        values = array(code)
        values.frombytes(data[src : src + count * values.itemsize])
        _le(values)
        if len(values) != count:
            raise ValueError("Truncated GLB accessor")
        body.extend(bytes((-len(body)) % 4))
        entry = {"offset": len(body), "size": count, "role": role}
        if role == "INDEX":
            packed = array("H", values)
        elif role == "NORMAL":
            packed = array("b", (round(max(-1, min(1, x)) * 127) for x in values))
        else:
            coords = [round(v * 1_000_000) for v in values]
            origin = []
            for axis in range(3):
                row = coords[axis::3]
                lo, hi = min(row), max(row)
                if hi - lo > 65535:
                    raise ValueError(f"{axis=}: part exceeds 65.535 mm extent")
                origin.append((hi + lo + 1) // 2)
            entry["origin"] = origin
            packed = array("h", (v - origin[k % 3] for k, v in enumerate(coords)))
        body.extend(_le(packed).tobytes())
        header["accessors"].append(entry)

    meta = json.dumps(header, separators=(",", ":"), ensure_ascii=False).encode()
    meta += b" " * ((-len(meta)) % 4)
    return struct.pack("<I", len(meta)) + meta + body
