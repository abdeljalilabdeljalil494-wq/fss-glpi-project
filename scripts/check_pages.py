#!/usr/bin/env python3
"""Validate and stage the dependency-free GitHub Pages site."""
from __future__ import annotations

import argparse
from html.parser import HTMLParser
from pathlib import Path
import re
import shutil
from urllib.parse import unquote, urlsplit

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "site"


class PageParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.references: list[tuple[str, str]] = []
        self.ids: set[str] = set()
        self.images_without_alt: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        values = dict(attrs)
        element_id = values.get("id")
        if element_id:
            self.ids.add(element_id)
        if tag == "img":
            if values.get("alt") is None:
                self.images_without_alt.append(values.get("src") or "(image without src)")
            if values.get("src"):
                self.references.append(("src", values["src"] or ""))
        for attribute in ("href", "src"):
            value = values.get(attribute)
            if value and not (tag == "img" and attribute == "src"):
                self.references.append((attribute, value))


def local_reference(page: Path, value: str, site_root: Path) -> tuple[Path | None, str]:
    parsed = urlsplit(value)
    if parsed.scheme or parsed.netloc or value.startswith("//"):
        return None, parsed.fragment
    if parsed.path.startswith("/"):
        raise ValueError(f"root-relative URL is not portable to a project Pages path: {value}")
    target = (page.parent / unquote(parsed.path)).resolve() if parsed.path else page.resolve()
    root = site_root.resolve()
    if target != root and root not in target.parents:
        raise ValueError(f"local URL escapes the site directory: {value}")
    if target.is_dir():
        target = target / "index.html"
    return target, unquote(parsed.fragment)


def validate(site_root: Path) -> list[str]:
    errors: list[str] = []
    canonical_home = site_root / "index.html"
    if not canonical_home.is_file():
        return [f"Missing {site_root}/index.html"]

    # GitHub Pages is currently configured to legacy branch-root publishing.
    # Keep a real root homepage in sync as well as the Actions artifact page.
    root_home = ROOT / "index.html"
    if not root_home.is_file():
        errors.append("Missing repository-root index.html for the current legacy Pages source")
    else:
        canonical_markup = canonical_home.read_text(encoding="utf-8")
        expected_root_markup = canonical_markup.replace('href="./assets/', 'href="./site/assets/')
        expected_root_markup = expected_root_markup.replace('src="./assets/', 'src="./site/assets/')
        marker = "<!doctype html>"
        expected_root_markup = expected_root_markup.replace(
            marker,
            marker + "\n<!-- Root-source mirror; canonical page: site/index.html -->",
            1,
        )
        actual_root_markup = root_home.read_text(encoding="utf-8")
        if actual_root_markup != expected_root_markup:
            errors.append("Repository-root index.html is stale; regenerate it from site/index.html")
        root_parser = PageParser()
        root_parser.feed(actual_root_markup)
        if not any(attribute == "href" and value.startswith("./site/assets/") for attribute, value in root_parser.references):
            errors.append("Root index.html must resolve assets through ./site/assets/ for project-root publishing")
        for attribute, value in root_parser.references:
            try:
                target, _ = local_reference(root_home, value, ROOT)
                if target is not None and not target.is_file():
                    errors.append(f"Broken root-homepage {attribute}: {value}")
            except ValueError as exc:
                errors.append(f"Invalid root-homepage reference: {exc}")

    for page in sorted(site_root.rglob("*.html")):
        parser = PageParser()
        try:
            parser.feed(page.read_text(encoding="utf-8"))
        except (OSError, UnicodeError) as exc:
            errors.append(f"Cannot read {page.relative_to(site_root)}: {exc}")
            continue
        if parser.images_without_alt:
            errors.append(f"Images missing alt text in {page.relative_to(site_root)}: {parser.images_without_alt}")
        for attribute, value in parser.references:
            try:
                target, fragment = local_reference(page, value, site_root)
                if target is None:
                    continue
                if not target.is_file():
                    errors.append(f"Broken {attribute} in {page.relative_to(site_root)}: {value}")
                elif fragment and target.suffix.lower() in {".html", ".htm"}:
                    target_parser = PageParser()
                    target_parser.feed(target.read_text(encoding="utf-8"))
                    if fragment not in target_parser.ids:
                        errors.append(f"Missing anchor #{fragment} in {page.relative_to(site_root)}: {value}")
            except (OSError, ValueError) as exc:
                errors.append(f"Invalid local reference in {page.relative_to(site_root)}: {exc}")

    css_url = re.compile(r"url\(\s*(['\"]?)(.*?)\1\s*\)", re.IGNORECASE)
    for stylesheet in sorted(site_root.rglob("*.css")):
        for value in css_url.findall(stylesheet.read_text(encoding="utf-8")):
            value = value[1].strip()
            if not value or value.startswith("data:"):
                continue
            try:
                target, _ = local_reference(stylesheet, value, site_root)
                if target is not None and not target.is_file():
                    errors.append(f"Broken CSS asset in {stylesheet.relative_to(site_root)}: {value}")
            except (OSError, ValueError) as exc:
                errors.append(f"Invalid CSS asset in {stylesheet.relative_to(site_root)}: {exc}")

    for file in site_root.rglob("*"):
        if not file.is_file() or file.suffix.lower() not in {".html", ".css", ".js"}:
            continue
        text = file.read_text(encoding="utf-8")
        if re.search(r"https?://(?:localhost|127\.0\.0\.1)(?::\d+)?", text, re.IGNORECASE):
            errors.append(f"Localhost URL found in Pages asset: {file.relative_to(site_root)}")
    return errors


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--build-dir", type=Path, help="Copy the validated site into this clean output directory")
    args = parser.parse_args()

    errors = validate(SOURCE)
    if errors:
        print("GitHub Pages validation failed:")
        for error in errors:
            print(f"- {error}")
        return 1

    print(f"Validated static site: {SOURCE.relative_to(ROOT)}")
    if args.build_dir:
        output = args.build_dir.resolve()
        if output == ROOT or ROOT in output.parents:
            raise SystemExit("Choose a build directory outside the repository to protect project data")
        if output.exists():
            raise SystemExit(f"Build directory already exists; remove it before rebuilding: {output}")
        shutil.copytree(SOURCE, output)
        errors = validate(output)
        if errors:
            for error in errors:
                print(f"- {error}")
            return 1
        print(f"Built static Pages artifact: {output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
