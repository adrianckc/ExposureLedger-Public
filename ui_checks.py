def check(page, exported):
    assert exported["counts"]["confirmed"] == 2
    page.get_by_role("button", name="Confirmed 2").click()
    assert page.locator(".ledger tbody tr").count() == 2
    page.get_by_role("button", name="M06").click()
    assert "T03" in page.locator(".message").inner_text()
    page.get_by_role("button", name="Unknown 2").click()
    assert "Trace interval incomplete" in page.locator(".message").inner_text()
    page.get_by_role("button", name="V2 · Move", exact=False).click()
    assert page.locator(".ledger tbody tr").count() == 2
    page.get_by_label("Scenario", exact=True).select_option(label="02 Conflicting traces")
    page.get_by_role("button", name="M02").click()
    page.get_by_text("Contradictory results").wait_for()
    page.get_by_label("Scenario", exact=True).select_option(label="04 Partial history")
    page.get_by_text("Incomplete rule history.", exact=False).wait_for()
