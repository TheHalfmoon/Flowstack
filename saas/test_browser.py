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

    def test_two_sessions_and_membership_removal(self):
        from django.conf import settings
        from django.test import Client
        from playwright.sync_api import sync_playwright, expect
        from .test_core import identity
        from .models import Membership
        from .services import start

        root = self.live_server_url
        for lang, width in (("en", 1280), ("ar", 390)):
            owner, guest = identity("team"+lang), identity("analyst"+lang)
            shared = start(owner, "Shared", "shared.invalid")
            private = start(guest, "Private", "private.invalid")
            path = root+f"/app/{shared.pk}/"
            other = root+f"/app/{private.pk}/"
            key = settings.SESSION_COOKIE_NAME
            cookies = []
            for user in (owner, guest):
                client = Client()
                client.force_login(user)
                cookies.append(client.cookies[key].value)

            with sync_playwright() as driver:
                browser = driver.chromium.launch()
                def session(token):
                    page = browser.new_page(viewport={"width":width, "height":880})
                    page.route("**/*", lambda route: route.continue_() if
                               route.request.url.startswith(root+"/") else route.abort())
                    page.context.add_cookies([{"name":key, "value":token, "url":root+"/"}])
                    self.assertEqual(page.goto(root+"/app/?lang="+lang).status, 200)
                    expect(page.locator("html")).to_have_attribute("dir", "rtl" if lang=="ar" else "ltr")
                    return page

                first, second = map(session, cookies)
                self.assertEqual(first.goto(other).status, 403)
                self.assertEqual(second.goto(path).status, 403)
                self.assertEqual(first.goto(path).status, 200)
                invite = first.locator('#team form:has(input[value=invite])')
                invite.locator('input[name=email]').fill(guest.email)
                invite.locator('select[name=role]').select_option("analyst")
                invite.locator("button").click()
                expect(first.locator('#team input[value=revoke]')).to_have_count(1)
                second.goto(root+"/app/")
                second.locator('form:has(input[value=accept]) button').click()
                expect(second).to_have_url(path)
                expect(second.locator('a[href="market/"]')).to_be_visible()
                expect(second.locator('#billing')).to_have_count(0)
                self.assertEqual(second.goto(path+"market/").status, 200)
                first.reload()
                entry = first.locator('#team details:has(input[value=member])')
                entry.locator("summary").click()
                entry.locator('select[name=role]').select_option("remove")
                entry.locator("button").click()
                expect(first).to_have_url(root+"/app/")
                self.assertEqual(second.reload().status, 403)
                self.assertEqual(second.goto(path).status, 403)
                self.assertEqual(second.goto(other).status, 200)
                self.assertEqual(first.goto(path).status, 200)
                expect(first.locator('#team input[value=member]')).to_have_count(0)
                browser.close()
            self.assertFalse(Membership.objects.filter(workspace=shared, user=guest).exists())

    def test_controlled_review(self):
        from datetime import timedelta
        from xml.etree import ElementTree
        from django.conf import settings
        from django.utils.timezone import now
        from playwright.sync_api import sync_playwright, expect
        from .test_core import identity, row
        from .services import start, ingest
        from .models import DraftReview, Receipt

        root = self.live_server_url
        # Keep ORM and the Django session outside Playwright's running event loop.
        for lang, width in (("en",1440), ("ar",390)):
            actor = identity("reviewer"+lang)
            ws = start(actor, "Research", "review.invalid")
            ingest(actor, ws.pk, [row()], 7)
            self.client.force_login(actor)
            session = settings.SESSION_COOKIE_NAME
            value = self.client.cookies[session].value
            with sync_playwright() as driver:
                browser = driver.chromium.launch()
                page = browser.new_page(viewport={"width":width, "height":880})
                page.route("**/*", lambda r: r.continue_() if
                           r.request.url.startswith(root+"/") else r.abort())
                page.context.add_cookies([{"name":session,"value":value,"url":root+"/"}])
                self.assertEqual(page.goto(f"{root}/app/{ws.pk}/?lang={lang}").status, 200)
                chart = page.locator('form[action="graphic/"]')
                chart.locator("input[name=rights]").check()
                with page.expect_download() as file:
                    chart.locator("button").click()
                svg = ElementTree.parse(file.value.path()).getroot()
                self.assertTrue(svg.tag.endswith("}svg"))
                page.locator('a[href="review/"]').click()
                expect(page.locator("html")).to_have_attribute("dir","rtl" if lang=="ar" else "ltr")
                page.locator('input[name=account]').fill("internal")
                for key, option in (("audience","private"),("disclosure","none"),("synthetic","no")):
                    page.locator(f'select[name={key}]').select_option(option)
                page.locator('button[value=settings]').click()
                page.locator('textarea[name=caption]').fill("Review · مراجعة")
                page.locator('input[name=due]').fill((now()+timedelta(days=2)).strftime("%Y-%m-%dT%H:%M"))
                page.locator('button[value=schedule]').click()
                page.locator("input[name=confirm]").check()
                page.locator('button[value=approve]').click()
                expect(page.locator('button[value=approve]')).to_have_count(0)
                badge = "تمت المراجعة الداخلية" if lang=="ar" else "Reviewed internally"
                expect(page.locator("article .badge")).to_contain_text(badge+" · 1")
                page.locator("details:has(select[name=disclosure]) summary").click()
                page.locator('select[name=disclosure]').select_option("own")
                page.locator('button[value=settings]').click()
                expect(page.locator('button[value=approve]')).to_be_visible()
                page.locator('button[value=cancel]').click()
                expect(page.locator('button[value=cancel]')).to_have_count(0)
                expect(page.locator("article .badge")).to_have_text("ملغاة" if lang=="ar" else "Canceled")
                page.close()
                browser.close()
            self.assertEqual(Receipt.objects.filter(workspace=ws,operation="evidence_svg",settled=True).count(),1)
            item = DraftReview.objects.get(workspace=ws)
            self.assertIsNone(item.approved_revision)
            self.assertIsNotNone(item.canceled_at)
            self.client.logout()
