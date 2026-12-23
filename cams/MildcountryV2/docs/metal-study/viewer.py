"""Build the standalone study.html viewer with the existing offline Three.js runtime."""

import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[3]))

from cams.MildcountryV2.src import model, viewer
from shared.cams.model import mesh_of

import mechanism

# Keep the trigger on its rail as the whole stem slides clear of the socket.
# Use the actual alternate CAD solid when both tabs are pressed. See check.py.
LIFT = 46
BODY = {
    "Stem": (
        (0, -LIFT, 0),
        "Both spring tabs are part of the stem. Slide the trigger over the tips first, then push the stem straight into the bridge. Check that both tabs spring out.",
    ),
    "Head bridge": (
        (0, 0, 0),
        "The two windows capture the stem tabs. With the wires unloaded, pinch both tabs inward and pull the stem straight out. The short end of the bridge stops the trigger.",
    ),
    "Trigger": (
        (0, -LIFT, 0),
        f"Slip the trigger over the two tabs and down onto the rail before fitting the bridge. Each of the four wire loops passes through a pair of holes centred {mechanism.LEVEL:g} mm from the rail centre.",
    ),
}
STACK = {
    "inner lobe": (
        19,
        "The round bore turns on sleeve B. The elastic runs from the inward-facing stud around sleeve A.",
    ),
    "spacer": (
        35,
        "One spacer spans both sleeves. It keeps the two lobes apart and leaves room for the trigger wires.",
    ),
    "outer lobe": (
        51,
        "The round bore turns on sleeve A. The elastic runs from the outward-facing stud around sleeve B.",
    ),
    "fork": (
        89,
        "Both hollow sleeves grow from this end plate. Their ends seat in the bridge so the screws can clamp the head while the lobes turn.",
    ),
}
HARDWARE = {}
for axle in ("A", "B"):
    HARDWARE[f"Axle {axle} screw"] = (
        -169,
        "A #6-32 × 3 inch pan-head machine screw runs inside the paired sleeves. The lobe bears on a smooth printed surface.",
    )
    HARDWARE[f"Axle {axle} nut"] = (
        112,
        "The right fork has a hexagonal recess for this #6-32 hex nut. The nut resists turning while the screw is installed.",
    )


def info(name):
    if name in BODY:
        shift, note = BODY[name]
        return "Body", shift, note
    if name in HARDWARE:
        z, note = HARDWARE[name]
        return "#6-32 hardware", (0, 0, z), note
    if name.endswith(" crimp"):
        where = (
            f"{mechanism.UPPER:g} mm down the wire from the lobe eye"
            if name.endswith("upper crimp")
            else f"{mechanism.LOWER:g} mm up the wire from the trigger wing"
        )
        od, bore, length = mechanism.TUBE
        note = (
            f"Tube centre sits {where}. The #2 tube is shown before crimping, "
            f"{od:g} mm outside, {bore:g} mm inside and {length:g} mm long."
        )
        return "Crimp tubes", (0, 0, 0), note
    side, detail = name.split(" ", 1)
    z, note = STACK[detail]
    return f"{side} stack", (0, 0, {"Left": -z, "Right": z}[side]), note


def routes(size, t):
    # Rename before packing. The original viewer darkens braided cords.
    return [
        (
            name.removesuffix(" cord") + " wire" if name.endswith(" cord") else name,
            color,
            diameter,
            points,
        )
        for name, color, diameter, points in mechanism.lines(size, t)
    ]


