"""Switch among the previous prototype, the slim working stem and the 1:1 visual target."""

import base64

from references.cams.BlackDiamond import compare as ref

OUT = ref.BUILD / "fit"


def once(text, old, new):
    if text.count(old) != 1:
        raise ValueError(f"Unexpected comparison template near {old[:50]}")
    return text.replace(old, new)


def write():
    html = (ref.HERE / "compare.html.in").read_text()
    js = (ref.HERE / "compare.js").read_text()
    js = once(
        js,
        "const tint = new T.Color(print ?",
        "const tint = new T.Color(id !== '#reference' ?",
    )
    js = once(js, "const grip = print ?", "const grip = (print || id==='#target') ?")
    start = js.index("  const [ref, bars, square]")
    end = js.index("  const pair =", start)
    js = (
        js[:start]
        + """  const [ref, old, slim, target] = await Promise.all([
    read('#reference',false),read('#design',true),read('#square',true),read('#target',false)
  ]);
  const designs={'09':old,'10':slim,target},latest='10';
"""
        + js[end:]
    )
    js = once(
        js,
        "    selector.value = state.study;",
        """    selector.value=state.study;
    $('#name').textContent=state.study==='target'?'Static preview':'BlockDiamond B4';
    $('#name').style.color=state.study==='target'?'#a94313':'';
    $('#footnote').textContent=state.study==='target'?'Reference head on the revised stem · Visual target only · No print files':'B4 souvenir · Released position · Never for climbing or support';""",
    )
    js = once(js, "['08','09'].includes(key)", "['09','10','target'].includes(key)")
    js = once(js, "angle:[.96,.155]", "angle:[Math.PI/3,.035]")
    # Keep the same camera fit when switching between B4 variants. All three
    # inputs share a body datum. The one with the largest extent sets the view.
    js = once(
        js,
        "if (!frame) frame = framing(items, rotation, w, h);",
        """if (!frame) frame = framing(state.mode==='solo'?items:[ref,old,slim,target], rotation, w,h);""",
    )
    start = html.index('<small id="singleStudy"')
    end = html.index("</div></div>", start)
    html = (
        html[:start]
        + """<select aria-label="BlockDiamond study" id="study"><option value="10">10 · Slim stem</option><option value="09">09 · Previous</option><option value="target">1:1 · Z4 head</option></select><b id="name">BlockDiamond B4</b>"""
        + html[end:]
    )
    html = once(
        html,
        "<script>{{VIEWER}}</script>",
        """<script type="application/octet-stream" id="target">{{TARGET}}</script>
<script>{{VIEWER}}</script>""",
    )
    start = html.index("<footer")
    end = html.index("</footer>", start)
    html = (
        html[:start]
        + """<footer><span>Released CAD · Both models use one scale</span><span id="footnote"></span>"""
        + html[end:]
    )
    for tag, content in {
        "LICENSE": (ref.VENDOR / "three.LICENSE").read_text(),
        "THREE": (ref.VENDOR / "three.min.js").read_text(),
        "PRODUCT": base64.b64encode(
            (ref.HERE.parent / "photos/Z4-0.3.jpg").read_bytes()
        ).decode(),
        "MACRO": base64.b64encode(
            (ref.HERE.parent / "photos/Z4-0.3-head.webp").read_bytes()
        ).decode(),
        "REFERENCE": ref.pack(ref.REFERENCE),
        "DESIGN": ref.pack(ref.BUILD / "square/open.glb"),
        "SQUARE": ref.pack(OUT / "open.glb"),
        "TARGET": ref.pack(OUT / "target/open.glb"),
        "VIEWER": js,
    }.items():
        html = once(html, "{{" + tag + "}}", content)
    (OUT / "compare.html").write_text(html)


if __name__ == "__main__":
    write()
