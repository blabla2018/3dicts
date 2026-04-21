import gzip
import unittest

from app import app


class CompressionTests(unittest.TestCase):
    def test_html_responses_are_gzipped_when_client_accepts_gzip(self):
        client = app.test_client()

        response = client.get("/", headers={"Accept-Encoding": "gzip"})

        self.assertEqual(response.headers.get("Content-Encoding"), "gzip")
        self.assertEqual(gzip.decompress(response.data)[:15], b"<!DOCTYPE html>")


if __name__ == "__main__":
    unittest.main()
