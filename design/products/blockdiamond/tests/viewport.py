"""Check the offline concealed B4 viewer at CSS and high-density display sizes."""

import os
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright


def check_panel(page):
    page.wait_for_function(
        """() => {
          const stage = document.getElementById('stage');
          const canvas = stage.querySelector('canvas');
          const panel = stage.getBoundingClientRect();
          const rect = canvas.getBoundingClientRect();
          // Only the backing store should grow when devicePixelRatio increases.
          const ratio = Math.min(devicePixelRatio, 2);
          return Math.abs(rect.width - stage.clientWidth) < 1 &&
            Math.abs(rect.height - stage.clientHeight) < 1 &&
            Math.abs(canvas.width - stage.clientWidth * ratio) < 1 &&
            Math.abs(canvas.height - stage.clientHeight * ratio) < 1 &&
            rect.right <= panel.right + .5 && rect.bottom <= panel.bottom + .5 &&
            document.documentElement.scrollWidth <= innerWidth;
        }"""
    )
    # Clipping alone can hide the overflow while leaving an oversized canvas.
    assert page.evaluate(
        """() => {
          const dial = document.getElementById('angle');
          dial.scrollIntoView({block: 'nearest'});
          const box = dial.getBoundingClientRect();
          return document.elementFromPoint(box.x + box.width / 2, box.y + box.height / 2) === dial;
        }"""
    )


def check(browser, path, width, height, density):
    page = browser.new_page(
        viewport={"width": width, "height": height},
        device_scale_factor=density,
        reduced_motion="reduce",
        offline=True,
    )
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.set_default_timeout(8000)
    page.goto(path.as_uri())
    page.wait_for_function("window.ready === true")
    check_panel(page)
    for view in ("head", "cable", "heel", "whole"):
        page.click("#" + view)
        assert page.locator("#" + view).get_attribute("aria-pressed") == "true"
        page.click("#cycle")
        page.click("#in")
        page.click("#reset")
        check_panel(page)
    page.locator("#angle").press("End")
    assert page.locator("#shorten").inner_text() == "3.91 mm"
    page.get_by_role("button", name="Orange").click()
    page.click("summary")
    check_panel(page)
    page.set_viewport_size({"width": 390 if width > 820 else 1128, "height": 610})
    check_panel(page)
    page.click("#cycle")
    assert page.locator("#travel").inner_text() == "0.00 mm"
    assert not errors, errors
    page.close()
    print(f"Passed {width}×{height} at {density}×", flush=True)


if __name__ == "__main__":
    target = Path(sys.argv[1]).resolve()
    with sync_playwright() as pw:
        browser = pw.chromium.launch(
            executable_path=os.environ.get("CHROMIUM_BIN"),
            args=["--enable-unsafe-swiftshader"],
        )
        for case in ((1128, 610, 2), (821, 510, 1.5), (375, 830, 3), (1296, 835, 1)):
            check(browser, target, *case)
        browser.close()
