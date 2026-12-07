#!/usr/bin/env python3
"""Generate the root-source GitHub Pages homepage from the canonical site page.

The supported Actions artifact remains `./site`. This mirror exists only because
this repository's current Pages setting is legacy branch-root publishing.
"""
import argparse
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CANONICAL = ROOT / "site" / "index.html"
DESTINATION = ROOT / "index.html"


def render_root_index(canonical_html: str) -> str:
    """Adapt the canonical static page's asset URLs for a repository-root build."""
    html = canonical_html.replace('href="./assets/', 'href="./site/assets/')
    html = html.replace('src="./assets/', 'src="./site/assets/')
    marker = "<!doctype html>"
    if marker not in html:
        raise ValueError("site/index.html must start with an HTML5 doctype")
    return html.replace(
        marker,
        marker + "\n<!-- Root-source mirror; canonical page: site/index.html -->",
        1,
    )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="Fail if the root mirror is missing or stale")
    args = parser.parse_args()

    if not CANONICAL.is_file():
        raise SystemExit(f"Missing canonical GitHub Pages homepage: {CANONICAL}")
    expected = render_root_index(CANONICAL.read_text(encoding="utf-8"))
    if args.check:
        if not DESTINATION.is_file() or DESTINATION.read_text(encoding="utf-8") != expected:
            raise SystemExit("Root index.html is missing or stale; run python scripts/sync_legacy_pages_index.py")
        print("Root-source homepage is synchronized with site/index.html")
        return 0

    DESTINATION.write_text(expected, encoding="utf-8")
    print(f"Generated root-source homepage: {DESTINATION.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
