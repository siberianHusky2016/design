"""Build the Red V3.10 A1 project, matching PETG STL sets and numbered bed map.

Run from the repository root with python -m cams.Toytem.src.v3.export.
The full kit prints the white sleeve last. The black cover has a flush white logo.
The V3.9 upgrade prints only the new front cover, part 16.
"""

import json
from collections.abc import Callable
from dataclasses import dataclass, replace
from io import BytesIO
from itertools import combinations
from types import ModuleType
from xml.etree import ElementTree as ET
from zipfile import ZipFile

import numpy as np
import trimesh
from manifold3d import Manifold
from matplotlib.collections import PolyCollection
from matplotlib.figure import Figure
from matplotlib.patches import Circle
from shapely.geometry import box

from design.components.printing import bambu as bp
from design.components.printing.bambu import archive, translation
from design.components.printing.profiles import a1_petg, add_third_slot
from design.products.toytem.parts.axle import ORIGINAL as ORIGINAL_AXLE
from design.products.toytem.parts.axle import AxleSpec
from design.products.toytem.parts.spring import BASE as ORIGINAL_SPRING
from design.products.toytem.parts.spring import SpringSpec
from shared.cams.model import mesh_of
from shared.cams.paths import TOYTEM

from . import model as m

TITLE = "Toytem Red V3.10"
OUT = TOYTEM / "prints/Red-V3"
CORE = "{http://schemas.microsoft.com/3dmanufacturing/core/2015/02}"
MODEL = "3D/3dmodel.model"
SETTINGS = "Metadata/model_settings.config"
COLORS = {"white": "#FFFFFF", "black": "#141414"}
BRIM = 4.0
NAMES = {2: "1 - Frame and covers", 1: "2 - White parts"}
UPGRADE_LABEL = "16 Trigger logo cover"
LOW_LABEL = "16 Low purge logo cover"
CAP_OPTIONS = {"Upgrade": m.LOGO_DEPTH, "Low purge cap": 0.2}


@dataclass(frozen=True)
class PlateSpec:
    """Per-project inputs. Defaults reproduce the original Red V3.10 archives."""

    title: str = TITLE
    accent: str = "red"
    color: str = m.RED
    frame: Callable[[], Manifold] = m.frame
    stem_masks: Callable[[int], Manifold] = m.stem_masks
    stem_trim: Callable[[int], Manifold] = m.stem_trim
    clock_deg: float = 0
    numbers: frozenset[int] = frozenset(range(1, 18))
    positions: tuple[tuple[int, float, float], ...] = ()
    mixed_name: str = NAMES[2]
    description: str = "Keep both groups in place. Print the white sleeve group last."
    separate_springs: bool = False
    # Keep the artwork, supports and fit checks on the same physical parts.
    grip: ModuleType = m
    spring_spec: SpringSpec = ORIGINAL_SPRING
    axle_spec: AxleSpec = ORIGINAL_AXLE
    keyed_grip: bool = False
    logo_part: int = 16
    black_brim: str = "outer_only"
    black_brim_width: float = BRIM
    print_overrides: tuple[tuple[str, str], ...] = ()

    @property
    def spring_turn(self):
        """Orient the strip on the same print face in both three-group kits."""
        return 90 if self.accent_ids else 0

    @property
    def logo_depth(self):
        return self.grip.LOGO_DEPTH

    @property
    def accent_cap(self):
        # Full-size plates have a third spool. Two-spool batches keep 16 black.
        return self.logo_part == 3 and {1, 16} <= self.numbers

    @property
    def accent_ids(self):
        ids = {6, 7, 12, 13} if self.separate_springs else set()
        if self.accent_cap:
            ids.add(16)
        return ids

    @property
    def groups(self):
        """Sequential objects in print order, keyed by their primary filament."""
        if self.numbers == {2, 3, 16}:
            return {"black": self.mixed_name}
        if self.accent_ids:
            label = (
                "springs and cap"
                if self.separate_springs and self.accent_cap
                else ("springs" if self.separate_springs else "cap")
            )
            return {
                self.accent: f"1 - {self.accent.title()} {label}",
                "black": "2 - " + self.mixed_name.removeprefix("1 - "),
                "white": "3 - White parts",
            }
        return {"black": self.mixed_name, "white": NAMES[1]}

    @property
    def spools(self):
        if 1 not in self.numbers:
            return COLORS
        return {**COLORS, self.accent: self.color}

    def frame_origin(self, part):
        return part.body.bounds[0] - np.array(
            self.frame().rotate((0, -90, 0)).bounding_box()[:3]
        )


