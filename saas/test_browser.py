"""Remote CI only. Capture layout defects without external page requests."""
import os
from unittest import skipUnless
from django.contrib.staticfiles.testing import StaticLiveServerTestCase
from .public import paths


@skipUnless(os.getenv("FLOW_TEST_BROWSER") == "1", "Needs an isolated browser runner")
class BrowserTests(StaticLiveServerTestCase):
    def test_pages(self):
        from playwright.sync_api import sync_playwright
        with sync_playwright() as driver:
            browser = driver.chromium.launch()
            for width in (390, 768, 1440):
                for lang in ("en", "ar"):
                    page = browser.new_page(viewport={"width": width, "height": 880})
                    page.route("**/*", lambda route: route.continue_() if
                               route.request.url.startswith(self.live_server_url+"/") else route.abort())
                    for slug in ["", *paths, "accounts/login", "accounts/signup"]:
                        url = self.live_server_url + "/" + (slug+"/" if slug else "") + "?lang="+lang
                        response = page.goto(url)
                        self.assertEqual(response.status, 200, url)
                        self.assertEqual(page.locator("html").get_attribute("dir"),
                                         "rtl" if lang == "ar" else "ltr")
                        self.assertTrue(page.locator("main").is_visible())
                        if slug == "accounts/signup":
                            self.assertEqual(page.locator("h1").inner_text(),
                                             "إنشاء حساب" if lang == "ar" else "Create account")
                            field = "تأكيد كلمة المرور" if lang == "ar" else "Confirm password"
                            self.assertTrue(page.get_by_label(field, exact=True).is_visible())
                        self.assertLessEqual(page.locator("html").evaluate("el => el.scrollWidth"), width+1, url)
                        page.locator("a.skip").focus()
                        self.assertEqual(page.locator(":focus").get_attribute("href"), "#main")
                        page.keyboard.press("Enter")
                        self.assertEqual(page.evaluate("location.hash"), "#main")
                    page.close()
            browser.close()

    def test_research(self):
        import json
        import postral
        from django.conf import settings
        from playwright.sync_api import sync_playwright, expect
        from .test_core import identity
        from .test_catalog import dataset
        from .services import start, ingest

        actor = identity("reader")
        ws = start(actor, "Tea", "tea.invalid")
        ingest(actor, ws.pk, dataset()["observations"], 7)
        self.client.force_login(actor)
        key = settings.SESSION_COOKIE_NAME
        cookie = self.client.cookies[key].value
        root = self.live_server_url
        with sync_playwright() as driver:
            browser = driver.chromium.launch()
            for width in (390, 768, 1440):
                for lang in ("en", "ar"):
                    page = browser.new_page(viewport={"width": width, "height": 880})
                    page.route("**/*", lambda r: r.continue_() if
                               r.request.url.startswith(root+"/") else r.abort())

                    def check_layout():
                        expect(page.locator("html")).to_have_attribute("dir", "rtl" if lang=="ar" else "ltr")
                        self.assertLessEqual(page.locator("html").evaluate("el => el.scrollWidth"), width+1, page.url)

                    self.assertEqual(page.goto(root+"/demo/medscale/?lang="+lang).status, 200)
                    check_layout()
                    page.locator(".origin summary").first.click()
                    expect(page.locator(".source a").first).to_be_visible()
                    page.locator('a[href="/demo/medscale/calendar/"]:visible').last.click()
                    check_layout()
                    expect(page.locator("article.record")).to_have_count(7)
                    page.locator("details:has(a[download]) summary").first.click()
                    with page.expect_download() as download:
                        page.locator("a[download]").first.click()
                    file = download.value
                    self.assertEqual(file.suggested_filename, "medscale-day-01-"+lang+".json")
                    proposal = json.loads(file.path().read_text(encoding="utf8"))
                    postral.verify(proposal)
                    self.assertEqual(proposal["approval"], "pending")
                    page.context.add_cookies([{"name":key, "value":cookie, "url":root+"/"}])
                    self.assertEqual(page.goto(f"{root}/app/{ws.pk}/market/?lang={lang}").status, 200)
                    check_layout()
                    for tab, count in (("ads",4), ("outliers",2), ("questions",6)):
                        page.locator(f'a[href^="?tab={tab}&"]').click()
                        expect(page.locator("article.record")).to_have_count(count)
                        self.assertTrue(page.locator(".record .origin a").first.get_attribute("href").startswith("https://"))
                        check_layout()
                    page.locator('a[href^="?tab=videos&"]').click()
                    page.locator('#results input[type=search]').fill("كوب")
                    page.locator('#results button').click()
                    expect(page.locator(".record")).to_have_count(12)
                    expect(page.locator("#results input[type=search]")).to_have_value("كوب")
                    check_layout()
                    self.assertEqual(page.goto(root+"/connections/").status, 200)
                    expect(page.locator("main code")).to_be_visible()
                    check_layout()
                    page.close()
            browser.close()
