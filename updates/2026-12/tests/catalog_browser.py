"""Verify the December release in Chromium at desktop and phone widths."""
import sys
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright


def check(browser, url, width):
    page = browser.new_page(viewport={"width": width, "height": 850}, locale="ko-KR")
    # Cover images and account services are independent of the catalog.
    page.route("**/*", lambda route: route.continue_() if
               urlsplit(route.request.url).netloc == urlsplit(url).netloc else route.abort())
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.goto(url, wait_until="domcontentloaded")
    expect(page.locator("#totalCount")).to_have_text("53,169", timeout=45000)
    expect(page.locator("#arConfirmedCount")).to_have_text("20,403")
    expect(page.locator("#libCount")).to_have_text("14")
    expect(page.locator(".catalog-note")).to_contain_text("동빙고 부분 수록")
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    search = page.locator("#searchInput")
    search.fill("9780736430531")
    page.get_by_role("button", name="AR·흥미 수준 조건을 풀고 미확인 책까지 검색").click()
    card = page.locator(".book-card")
    expect(card).to_have_count(1)
    expect(card).to_contain_text("Mulan (Disney Princess)")
    page.locator("#libBar button").filter(has_text="청파어린이영어도서관").click()
    expect(card).to_have_count(1)
    card.locator(".fav-btn").click()
    page.locator("#favHeaderBtn").click()
    expect(page.locator("#favBadge")).to_have_text("1")
    expect(card).to_have_count(1)
    card.click()
    expect(page.locator("#bookModal")).to_contain_text("청파어린이영어도서관")
    page.locator(".modal-close-btn").first.click()
    page.locator(".brand").click()
    search.fill("Fly Guy")
    expect(card.first).to_be_visible()
    previous = page.locator("#sortBtn").inner_text()
    page.locator("#sortBtn").click()
    expect(page.locator("#sortBtn")).not_to_have_text(previous)
    assert not errors, errors
    page.close()
    print(f"Catalog interactions passed at {width}px", flush=True)


if __name__ == "__main__":
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel="chrome")
        for width in (1280, 360):
            check(browser, sys.argv[1], width)
        browser.close()
