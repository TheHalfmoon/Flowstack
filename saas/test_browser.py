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
            for width in (390, 1440):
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
