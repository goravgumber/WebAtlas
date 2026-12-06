"""Local deterministic HTTP fixture server for WebAtlas tests."""

from __future__ import annotations

import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

BASE_CSS = """
<style>
  body { font-family: Arial, sans-serif; color: #1f2937; background-color: #ffffff; margin: 0; }
  header { background: #0f172a; color: #ffffff; padding: 16px; }
  nav a { color: #ffffff; margin-right: 12px; }
  .dropdown { position: relative; display: inline-block; }
  .mobile-menu-btn { display: none; }
  main { max-width: 1120px; margin: 0 auto; padding: 24px; }
  .btn { background: #2563eb; color: #ffffff; border-radius: 6px; padding: 10px 16px; display: inline-block; text-decoration: none; }
  .grid { display: grid; grid-template-columns: repeat(2, 1fr); gap: 16px; }
  .card { border: 1px solid #e5e7eb; border-radius: 8px; padding: 16px; box-shadow: 0 1px 3px rgba(0,0,0,0.1); }
  @media (max-width: 600px) {
    .mobile-menu-btn { display: inline-block; }
    .desktop-nav { display: none; }
    .grid { grid-template-columns: 1fr; }
  }
</style>
"""

HEADER_HTML = """
<header>
  <button class="mobile-menu-btn" aria-label="Toggle Menu" aria-expanded="false">Menu</button>
  <nav class="desktop-nav" aria-label="Primary Navigation">
    <a href="/">Home</a>
    <a href="/about">About</a>
    <div class="dropdown">
      <a href="/services">Services</a>
      <a href="/services/design">UI Design</a>
    </div>
    <a href="/interactive">Interactive</a>
    <a href="/spa">SPA Route</a>
    <a href="/contact">Contact</a>
    <a href="https://external.example.org/docs">External Docs</a>
  </nav>
</header>
"""

FOOTER_HTML = """
<footer>
  <nav aria-label="Footer Navigation">
    <a href="/about">About Us</a>
    <a href="/broken-link">Broken Link</a>
    <a href="/old-about">Legacy About</a>
    <a href="/about?ref=footer&utm_source=test">About Tracking Query</a>
    <a href="/about?view=summary">About Summary Query</a>
    <a href="#top">Back to top</a>
  </nav>
  <p>&copy; 2026 Northstar Studio</p>
</footer>
"""

PAGES: dict[str, tuple[int, str]] = {
    "/": (
        200,
        f"""<!DOCTYPE html>
<html><head><title>Northstar Studio — Home</title>
<meta name="description" content="Product design and engineering studio.">
<meta property="og:title" content="Northstar Studio">
<link rel="canonical" href="/">
{BASE_CSS}</head>
<body>
{HEADER_HTML}
<main>
  <section id="hero" class="hero-banner">
    <h1>Design Systems Built to Scale</h1>
    <p>We craft accessible, fast web applications.</p>
    <a class="btn" href="/contact">Start a Project</a>
    <img src="/logo.png" alt="Northstar Studio Logo">
  </section>
  <section id="features" class="grid">
    <h2>Core Capabilities</h2>
    <div class="card"><h3>Architecture</h3><p>Modular frontends.</p></div>
    <div class="card"><h3>Performance</h3><p>Sub-second loads.</p></div>
  </section>
  <div>
    <p>An unnamed highlight block without a section tag or heading.</p>
  </div>
</main>
{FOOTER_HTML}
</body></html>""",
    ),
    "/about": (
        200,
        f"""<!DOCTYPE html>
<html><head><title>About Northstar Studio</title>
<meta name="description" content="Learn about our team and mission.">
{BASE_CSS}</head>
<body>
{HEADER_HTML}
<main>
  <section id="about-intro">
    <h1>About Northstar Studio</h1>
    <p>Founded in 2020 to help teams ship better web products.</p>
  </section>
  <section id="mission">
    <h2>Our Mission &amp; Vision</h2>
    <p>Clarity, speed, and accessibility first.</p>
  </section>
  <section id="team">
    <h2>Leadership Team</h2>
    <p>Meet the engineers and designers behind Northstar.</p>
  </section>
</main>
{FOOTER_HTML}
</body></html>""",
    ),
    "/services": (
        200,
        f"""<!DOCTYPE html>
<html><head><title>Services — Northstar Studio</title>{BASE_CSS}</head>
<body>{HEADER_HTML}<main>
  <section class="services"><h1>Our Services</h1><p>Strategy, UX, and engineering.</p></section>
</main>{FOOTER_HTML}</body></html>""",
    ),
    "/services/design": (
        200,
        f"""<!DOCTYPE html>
<html><head><title>UI Design — Northstar Studio</title>{BASE_CSS}</head>
<body>{HEADER_HTML}<main>
  <nav aria-label="Breadcrumb"><a href="/">Home</a> / <a href="/services">Services</a> / <span>UI Design</span></nav>
  <section><h1>UI Design</h1><p>Component libraries and tokens.</p></section>
</main>{FOOTER_HTML}</body></html>""",
    ),
    "/interactive": (
        200,
        f"""<!DOCTYPE html>
<html><head><title>Interactive Demo — Northstar Studio</title>{BASE_CSS}</head>
<body>{HEADER_HTML}<main>
  <section id="tabs-demo">
    <h1>Interactive Controls</h1>
    <div role="tablist">
      <button role="tab" aria-selected="true" aria-controls="panel-1" onclick="this.setAttribute('aria-selected','true')">Tab One</button>
      <button role="tab" aria-selected="false" aria-controls="panel-2" onclick="this.setAttribute('aria-selected','true')">Tab Two</button>
    </div>
    <div id="panel-1">Panel 1 content</div>
    <div id="panel-2">Panel 2 content</div>
  </section>
  <section id="faq" class="faq">
    <h2>Frequently Asked Questions</h2>
    <details>
      <summary>How long does a redesign take?</summary>
      <p>Typically 4 to 8 weeks.</p>
    </details>
    <button aria-expanded="false" onclick="this.setAttribute('aria-expanded', this.getAttribute('aria-expanded') === 'true' ? 'false' : 'true')">More Info</button>
  </section>
</main>{FOOTER_HTML}</body></html>""",
    ),
    "/spa": (
        200,
        f"""<!DOCTYPE html>
<html><head><title>SPA Route — Northstar Studio</title>{BASE_CSS}</head>
<body>{HEADER_HTML}<main id="app-root">
  <noscript>JavaScript required</noscript>
</main>
<script>
  const root = document.getElementById('app-root');
  root.innerHTML = '<section id="spa-hero"><h1>Client-Rendered Dashboard</h1><p>Injected by JS.</p><a href="/spa-child">SPA Child Page</a></section>';
</script>
{FOOTER_HTML}</body></html>""",
    ),
    "/spa-child": (
        200,
        f"""<!DOCTYPE html>
<html><head><title>SPA Child — Northstar Studio</title>{BASE_CSS}</head>
<body>{HEADER_HTML}<main>
  <section><h1>SPA Child Page</h1><p>Discovered only via JS-rendered link.</p></section>
</main>{FOOTER_HTML}</body></html>""",
    ),
    "/contact": (
        200,
        f"""<!DOCTYPE html>
<html><head><title>Contact — Northstar Studio</title>{BASE_CSS}</head>
<body>{HEADER_HTML}<main>
  <section id="contact-form">
    <h1>Contact Us</h1>
    <form id="inquiry-form" action="/submit-contact" method="post">
      <input type="text" name="name" required>
      <input type="email" name="email" required>
      <button type="submit">Send Message</button>
    </form>
  </section>
</main>{FOOTER_HTML}</body></html>""",
    ),
    "/orphan": (
        200,
        f"""<!DOCTYPE html>
<html><head><title>Orphan Page</title>{BASE_CSS}</head>
<body>{HEADER_HTML}<main><section><h1>Orphan Landing</h1><p>Only in sitemap.</p></section></main>{FOOTER_HTML}</body></html>""",
    ),
    "/private": (403, "<html><body>Forbidden</body></html>"),
    "/disallowed": (200, "<html><body>Should be blocked by robots.txt</body></html>"),
    "/submit-contact": (500, "<html><body>Form should NEVER be submitted!</body></html>"),
}