RED = PlateSpec()
SPOOLS = RED.spools


@dataclass
class Part:
    label: str
    color: str
    body: trimesh.Trimesh
    support: bool

    @property
    def spring(self):
        return self.label.endswith(" spring")

    @property
    def footprint(self):
        return box(*self.body.bounds[:, :2].ravel())


def layout(parts, *, spec=RED):
    """Keep the tall white axle sleeve last. Seat each cover face down."""
    zones = {color: [] for color in spec.groups}
    centers = {
        1: (218, 128),
        2: (166, 211),
        3: (166, 137),
        4: (27.5, 25),
        5: (60.5, 25),
        6: (24.5, 230),
        7: (60.5, 230),
        8: (42.5, 199),
        9: (42.5, 165),
        10: (42.5, 131),
        11: (42.5, 97),
        12: (24.5, 63),
        13: (60.5, 63),
        14: (156, 17),
        15: (176, 17),
        16: (166, 81),
        17: (166, 43.5),
    }
    centers.update({n: (x, y) for n, x, y in spec.positions})
    assert spec.numbers <= set(range(1, len(parts) + 1)) <= centers.keys()
    for n, (name, color, solid, support) in enumerate(parts, 1):
        if n not in spec.numbers:
            continue
        assert color == ("white" if 4 <= n <= 13 else "black"), name
        if n in (2, 3, 16, 17):
            solid = solid.rotate((0, 0, 90))
        if spec.spring_turn and n in (6, 7, 12, 13):
            solid = solid.rotate((0, 0, spec.spring_turn))
        if n in spec.accent_ids:
            color = spec.accent
        body = mesh_of(solid)
        body.apply_translation(
            np.r_[centers[n] - body.bounds.mean(0)[:2], -body.bounds[0, 2]]
        )
        lo, hi = body.bounds
        assert min(lo[:2]) > 8 and max(hi[:2]) < 248 and abs(lo[2]) < 1e-5, (
            name,
            body.bounds,
        )
        assert hi[2] < (256 if color == "white" else 25)
        zones[color].append(Part(f"{n:02} {name}", color, body, support))
    springs = [
        p
        for p in zones.get(spec.accent if spec.separate_springs else "white", ())
        if p.spring
    ]
    assert [p.label[:2] for p in springs] in ([], ["06", "07", "12", "13"])
    for working, spare in zip(springs[:2], springs[2:], strict=True):
        assert np.allclose(
            working.body.triangles - working.body.bounds[0],
            spare.body.triangles - spare.body.bounds[0],
            atol=1e-5,
            rtol=0,
        )
    for color, group in zones.items():
        for a, b in combinations(group, 2):
            assert a.footprint.distance(b.footprint) > (9 if color == "black" else 4), (
                a.label,
                b.label,
            )
    # The optional spring batch sits above the white group on the left.
    for group in (v for k, v in zones.items() if k != "black"):
        gap = min(p.body.bounds[0, 0] for p in zones["black"]) - max(
            p.body.bounds[1, 0] for p in group
        )
        assert gap - spec.black_brim_width > 73, gap
    if spec.accent_ids:
        assert {int(p.label[:2]) for p in zones[spec.accent]} == spec.accent_ids
        gap = min(p.body.bounds[0, 1] for p in zones[spec.accent]) - max(
            p.body.bounds[1, 1] for p in zones["white"]
        )
        assert gap > 73, gap
    return zones


def upgrade(zones):
    """Center the completed cover before splitting its colors."""
    cover = next(p for p in zones["black"] if p.label.startswith("16 "))
    delta = np.r_[[128, 128] - cover.body.bounds.mean(0)[:2], 0]
    return {"black": [replace(cover, body=cover.body.copy().apply_translation(delta))]}


