#!/usr/bin/env python3
"""Deterministic, offline checks for the generated site."""

from __future__ import annotations

import argparse
from datetime import date
from html.parser import HTMLParser
import json
from pathlib import Path
import re
import sys
from urllib.parse import unquote, urljoin, urlsplit, urlunsplit
import xml.etree.ElementTree as ET


AREAS = (
    "Endpoint management",
    "Security and compliance",
    "Operations and developer tooling",
)
PROJECT_SECTIONS = (
    "The problem",
    "Who it is for",
    "How it works",
    "Key features",
    "Standards and platforms",
    "Tech stack, tests and CI",
    "Limits and next steps",
    "Links",
)
MIN_SECTION_WORDS = 15
NAME_RE = re.compile(r"^[A-Za-z0-9_.-]+$")
COMMIT_RE = re.compile(r"^[0-9a-f]{40}$")
SECRET_QUERY_NAMES = {"access_token", "api_key", "auth", "key", "password", "secret", "token"}


class InputError(ValueError):
    pass


class ArgumentParser(argparse.ArgumentParser):
    def error(self, message):
        raise InputError(message)


def _pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise InputError(f"duplicate JSON key: {key}")
        result[key] = value
    return result


def _read_text(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8")
    except (OSError, UnicodeError) as exc:
        raise InputError(f"cannot read UTF-8 input {path}: {exc}") from exc


def _exact_keys(value, expected, label):
    if not isinstance(value, dict):
        raise InputError(f"{label} must be an object")
    actual = set(value)
    expected = set(expected)
    if actual != expected:
        raise InputError(f"{label} fields must be exactly: {', '.join(sorted(expected))}")


def _string(value, label):
    if not isinstance(value, str) or not value.strip():
        raise InputError(f"{label} must be a non-empty string")


def _date(value, label):
    _string(value, label)
    try:
        parsed = date.fromisoformat(value)
    except ValueError as exc:
        raise InputError(f"{label} must be a calendar date in YYYY-MM-DD format") from exc
    if parsed.isoformat() != value:
        raise InputError(f"{label} must be a calendar date in YYYY-MM-DD format")


def _safe_url(value, label, *, http_only=True):
    _string(value, label)
    parsed = urlsplit(value)
    schemes = {"http", "https"} if http_only else {"https"}
    if parsed.scheme not in schemes or not parsed.netloc or parsed.username is not None or parsed.password is not None:
        raise InputError(f"{label} must be an absolute safe URL")
    for pair in parsed.query.split("&") if parsed.query else ():
        if pair.partition("=")[0].lower() in SECRET_QUERY_NAMES:
            raise InputError(f"{label} contains a confidential query parameter")
    return parsed


def _load_evidence(path: Path):
    try:
        evidence = json.loads(_read_text(path), object_pairs_hook=_pairs)
    except json.JSONDecodeError as exc:
        raise InputError(f"invalid JSON in {path}: {exc}") from exc
    _validate_evidence(evidence)
    return evidence


def _validate_evidence(evidence):
    _exact_keys(evidence, {"schema", "projects", "external_links"}, "evidence")
    if type(evidence["schema"]) is not int or evidence["schema"] != 1:
        raise InputError("schema must be integer 1")
    if not isinstance(evidence["projects"], list) or not isinstance(evidence["external_links"], list):
        raise InputError("projects and external_links must be lists")

    names = set()
    previous_area = -1
    for index, project in enumerate(evidence["projects"]):
        label = f"projects[{index}]"
        _exact_keys(
            project,
            {"name", "lang", "area", "summary", "readme_url", "public_checked_on", "excerpt"},
            label,
        )
        for field in ("name", "lang", "area", "summary", "readme_url", "public_checked_on"):
            _string(project[field], f"{label}.{field}")
        if not NAME_RE.fullmatch(project["name"]):
            raise InputError(f"{label}.name is invalid")
        folded = project["name"].casefold()
        if folded in names:
            raise InputError("project names must be unique ignoring case")
        names.add(folded)
        if project["area"] not in AREAS:
            raise InputError(f"{label}.area is invalid")
        area_index = AREAS.index(project["area"])
        if area_index < previous_area:
            raise InputError("projects must follow layout area order")
        previous_area = area_index
        _date(project["public_checked_on"], f"{label}.public_checked_on")
        readme = _safe_url(project["readme_url"], f"{label}.readme_url", http_only=False)
        if readme.query or readme.fragment:
            raise InputError(f"{label}.readme_url must not have query or fragment")
        parts = [unquote(part) for part in readme.path.split("/") if part]
        if len(parts) < 5 or parts[1] != project["name"] or parts[2] != "blob" or not COMMIT_RE.fullmatch(parts[3]):
            raise InputError(f"{label}.readme_url must identify the project at a full commit")
        if not all(parts[4:]):
            raise InputError(f"{label}.readme_url must include the README path")
        _exact_keys(project["excerpt"], {"lang", "area", "summary"}, f"{label}.excerpt")
        for field in ("lang", "area", "summary"):
            excerpts = project["excerpt"][field]
            if not isinstance(excerpts, list) or not excerpts:
                raise InputError(f"{label}.excerpt.{field} must be a non-empty list")
            for item in excerpts:
                _string(item, f"{label}.excerpt.{field} item")

    urls = set()
    for index, link in enumerate(evidence["external_links"]):
        label = f"external_links[{index}]"
        _exact_keys(link, {"url", "checked_on", "status"}, label)
        _safe_url(link["url"], f"{label}.url")
        _date(link["checked_on"], f"{label}.checked_on")
        if type(link["status"]) is not int or not 200 <= link["status"] <= 299:
            raise InputError(f"{label}.status must be an integer from 200 to 299")
        if link["url"] in urls:
            raise InputError("external link URLs must be unique")
        urls.add(link["url"])


def _base_url(value):
    parsed = _safe_url(value, "base URL")
    if parsed.query or parsed.fragment:
        raise InputError("base URL must not have query or fragment")
    path = parsed.path or "/"
    if not path.endswith("/"):
        path += "/"
    return urlunsplit((parsed.scheme, parsed.netloc, path, "", ""))


def _text(value):
    return " ".join(value.split())


def _markdown_text(value):
    value = re.sub(r"!\[([^]]*)\]\([^)]*\)", r"\1", value)
    value = re.sub(r"\[([^]]+)\]\([^)]*\)", r"\1", value)
    value = re.sub(r"[`*_~]", "", value)
    return _text(value)


class ProjectParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.section_count = 0
        self.section_depth = 0
        self.current_area = ""
        self.rows = []
        self._in_h3 = False
        self._h3 = []
        self._row = None
        self._td = 0
        self._name = []
        self._lang = []
        self._summary = []
        self._strong = False
        self._meta = False
        self._ignored = 0

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "section":
            classes = attrs.get("class", "").split()
            if self.section_depth:
                self.section_depth += 1
            elif "projects" in classes:
                self.section_count += 1
                self.section_depth = 1
        elif self.section_depth:
            if tag == "h3":
                self._in_h3 = True
                self._h3 = []
            elif tag == "tr":
                self._row = True
                self._td = 0
                self._name, self._lang, self._summary = [], [], []
            elif tag == "td" and self._row:
                self._td += 1
            elif tag == "strong" and self._row and self._td == 1:
                self._strong = True
            elif tag == "span" and self._row and self._td == 1 and "meta" in attrs.get("class", "").split():
                self._meta = True
            elif tag in {"script", "style"}:
                self._ignored += 1

    def handle_endtag(self, tag):
        if tag == "section" and self.section_depth:
            self.section_depth -= 1
        elif not self.section_depth:
            return
        elif tag == "h3" and self._in_h3:
            self.current_area = _text("".join(self._h3))
            self._in_h3 = False
        elif tag == "strong":
            self._strong = False
        elif tag == "span":
            self._meta = False
        elif tag in {"script", "style"} and self._ignored:
            self._ignored -= 1
        elif tag == "tr" and self._row:
            self.rows.append(
                {
                    "name": _text("".join(self._name)),
                    "lang": _text("".join(self._lang)),
                    "area": self.current_area,
                    "summary": _text("".join(self._summary)),
                }
            )
            self._row = None

    def handle_data(self, data):
        if not self.section_depth or self._ignored:
            return
        if self._in_h3:
            self._h3.append(data)
        if self._row and self._strong:
            self._name.append(data)
        if self._row and self._meta:
            self._lang.append(data)
        if self._row and self._td == 2:
            self._summary.append(data)


def check_evidence(root, evidence):
    root = Path(root)
    parser = ProjectParser()
    parser.feed(_read_text(root / "index.html"))
    findings = []
    if parser.section_count != 1:
        findings.append(f"index.html: expected one projects section, found {parser.section_count}")
    expected = [
        {
            "name": item["name"],
            "lang": _text(item["lang"]),
            "area": _text(item["area"]),
            "summary": _markdown_text(item["summary"]),
        }
        for item in evidence["projects"]
    ]
    if len(parser.rows) != len(expected):
        findings.append(f"index.html: project row count is {len(parser.rows)}, expected {len(expected)}")
    for index, (actual, wanted) in enumerate(zip(parser.rows, expected), 1):
        for field in ("name", "lang", "area", "summary"):
            if actual[field] != wanted[field]:
                findings.append(
                    f"index.html: project row {index} {field} is {actual[field]!r}, expected {wanted[field]!r}"
                )
    return sorted(set(findings))


class SectionParser(HTMLParser):
    """Collects the h2 sections of a page: heading, word count and link count."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.sections = []
        self._heading = None
        self._ignored = 0
        self._article_depth = 0
        self._footer_depth = 0
        self._seen_article = False
        self._stopped = False

    def handle_starttag(self, tag, attrs):
        if tag in {"script", "style"}:
            self._ignored += 1
            return
        if self._ignored:
            return
        if self._footer_depth:
            if tag == "footer":
                self._footer_depth += 1
            return
        if tag == "article":
            if not self._seen_article:
                self.sections = []
                self._heading = None
                self._seen_article = True
                self._stopped = False
            if self._seen_article and not self._stopped:
                self._article_depth += 1
            return
        if tag == "footer":
            if self._article_depth:
                self._footer_depth = 1
            else:
                self._heading = None
                self._stopped = True
            return
        if self._stopped:
            return
        if tag == "h2":
            self._heading = []
            self.sections.append({"title": "", "words": 0, "links": 0})
        elif tag == "a" and self.sections and dict(attrs).get("href"):
            self.sections[-1]["links"] += 1

    def handle_endtag(self, tag):
        if tag in {"script", "style"} and self._ignored:
            self._ignored -= 1
            return
        if self._ignored:
            return
        if self._footer_depth:
            if tag == "footer":
                self._footer_depth -= 1
            return
        if tag == "article" and self._article_depth:
            self._article_depth -= 1
            if not self._article_depth:
                self._heading = None
                self._stopped = True
            return
        if self._stopped:
            return
        if tag == "h2" and self._heading is not None:
            self.sections[-1]["title"] = _text("".join(self._heading))
            self._heading = None

    def handle_data(self, data):
        if self._ignored or self._footer_depth or self._stopped:
            return
        if self._heading is not None:
            self._heading.append(data)
        elif self.sections:
            self.sections[-1]["words"] += len(data.split())


def check_project_pages(root, evidence):
    """Every listed project has a page with all required, non-trivial sections."""
    root = Path(root)
    findings = []
    for item in evidence["projects"]:
        name = item["name"]
        page = root / "projects" / name / "index.html"
        label = f"projects/{name}/index.html"
        if not page.is_file():
            findings.append(f"{label}: project page is missing")
            continue
        parser = SectionParser()
        parser.feed(_read_text(page))
        found = {section["title"]: section for section in parser.sections}
        for title in PROJECT_SECTIONS:
            section = found.get(title)
            if section is None:
                findings.append(f"{label}: missing section {title!r}")
            elif title == "Links":
                if section["links"] < 1:
                    findings.append(f"{label}: section {title!r} has no links")
            elif section["words"] < MIN_SECTION_WORDS:
                findings.append(
                    f"{label}: section {title!r} has {section['words']} words, expected at least {MIN_SECTION_WORDS}"
                )
    return sorted(set(findings))


class LinkParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.links = []
        self.ids = set()

    def handle_starttag(self, tag, attrs):
        for name, value in attrs:
            if name == "id" and value is not None:
                self.ids.add(value)
            if name in {"href", "src"} and value is not None:
                self.links.append(value)


def _html_links(text):
    parser = LinkParser()
    parser.feed(text)
    return parser.links, parser.ids


def _xml_links(path, text):
    try:
        root = ET.fromstring(text)
    except ET.ParseError as exc:
        raise InputError(f"invalid XML in {path}: {exc}") from exc
    links = []
    for element in root.iter():
        for name, value in element.attrib.items():
            if name.rsplit("}", 1)[-1] in {"href", "src"}:
                links.append(value)
        local = element.tag.rsplit("}", 1)[-1]
        if local in {"link", "url"} and element.text and element.text.strip():
            links.append(element.text.strip())
        if local in {"description", "content", "summary"} and element.text:
            embedded, _ = _html_links(element.text)
            links.extend(embedded)
    return links


def _document_url(root, path, base_url):
    relative = path.relative_to(root).as_posix()
    if relative == "index.html":
        relative = ""
    elif relative.endswith("/index.html"):
        relative = relative[: -len("index.html")]
    return urljoin(base_url, relative)


def _target_path(root, parsed, base):
    decoded_path = unquote(parsed.path)
    base_path = base.path
    if decoded_path == base_path[:-1]:
        decoded_path = base_path
    if not decoded_path.startswith(base_path):
        return None, "outside base path"
    relative = decoded_path[len(base_path) :].lstrip("/")
    target = root / relative
    if decoded_path.endswith("/") or target.is_dir():
        target = target / "index.html"
    try:
        resolved = target.resolve(strict=False)
        resolved.relative_to(root.resolve())
    except (OSError, ValueError):
        return target, "path escape"
    return target, None


def check_links(root, base_url, evidence):
    root = Path(root)
    base_url = _base_url(base_url)
    base = urlsplit(base_url)
    confirmed = {item["url"] for item in evidence["external_links"]}
    findings = set()
    documents = sorted([*root.rglob("*.html"), *root.rglob("*.xml")])
    id_cache = {}
    for source in documents:
        text = _read_text(source)
        links = _html_links(text)[0] if source.suffix.lower() == ".html" else _xml_links(source, text)
        source_name = source.relative_to(root).as_posix()
        source_url = _document_url(root, source, base_url)
        for raw in links:
            if not raw or raw.startswith("#"):
                absolute = source_url + raw
            elif raw.startswith("//"):
                absolute = f"{base.scheme}:{raw}"
            else:
                absolute = urljoin(source_url, raw)
            parsed = urlsplit(absolute)
            if parsed.scheme in {"mailto", "tel"}:
                continue
            if parsed.scheme not in {"http", "https"}:
                findings.add(f"{source_name}: {raw}: unsupported scheme")
                continue
            if (parsed.scheme.lower(), parsed.netloc.lower()) != (base.scheme.lower(), base.netloc.lower()):
                if absolute not in confirmed:
                    findings.add(f"{source_name}: {absolute}: external link is not confirmed")
                continue
            target, error = _target_path(root, parsed, base)
            if error:
                findings.add(f"{source_name}: {raw}: {error}")
                continue
            if not target.is_file():
                findings.add(f"{source_name}: {raw}: missing local target")
                continue
            fragment = unquote(parsed.fragment)
            if fragment:
                if target.suffix.lower() not in {".html", ".htm"}:
                    findings.add(f"{source_name}: {raw}: fragment on non-HTML target")
                else:
                    if target not in id_cache:
                        id_cache[target] = _html_links(_read_text(target))[1]
                    if fragment not in id_cache[target]:
                        findings.add(f"{source_name}: {raw}: missing fragment id")
    return sorted(findings)


def _validate_inputs(root, evidence_path, base_url):
    if not root.is_dir():
        raise InputError(f"build directory does not exist: {root}")
    html_files = sorted(root.rglob("*.html"))
    if not html_files:
        raise InputError("build directory contains no HTML")
    for path in [*html_files, *sorted(root.rglob("*.xml"))]:
        text = _read_text(path)
        if path.suffix.lower() == ".xml":
            _xml_links(path, text)
    evidence = _load_evidence(evidence_path)
    return evidence, _base_url(base_url)


def main(argv=None):
    parser = ArgumentParser(prog="check_site.py", add_help=True)
    parser.add_argument("root", type=Path)
    parser.add_argument("evidence", type=Path)
    parser.add_argument("--base-url", required=True)
    try:
        args = parser.parse_args(argv)
        evidence, base_url = _validate_inputs(args.root, args.evidence, args.base_url)
        findings = (
            check_evidence(args.root, evidence)
            + check_project_pages(args.root, evidence)
            + check_links(args.root, base_url, evidence)
        )
    except (InputError, ValueError) as exc:
        print(f"input: {exc}", file=sys.stderr)
        return 2
    findings = sorted(set(findings))
    for finding in findings:
        print(finding, file=sys.stderr)
    return 1 if findings else 0


if __name__ == "__main__":
    raise SystemExit(main())
