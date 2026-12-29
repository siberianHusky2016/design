"""Exercise the matched cameras, model selector and labeled 1:1 preview offline."""

from pathlib import Path

from playwright.sync_api import sync_playwright

out = Path(__file__).resolve().parents[4] / "build/blockdiamond/fit"


def main():
    (out / "qa").mkdir(exist_ok=True, parents=True)
    with sync_playwright() as p:
        b = p.chromium.launch(args=["--enable-unsafe-swiftshader"])
        for width, height in [(1240, 875), (390, 840)]:
            q = b.new_page(
                viewport={"width": width, "height": height},
                offline=True,
                reduced_motion="reduce",
            )
            err = []
            q.on("pageerror", lambda e, errors=err: errors.append(str(e)))
            q.set_default_timeout(12000)
            q.goto((out / "compare.html").as_uri())
            try:
                q.wait_for_function("window.ready===true")
            except Exception:
                print("ERROR", q.locator("#status").inner_text(), err)
                raise
            sel = q.locator("#study")
            assert sel.input_value() == "10"
            for state in ["10", "target", "09", "10"]:
                sel.select_option(state)
                q.wait_for_timeout(170)
                print(
                    width,
                    state,
                    q.eval_on_selector_all(
                        "tbody tr", "els=>els.map(row=>row.children[2].textContent)"
                    ),
                    flush=True,
                )
                assert q.locator(
                    "tbody tr:nth-child(1) td:nth-child(3)"
                ).inner_text() == ("22.6" if state == "target" else "46.1")
                assert q.locator(
                    "tbody tr:nth-child(3) td:nth-child(3)"
                ).inner_text() == ("67.4" if state == "09" else "48.0")
                assert q.evaluate("document.documentElement.scrollWidth <= innerWidth")
                q.screenshot(path=out / f"qa/compare-{width}-{state}.jpg")
            q.click("[data-mode=ghost]")
            q.locator("#mix").press("Home")
            q.click("[data-mode=split]")
            q.click("[data-focus=stem]")
            q.click("[data-view=lobe]")
            q.screenshot(path=out / f"qa/side-{width}.jpg")
            q.click("#measure")
            assert q.locator("#metrics").is_visible()
            q.goto((out / "index.html").as_uri())
            q.wait_for_function("window.ready===true")
            q.screenshot(path=out / f"qa/whole-{width}.jpg")
            q.click("#sleeve")
            q.click("#cycle")
            q.screenshot(path=out / f"qa/coil-{width}.jpg")
            assert not err, err
            q.close()
        b.close()


if __name__ == "__main__":
    main()
