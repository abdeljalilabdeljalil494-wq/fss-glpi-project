#!/usr/bin/env python3
"""Build GitHub Pages routes from the real Flask-served FSS operational frontend.

The Pages login is a static shell only. Authentication remains an HTTPS request to the
configured Flask API; no success is simulated and no setup form is published.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
SITE = ROOT / "site"
STATIC = ROOT / "static"
APP_ASSETS = (
    "style.css",
    "fss-design-system.css",
    "config.js",
    "app.js",
    "agents.js",
    "magasin.js",
    "magasin-login.js",
)


def safe_base_path(value: str) -> str:
    path = value.strip().rstrip("/")
    if not path:
        raise ValueError("Pages base path is required (for this repository: /fss-glpi-project)")
    if not re.fullmatch(r"/[A-Za-z0-9/_-]+", path) or ".." in path:
        raise ValueError("Pages base path must be a simple project path such as /fss-glpi-project")
    return path


def safe_api_origin(value: str) -> str:
    value = value.strip()
    if not value:
        return ""
    parsed = urlsplit(value)
    if (parsed.scheme != "https" or not parsed.netloc or parsed.username or parsed.password
            or parsed.path not in ("", "/") or parsed.query or parsed.fragment):
        raise ValueError("FSS_API_BASE_URL must be an HTTPS origin only (no path, credentials, query, or fragment)")
    if any(ch.isspace() or ch in "'\";,\\" for ch in parsed.netloc):
        raise ValueError("FSS_API_BASE_URL contains invalid characters")
    if parsed.port is not None and not 1 <= parsed.port <= 65535:
        raise ValueError("FSS_API_BASE_URL has an invalid port")
    return f"https://{parsed.netloc.lower()}"


def operational_page(source: Path, asset_prefix: str, *, remove_setup: bool = False) -> str:
    html = source.read_text(encoding="utf-8")
    if remove_setup:
        html, count = re.subn(r'<div id="setupbox" class="hidden">.*?</div>', "", html, count=1, flags=re.S)
        if count != 1:
            raise ValueError("Expected the existing setup box in static/index.html")
    for name in APP_ASSETS:
        html = html.replace(f'href="/static/{name}"', f'href="{asset_prefix}{name}"')
        html = html.replace(f'src="/static/{name}"', f'src="{asset_prefix}{name}"')
    if "/static/" in html:
        raise ValueError(f"Unmapped /static reference remains in {source.relative_to(ROOT)}")
    if remove_setup and 'id="setupbox"' in html:
        raise ValueError("Public Pages homepage must not include first-administrator setup")
    return html


def expected_outputs(base_path: str, api_origin: str) -> dict[Path, bytes]:
    presentation = SITE / "presentation" / "index.html"
    if not presentation.is_file():
        raise ValueError("Missing preserved presentation page: site/presentation/index.html")
    presentation_html = presentation.read_text(encoding="utf-8")
    for token in ('../assets/site.css', '../assets/site.js', '../assets/architecture-overview.webp'):
        if token not in presentation_html:
            raise ValueError(f"Presentation page is missing the expected relative resource: {token}")

    root_config = (
        "/* Generated for GitHub Pages: public API origin only; no secrets. */\n"
        f"window.FSS_PAGES_MODE = true;\n"
        f"window.FSS_APP_BASE_PATH = {json.dumps(base_path, ensure_ascii=False)};\n"
        f"window.FSS_API_BASE_URL = {json.dumps(api_origin, ensure_ascii=False)};\n"
        + (STATIC / "config.js").read_text(encoding="utf-8")
    )

    files: dict[Path, bytes] = {
        Path("index.html"): operational_page(STATIC / "index.html", "./assets/app/", remove_setup=True).encode("utf-8"),
        Path("magasin/index.html"): operational_page(STATIC / "magasin.html", "../assets/app/").encode("utf-8"),
        Path("magasin/login/index.html"): operational_page(STATIC / "magasin-login.html", "../../assets/app/").encode("utf-8"),
        Path("assets/app/config.js"): root_config.encode("utf-8"),
    }
    for name in APP_ASSETS:
        if name == "config.js":
            continue
        files[Path("assets/app") / name] = (STATIC / name).read_bytes()
    return files


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="Fail if generated Pages routes differ from sources")
    parser.add_argument("--base-path", default=os.getenv("FSS_PAGES_BASE_PATH", "/fss-glpi-project"))
    parser.add_argument("--api-base-url", default=os.getenv("FSS_API_BASE_URL", ""))
    args = parser.parse_args()
    try:
        base_path = safe_base_path(args.base_path)
        api_origin = safe_api_origin(args.api_base_url)
        outputs = expected_outputs(base_path, api_origin)
    except (OSError, ValueError) as exc:
        parser.error(str(exc))

    mismatches = []
    for relative, expected in outputs.items():
        target = SITE / relative
        if args.check:
            if not target.is_file() or target.read_bytes() != expected:
                mismatches.append(relative.as_posix())
        else:
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(expected)

    if args.check:
        if mismatches:
            print("Generated Pages files are stale; run python scripts/build_operational_pages.py")
            for name in mismatches:
                print(f"- {name}")
            return 1
        print("GitHub Pages operational frontend is synchronized with static/ sources")
        return 0

    # Remove only files under the generated app asset directory that are no longer part of the manifest.
    managed = {SITE / relative for relative in outputs}
    app_asset_dir = SITE / "assets" / "app"
    if app_asset_dir.exists():
        for item in app_asset_dir.rglob("*"):
            if item.is_file() and item not in managed:
                item.unlink()
    print(f"Built Pages login, magasinier routes, and app assets under {SITE}")
    if not api_origin:
        print("FSS_API_BASE_URL is unset: Pages will show the real login UI but fail closed with a backend-not-configured message.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
