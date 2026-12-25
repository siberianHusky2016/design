"""Offline Gold #2 assembly viewer, using the same geometry and paths as the A1 kit."""

import json
from urllib.parse import quote

import numpy as np
import trimesh

import gold_2 as g
from gold_2_export import ZONES

# isort: split
from cams.MildcountryV2.src import viewer as v

INFO = {
    "Stem": (
        (0, -29, 0),
        "One black stem and white loop. The 2 reads upright with the loop on top. Fit the trigger first, then insert the nut from the emblem side.",
    ),
    "Bridge": (
        (0, 0, 0),
        "The black bridge carries four curved pads and a driver tunnel between the axles. Seat the keyed pilot before tightening.",
    ),
    "Trigger": (
        (-44, -29, 0),
        "Black letters fill the top three layers. Align the rear guide rib with the rail groove. Face the finger scallops toward the head.",
    ),
    "Axle A": (
        (0, 0, -131),
        "Insert from the left, nearer the number face. The two ring grooves sit close to the center collar.",
    ),
    "Axle B": (
        (0, 0, 131),
        "Insert from the right, nearer the emblem face. The two grooves sit toward the ends.",
    ),
    "#6-32 × 2 in screw": (
        (0, 114, 0),
        "Paulin 846-725. Use the entire 50.8 mm screw. Insert it through the top of the bridge. Use a long #1 square driver.",
    ),
    "#6-32 hex nut": (
        (26, -29, 0),
        "Side-load one matching nut from the emblem side below the trigger. The slot holds two flats. The screw point stays inside the stem.",
    ),
}
STACK = {
    "inner lobe": (
        17,
        "The pivot turns on B. Point the stud toward the bridge. The return runs around A.",
    ),
    "spacer": (31, "Slide the flat 4 mm spacer over both axles between the lobes."),
    "outer lobe": (
        45,
        "The pivot turns on A. Point the stud toward the cap. The return runs around B.",
    ),
    "cap": (
        62,
        "Place the large pocket over the outer lobe boss. Both pads face the lobe. Both axle ends open inside the protective rims.",
    ),
}


def geometry(groups):
    meshes = []
    overlay = []
    offset = 0
    for i, (_, color, solid) in enumerate(groups):
        mesh = g.mesh(solid)
        if i:
            overlay.append(
                (
                    g.COLORS[color],
                    v.encode(np.arange(offset, offset + len(mesh.faces)), "<u4"),
                )
            )
        meshes.append(mesh)
        offset += len(mesh.faces)
    mesh = trimesh.util.concatenate(meshes)
    bits = 16 if len(mesh.vertices) < 65536 else 32
    return (
        v.encode(mesh.vertices),
        v.encode(mesh.faces, "<u2" if bits == 16 else "<u4"),
        bits,
        tuple(overlay),
    )


