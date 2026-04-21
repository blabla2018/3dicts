import unittest

from app import PROXY_CACHE_SECONDS, app, build_proxy_response


class ProxyCacheHeaderTests(unittest.TestCase):
    def test_successful_proxy_response_allows_private_browser_cache(self):
        with app.app_context():
            response = build_proxy_response(
                "<html></html>",
                status_code=200,
                cache_seconds=PROXY_CACHE_SECONDS,
            )

        self.assertEqual(
            response.headers["Cache-Control"],
            f"private, max-age={PROXY_CACHE_SECONDS}, stale-while-revalidate=60",
        )

    def test_not_found_proxy_response_allows_private_browser_cache(self):
        with app.app_context():
            response = build_proxy_response(
                "<html></html>",
                status_code=404,
                cache_seconds=PROXY_CACHE_SECONDS,
            )

        self.assertEqual(
            response.headers["Cache-Control"],
            f"private, max-age={PROXY_CACHE_SECONDS}, stale-while-revalidate=60",
        )

    def test_error_proxy_response_is_not_stored(self):
        with app.app_context():
            response = build_proxy_response(
                "<html></html>",
                status_code=500,
                cache_seconds=PROXY_CACHE_SECONDS,
            )

        self.assertEqual(response.headers["Cache-Control"], "no-store")


if __name__ == "__main__":
    unittest.main()
