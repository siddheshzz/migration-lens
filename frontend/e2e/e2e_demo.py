"""
End-to-end test: drives the real web UI in a browser on the demo data set.

    # terminal 1
    python scripts/make_demo_data.py
    cd frontend && npm run build && cd ..
    uvicorn migration_lens.api.main:app --port 8000
    # terminal 2
    pip install playwright && playwright install chromium
    python frontend/e2e/e2e_demo.py --base http://localhost:8000 --shots e2e-shots

Walks through: upload both files → review suggested mapping → fix the
unmapped picklist value → approve → transform → validate, asserting the
numbers on screen and saving a screenshot of each step.
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

from playwright.sync_api import Page, expect, sync_playwright

ROOT = Path(__file__).resolve().parents[2]
DEMO = ROOT / "data" / "demo"


def shot(page: Page, out: Path, name: str) -> None:
    page.screenshot(path=str(out / f"{name}.png"), full_page=True)
    print(f"  screenshot {name}.png")


def run(base: str, out: Path, executable: str | None) -> None:
    out.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=executable) if executable else pw.chromium.launch()
        page = browser.new_page(viewport={"width": 1440, "height": 900})
        page.on("pageerror", lambda e: (_ for _ in ()).throw(AssertionError(f"JS error: {e}")))

        print("1. Overview")
        page.goto(base + "/#/")
        expect(page.get_by_role("heading", name="Overview")).to_be_visible()
        page.get_by_label("Reviewing as").fill("Soma (QA)")

        print("2. Upload sources")
        page.get_by_role("link", name="New migration").first.click()
        page.get_by_label("Choose Old system export").set_input_files(DEMO / "old_org_contacts.csv")
        expect(page.get_by_test_id("source-upload")).to_contain_text("400 rows · 9 columns")
        page.get_by_label("Choose New org export").set_input_files(DEMO / "new_org_contacts_export.csv")
        expect(page.get_by_test_id("target-upload")).to_contain_text("397 rows · 8 columns")
        expect(page.get_by_test_id("source-upload")).to_contain_text("Date DD/MM/YYYY")
        shot(page, out, "01_sources")

        print("3. Suggested mapping")
        page.get_by_role("button", name="Suggest mapping").click()
        table = page.get_by_test_id("mapping-table")
        expect(table).to_be_visible()
        expect(page.get_by_label("Source for Legacy_Id__c")).to_have_value("Id")
        expect(page.get_by_label("Source for Birthdate")).to_have_value("DOB")
        expect(table.locator("tr[data-target='Birthdate']")).to_contain_text("Date DD/MM/YYYY → YYYY-MM-DD")
        expect(table.locator("tr[data-target='MobilePhone']")).to_contain_text("Add +91 prefix")
        expect(table.locator("tr[data-target='Member_Status__c']")).to_contain_text("1 value not mapped: X")
        expect(page.get_by_role("button", name="Freeze & continue")).to_be_disabled()
        shot(page, out, "02_mapping_suggested")

        print("4. Approve confident rows, decide the rest")
        page.get_by_role("button", name=re.compile("Approve all ≥ 90%")).click()
        expect(page.get_by_role("button", name=re.compile(r"Needs review 1"))).to_be_visible()
        # The status picklist still has an unmapped 'X': keep it unmapped (strict → rejects) and approve.
        expect(page.get_by_test_id("value-panel")).to_contain_text("Status")
        expect(page.get_by_label("Target value for S")).to_have_value("Suspended")
        page.locator("tr[data-target='Member_Status__c']").get_by_role("button", name="Approve").click()
        expect(page.get_by_text("Every row has a decision.")).to_be_visible()
        shot(page, out, "03_mapping_approved")
        page.get_by_role("button", name="Freeze & continue").click()

        print("5. Transform")
        page.get_by_role("button", name="Run transform").click()
        result = page.get_by_test_id("transform-result")
        expect(result).to_contain_text("397")
        expect(page.get_by_test_id("rejects")).to_contain_text("Member_Status__c: value 'X' could not be converted")
        expect(page.locator("table").filter(has_text="Legacy_Id__c").first).to_contain_text("+91 ")
        href = page.get_by_role("link", name="Download load_Contact.csv").get_attribute("href")
        body = page.request.get(base + href).text()
        assert body.splitlines()[0].startswith("Legacy_Id__c,FirstName"), body[:80]
        assert len(body.strip().splitlines()) == 398, "397 rows + header"
        shot(page, out, "04_transform")
        page.get_by_role("button", name="Continue to validation").click()

        print("6. Validate")
        page.get_by_role("button", name="Run validation").click()
        res = page.get_by_test_id("results")
        expect(res).to_be_visible(timeout=20000)
        kpis = page.get_by_label("Summary")
        expect(kpis).to_contain_text("Matched395")
        expect(kpis).to_contain_text("Missing in target5")
        expect(kpis).to_contain_text("Extra in target2")
        groups = page.get_by_test_id("mismatch-groups")
        expect(groups).to_contain_text("MailingCity")
        expect(groups).to_contain_text("Rule could not convert value")
        expect(groups).not_to_contain_text("Birthdate")
        expect(groups).not_to_contain_text("MobilePhone")
        expect(res).to_contain_text("Not passed")
        shot(page, out, "05_validation")

        print("7. Run appears on overview")
        page.get_by_role("link", name="Back to overview").click()
        expect(page.get_by_role("link", name="Contact").first).to_be_visible()
        shot(page, out, "06_overview")

        browser.close()
    print("E2E PASSED")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="http://localhost:8000")
    ap.add_argument("--shots", default="e2e-shots")
    ap.add_argument("--chrome", default=None, help="Path to a Chrome/Chromium binary (optional)")
    a = ap.parse_args()
    try:
        run(a.base.rstrip("/"), Path(a.shots), a.chrome)
    except AssertionError as exc:
        print(f"E2E FAILED: {exc}")
        sys.exit(1)