def dataset():
    steps = np.linspace(0, 1, v.STEPS + 1)
    poses = np.array([g.transforms(t) for t in steps])
    shapes = {}
    parts = []
    zone_number = {
        key: i for i, (_, _, layout) in enumerate(ZONES, 1) for key in layout
    }
    for n, part in enumerate(g.build() + g.hardware(), 1):
        if part.name in INFO:
            shift, note = INFO[part.name]
        else:
            side, what = part.name.split(" ", 1)
            z, note = STACK[what]
            shift = (0, 0, z if side == "Right" else -z)
        zone = zone_number.get(n)
        groups = g.materials(n) if zone else [(part.name, None, part.solid)]
        shape = geometry(groups)
        section = None
        if n in (1, 2):
            # The side camera looks down +Z. Keep the far half of each
            # part, including real exposed walls and the nut pocket.
            normal = part.matrix[2, :3]
            half = part.solid.trim_by_plane(normal, -part.matrix[2, 3])
            cut = geometry([(part.name, None, half)])
            section = shapes.setdefault(cut, len(shapes))
        parts.append(
            {
                "section": section,
                "name": part.name,
                "number": n,
                "zoneID": zone,
                "trim": None,
                "color": part.color,
                "metal": not zone,
                "material": ZONES[zone - 1][0] if zone else "Hardware",
                "note": note,
                "shift": shift,
                "shape": shapes.setdefault(shape, len(shapes)),
                "poses": v.movement(poses[:, n - 1]),
            }
        )
    tubes = [dict(g.paths(t, frames=True)) for t in steps]
    od, bore, h = g.a.TUBE
    barrel = geometry([("Tube", None, g.a.post(od, h, -h / 2, hole=bore))])
    for name in tubes[0]:
        for end, label in enumerate(("upper", "lower")):
            mats = np.array([row[name][end] for row in tubes])
            parts.append(
                {
                    "name": f"{name} {label} crimp",
                    "number": 0,
                    "zoneID": None,
                    "trim": None,
                    "color": "#8C969F",
                    "metal": True,
                    "material": "Hardware",
                    "kind": "cords",
                    "note": f"Tube center {g.grip.UPPER if not end else g.grip.LOWER:g} mm from the {'lobe eye' if not end else 'trigger'}.",
                    "shift": (0, 0, 0),
                    "shape": shapes.setdefault(barrel, len(shapes)),
                    "poses": v.movement(mats),
                }
            )
    kit = {
        "parts": parts,
        "axles": [-g.m.HALF, g.m.HALF],
        "routes": v.routing([g.lines(t) for t in steps]),
    }
    return json.dumps(
        {"kits": {"2": kit}, "shapes": list(shapes)}, separators=(",", ":")
    )


