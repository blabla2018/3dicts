import html
import os
import threading
from datetime import datetime
from urllib.parse import quote_plus, unquote, urljoin, urlparse

import httpx
from bs4 import BeautifulSoup
from cachetools import TTLCache
from flask import Flask, Response, render_template, request
from flask_compress import Compress

app = Flask(__name__)
Compress(app)
REQUEST_TIMEOUT_SECONDS = 12.0
PROXY_CACHE_SECONDS = 600

ALLOWED_DICTIONARY_HOSTS = frozenset({
    "www.ldoceonline.com",
    "dictionary.cambridge.org",
    "www.oxfordlearnersdictionaries.com",
})

_proxy_cache: TTLCache = TTLCache(maxsize=500, ttl=PROXY_CACHE_SECONDS)
_proxy_cache_lock = threading.Lock()


def is_allowed_url(url: str) -> bool:
    """Return True only for https URLs on the known dictionary hosts, default port."""
    try:
        parsed = urlparse(url)
        if parsed.scheme != "https":
            return False
        # hostname is lowercase and strips port / userinfo, unlike netloc
        if parsed.hostname not in ALLOWED_DICTIONARY_HOSTS:
            return False
        # Reject explicit non-standard ports (None means default 443)
        if parsed.port is not None and parsed.port != 443:
            return False
        return True
    except Exception:
        return False


REQUEST_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/91.0.4472.114 Safari/537.36"
    )
}

def get_app_version():
    explicit_version = os.environ.get("APP_VERSION", "").strip()
    if explicit_version:
        return explicit_version
    return f"v{datetime.now():%y.%m.%d}"

APP_VERSION = get_app_version()

def rewrite_urls(soup, base_url):
    """Resolve resources and route dictionary links through the proxy."""
    for tag in soup.find_all(True):
        if tag.has_attr("src"):
            tag["src"] = urljoin(base_url, tag["src"].strip())
        if tag.name not in {"a", "link"} or not tag.has_attr("href"):
            continue
        href = tag["href"].strip()
        if tag.name == "link":
            tag["href"] = urljoin(base_url, href)
        elif not href.startswith(("javascript:", "mailto:", "tel:")):
            tag["href"] = f"/proxy?url={urljoin(base_url, href)}"

def get_dictionary_content_div(soup, url):
    if "ldoceonline.com" in url:
        return soup.find("div", class_="entry_content")
    if "cambridge.org" in url:
        path = urlparse(url).path.lower()
        if "/topics/" in path:
            return (
                soup.select_one("ul.hul-ib.lm-0.lmb-10.htc")
                or soup.select_one("ul.hul-ib.htc")
                or soup.find("ul", class_="hul-ib")
            )
        if "/thesaurus/" in path:
            return soup.find("div", class_="thesaurus")
        # Cambridge uses different containers for regular entries and idioms.
        return soup.find("div", class_="entry") or soup.find("div", class_="di-body")
    if "oxfordlearnersdictionaries.com" in url:
        return soup.find(id="entryContent")
    return None

def render_status_page(message, background="#eef6ff", color="#2b4f7a"):
    safe_message = html.escape(message)
    return f"""
    <html>
      <head>
        <meta charset="utf-8" />
        <meta name="viewport" content="width=device-width, initial-scale=1" />
        <style>
          html, body {{ margin: 0; height: 100%; }}
          body {{
            display: flex;
            align-items: center;
            justify-content: center;
            background: {background};
            font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
            color: {color};
            font-size: 22px;
            font-weight: 600;
            text-align: center;
            padding: 24px;
          }}
        </style>
      </head>
      <body data-fixed-scale="1">{safe_message}</body>
    </html>
    """

def render_not_found_page():
    return render_status_page("Not found")

def render_fetch_error_page():
    return render_status_page("Not available", background="#f7f9fc", color="#4b5d73")

