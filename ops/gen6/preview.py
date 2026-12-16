"""Offline Chromium inspection of a fixed synthetic scenario."""

from pathlib import Path

from jinja2 import Environment, FileSystemLoader
from playwright.sync_api import sync_playwright

from app.generation5.schema import NAMES
from app.generation6.world import Recipe, generate


def main():
    dest = Path("evidence/studio")
    dest.mkdir(parents=True, exist_ok=True)
    case = generate(Recipe(months=1, noise="high"))
    template = Environment(
        loader=FileSystemLoader("app/web/templates"), autoescape=True
    ).get_template("operations.html")
    markup = template.render(
        p={"csrf": "offline", "role": "owner", "name": "Rosa"},
        workspace_name="Operations lab",
        role_label={"owner": "Owner"},
        items=[],
        case=case,
        spec=case["spec"],
        names=NAMES,
        root="/company/simulations/operations",
    )
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        page = browser.new_page(offline=True)
        page.set_content(markup)
        for css in ("app", "simulations"):
            page.add_style_tag(path=f"app/web/static/{css}.css")
        assert page.locator("form.recipe").evaluate("f=>f.checkValidity()")
        page.locator("summary").filter(has_text="Disputed orders").first.click()
        page.locator("summary").filter(has_text="Order 1.").first.click()
        assert page.get_by_text("Matched", exact=False).count() > 0
        page.evaluate("""() => {
           document.querySelectorAll('form, script, link, header, footer, .fiction, a').forEach(el=>el.remove())
           document.querySelector('h1').textContent='Operations lab · Raleigh HVAC'
           document.querySelector('.intro small').textContent='GENERATION 6 / OFFLINE EXAMPLE / HIGH NOISE / EXPEDITED PARTS'
           window.scrollTo(0,0)
        }""")
        (dest / "review.html").write_text(page.content())
        for name, width in [("phone", 390), ("desktop", 1200)]:
            page.set_viewport_size({"width": width, "height": 920})
            assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
            page.screenshot(path=dest / (name + ".png"))
        browser.close()


if __name__ == "__main__":
    main()