def export():
    page = (v.HERE / "viewer.html.in").read_text()

    def change(old, new):
        nonlocal page
        assert old in page, old
        page = page.replace(old, new)

    def block(start, end, new):
        i = page.index(start)
        change(page[i : page.index(end, i)], new)

    change("MildCountry V2", "MildCountry V2.2")
    change("Assembly guide", "Gold #2")
    change(
        '<button data-zone="grip">Grip</button>',
        '<button data-zone="grip">Grip</button><button data-zone="loop">Loop ↑</button><button data-zone="joint">Joint</button>',
    )
    change(
        "camera.lookAt(target);",
        'camera.up.set(0, zone === "loop" ? -1 : 1, 0); camera.lookAt(target);',
    )
    change(
        '} else if (zone === "grip") {',
        """ } else if (zone === "joint") {
      target.set(0,-72,0); width = 47; height = 80;
    } else if (zone === "loop") {
      target.y = bounds.min.y + 39;
      width = 78; height = 94;
    } else if (zone === "grip") {""",
    )
    change(
        "solo = false; zone = b.dataset.zone;",
        'solo = false; zone = b.dataset.zone; if (zone === "loop") {angle = "front"; yaw=tilt=0;}',
    )
    change(
        "function visible() {",
        """function sectionView() {
  const cut = zone === "joint" && !solo;
  for (const p of parts) {
    if (p.section != null) {
      p.object.geometry = geometry(cut ? p.section : p.shape).base;
      if (cut) p.object.children.forEach(c => c.visible = false);
    }
    if (cut) p.object.visible = [1,2,14,15].includes(p.number);
  }
  if (cut) {
    for (const supply of supplies) supply.object.visible = false;
    axes.forEach(line => line.visible = false);
    $("#hint").innerHTML = "Section through the stem<br>with the trigger hidden";
  }
}

function visible() {""",
    )
    change(
        "  schedule();\n}\n\nfunction details",
        "  sectionView(); schedule();\n}\n\nfunction details",
    )
    change(
        "if (selected) select(null); else fit();",
        """if (zone === "joint") {
    angle = "side"; yaw = -Math.PI/2; tilt=0; $("#explode").value = 0;
  }
  select(null);""",
    )
    change(
        '$("#explode").oninput = () => {',
        """$("#explode").oninput = () => {
  if(zone === "joint") reset("oblique","all");""",
    )
    change(
        '$("#fit").onclick = () => {select(null); reset()};',
        '$("#fit").onclick = () => {reset(); select(null)};',
    )
    change("0xfffcf7, 0xc7d1df, 1.55", "0xfffcf7, 0xc7d1df, 1.24")
    change("0xfff8ed, 2.05", "0xfff8ed, 1.80")
    change('record.material === "Silver"', "record.metal")
    change("code:pad(record.number)", 'code:record.plate ? pad(record.number) : "+"')
    change('name === "Trigger front"', 'name === "Trigger"')
    change("/cord|pull|line/i", "/wire/i")
    change(">Cords<", ">Wires<")
    change(">Paint<", ">Color details<")
    change("const coat = material(ink, true);", "const coat = material(ink, false);")
    change("see the cord<br>", "see wires, tubes<br>")
    change(
        "if (item.kind) item.object.geometry.dispose();",
        "if (item.points) item.object.geometry.dispose();",
    )
    change('parts.length + " printed parts"', '"13 printed parts"')
    change('size === "prototype" ? -6 : -bounds.max.z', "bounds.min.z")
    change(
        'item.kind === "cords" ? "Trigger cords"',
        'item.kind === "cords" ? "Wires and crimps"',
    )
    change('size === "prototype" ? "Prototype plate"', '!item.plate ? "Joint hardware"')
    change("height = -bounds.min.y - 32;", "height = -bounds.min.y - 10;")
    change(
        'document.title = "MildCountry V2.2 " + (size === "prototype" ? "prototype" : "#" + size) + " · Gold #2";',
        'document.title = "MildCountry V2.2 · Gold #2 assembly";',
    )
    block(
        "  const trial = size ===",
        "function select(item",
        """  $("#part-id").textContent = !item ? "Gold #2 · Tabletop toy" :
    item.plate ? "Part " + item.code + " · Zone " + pad(item.plate) + " · " + item.material : "Separate hardware or supply";
  $("#part").textContent = item?.name || "Gold #2 assembly";
  $("#description").textContent = !item ?
    "Use Joint to see the recessed screw and nut. Separate the parts to see the curved supports on the caps and bridge." :
    item.note || (item.kind === "cords" ? "One continuous wire joins the lobe and its pair of trigger ports." :
    "The elastic runs between the lobe stud and the opposite axle groove.");
}

""",
    )
    block(
        "for (const [n, kit] of Object.entries(kits))",
        'each("[data-angle]", b => b.onclick',
        """function loadHash() {
  const zone = location.hash.slice(1);
  if (!parts.length) mount(2);
  if (zone === "joint") { reset("side", "joint"); motion(); return; }
  if (["all","head","grip","loop"].includes(zone)) reset(zone === "loop" ? "front" : "oblique",zone);
}
window.addEventListener("hashchange", loadHash);
""",
    )
    change(
        'class="size" role="group" aria-label="Toy cam size"></div>',
        'class="size"><a href="next-iteration.html">Build guide</a><a href="'
        + quote(g.PROJECT.name)
        + '" download>A1 project ↓</a></div>',
    )
    change(
        "</style>",
        """.size a{font-weight:600;padding:7px 12px;color:#1c3d45;text-underline-offset:3px}
.size a:last-child{background:#183640;border-radius:6px;color:white;text-decoration:none}
.size{justify-content:center}.options{gap:6px 12px}.options label{font-size:13px}
@media(max-width:490px){.row .group button{padding-inline:5px;font-size:12px}}
#stage{background:radial-gradient(ellipse at 44% 50%,#fff,#dce4e6)}
</style>""",
    )
    # In the shared UI, list the four sequential zones on the single plate.
    change(".plate", ".zoneID")
    change('"Plate " + pad(item.zoneID)', '"Zone " + pad(item.zoneID)')
    change("p.zoneID === 3", "p.zoneID === 1")
    change("a[1][0].zoneID || 4", "a[1][0].zoneID || 5")
    change("b[1][0].zoneID || 4", "b[1][0].zoneID || 5")
    change("<!-- THREE -->", v.three_library())
    change("/* KITS */", dataset())
    g.VIEW.write_text(page)
    print(g.VIEW.name)


if __name__ == "__main__":
    export()