def build_base_html_doc(source_soup):
    new_soup = BeautifulSoup("<html><head></head><body></body></html>", "html.parser")
    if source_soup.title:
        new_soup.head.append(source_soup.title)

    seen_css = set()
    for css in source_soup.find_all("link", rel="stylesheet"):
        href = css.get("href")
        if not href or href in seen_css:
            continue
        # The advertising widget is absent from the extracted article.
        if href.startswith("https://cdn.polarbyte.com/idm/") and href.endswith("/iaw.min.css"):
            continue
        seen_css.add(href)
        new_soup.head.append(css)

    style = new_soup.new_tag("style")
    style.string = """
        html, body {
            max-width: 100%;
            overflow-x: hidden;
            font-size: 16px !important;
        }
        body {
            padding: 10px 10px 30px 10px !important;
            box-sizing: border-box;
            font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
            line-height: 1.6;
            color: #2c3e50;
            background-color: #ffffff;
        }
        img {
            max-width: 100% !important;
            height: auto !important;
        }
        .entry_content, .entry, .di-body, #entryContent, .thesaurus {
            margin: 0 !important;
            padding: 0 !important;
        }
        a { color: #007bff; text-decoration: none; }
        a:hover { text-decoration: underline; }
    """
    new_soup.head.append(style)
    return new_soup

def extract_suggestions_from_selector(soup, selector, base_url):
    suggestions = []
    seen = set()
    for link in soup.select(selector):
        text = link.get_text(" ", strip=True)
        href = (link.get("href") or "").strip()
        if not text or not href:
            continue
        url = urljoin(base_url, href)
        key = f"{text.lower()}::{url}"
        if key in seen:
            continue
        seen.add(key)
        suggestions.append((text, url))
    return suggestions

def append_interaction_script(new_soup):
    script = new_soup.new_tag("script")
    script.string = """
        (function () {
            let startX = 0;
            let startY = 0;
            let touchFromEdge = false;
            let canOpenSearch = false;
            const EDGE_GUARD_PX = 24;
            const PULL_SEARCH_PX = 72;

            document.addEventListener("touchstart", function (event) {
                if (!event.touches || event.touches.length !== 1) return;
                startX = event.touches[0].clientX;
                startY = event.touches[0].clientY;
                const viewportWidth = window.innerWidth || document.documentElement.clientWidth || 0;
                touchFromEdge = startX <= EDGE_GUARD_PX || startX >= (viewportWidth - EDGE_GUARD_PX);
                canOpenSearch = (window.scrollY || document.documentElement.scrollTop || document.body.scrollTop || 0) <= 4;
            }, { passive: true });

            document.addEventListener("touchend", function (event) {
                if (!event.changedTouches || event.changedTouches.length !== 1) return;
                if (touchFromEdge) return;
                const endX = event.changedTouches[0].clientX;
                const endY = event.changedTouches[0].clientY;
                const dx = endX - startX;
                const dy = endY - startY;
                if (canOpenSearch && dy > PULL_SEARCH_PX && Math.abs(dy) > Math.abs(dx) * 1.2) {
                    // Keep focus inside touchend so mobile keyboards can open.
                    if (window.parent !== window && window.parent.origin === window.origin) {
                        window.parent.openSearchOverlay({ clear: true, userGesture: true });
                    }
                    return;
                }
                if (Math.abs(dx) < 40 || Math.abs(dx) < Math.abs(dy) * 1.2) return;
                if (window.parent) {
                    window.parent.postMessage(
                        { type: "dict-swipe", direction: dx < 0 ? "left" : "right" },
                        "*"
                    );
                }
            }, { passive: true });
        })();
    """
    new_soup.body.append(script)

def build_not_found_suggestions_html(redirect_url, soup):
    host = urlparse(redirect_url).netloc
    suggestions = []

    if "dictionary.cambridge.org" in host:
        path = urlparse(redirect_url).path
        query_word = ""
        marker = "/english/"
        if marker in path:
            query_word = unquote(path.split(marker, 1)[1].split("/", 1)[0]).strip()
        if query_word:
            spellcheck_url = f"https://dictionary.cambridge.org/spellcheck/english/?q={quote_plus(query_word)}"
            spellcheck_response = fetch_url(spellcheck_url, headers=REQUEST_HEADERS, follow_redirects=True)
            spellcheck_soup = BeautifulSoup(spellcheck_response.text, "lxml")
            suggestions = extract_suggestions_from_selector(
                spellcheck_soup,
                "h1 ~ ul li a",
                str(spellcheck_response.url),
            )
    elif "www.ldoceonline.com" in host:
        suggestions = extract_suggestions_from_selector(soup, "ul.didyoumean li a", redirect_url)
    elif "www.oxfordlearnersdictionaries.com" in host:
        suggestions = extract_suggestions_from_selector(soup, "ul.result-list li a", redirect_url)

    if not suggestions:
        return None

    source_soup = BeautifulSoup("<html><head></head><body></body></html>", "html.parser")
    new_soup = build_base_html_doc(source_soup)

    style = new_soup.new_tag("style")
    style.string = """
        html, body { min-height: 100%; touch-action: pan-y; }
        h4 { margin: 0 0 10px; font-size: 20px; }
        ul { margin: 0; padding-left: 20px; }
        li { margin: 6px 0; }
    """
    new_soup.head.append(style)

    title = new_soup.new_tag("h4")
    title.string = "Did you mean?"
    new_soup.body.append(title)

    suggestions_list = new_soup.new_tag("ul")
    for text, url in suggestions[:15]:
        item = new_soup.new_tag("li")
        link = new_soup.new_tag("a", href=f"/proxy?url={html.escape(url, quote=True)}")
        link.string = text
        item.append(link)
        suggestions_list.append(item)
    new_soup.body.append(suggestions_list)

    append_interaction_script(new_soup)
    return str(new_soup)