def profile(is_upgrade=False, *, low_purge=False, spec=RED):
    cfg = a1_petg()
    assert cfg["printer_settings_id"] == "Bambu Lab A1 0.4 nozzle"
    assert cfg["filament_colour"] == list(COLORS.values())
    assert cfg["filament_settings_id"] == ["Bambu PETG Basic @BBL A1"] * 2
    if not is_upgrade and 1 in spec.numbers:
        add_third_slot(cfg)
        cfg.update(
            filament_colour=list(spec.spools.values()),
            default_filament_colour=list(spec.spools.values()),
            flush_volumes_matrix=[
                "0",
                "121",
                "272",
                "576",
                "0",
                "440",
                "570",
                "183",
                "0",
            ],
        )
    # Black first lets white finish layer one and start layer two.
    # A single white layer needs only one switch when white prints first.
    first = ["2", "3", "1"]
    if is_upgrade or 1 not in spec.numbers:
        first = ["1", "2"] if low_purge else ["2", "1"]
    changes = {
        "print_sequence": "by object",
        "first_layer_print_sequence": first,
        "enable_prime_tower": "0",
        "wall_loops": "4",
        "wall_generator": "arachne",
        "elefant_foot_compensation": "0.15",
        "enable_support": "0",
        "support_on_build_plate_only": "1",
        "support_object_xy_distance": "0.45",
        "support_type": "normal(manual)",
        "support_style": "snug",
        "support_interface_top_layers": "3",
        "support_interface_spacing": "0.25",
        "support_top_z_distance": "0.2",
        "support_threshold_angle": "35",
        "flush_into_support": "0",
        "support_filament": "2",
        "support_interface_filament": "2",
        "brim_type": "no_brim",
        "brim_width": str(BRIM),
        "brim_object_gap": "0.1",
    }
    for key, value in spec.print_overrides:
        changes[key] = [value] if isinstance(cfg.get(key), list) else value
    mods = cfg["different_settings_to_system"]
    mods[0] = ";".join(sorted(set(mods[0].split(";")).union(changes)))
    cfg.update(changes, curr_bed_type="Textured PEI Plate")
    return cfg


def frame_volumes(base, layers, *, spec=RED):
    """Keep both colors of 01 on the very same assembly transform."""
    origin = spec.frame_origin(base)

    def part(name, color, solid):
        body = mesh_of(solid.rotate((0, -90, 0))).apply_translation(origin)
        assert body.is_volume and body.body_count == 1, name
        return Part("01 " + name, color, body, m.RAIL_BED > 0)

    frame = spec.frame()
    core = frame - spec.stem_masks(layers)
    assert len(core.decompose()) == 1
    black = [part("Frame core", "black", core)]
    accents = []
    remade = core
    # X is print height. Z identifies the left or right rail in the grip view.
    trims = sorted(
        spec.stem_trim(layers).decompose(),
        key=lambda x: (x.bounding_box()[0] > m.RAIL_X, x.bounding_box()[2] < 0),
    )
    assert len(trims) == 4
    for i, trim in enumerate(trims):
        face = "Bed" if i < 2 else "Grip"
        rail = "left" if i % 2 == 0 else "right"
        accent = part(f"{face} face - {rail} accent", spec.accent, trim)
        limits = (0.0, 0.2 * layers) if i < 2 else (4.4 - 0.2 * layers, 4.4)
        assert np.allclose(
            accent.body.bounds[:, 2], np.array(limits) + m.RAIL_BED, atol=1e-5
        )
        assert np.allclose(
            accent.body.bounds[:, 1] - origin[1], [m.TRIM_LOW, m.TRIM_HIGH], atol=1e-5
        )
        accents.append(accent)
        remade += trim
    assert abs(sum(k.body.volume for k in [*black, *accents]) - base.body.volume) < 0.01
    assert len(remade.decompose()) == 1
    assert (remade - frame).volume() < 1e-5
    assert (frame - remade).volume() < 1e-5
    return [*black, *accents]


def logo_geometry(grip, number, depth):
    """Return carrier and inlay in the same print coordinates, before XY placement."""
    if number == 3:
        carrier, ink = grip.wing(False), grip.rear_inlay(depth)

        def orient(solid):
            return solid.rotate((0, -90, 0)).rotate((0, 0, 90))
    elif number == 16:
        carrier, ink = grip.cover(True), grip.logo_inlay(depth)

        def orient(solid):
            return grip.cover_print(solid, True).rotate((0, 0, 90))
    else:
        raise ValueError("Logo requires the back body or the screw cover.")
    return carrier, ink, orient


