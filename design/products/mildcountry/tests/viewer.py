"""Smoke-test the built offline viewer with Playwright and Chromium."""

import os
import sys
from pathlib import Path
from urllib.parse import unquote, urlsplit

from playwright.sync_api import sync_playwright


def check(page, directory):
    info = sorted(directory.glob("*/index.html"))
    assert len(info) == 3
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.set_default_timeout(10000)
    page.goto((directory / "family.html").as_uri())
    page.wait_for_selector("canvas")
    assert page.locator("#legend button").count() == 3
    assert page.locator("#sizes [aria-pressed=true]").inner_text() == "All three"
    assert page.locator("#count").inner_text() == "14 parts per size"

    def click(attr, value):
        page.locator(f'[data-{attr}="{value}"]').click()

    page.goto((directory / "family.html").as_uri() + "#1/cover")
    page.locator("#cover").wait_for(state="visible")
    assert page.evaluate("size === '1' && tilt > 1.4")
    assert page.locator("#count").inner_text() == "14 printed parts"
    cover_url = page.locator("#cover a").evaluate("a => a.href")
    cover_path = Path(unquote(urlsplit(cover_url).path))
    assert cover_path.is_file() and cover_path.parent == directory
    assert "Bridge cover" in cover_path.name
    assert page.evaluate(
        """parts[13].name === "Bridge cover" && parts[13].shared &&
           parts[13].object.visible && parts[13].object.geometry === geometry(parts[13].seated).base"""
    )
    click("cover", "removed")
    click("size", "compare")
    assert page.evaluate("columns.every(m => !m.parts[13].object.visible)")
    click("cover", "fitted")
    assert page.evaluate("columns.every(m => m.parts[13].object.visible)")
    click("zone", "joint")
    assert page.locator("#cover").is_hidden()
    # Adding the cover moves the screw and nut one place in the parts list.
    assert page.evaluate(
        """columns.every(m => m.parts.filter(p => p.object.visible)
           .map(p => p.number).join() === "1,2,15,16")"""
    )
    page.locator("#list button").filter(has_text="Bridge cover").click()
    page.locator("#solo").click()
    assert page.evaluate(
        """columns.every(m => m.parts[13].object.visible &&
           m.parts[13].object.geometry === geometry(m.parts[13].shape).base)"""
    )
    page.locator("#clear").click()
    click("zone", "head")
    click("pull", 100)
    readings = page.locator("#legend span").all_text_contents()
    assert len(set(readings)) == 3
    assert all(t.split(" / ")[0] == t.split(" / ")[1].split()[0] for t in readings)
    for number, travel in enumerate(readings, 1):
        click("size", number)
        assert page.locator("#travel").inner_text() == travel
        assert (
            page.locator('[data-zone="head"]').get_attribute("aria-pressed") == "true"
        )
    click("size", "compare")
    click("zone", "fingers")
    click("finger", 2)
    assert all(
        float(t.split()[0]) > 0
        for t in page.locator("#legend span").all_text_contents()
    )

    page.locator("#list button").filter(has_text="Left inner lobe").click()
    page.locator("#solo").click()
    for size in ("compare", "3", "compare"):
        click("size", size)
        assert page.evaluate(
            """columns.every(m => m.items.filter(i=>i.object.visible).length === 1
                && m.items.find(i=>i.object.visible).name === "Left inner lobe")"""
        )
    page.locator("#clear").click()
    click("offset", 100)
    assert page.evaluate("columns.every(m => m.axes.every(line => line.visible))")
    click("offset", 0)
    for width in (320, 375, 910, 1440):
        page.set_viewport_size({"width": width, "height": 840})
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        assert page.evaluate(
            """[...document.querySelectorAll("#legend button, #sizes button")]
                .every(b => b.getBoundingClientRect().right <= innerWidth)"""
        )
    for number in range(1, len(info) + 1):
        page.goto((directory / "family.html").as_uri() + f"#{number}/fingers")
        page.wait_for_function("num => size === num", arg=str(number))
        page.locator("#gauge").wait_for(state="visible")
        assert page.locator("#sizes [aria-pressed=true]").get_attribute(
            "data-size"
        ) == str(number)
        for target in (1, 2, 3, "compare"):
            click("size", target)
            links = page.locator("#downloads a").evaluate_all("a=>a.map(e=>e.href)")
            assert len(links) == (1 if target == "compare" else 4)
            for link in links:
                path = Path(unquote(urlsplit(link).path))
                folder = directory if target == "compare" else info[target - 1].parent
                assert path.is_file() and path.parent == folder
    assert not errors, errors
    print("Offline comparison, shared controls, layout and print links passed.")


if __name__ == "__main__":
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(
            executable_path=os.environ.get("CHROMIUM_BIN"),
            args=[
                "--enable-unsafe-swiftshader",
                "--use-gl=angle",
                "--use-angle=swiftshader",
            ],
        )
        check(browser.new_page(offline=True), Path(sys.argv[1]).resolve())
        browser.close()