def is_not_found_page(content_div, requested_url, final_url, status_code):
    host = urlparse(requested_url).netloc

    if "oxfordlearnersdictionaries.com" in host:
        return status_code == 404 or content_div is None
    if "ldoceonline.com" in host:
        return "spellcheck" in final_url or content_div is None
    if "dictionary.cambridge.org" in host:
        path = urlparse(final_url).path.lower()
        is_dictionary_entry = path.startswith("/dictionary/english/") or path.startswith("/us/dictionary/english/")
        if is_dictionary_entry:
            return content_div is None
        return status_code == 404
    return status_code == 404

def clean_html(soup, content_div, url):
    if content_div is None:
        return soup

    is_cambridge = "cambridge.org" in url
    is_oxford = "oxfordlearnersdictionaries.com" in url

    # One pass over tags: strip handlers, drop heavy tags, and convert AMP images.
    seen_image = False
    for tag in content_div.find_all(True):
        if tag.name is None or tag.attrs is None:
            continue
        tag_name = tag.name.lower()

        if tag_name == "img":
            if seen_image and not tag.has_attr("loading"):
                tag["loading"] = "lazy"
            seen_image = True

        if tag_name in {"script", "noscript", "iframe"}:
            tag.decompose()
            continue

        if tag_name == "amp-img":
            img = soup.new_tag("img")
            for attr in ["src", "alt", "width", "height", "class", "style", "srcset"]:
                val = tag.get(attr)
                if val:
                    img[attr] = val
            if not img.get("loading"):
                img["loading"] = "lazy"
            tag.replace_with(img)
            continue

        if is_cambridge and tag_name == "a" and tag.has_attr("amp-access"):
            tag.decompose()
            continue

        if is_cambridge and "c_aud" in (tag.get("class") or []):
            tag.clear()
            tag.string = "Play"
            tag["class"] = ["c_aud", "local-audio-btn"]

        for attr in list(tag.attrs):
            if attr.lower().startswith("on"):
                del tag.attrs[attr]

    if is_oxford:
        ring_links = content_div.select_one("#ring-links-box")
        if ring_links:
            ring_links.decompose()

    # Create a new HTML document
    new_soup = build_base_html_doc(soup)

    # Add custom styles for entry pages.
    style = new_soup.new_tag("style")
    style.string = """
        .ad, .advertisement, .banner { display: none !important; }
        iframe { display: none !important; }
    """
    new_soup.head.append(style)

    # Insert the required div into body
    new_soup.body.append(content_div)

    # Add script for Oxford audio and interactions
    if is_oxford and content_div.select_one(".unbox, .audio_play_button"):
        script = new_soup.new_tag("script")
        script.string = """
            document.querySelectorAll('.unbox').forEach(function(el){
                el.addEventListener('click', function(){
                    el.classList.toggle('is-active');
                });
            });

            document.querySelectorAll('.audio_play_button').forEach(function(btn){
                btn.addEventListener('click', function(event){
                    event.stopPropagation();
                    const audioSrc = btn.getAttribute('data-src-mp3');
                    if (audioSrc) {
                        const audio = new Audio(audioSrc);
                        audio.play();
                    }
                });
            });
        """
        new_soup.body.append(script)

    if is_cambridge and content_div.select_one(".local-audio-btn"):
        style = new_soup.new_tag("style")
        style.string = """
            .local-audio-btn {
                display: inline-block;
                margin-right: 6px;
                padding: 2px 8px;
                border: 1px solid #007bff;
                border-radius: 999px;
                color: #007bff;
                background: #f5faff;
                font-size: 12px;
                font-weight: 600;
                cursor: pointer;
                user-select: none;
            }
            .local-audio-btn:hover {
                background: #e8f2ff;
            }
        """
        new_soup.head.append(style)

        script = new_soup.new_tag("script")
        script.string = """
            document.querySelectorAll('.local-audio-btn').forEach(function(btn){
                btn.addEventListener('click', function(event){
                    event.preventDefault();
                    event.stopPropagation();

                    const scope = btn.closest('.dpron-i, .pron-info, .pos-header, .entry-body__el') || document;
                    const source = scope.querySelector('source[type="audio/mpeg"]');
                    if (!source) return;

                    const src = source.getAttribute('src');
                    if (!src) return;

                    const audio = new Audio(src);
                    audio.play();
                });
            });
        """
        new_soup.body.append(script)

    append_interaction_script(new_soup)

    return new_soup