def cover_volumes(base, depth, grip=m, number=16):
    """Apply the carrier's transform to the base and every white region."""
    solid, inlay, placed = logo_geometry(grip, number, depth)
    origin = base.body.bounds[0] - np.asarray(placed(solid).bounding_box()[:3])
    core = solid - inlay if number == 3 else grip.cover_base(depth)
    regions = sorted(inlay.decompose(), key=lambda a: a.bounding_box()[1])
    assert len(regions) == 3
    assert (inlay - solid).volume() < 1e-5 and (inlay ^ core).volume() < 1e-5
    assert (solid - (core + inlay)).volume() < 1e-5
    parts = [
        Part(
            "16 Logo cover base" if number == 16 else "03 Trigger back",
            "black",
            mesh_of(placed(core)).apply_translation(origin),
            False,
        )
    ]
    for i, region in enumerate(regions, 1):
        body = mesh_of(placed(region)).apply_translation(origin)
        assert np.allclose(body.bounds[:, 2], [0, depth], atol=1e-5)
        parts.append(Part(f"{number:02} White inlay {i}", "white", body, False))
    assert all(p.body.is_volume and p.body.body_count == 1 for p in parts)
    assert abs(sum(p.body.volume for p in parts) - base.body.volume) < 0.001
    return parts


def color_zones(zones, layers=m.TRIM_LAYERS, *, depth=None, spec=RED):
    """Keep the frame and cap in the first object with their registered volumes."""
    assembled = []
    for p in zones["black"]:
        if p.label.startswith("01 "):
            assembled.extend(frame_volumes(p, layers, spec=spec))
        elif int(p.label[:2]) == spec.logo_part:
            assembled.extend(
                cover_volumes(
                    p,
                    depth if depth is not None else spec.logo_depth,
                    spec.grip,
                    spec.logo_part,
                )
            )
        else:
            assembled.append(p)
    return {**zones, "black": assembled}


def support_mask(part, origin):
    """Enforce support on the slotted rails and the elevated thumb arch.

    Bed X points along negative assembly Z. Keep enforcers outside the
    windows, rail slots and ribbon passages so all supports lift off below.
    """
    xyz = part.body.triangles_center
    y = xyz[:, 1] - origin[1]
    z = origin[0] - xyz[:, 0]
    arch = m.thumb_bridge().bounding_box()
    rails = (y > m.lower_eye().bounding_box()[4] - 0.1) & (y < m.EXIT - 0.1)
    thumb = (y > arch[1] - 0.1) & (y < arch[4] + 0.1) & (z > arch[2]) & (z < arch[5])
    return (
        (part.body.face_normals[:, 2] < -0.60)
        & (rails | thumb)
        & (xyz[:, 2] > 0.3)
        & (xyz[:, 2] < m.RAIL_BED + 1.1)
    )


