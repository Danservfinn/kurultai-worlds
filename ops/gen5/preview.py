"""Render synthetic templates in disposable offline Chromium. No running app or clients needed."""

import json
from pathlib import Path

from jinja2 import Environment, FileSystemLoader
from playwright.sync_api import sync_playwright

from app.generation5.executives import INITIATIVES, SEATS
from app.generation5.schema import (
    ADS,
    FEATURES,
    NAMES,
    ROLES,
    SHOCKS,
    START,
    Policy,
    Recipe,
)
from app.generation5.studio import generate


def main():
    dst = Path("output/gen5")
    dst.mkdir(parents=True, exist_ok=True)
    recipe = Recipe.model_validate_json(Path("docs/gen5-example.json").read_bytes())
    example = generate(recipe)
    env = Environment(loader=FileSystemLoader("app/web/templates"), autoescape=True)
    template = env.get_template("portfolio.html")
    modes = {
        "pair": "SaaS + local SMB",
        "saas": "SaaS company",
        "local": "Local service SMB",
        "original": "Four original companies",
        "all": "All six companies",
    }
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        page = browser.new_page(offline=True)
        for case in [None, example]:
            markup = template.render(
                p={"csrf": "fixture", "role": "owner", "name": "Rosa"},
                workspace_name="Portfolio lab",
                role_label={"owner": "Owner"},
                initiatives=INITIATIVES,
                seats=SEATS,
                spec=recipe.model_dump(),
                items=[],
                case=case,
                root="/company/simulations/portfolio",
                modes=modes,
                companies=recipe.companies,
                names=NAMES,
                roles=ROLES,
                events=SHOCKS,
                features=FEATURES,
                ads=ADS,
                opening=START,
                defaults=Policy().model_dump(),
            )
            page.set_content(markup)
            for css in ("app", "simulations", "portfolio"):
                page.add_style_tag(path="app/web/static/" + css + ".css")
            for label, width, height in [("desktop", 1200, 930), ("phone", 390, 844)]:
                page.set_viewport_size({"width": width, "height": height})
                assert page.evaluate(
                    "document.documentElement.scrollWidth <= innerWidth"
                )
                page.screenshot(
                    path=dst / (label + ("-result.png" if case else "-form.png"))
                )
            assert page.locator("form.recipe").evaluate("(form)=>form.checkValidity()")
            fields = page.locator("form.recipe").evaluate(
                "(form)=> Object.fromEntries(new FormData(form))"
            )
            assert (
                fields["saas_config.accounts"] == "300"
                and fields["local_config.crew"] == "2"
            )
            if not case:
                (dst / "fixture-form.json").write_text(
                    json.dumps({k: v for k, v in fields.items() if k != "csrf"})
                )
            if case:
                assert page.locator("details.function").count() == 32 * len(
                    recipe.companies
                )
                page.evaluate("""() => {
                    document.querySelectorAll('form, script, link, header, footer, .fiction, nav, a').forEach(el => el.remove())
                    document.querySelector('.intro small').textContent = 'GENERATION 5 / SYNTHETIC / FULL C-SUITE REVIEW / SEED 910'
                    document.querySelector('h1').textContent = 'Executive review'
                    document.querySelector('h1 + p').textContent += ' Expand any company below, then select Executive scorecard and a function.'
                    const item=document.querySelector('details.function')
                    for(let x=item;x;x=x.parentElement) if(x.tagName==='DETAILS') x.open=true
                }""")
                assert not page.locator("script, [src], form, [href]").count()
                (dst / "executive-review.html").write_text(page.content())
                for name, width, height in [
                    ("desktop", 1200, 930),
                    ("phone", 390, 844),
                ]:
                    page.set_viewport_size({"width": width, "height": height})
                    assert page.evaluate(
                        "document.documentElement.scrollWidth <= innerWidth"
                    )
                    page.locator("summary").filter(
                        has_text="Executive scorecard"
                    ).first.evaluate("(el)=>el.scrollIntoView()")
                    page.screenshot(path=dst / (name + "-executive.png"))
        browser.close()
    print("Desktop and mobile templates rendered offline.")


if __name__ == "__main__":
    main()