def get_base_url(url):
    parsed_url = urlparse(url)
    return f"{parsed_url.scheme}://{parsed_url.netloc}"

def fetch_url(url, headers=None, follow_redirects=True):
    return app.http_client.get(
        url,
        headers=headers,
        follow_redirects=follow_redirects,
        timeout=REQUEST_TIMEOUT_SECONDS,
    )

def build_proxy_response(html: str, status_code: int = 200, cache_seconds: int = 0):
    response = Response(html, content_type="text/html", status=status_code)
    if cache_seconds > 0 and status_code in {200, 404}:
        response.headers["Cache-Control"] = (
            f"private, max-age={cache_seconds}, stale-while-revalidate=60"
        )
    else:
        response.headers["Cache-Control"] = "no-store"
    return response

@app.route("/")
def index():
    word = request.args.get("word", "").strip()
    return render_template("index.html", word=word, app_version=APP_VERSION)

@app.route("/help")
def help_page():
    return render_template("help.html", app_version=APP_VERSION)

@app.route("/settings")
def settings_page():
    return render_template("settings.html", app_version=APP_VERSION)

@app.route("/proxy")
def proxy():
    redirect_url = request.args.get("url", "")
    if not redirect_url:
        return Response("Missing URL", status=400)

    if not is_allowed_url(redirect_url):
        return Response("Forbidden", status=403)

    with _proxy_cache_lock:
        cached = _proxy_cache.get(redirect_url)
    if cached is not None:
        return build_proxy_response(cached[0], cached[1], cache_seconds=PROXY_CACHE_SECONDS)

    try:
        response = fetch_url(redirect_url, headers=REQUEST_HEADERS, follow_redirects=True)
        final_url = str(response.url)

        # Validate the URL we actually landed on after any redirects
        if not is_allowed_url(final_url):
            return build_proxy_response(render_fetch_error_page(), status_code=403)

        content = response.text
        soup = BeautifulSoup(content, "lxml")

        # Compute once; pass to both is_not_found_page and clean_html
        content_div = get_dictionary_content_div(soup, final_url)

        if is_not_found_page(content_div, redirect_url, final_url, response.status_code):
            fixed_suggestions_html = build_not_found_suggestions_html(redirect_url, soup)
            if fixed_suggestions_html is not None:
                result = (fixed_suggestions_html, 200)
            else:
                result = (render_not_found_page(), 404)
            with _proxy_cache_lock:
                _proxy_cache[redirect_url] = result
            return build_proxy_response(*result, cache_seconds=PROXY_CACHE_SECONDS)

        if response.status_code != 200:
            return build_proxy_response(render_fetch_error_page(), status_code=502)

        # Clean and rewrite using the final URL for correct relative-URL resolution
        cleaned = clean_html(soup, content_div, final_url)
        rewrite_urls(cleaned, get_base_url(final_url))

        result = (str(cleaned), 200)
        with _proxy_cache_lock:
            _proxy_cache[redirect_url] = result
        return build_proxy_response(*result, cache_seconds=PROXY_CACHE_SECONDS)
    except Exception:
        return build_proxy_response(render_fetch_error_page(), status_code=500)

app.http_client = httpx.Client()

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5002))
    debug = os.environ.get("FLASK_DEBUG", "0") == "1"
    host = os.environ.get("HOST", "127.0.0.1")
    app.run(host=host, port=port, debug=debug)