def dataset(size, shapes):
    parts = mechanism.build(size)
    spec = model.SIZES[size]
    steps = np.linspace(0, 1, viewer.STEPS + 1)
    matrices = np.array([mechanism.transforms(size, float(t)) for t in steps])
    assert matrices.shape == (len(steps), len(parts), 4, 4)
    assert np.allclose(matrices[0], [p.matrix for p in parts])
    records = []
    for i, part in enumerate(parts):
        category, shift, note = info(part.name)
        shape = viewer.geometry(mesh_of(part.solid), part, spec)
        records.append(
            {
                "name": part.name,
                "number": i + 1,
                "note": note,
                "shift": shift,
                "trim": -spec.saddle - 2 if part.name == "Stem" else None,
                "color": part.color,
                "category": category,
                "metal": part.name in HARDWARE or part.group == "crimp",
                "kind": "wires" if part.group == "crimp" else None,
                "run": part.name.rsplit(" ", 2)[0] if part.group == "crimp" else None,
                "shape": shapes.setdefault(shape, len(shapes)),
                "poses": viewer.movement(matrices[:, i]),
            }
        )
        if part.name == "Stem":
            pressed = mechanism.stem(spec, mechanism.RELEASE)
            alternate = viewer.geometry(mesh_of(pressed), part, spec)
            records[-1]["pressed"] = shapes.setdefault(alternate, len(shapes))
    return {
        "parts": records,
        "tip": mechanism.TIP,
        "routes": viewer.routing([routes(size, float(t)) for t in steps]),
        "axles": [-model.HALF, model.HALF],
        "accent": spec.accent,
        "color": model.PALETTE[spec.accent],
        "joint": mechanism.top(spec),
        "separation": LIFT,
    }