def package(zones, layers=m.TRIM_LAYERS, *, depth=None, spec=RED):
    """The white sleeve prints last in the kit. The upgrade uses one group."""
    is_upgrade = len(zones) == 1
    depth = spec.logo_depth if depth is None else depth
    assert depth == spec.logo_depth or (is_upgrade and depth in CAP_OPTIONS.values())
    low_purge = depth == 0.2
    assert is_upgrade or not low_purge
    zones = color_zones(zones, layers, depth=depth, spec=spec)
    if not is_upgrade and 1 in spec.numbers:
        frame_origin = spec.frame_origin(zones["black"][0])
    title = spec.title
    if is_upgrade and spec.logo_part == 16:
        title += " - Low purge cap" if low_purge else " - Upgrade"
    items = [(p.label, p.body) for group in zones.values() for p in group]
    cfg = profile(is_upgrade, low_purge=low_purge, spec=spec)
    files = bp.project_files([(title, COLORS["white"], items)], title, profile=cfg)
    ET.register_namespace("", CORE[1:-1])
    root = ET.fromstring(files[MODEL])
    root.set("xmlns:BambuStudio", "http://schemas.bambulab.com/package/2021")
    root.find(f"{CORE}metadata[@name='Application']").text = (
        "BambuStudio-" + cfg["version"]
    )
    description = (
        f"Print cover 16 with its {depth:.2f} mm white mark against the bed. Use white in slot 1 and black in slot 2."
        if is_upgrade and spec.logo_part == 16
        else spec.description
    )
    root.find(f"{CORE}metadata[@name='Description']").text = (
        description + " Tabletop toy only. Never use for climbing."
    )
    res = root.find(CORE + "resources")
    build = root.find(CORE + "build")
    bases = res.find(CORE + "basematerials")
    bases.clear()
    bases.set("id", "1")
    build.clear()
    leaves = {}
    for obj in res.findall(CORE + "object"):
        if obj.find(CORE + "mesh") is None:
            res.remove(obj)
        else:
            leaves[obj.get("name")] = obj
    config = ET.Element("config")
    plate = ET.Element("plate")
    bp.metadata(plate, plater_id=1, plater_name=title, locked="false")
    spools = COLORS if is_upgrade else spec.spools
    for color, hex_color in spools.items():
        ET.SubElement(bases, CORE + "base", name=color, displaycolor=hex_color + "FF")
    for color, group in zones.items():
        slot = list(spec.spools).index(color) + 1
        key = str(100 + slot)
        label = spec.groups[color]
        if is_upgrade and spec.logo_part == 16:
            label = LOW_LABEL if low_purge else UPGRADE_LABEL
        origin = np.mean([p.body.bounds.mean(0) for p in group], axis=0)
        parent = ET.SubElement(res, CORE + "object", id=key, name=label, type="model")
        children = ET.SubElement(parent, CORE + "components")
        ET.SubElement(build, CORE + "item", objectid=key, transform=translation(origin))
        meta = ET.SubElement(config, "object", id=key)
        bp.metadata(
            meta,
            name=label,
            extruder=slot,
            enable_support=int(any(p.support for p in group)),
        )
        # Auto brim singles out the upright sleeve on the white group.
        # An outer brim on that whole assembly would join the spring turns.
        brim = {"black": spec.black_brim, "white": "auto_brim"}.get(color, "no_brim")
        bp.metadata(
            meta,
            brim_type="no_brim" if is_upgrade else brim,
            brim_width=spec.black_brim_width if color == "black" else BRIM,
        )
        for p in group:
            leaf = leaves.pop(p.label)
            extruder = list(spec.spools).index(p.color) + 1
            leaf.set("pindex", str(extruder - 1))
            if p.support:
                # Bambu triangle-selector state 4 is a support enforcer.
                for face, paint in zip(
                    leaf.iter(CORE + "triangle"),
                    support_mask(p, frame_origin),
                    strict=True,
                ):
                    if paint:
                        face.set("paint_supports", "4")
            pid = leaf.get("id")
            ET.SubElement(
                children,
                CORE + "component",
                objectid=pid,
                transform=translation(p.body.bounds.mean(0) - origin),
            )
            volume = ET.SubElement(meta, "part", id=pid, subtype="normal_part")
            bp.metadata(
                volume, name=p.label, extruder=extruder, enable_support=int(p.support)
            )
            # A fourth perimeter turns back before landing on the ledge
            # over the flared slot. Keep the other parts at four walls.
            if p.label.startswith(("02 ", "03 ")) and p.color == "black":
                bp.metadata(volume, wall_loops=3)
                # Two solid backing layers under the fused rear emblem.
                if spec.logo_part == 3 and p.label.startswith("03 "):
                    bp.metadata(volume, bottom_shell_layers=round(depth / 0.2) + 2)
        bp.metadata(
            ET.SubElement(plate, "model_instance"),
            object_id=key,
            instance_id=0,
            identify_id=slot,
        )
    assert not leaves
    config.append(plate)
    files[MODEL] = ET.tostring(root, encoding="utf-8", xml_declaration=True)
    files[SETTINGS] = ET.tostring(config, encoding="utf-8", xml_declaration=True)
    files[bp.SETTINGS] = json.dumps(cfg, sort_keys=True).encode()
    return files


def registered_stls(printed, *, spec=RED):
    """Load each pair of files as one multipart object, sharing its original origin."""
    group = printed["black"]
    pairs = {}
    if spec.logo_part in spec.numbers:
        key = f"{spec.logo_part:02}"
        logo = [p.body for p in group if p.label.startswith(key + " ")]
        pairs[f"Logo/{key} Base - black"] = logo[0]
        pairs[f"Logo/{key} Emblem - white"] = trimesh.util.concatenate(logo[1:])
    if 1 in spec.numbers:
        pairs["Frame/01 Base - black"] = group[0].body
        pairs[f"Frame/01 Rail accents - {spec.accent}"] = trimesh.util.concatenate(
            [p.body for p in group if p.color == spec.accent]
        )
    return pairs


