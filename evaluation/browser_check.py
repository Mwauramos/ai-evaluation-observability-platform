"""Optional Playwright smoke test against a prepared local results server."""
import argparse
import json
from pathlib import Path
from playwright.sync_api import sync_playwright

PAGES = (("overview", "Overview"), ("benchmarks", "Benchmarks"), ("compare", "Experiment comparison"),
         ("quality", "Quality evaluation"), ("failures", "Failure analysis"),
         ("traces", "Traces and monitoring"), ("gates", "Quality gates and reports"))


def check(url, output, executable=None):
    output.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(executable_path=executable, headless=True)
        evidence = {}
        for width, height in [(1440, 980), (390, 844)]:
            page = browser.new_page(viewport={"width": width, "height": height},
                                    device_scale_factor=2, accept_downloads=True)
            errors = []
            page.on("pageerror", lambda error: errors.append(str(error)))
            page.goto(url)
            page.get_by_role("heading", name="Overview", exact=True).wait_for()
            for slug, title in PAGES:
                page.locator("nav").get_by_role("link", name=title, exact=True).click()
                page.get_by_role("heading", name=title, exact=True).wait_for()
                if slug in {"compare", "quality", "failures", "traces", "gates"}:
                    run = page.get_by_label("Evaluation run")
                    options = run.locator("option").all_text_contents()
                    rag = next(i for i, name in enumerate(options) if "Document RAG · new" in name)
                    run.select_option(index=rag)
                    if slug == "compare":
                        page.get_by_text("paired cases", exact=False).first.wait_for()
                    if slug == "quality":
                        page.get_by_text("92.2%", exact=True).first.wait_for()
                        structured = next(i for i, name in enumerate(options) if "USGS structured extraction · new" in name)
                        run.select_option(index=structured)
                        page.get_by_text("Source attribution", exact=True).first.wait_for()
                        if width == 1440:
                            page.screenshot(path=output / "quality-structured.png", animations="disabled")
                        page.get_by_label("Evaluation run").select_option(index=rag)
                        page.get_by_text("92.2%", exact=True).first.wait_for()
                    if slug == "failures":
                        page.get_by_text("Expected and observed", exact=True).first.click()
                        page.locator("details[open]").first.wait_for()
                    if slug == "traces":
                        page.get_by_text("generation.offline_extract", exact=True).first.wait_for()
                    if slug == "gates":
                        with page.expect_download() as downloaded:
                            page.get_by_role("link", name="Download metrics CSV").click()
                        assert downloaded.value.suggested_filename.endswith(".csv")
                assert not page.locator('[role="alert"]').count(), page.locator("main").inner_text()
                assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1"), slug
                if width == 1440 or slug == "overview":
                    page.screenshot(path=output / (slug + ("" if width == 1440 else "-mobile") + ".png"),
                                    animations="disabled")
            assert not errors, errors
            evidence[str(width)] = [title for _, title in PAGES]
            page.close()
        browser.close()
    return evidence


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", default="http://127.0.0.1:8875/")
    parser.add_argument("--output", type=Path, default=Path("visuals"))
    parser.add_argument("--browser")
    args = parser.parse_args()
    print(json.dumps(check(args.url, args.output, args.browser), indent=2))
