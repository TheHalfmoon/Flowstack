"""Check public rendering independently of accounts, data suppliers and billing."""
from django.http import Http404
from django.test import RequestFactory, SimpleTestCase

from saas.public import page, paths


class PublicPages(SimpleTestCase):
    def setUp(self):
        self.factory = RequestFactory()

    def render_page(self, slug="home", language="en"):
        request = self.factory.get("/" if slug == "home" else f"/{slug}/")
        request.LANGUAGE_CODE = language
        response = page(request, slug)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.headers["Content-Language"], language)
        return response.content.decode()

    def test_languages_navigation_and_metadata(self):
        self.assertEqual(len(set(paths)), len(paths))
        self.assertTrue({"mcp-guide", "docs", "status", "pricing", "cookies", "research"} <= set(paths))
        for language, direction in (("en", "ltr"), ("ar", "rtl")):
            titles = set()
            combined = []
            for slug in ("home", *paths):
                with self.subTest(slug=slug, language=language):
                    html = self.render_page(slug, language)
                    self.assertIn(f'lang="{language}" dir="{direction}"', html)
                    self.assertEqual(html.count("<h1>"), 1)
                    self.assertIn('rel="canonical"', html)
                    self.assertIn('hreflang="ar"', html)
                    self.assertIn('name="description"', html)
                    self.assertIn('href="#main"', html)
                    self.assertNotIn("<script", html)
                    self.assertNotIn("{{", html)
                    titles.add(html.split("<title>")[1].split("</title>")[0])
                    combined.append(html)
            self.assertEqual(len(titles), len(paths) + 1)
            for path in (*paths, "accounts/signup", "accounts/login"):
                self.assertIn(f'href="/{path}/"', "".join(combined))

    def test_dated_evidence_and_provisional_pricing(self):
        home = self.render_page()
        self.assertIn('action="/app/"', home)
        self.assertIn('name="domain"', home)
        self.assertIn("20261223/20261229", home)
        self.assertIn("3,548", home)
        research = self.render_page("research", "ar")
        self.assertIn("11,696", research)
        self.assertIn("426", research)
        self.assertIn("لم تبلغ", research)
        pricing = self.render_page("pricing")
        for text in ("$29", "$89", "$199", "provisional", "checkout is closed"):
            self.assertIn(text, pricing)

    def test_local_forms_and_csrf(self):
        for slug in ("contact", "enterprise"):
            html = self.render_page(slug, "ar")
            self.assertIn('action="/inquiry/"', html)
            self.assertIn('name="csrfmiddlewaretoken"', html)
            self.assertIn(f'name="kind" value="{slug}"', html)
            for name in ("email", "domain", "message"):
                self.assertIn(f'name="{name}"', html)
        html = self.render_page("cookies")
        self.assertIn('action="/preferences/"', html)
        self.assertIn('name="csrfmiddlewaretoken"', html)
        for choice in ("yes", "no"):
            self.assertIn(f'name="optional" value="{choice}"', html)

    def test_method_and_unknown_page(self):
        with self.assertRaises(Http404):
            self.render_page("not-a-page")
        self.assertEqual(page(self.factory.post("/contact/"), "contact").status_code, 405)