class _FixtureHandler(BaseHTTPRequestHandler):
    form_submitted = False

    def log_message(self, format: str, *args) -> None:  # noqa: A003
        return

    def do_POST(self) -> None:  # noqa: N802
        _FixtureHandler.form_submitted = True
        self.send_response(500)
        self.end_headers()
        self.wfile.write(b"Form submission should not happen")

    def do_GET(self) -> None:  # noqa: N802
        path = self.path.split("?", 1)[0]
        if path == "/robots.txt":
            host = self.headers.get("Host", "127.0.0.1")
            body = f"User-agent: *\nDisallow: /disallowed\nSitemap: http://{host}/sitemap.xml\n"
            self.send_response(200)
            self.send_header("Content-Type", "text/plain")
            self.end_headers()
            self.wfile.write(body.encode("utf-8"))
            return

        if path == "/sitemap.xml":
            host = self.headers.get("Host", "127.0.0.1")
            body = (
                '<?xml version="1.0" encoding="UTF-8"?>'
                '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
                f"<url><loc>http://{host}/</loc></url>"
                f"<url><loc>http://{host}/about</loc></url>"
                f"<url><loc>http://{host}/orphan</loc></url>"
                "</urlset>"
            )
            self.send_response(200)
            self.send_header("Content-Type", "application/xml")
            self.end_headers()
            self.wfile.write(body.encode("utf-8"))
            return

        if path == "/old-about":
            self.send_response(301)
            self.send_header("Location", "/about")
            self.end_headers()
            return

        if path in PAGES:
            status, html = PAGES[path]
            self.send_response(status)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            self.wfile.write(html.encode("utf-8"))
            return

        self.send_response(404)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.end_headers()
        self.wfile.write(b"<html><body><h1>404 Not Found</h1></body></html>")


class FixtureServer:
    """Context manager running the deterministic local fixture HTTP server."""

    def __init__(self) -> None:
        self._server = ThreadingHTTPServer(("127.0.0.1", 0), _FixtureHandler)
        self._thread = threading.Thread(target=self._server.serve_forever, daemon=True)
        _FixtureHandler.form_submitted = False

    @property
    def base_url(self) -> str:
        host, port = self._server.server_address
        return f"http://{host}:{port}"

    @property
    def form_submitted(self) -> bool:
        return _FixtureHandler.form_submitted

    def __enter__(self) -> "FixtureServer":
        self._thread.start()
        return self

    def __exit__(self, exc_type, exc_val, exc_tb) -> None:
        self._server.shutdown()
        self._server.server_close()