def verify_project(project, printed, *, depth=None, spec=RED):
    """Read the kit or upgrade back, including every placed colored volume."""
    with ZipFile(project) as z:
        assert z.testzip() is None
        root = ET.fromstring(z.read(MODEL))
        cfg = ET.fromstring(z.read(SETTINGS))
        assert json.loads(z.read(bp.SETTINGS)) == profile(
            len(printed) == 1, low_purge=depth == 0.2, spec=spec
        )
    (plate,) = cfg.findall("plate")
    leaves = {
        o.get("id"): o for o in root.find(CORE + "resources").findall(CORE + "object")
    }

    def shift(o):
        return np.fromstring(o.get("transform"), sep=" ")[-3:]

    def value(o, key):
        return o.find(f"metadata[@key='{key}']").get("value")

    groups = zip(
        printed.items(),
        root.find(CORE + "build"),
        cfg.findall("object"),
        plate.findall("model_instance"),
        strict=True,
    )
    if "white" in printed and 1 in spec.numbers:
        frame_origin = spec.frame_origin(printed["black"][0])
    for (color, group), item, meta, inst in groups:
        slot = list(spec.spools).index(color) + 1
        oid = item.get("objectid")
        assert oid == meta.get("id") == value(inst, "object_id")
        assert int(value(meta, "extruder")) == slot
        for p, ref, part in zip(
            group,
            leaves[oid].find(CORE + "components"),
            meta.findall("part"),
            strict=True,
        ):
            leaf = leaves[ref.get("objectid")]
            wall_setting = part.find("metadata[@key='wall_loops']")
            if p.label.startswith(("02 ", "03 ")) and p.color == "black":
                assert wall_setting is not None and wall_setting.get("value") == "3"
            else:
                assert wall_setting is None
            assert leaf.get("id") == part.get("id") and p.label == value(
                part, "name"
            ) == leaf.get("name")
            assert (
                list(spec.spools).index(p.color) + 1
                == int(leaf.get("pindex")) + 1
                == int(value(part, "extruder"))
            )
            vertices = [
                [float(v.get(k)) for k in "xyz"] for v in leaf.iter(CORE + "vertex")
            ]
            faces = [
                [int(f.get(k)) for k in ("v1", "v2", "v3")]
                for f in leaf.iter(CORE + "triangle")
            ]
            assert np.allclose(
                vertices + shift(item) + shift(ref),
                p.body.vertices,
                atol=2e-6,
                rtol=0,
            )
            assert np.array_equal(faces, p.body.faces)
            masks = [
                f.get("paint_supports") == "4" for f in leaf.iter(CORE + "triangle")
            ]
            if p.support:
                assert np.array_equal(masks, support_mask(p, frame_origin))
            else:
                assert not any(masks)


def verify(project, stls, zones, *, spec=RED, include_caps=True):
    """Compare all exported meshes to the oriented physical parts."""
    printed = color_zones(zones, spec=spec)
    verify_project(project, printed, spec=spec)
    if include_caps:
        for name, depth in CAP_OPTIONS.items():
            verify_project(
                project.with_name(f"{TITLE} {name} A1.3mf"),
                color_zones(upgrade(zones), depth=depth),
                depth=depth,
            )
    if stls is None:
        return
    with ZipFile(stls) as z:
        assert z.testzip() is None

        def read(name):
            return trimesh.load_mesh(BytesIO(z.read(name + ".stl")), file_type="stl")

        for name, body in registered_stls(printed, spec=spec).items():
            mesh = read(name)
            assert mesh.is_volume and np.allclose(
                mesh.triangles, body.triangles, atol=2e-5, rtol=0
            )
        for slot, (color, group) in enumerate(zones.items(), 1):
            all_stl = read(f"Sets/{slot} {color.title()}")
            assert all_stl.body_count == len(group) and all_stl.is_volume
            assert np.allclose(
                all_stl.triangles,
                np.vstack([p.body.triangles for p in group]),
                atol=2e-5,
                rtol=0,
            )
            for p in group:
                single = read(f"Parts/{p.label}")
                assert single.is_volume and single.body_count == 1
                assert np.allclose(
                    single.triangles, p.body.triangles, atol=2e-5, rtol=0
                )


def write_project(zones, project, stls=None, *, spec=RED, include_caps=False):
    """Write and verify one A1 plate and its optional STL set."""
    archive(project, package(zones, spec=spec))
    if include_caps:
        for name, depth in CAP_OPTIONS.items():
            archive(
                project.with_name(f"{TITLE} {name} A1.3mf"),
                package(upgrade(zones), depth=depth),
            )
    if stls is not None:
        write_stls(zones, stls, spec=spec)
    verify(project, stls, zones, spec=spec, include_caps=include_caps)