def template():
    """Adapt the V2 page in memory. Keep the production viewer and print IDs intact."""
    page = (viewer.HERE / "viewer.html.in").read_text()

    def change(old, new):
        nonlocal page
        if old not in page:
            raise ValueError(f"V2 template changed near {old!r}")
        page = page.replace(old, new)

    def replace_section(start, end, new):
        a = page.index(start)
        b = page.index(end, a)
        change(page[a:b], new)

    change("Assembly guide", "Clip joint")
    change("Demo only", "Prototype")
    change(
        "Tabletop toys only. Never use for climbing or load support.",
        "Tabletop toy concept only. Never use for climbing or load support.",
    )
    change(
        "Supply paths and exploded spacing are illustrative.",
        "Joint shows relaxed and pressed shapes. Actual flex and retention need testing.",
    )
    change("the kit parts", "the parts")
    change("Printed parts and supplies", "Printed parts, metal hardware and supplies")
    change('record.material === "Silver"', "record.metal")
    change('"Trigger front"', '"Trigger"')
    change('size === "prototype" ? -6 : -bounds.max.z', "bounds.min.z")
    change("cords", "wires")
    change("Cords", "Wires")
    change(
        "Assemble to see the cord<br>and return paths",
        "Assemble to see wires,<br>crimps and returns",
    )
    replace_section(
        "function supply(record)",
        "// A ring at",
        """
function supply(record) {
  const wire = record.name.endsWith(" wire");
  const object = new T.Mesh(new T.BufferGeometry(), material(record.color, wire));
  return {...record, object, code:"+", kind:wire ? "wires" : "returns",
          run:wire ? record.name.slice(0,-5) : null, points:read(record.points)};
}

""",
    )
    change(
        "if (item.kind) item.object.geometry.dispose();",
        "if (item.points) item.object.geometry.dispose();",
    )
    change(
        "if (solo) {\n    const obj = selected.object;",
        """if (solo || selected?.run) {
    const obj = selected.object;""",
    )
    change(
        "width = height = Math.max(12, box.getSize(new V()).length() * 1.15);",
        """
    width = height = Math.max(solo ? 8 : 40, box.getSize(new V()).length() * 1.15);""",
    )
    change(
        "!solo && b.dataset.zone === zone",
        '!solo && b.dataset.zone === (selected?.run ? "wire" : zone)',
    )
    change(
        "const chosen = item === selected, fade = selected && !chosen;",
        """
    const chosen = item === selected, linked = selected?.run && selected.run === item.run;
    const seeThrough = joint && !selected && item.name === "Head bridge" && tabsPressed();
    const fade = seeThrough || (selected && !chosen && !linked);""",
    )
    change(
        "const m = object.material;",
        """
    if (joint) object.visible = item.category === "Body";
    if (selected?.run && !solo && !linked) {
      object.visible = item.name === "Trigger" || item.name === selected.run + " lobe";
    }
    const m = object.material;""",
    )
    change(
        "m.opacity = fade ? .16 : 1;", "m.opacity = seeThrough ? .3 : fade ? .16 : 1;"
    )
    # A thin metal line needs stronger contrast in the white assembly view.
    change(
        "m.color.set(item.color);",
        """m.color.set(item.color);
    if (joint && item.name === "Stem") m.color.set(0x047c73);
    if (item.run && !selected?.run) m.color.multiplyScalar(.48);
    if (selected?.run && fade) m.color.lerp(new T.Color(0xb8c7d5), .22);""",
    )
    change(
        "line.visible = expanded && !solo", "line.visible = expanded && !solo && !joint"
    )
    change(
        '$("#returns").disabled = expanded || solo;',
        '$("#returns").disabled = expanded || solo || joint;',
    )
    change(
        '$("#hint").innerHTML = expanded && !solo ?',
        '$("#hint").innerHTML = joint ? "Stem highlighted in teal<br>" + clipStatus() : expanded && !solo ?',
    )
    # Let the user pick a tube through the translucent lobe or trigger.
    change(
        "const hit = ray.intersectObjects(items.filter(item => item.object.visible).map(item => item.object), false)[0];",
        """
  const hits = ray.intersectObjects(items.filter(item => item.object.visible).map(item => item.object), false);
  const hit = selected?.run ? hits.find(h => h.object.userData.item.run) || hits[0] : hits[0];""",
    )
    change(
        'const expanded = $("#explode").value !== "0";',
        """
  const expanded = $("#explode").value !== "0";
  stage.classList.toggle("wire-detail", !!selected?.run);
  const joint = zone === "joint" && !solo && !selected?.run;
  if (!selected) details(null);""",
    )
    change(
        "</style>",
        """#stage.wire-detail{background:radial-gradient(ellipse at center,#425462,#1d2932)}
#stage.wire-detail .hint{color:#f0f4fa}
#count{text-align:right;white-space:pre-line;max-width:165px}
@media(max-width:410px){.row .group button{font-size:12px;padding:8px 6px}}
</style>""",
    )
    change('const trial = size === "prototype";', "")
    replace_section(
        '$("#part-id").textContent = trial',
        "function select(item, fromList",
        """
    const edition = {1:"CAD only", 2:"Full A1 kit", 3:"Black plate only"};
    $("#part-id").textContent = "Size #" + size + " · " + edition[size];
    if (zone === "joint") {
      $("#part").textContent = "Two spring tabs";
      $("#description").textContent = "The teal stem clips into both side windows. Pinch both tabs to release. Drag Separate parts to see the bridge turn transparent as the tabs slide through it.";
    } else {
      $("#part").textContent = "Clip-in stem";
      $("#description").textContent = "Choose Joint to inspect the two stem tabs or Wire for a close-up of one 0.61 mm trigger wire and its two crimps. Only the two axles use screws.";
    }
  } else {
    $("#part-id").textContent = item.points ? "Separate supply · Nominal path" :
      "Part " + item.code + " · " + (item.metal ? "Metal hardware" : "Single print");
    $("#part").textContent = item.name;
    $("#description").textContent = item.note || (item.run
      ? "One continuous wire doubles back through a #2 tube at each end. Select a tube for a close-up. The two holes at each end are 1.6 mm across, spaced 4.36 mm apart."
      : "This elastic reopens one lobe when you release the trigger.");
  }
}

function showWire() {
  solo = false;
  const run = selected?.run || "Right outer";
  $("#explode").value = 0;
  $("#wires").checked = true;
  select(supplies.find(item => item.run === run));
}

""",
    )
    change(
        "selected = item;\n  if (!item)",
        """selected = item;
  if (item?.run && !solo) {
    zoom = 1; pan.set(0,0,0);
    angle = "oblique"; yaw = item.run.startsWith("Left") ? -.88 : .88; tilt = -.15;
  }
  if (!item)""",
    )
    change(
        "solo = false; zone = b.dataset.zone;",
        """if (b.dataset.zone === "wire") return showWire();
  solo = false; zone = b.dataset.zone;""",
    )
    change(
        '$("#count").textContent = parts.length + " printed parts";',
        """const prints = parts.filter(p => !p.metal).length, tubes = parts.filter(p => p.run).length;
  $("#count").textContent = prints + " prints · " + (parts.length - prints - tubes) + " fasteners\\n"
    + tubes + " tubes · " + supplies.filter(s => s.run).length + " wires · "
    + supplies.filter(s => !s.run).length + " returns";""",
    )
    change(
        'size === "prototype" ? "Prototype plate" : "Plate " + pad(item.plate) + "  ·  " + item.material',
        "item.category",
    )
    change(
        "[...categories].sort((a,b) => (a[1][0].plate || 4) - (b[1][0].plate || 4))",
        "categories",
    )
    change(
        "for (const item of items) {\n    const category = item.kind ?",
        """for (const item of items) {
    const category = item.points ?""",
    )
    replace_section(
        "const accent = parts.find",
        "listParts(); details(null);",
        """
  document.documentElement.style.setProperty("--accent", kit.color);
  document.title = "MildCountry V2 #" + size + " · Clip joint";
  """,
    )
    replace_section(
        "const accent = kit.parts.find",
        "b.onclick = () => {if (String(size)",
        """
  const b = document.createElement("button");
  b.dataset.size = n;
  b.innerHTML = '<span class="dot"></span><span>#' + n + '<span class="tone"> ' + kit.accent + '</span></span>';
  b.style.setProperty("--color", kit.color);
  """,
    )
    # Keep the close-up on the three parts involved in assembly. In Wire
    # mode the existing visibility filters take precedence over this region.
    change(
        "pan.set(0,0,0);\n  fit();\n}\n\nfunction motion()",
        "pan.set(0,0,0);\n  visible(); fit();\n}\n\nfunction motion()",
    )
    # The same rail, number and lettering appear in each stem mesh. Only
    # the tips change, so paint overlays on the grip stay in place.
    change(
        "function motion() {",
        """function tabsPressed() {
  const kit = kits[size], gap = +$("#explode").value / 100 * kit.separation;
  return gap > 0 && gap < kit.tip;
}

function clipStatus() {
  if (+$("#explode").value === 0) return "Both tabs seated";
  return tabsPressed() ? "Tabs pressed inward" : "Tabs clear of socket";
}

function motion() {""",
    )
    change(
        "    obj.matrix.set(...p.pose",
        """    if (p.pressed !== undefined) {
      obj.geometry = geometry(tabsPressed() ? p.pressed : p.shape).base;
    }
    obj.matrix.set(...p.pose""",
    )
    replace_section(
        "const hash = location.hash.slice(1);",
        '}\nwindow.addEventListener("hashchange"',
        """
  const [number, detail] = location.hash.slice(1).split("-");
  const n = Number(number);
  const view = ["head", "joint"].includes(detail) ? detail : null;
  if (view) $("#explode").value = 100;
  mount(kits[n] ? n : 2);
  if (view) reset("oblique", view);
  if (detail === "wire") showWire();
""",
    )
    # Look into one side window, with the split between the two tabs visible.
    change(
        "[yaw, tilt] = angles[angle];",
        """[yaw, tilt] = angle === "oblique" && region === "joint"
    ? [.46, -.14] : angles[angle];""",
    )
    change(
        "if (selected) select(null); else fit();",
        """if (selected) select(null);
  if (angle === "oblique") reset("oblique", zone); else { visible(); fit(); }""",
    )
    change("oblique:[-.77, -.105]", "oblique:[-.69, -.24]")
    change(
        'data-zone="grip">Grip',
        'data-zone="joint">Joint</button><button data-zone="wire">Wire',
    )
    replace_section(
        '} else if (zone === "grip")',
        "if (Math.abs(tilt)",
        """} else if (zone === "joint") {
      const gap = +$("#explode").value / 100 * kits[size].separation;
      target.set(0, kits[size].joint - 3 - gap/2, 0);
      width = 84;
      height = 83 + gap;
    }
    """,
    )
    return page


def export():
    shapes = {}
    kits = {size: dataset(size, shapes) for size in model.SIZES}
    packed = json.dumps({"kits": kits, "shapes": list(shapes)}, separators=(",", ":"))
    page = (
        template()
        .replace("<!-- THREE -->", viewer.three_library())
        .replace("/* KITS */", packed)
    )
    page = "\n".join(line.rstrip() for line in page.splitlines()) + "\n"
    output = HERE / "study.html"
    output.write_text(page)
    print(f"{output.name} · {len(shapes)} unique shapes · {len(page) / 1e6:.1f} MB")


if __name__ == "__main__":
    export()
