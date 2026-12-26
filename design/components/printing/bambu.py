"""Deterministic Bambu 3MF writer. Meshes use local bed coordinates in mm."""

import json
from pathlib import Path
from xml.etree import ElementTree as ET
from xml.sax.saxutils import escape, quoteattr
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from .profiles import p1s_petg

CORE = "{http://schemas.microsoft.com/3dmanufacturing/core/2015/02}"
MODEL = "3D/3dmodel.model"
MODEL_SETTINGS = "Metadata/model_settings.config"
SETTINGS = "Metadata/project_settings.config"
# Studio uses a two-column grid for three plates, with a 20% gap.
PITCH = 256 * 1.2
ORIGINS = ((0, 0), (PITCH, 0), (0, -PITCH))


def metadata(element, **values):
    for key, value in values.items():
        ET.SubElement(element, "metadata", key=key, value=str(value))


def project_files(plates, project_title, *, profile=None):
    """Write (name, #RRGGBB, [(part name, mesh in bed coordinates), ...]) triples."""
    if len(plates) not in (1, 3):
        raise ValueError("Expected one fit plate or three kit plates.")
    if profile is None:
        profile = p1s_petg([color for _, color, _ in plates])
    model = [
        (
            '<model xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02" '
            'xmlns:BambuStudio="http://schemas.bambulab.com/package/2021" xml:lang="en-US" unit="millimeter">'
        ),
        f'<metadata name="Application">BambuStudio-{profile["version"]}</metadata>',
        '<metadata name="BambuStudio:3mfVersion">1</metadata>',
        f'<metadata name="Title">{escape(project_title)} - tabletop souvenir only</metadata>',
        '<metadata name="Description">Print each plate once with its own PETG filament. Never use for climbing.</metadata>',
        '<resources><basematerials id="1">',
    ]
    for title, color, _ in plates:
        model.append(f'<base name={quoteattr(title)} displaycolor="{color}FF"/>')
    model.append("</basematerials>")
    settings = ET.Element("config")
    build = ET.Element("build")
    plate_settings = []
    index = 0
    for slot, ((title, _, bodies), (dx, dy)) in enumerate(zip(plates, ORIGINS), 1):
        plate = ET.Element("plate")
        metadata(plate, plater_id=slot, plater_name=title, locked="false")
        plate_settings.append(plate)
        for name, mesh in bodies:
            index += 1
            part, assembly = 2 * index, 2 * index + 1
            # Keep vertices close to zero. Only the build transform moves them
            # to the plate origin, preserving precision on the offset plates.
            center = mesh.bounds.mean(axis=0)
            x, y, z = center
            model.append(
                f'<object id="{part}" type="model" name={quoteattr(name)} pid="1" pindex="{slot - 1}"><mesh><vertices>'
            )
            model.extend(
                f'<vertex x="{a:.7f}" y="{b:.7f}" z="{c:.7f}"/>'
                for a, b, c in mesh.vertices - center
            )
            model.append("</vertices><triangles>")
            model.extend(
                f'<triangle v1="{a}" v2="{b}" v3="{c}"/>' for a, b, c in mesh.faces
            )
            model.append("</triangles></mesh></object>")
            model.append(
                f'<object id="{assembly}" type="model" name={quoteattr(name)}><components><component objectid="{part}"/></components></object>'
            )
            ET.SubElement(
                build,
                "item",
                objectid=str(assembly),
                transform=f"1 0 0 0 1 0 0 0 1 {x + dx:.7f} {y + dy:.7f} {z:.7f}",
            )
            obj = ET.SubElement(settings, "object", id=str(assembly))
            metadata(obj, name=name, extruder=slot)
            volume = ET.SubElement(obj, "part", id=str(part), subtype="normal_part")
            metadata(volume, name=name, extruder=slot)
            metadata(
                ET.SubElement(plate, "model_instance"),
                object_id=assembly,
                instance_id=0,
                identify_id=index,
            )
    settings.extend(plate_settings)
    model += ["</resources>", ET.tostring(build, encoding="unicode"), "</model>"]
    xml = '<?xml version="1.0" encoding="UTF-8"?>\n'
    types = (
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        '<Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/>'
        '<Override PartName="/Metadata/model_settings.config" ContentType="application/xml"/>'
        '<Override PartName="/Metadata/project_settings.config" ContentType="application/json"/></Types>'
    )
    rels = (
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="model" Target="/3D/3dmodel.model" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/></Relationships>'
    )
    return {
        "[Content_Types].xml": xml + types,
        "_rels/.rels": xml + rels,
        MODEL: xml + "".join(model),
        MODEL_SETTINGS: xml + ET.tostring(settings, encoding="unicode"),
        SETTINGS: json.dumps(profile, sort_keys=True, ensure_ascii=False),
    }


def archive(destination, files):
    """Write a reproducible project or mesh bundle. Do not embed host timestamps."""
    destination = Path(destination)
    destination.parent.mkdir(parents=True, exist_ok=True)
    with ZipFile(destination, "w") as out:
        for name, data in files.items():
            out.writestr(ZipInfo(name), data, compress_type=ZIP_DEFLATED)

    with ZipFile(destination) as z:
        assert z.testzip() is None


def write_project(destination, plates, project_title):
    """Write one or three single-color plates using the P1S PETG profile."""
    archive(destination, project_files(plates, project_title))


def values(node):
    return {m.get("key"): m.get("value") for m in node.findall("metadata")}


def set_value(node, key, value):
    for entry in node.findall("metadata"):
        if entry.get("key") == key:
            entry.set("value", str(value))
            return
    metadata(node, **{key: value})


def translation(xyz):
    return "1 0 0 0 1 0 0 0 1 " + " ".join(f"{v:.7f}" for v in xyz)