def write_stls(zones, stls, *, spec=RED):
    files = {}
    for slot, (color, group) in enumerate(zones.items(), 1):
        bodies = [p.body for p in group]
        files[f"Sets/{slot} {color.title()}.stl"] = trimesh.util.concatenate(
            bodies
        ).export(file_type="stl")
        for p in group:
            files[f"Parts/{p.label}.stl"] = p.body.export(file_type="stl")
    for name, body in registered_stls(color_zones(zones, spec=spec), spec=spec).items():
        files[name + ".stl"] = body.export(file_type="stl")
    archive(stls, files)


def export(parts, out=OUT):
    zones = layout(parts)
    project, stls = out / (TITLE + " A1.3mf"), out / (TITLE + " STLs.zip")
    write_project(zones, project, stls, include_caps=True)
    bed_map(zones, out / "plate.png")


def bed_map(zones, path, *, spec=RED):
    """Orthographic preview in actual bed coordinates. Omit the slicer's brim."""
    fig = Figure(figsize=(12.8, 8), facecolor="#faf9f5")
    ink, gray = "#1d2a30", "#526471"
    # Blue has enough contrast for white numbers at the exact spool color.
    highlight = {"red": "#bc3034", "orange": "#b25012"}.get(spec.accent, spec.color)
    ax = fig.add_axes([0.048, 0.107, 0.5, 0.8], aspect="equal", facecolor="#c3ced2")
    ticks = np.arange(0, 257, 32)
    ax.set(xticks=ticks, yticks=ticks, xlim=(0, 256), ylim=(0, 256))
    ax.tick_params(length=0, pad=6, colors=gray, labelsize=8)
    ax.grid(color="white", alpha=0.46, linewidth=0.7)
    ax.set_axisbelow(True)
    for edge in ax.spines.values():
        edge.set_color("#9cabb1")
    ax.set_title(
        "A1   /   256 × 256 mm", loc="left", color=ink, size=12, weight="bold", pad=12
    )
    ax.set_title(
        "TOP VIEW     •     32 mm GRID", loc="right", color=gray, size=9, pad=12
    )
    for group in zones.values():
        for p in group:
            body = p.body
            ids = np.where(body.face_normals[:, 2] > 0.0001)[0]
            ids = ids[np.argsort(body.triangles_center[ids, 2])]
            pts = body.triangles[ids, :, :2]
            shade = body.face_normals[ids] @ [-0.43, 0.51, 0.72]
            depth = body.triangles_center[ids, 2] / body.extents[2]
            if p.color == "white":
                rgb = (0.64 + 0.30 * shade + 0.14 * depth)[:, None] * [1, 1, 0.985]
            elif p.color == spec.accent:
                pigment = (
                    np.frombuffer(bytes.fromhex(spec.color[1:]), dtype=np.uint8) / 255
                )
                rgb = (0.56 + 0.5 * shade + 0.12 * depth)[:, None] * pigment
            else:
                rgb = (0.055 + 0.13 * shade + 0.058 * depth)[:, None] * [
                    0.86,
                    0.98,
                    1.1,
                ]
            ax.add_collection(
                PolyCollection(
                    pts + [0.45, -0.85],
                    facecolor="#89989e",
                    edgecolor="face",
                    linewidth=0.3,
                )
            )
            ax.add_collection(
                PolyCollection(
                    pts, facecolor=rgb.clip(0, 1), edgecolor="face", linewidth=0.24
                )
            )
            x, y = body.bounds.mean(0)[:2]
            n = int(p.label[:2])
            # Keep the leaders outside the tightly packed pair of columns.
            small_label = False
            if spec.accent_cap and not spec.separate_springs and n in (8, 9, 10, 11):
                x = 4.0
                small_label = True
                ax.plot([x, body.bounds[0, 0] - 0.4], [y, y], color=highlight, lw=0.8)
            elif (
                spec.accent_cap
                and not spec.separate_springs
                and n in (4, 5, 6, 7, 12, 13)
            ):
                x = 104
                ax.plot([body.bounds[1, 0] + 1.0, x], [y, y], color=highlight, lw=0.9)
            elif spec.separate_springs and spec.accent_cap and n == 16:
                y -= 28
                ax.plot([x, x], [body.bounds[0, 1] - 1, y], color=highlight, lw=0.9)
            elif p.spring and spec.positions:
                direction = -1 if n in (6, 12) else 1
                edge = body.bounds[int(direction > 0), 0] + direction
                x += direction * (13 if direction < 0 and spec.accent_cap else 17)
                ax.plot([edge, x], [y, y], color=highlight, lw=0.9)
            elif spec.separate_springs and n in (4, 5):
                y -= 21
                ax.plot([x, x], [body.bounds[0, 1] - 1, y], color=highlight, lw=0.9)
            elif n in (1, 4, 5, 6, 7, 12, 13):
                top = n in (1, 6, 7)
                edge = body.bounds[int(top), 1] + (1 if top else -1)
                y = {1: 235, 4: 10, 5: 10, 6: 248, 7: 248, 12: 44, 13: 44}[n]
                ax.plot([x, x], [edge, y], color=highlight, lw=0.9)
            else:
                d = (
                    1
                    if p.color == "white" or (n == 15 and spec.separate_springs)
                    else -1
                )
                x += d * (37 if p.color == "white" else 16 if n in (14, 15) else 26)
                ax.plot(
                    [body.bounds[(d + 1) // 2, 0] + 1.5 * d, x],
                    [y, y],
                    color=highlight,
                    lw=0.9,
                )
            ax.add_patch(
                Circle(
                    (x, y),
                    3.75 if small_label else 6.2,
                    color=highlight,
                    lw=0,
                    zorder=3,
                )
            )
            ax.text(
                x,
                y,
                p.label[:2],
                color="white",
                size=7.2 if small_label else 9,
                ha="center",
                va="center",
                weight="bold",
                zorder=4,
            )

    # Show only the grip face stripes here. The reverse faces the bed.
    for p in color_zones(zones, spec=spec)["black"]:
        if p.color == spec.accent and p.body.bounds[0, 2] > m.RAIL_BED + 0.5:
            triangles = p.body.triangles[p.body.face_normals[:, 2] > 0.0001, :, :2]
            ax.add_collection(
                PolyCollection(
                    triangles,
                    facecolor=spec.color,
                    edgecolor="face",
                    linewidth=0.15,
                    zorder=3,
                )
            )

    def note(x, y, text, size, color=ink, bold=False, align="left"):
        fig.text(
            x,
            y,
            text,
            va="center",
            ha=align,
            color=color,
            size=size,
            weight="bold" if bold else "normal",
        )

    note(
        0.30,
        0.043,
        "FRONT OF BED     •     BRIMS AND SUPPORTS OMITTED",
        8.5,
        gray,
        True,
        "center",
    )
    note(0.6, 0.93, spec.title, min(25, 485 / len(spec.title)), ink, True)
    note(0.6, 0.874, "0.4 mm nozzle    /    0.20 mm layers    /    PETG", 11, gray)
    y = 0.8
    for color, group in zones.items():
        note(
            0.6,
            y,
            spec.groups[color].upper(),
            12,
            highlight,
            True,
        )
        note(0.95, y, "HEIGHT", 8.5, gray, True, "right")
        for p in group:
            y -= 0.025 if spec.accent_ids else 0.029
            note(0.6, y, p.label[:2], 10, gray, True)
            note(
                0.643,
                y,
                f"Frame, {spec.accent} on both faces"
                if p.label.startswith("01 ")
                else "Cover, white logo down"
                if p.label.startswith("16 ") and spec.logo_part == 16
                else p.label[3:],
                11.5,
            )
            note(0.95, y, f"{p.body.extents[2]:.1f} mm", 10.5, gray, False, "right")
        y -= 0.062
    note(0.6, 0.185, "3 walls on triggers 02 and 03. Use 4 elsewhere.", 10, ink, True)
    note(0.6, 0.145, "Keep the supports under the rails and thumb arch.", 10, gray)
    note(
        0.6,
        0.106,
        f"Slot 1 white    /    Slot 2 black    /    Slot 3 {spec.accent}    •    PETG",
        9.8,
        gray,
    )
    note(
        0.6,
        0.045,
        "TABLETOP TOY ONLY    /    NEVER USE FOR CLIMBING",
        9,
        "#bc3034",
        True,
    )
    fig.savefig(path, dpi=165)


if __name__ == "__main__":
    from .model import print_parts

    export(print_parts())
