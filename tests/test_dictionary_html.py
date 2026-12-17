import unittest
from unittest.mock import patch

import httpx
from bs4 import BeautifulSoup

from app import app


class DictionaryHtmlTests(unittest.TestCase):
    def test_proxy_keeps_article_resources_and_removes_active_content(self):
        cases = [
            ("www.ldoceonline.com", "/dictionary/test", 'class="entry_content"'),
            ("dictionary.cambridge.org", "/dictionary/english/test", 'class="entry"'),
            ("www.oxfordlearnersdictionaries.com", "/definition/english/test", 'id="entryContent"'),
        ]
        for host, path, container in cases:
            with self.subTest(host=host), patch("app._proxy_cache", {}), patch("app.fetch_url") as fetch:
                base = f"https://{host}"
                url = base + path
                fetch.return_value = httpx.Response(200, request=httpx.Request("GET", url), text=f"""
                    <html><head><link rel="stylesheet" href="/styles.css">
                    <link rel="stylesheet" href="https://cdn.polarbyte.com/idm/old/iaw.min.css"></head>
                    <body><aside>Advertisement</aside><div {container}>
                    <a href="/word" onclick="bad()">слово</a>
                    <audio><source type="audio/mpeg" src="/word.mp3"></audio>
                    <amp-img src="/image.jpg"></amp-img>
                    <img src="/first.jpg"><img src="/second.jpg"><img src="/third.jpg" loading="eager">
                    <script src="/external.js"></script><iframe src="/ad"></iframe>
                    </div></body></html>
                """)
                response = app.test_client().get("/proxy", query_string={"url": url})
                self.assertEqual(response.status_code, 200)
                page = BeautifulSoup(response.get_data(as_text=True), "html.parser")
                self.assertEqual(page.a.text, "слово")
                self.assertEqual(page.a["href"], f"/proxy?url={base}/word")
                self.assertEqual(page.link["href"], base + "/styles.css")
                self.assertEqual(len(page.select("link[rel=stylesheet]")), 1)
                self.assertEqual([img.get("loading") for img in page.select("img")],
                                 ["lazy", None, "lazy", "eager"])
                self.assertEqual(page.source["src"], base + "/word.mp3")
                self.assertEqual(page.img["src"], base + "/image.jpg")
                self.assertFalse(page.select("aside, script[src], iframe, [onclick]"))
