"""Package a fit gauge or three Toytem plates as a Bambu Studio project."""

import json
from pathlib import Path
from xml.etree import ElementTree as ET
from xml.sax.saxutils import escape, quoteattr
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from shared.cams.paths import ROOT, prints

PROFILE = ROOT / "carabiners/CamD/prints/Cam D with Gate.3mf"
SETTINGS = "Metadata/project_settings.config"
# Studio uses a two-column grid for three plates, with a 20% gap.
PITCH = 256 * 1.2
ORIGINS = ((0, 0), (PITCH, 0), (0, -PITCH))


def _profile(destination, colors):
    """Read the repository's P1S/Generic PETG profile, without any clip geometry."""
    # A standalone kit can reuse the profile in its last generated copy.
    bundled = prints("Toytem") / "Toytem colors.3mf"
    template = next((path for path in (PROFILE, bundled, destination) if path.is_file()), None)
    if template is None:
        raise FileNotFoundError(
            f"An existing 3MF profile is required. Restore {PROFILE} or {bundled}."
        )
    with ZipFile(template) as archive:
        config = json.loads(archive.read(SETTINGS))
    if (
        config["printer_model"] != "Bambu Lab P1S"
        or config["nozzle_diameter"] != ["0.4"]
        or config["filament_type"] != ["PETG"] * 3
    ):
        raise ValueError(f"Expected a three-slot P1S 0.4 mm PETG project in {template}")
    config.update(
        # Retain the template's unused PETG slots for the single-plate gauge.
        filament_colour=colors + config["filament_colour"][len(colors):],
        extruder_colour=colors[:1],
        layer_height="0.2",
        initial_layer_print_height="0.2",
        wall_generator="arachne",
        wall_loops="3",
        sparse_infill_density="15%",
        elefant_foot_compensation="0.15",
        brim_type="no_brim",
        enable_support="0",
        enable_prime_tower="0",
        wipe_tower_x=["15"] * 3,
        wipe_tower_y=["220"] * 3,
        different_settings_to_system=[
            "brim_type;enable_prime_tower;wall_generator;wall_loops",
            "",
            "",
            "",
            "",
        ],
    )
    return config


def _metadata(element, **values):
    for key, value in values.items():
        ET.SubElement(element, "metadata", key=key, value=str(value))


def write_project(destination, plates, project_title="Toytem"):
    """Write (name, #RRGGBB, [(part name, mesh in bed coordinates), ...]) triples."""
    if len(plates) not in (1, 3):
        raise ValueError("Expected one fit plate or three kit plates.")
    destination = Path(destination)
    profile = _profile(destination, [color for _, color, _ in plates])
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
        _metadata(plate, plater_id=slot, plater_name=title, locked="false")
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
            model.extend(f'<triangle v1="{a}" v2="{b}" v3="{c}"/>' for a, b, c in mesh.faces)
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
            _metadata(obj, name=name, extruder=slot)
            volume = ET.SubElement(obj, "part", id=str(part), subtype="normal_part")
            _metadata(volume, name=name, extruder=slot)
            _metadata(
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
    files = {
        "[Content_Types].xml": xml + types,
        "_rels/.rels": xml + rels,
        "3D/3dmodel.model": xml + "".join(model),
        "Metadata/model_settings.config": xml + ET.tostring(settings, encoding="unicode"),
        SETTINGS: json.dumps(profile, sort_keys=True, ensure_ascii=False),
    }
    destination.parent.mkdir(parents=True, exist_ok=True)
    with ZipFile(destination, "w") as out:
        for name, data in files.items():
            out.writestr(ZipInfo(name), data, compress_type=ZIP_DEFLATED)
