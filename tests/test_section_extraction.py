"""Tests for section extraction ordering, recognition, and unnamed sections."""

from webatlas.sections import extract_sections_from_html


def test_section_ordering_and_unnamed_sections():
    html = """
    <html><body>
      <header><nav><a href="/">Home</a></nav></header>
      <main>
        <section id="hero"><h1>Welcome</h1><p>Lead text</p><a class="btn" href="/go">Go</a></section>
        <div><p>Unnamed middle block</p></div>
        <section id="pricing"><h2>Pricing</h2><p>$10/mo</p></section>
      </main>
      <footer><p>Copyright</p></footer>
    </body></html>
    """
    sections = extract_sections_from_html(html, "https://example.com/")
    assert [s.order for s in sections] == [1, 2, 3, 4, 5]
    assert sections[0].section_type == "header"
    assert sections[1].section_type == "hero"
    assert sections[2].section_type == "custom"
    assert "Content Section" in sections[2].name
    assert sections[3].section_type == "pricing"
    assert sections[4].section_type == "footer"


def test_navbar_and_hero_header_separated():
    html = """
    <html><body>
      <nav class="navbar"><a href="/">Home</a><a href="/docs">Docs</a></nav>
      <header class="hero hero--primary"><h1>Hero Title</h1><a class="btn" href="/start">Start</a></header>
      <main><section id="features"><h2>Features</h2></section></main>
      <footer><p>Footer</p></footer>
    </body></html>
    """
    sections = extract_sections_from_html(html, "https://example.com/")
    assert [s.section_type for s in sections] == ["header", "hero", "features", "footer"]
