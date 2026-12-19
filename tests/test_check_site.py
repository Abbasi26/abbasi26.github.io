import contextlib
import importlib.util
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest import mock


SCRIPT = Path(__file__).parents[1] / "scripts" / "check_site.py"


def load_checker():
    spec = importlib.util.spec_from_file_location("check_site", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class SiteFixture:
    def __init__(self, root: Path):
        self.root = root
        (root / "docs").mkdir(parents=True)
        (root / "assets").mkdir()
        (root / "docs" / "index.html").write_text(
            '<!doctype html><html><body><h1 id="details">Details</h1></body></html>',
            encoding="utf-8",
        )
        (root / "assets" / "site.css").write_text("body{}", encoding="utf-8")
        (root / "index.html").write_text(
            """<!doctype html><html><body>
            <section class="projects"><h2>Projects</h2>
            <h3>Endpoint management</h3><table><tr>
            <td><a href="https://code.example/owner/alpha"><strong>alpha</strong></a>
            <br><span class="meta">Python</span></td>
            <td>Checks <code>one</code> &amp; two.</td></tr></table></section>
            <a href="docs/#details">Docs</a><a href="docs/?view=all#details">Query</a>
            <a href="//outside.example/guide#start">Guide</a>
            <a href="mailto:test@example.test">Mail</a><a href="tel:+12025550123">Phone</a>
            <link href="assets/site.css" rel="stylesheet"></body></html>""",
            encoding="utf-8",
        )
        self.write_project_page("alpha")
        (root / "index.xml").write_text(
            """<?xml version="1.0"?><rss><channel>
            <link>https://site.example/base/</link>
            <item><link>https://site.example/base/docs/</link>
            <description>&lt;a href="https://outside.example/guide#start"&gt;Guide&lt;/a&gt;</description>
            </item></channel></rss>""",
            encoding="utf-8",
        )
        self.evidence = {
            "schema": 1,
            "projects": [
                {
                    "name": "alpha",
                    "lang": "Python",
                    "area": "Endpoint management",
                    "summary": "Checks `one` & two.",
                    "readme_url": "https://code.example/owner/alpha/blob/" + "a" * 40 + "/README.md",
                    "public_checked_on": "2026-12-05",
                    "excerpt": {
                        "lang": ["Python"],
                        "area": ["Endpoint management"],
                        "summary": ["Checks one and two"],
                    },
                }
            ],
            "external_links": [
                {"url": "https://code.example/owner/alpha", "checked_on": "2026-12-05", "status": 200},
                {"url": "https://outside.example/guide#start", "checked_on": "2026-12-05", "status": 299},
            ],
        }

    def write_project_page(self, name, omit=(), short=()):
        checker = load_checker()
        body = []
        for title in checker.PROJECT_SECTIONS:
            if title in omit:
                continue
            if title == "Links":
                body.append(f'<h2 id="links">{title}</h2><ul><li><a href="https://code.example/owner/{name}">Repository</a></li></ul>')
            else:
                words = "word " * (3 if title in short else 20)
                body.append(f"<h2>{title}</h2><p>{words}</p>")
        page = self.root / "projects" / name / "index.html"
        page.parent.mkdir(parents=True, exist_ok=True)
        page.write_text("<!doctype html><html><body>" + "".join(body) + "</body></html>", encoding="utf-8")

    def write_evidence(self) -> Path:
        path = self.root / "evidence.json"
        path.write_text(json.dumps(self.evidence), encoding="utf-8")
        return path


class CheckSiteTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.site = SiteFixture(self.root)

    def test_valid_site_is_silent_read_only_and_network_free(self):
        checker = load_checker()
        evidence_path = self.site.write_evidence()
        before = {p.relative_to(self.root): p.read_bytes() for p in self.root.rglob("*") if p.is_file()}
        stdout, stderr = io.StringIO(), io.StringIO()

        with mock.patch("socket.socket", side_effect=AssertionError("network used")), mock.patch(
            "subprocess.run", side_effect=AssertionError("subprocess used")
        ), contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
            result = checker.main([str(self.root), str(evidence_path), "--base-url", "https://site.example/base/"])

        after = {p.relative_to(self.root): p.read_bytes() for p in self.root.rglob("*") if p.is_file()}
        self.assertEqual(0, result)
        self.assertEqual("", stdout.getvalue())
        self.assertEqual("", stderr.getvalue())
        self.assertEqual(before, after)

    def test_link_findings_cover_missing_ids_files_schemes_and_external_fragments(self):
        checker = load_checker()
        index = self.root / "index.html"
        index.write_text(
            index.read_text(encoding="utf-8")
            + '<a href="missing.html">Missing</a><a href="docs/#absent">ID</a>'
            + '<a href="assets/site.css#part">CSS</a><a href="javascript:void(0)">Bad</a>'
            + '<a href="https://outside.example/guide#other">Other</a>',
            encoding="utf-8",
        )

        findings = checker.check_links(self.root, "https://site.example/base/", self.site.evidence)

        text = "\n".join(findings)
        self.assertIn("missing.html", text)
        self.assertIn("absent", text)
        self.assertIn("site.css#part", text)
        self.assertIn("javascript", text)
        self.assertIn("guide#other", text)

    def test_local_paths_handle_subpath_encoding_and_reject_escape(self):
        checker = load_checker()
        (self.root / "space name.html").write_text('<h1 id="encoded value">ok</h1>', encoding="utf-8")
        index = self.root / "index.html"
        index.write_text(
            index.read_text(encoding="utf-8")
            + '<a href="/base/space%20name.html#encoded%20value">Encoded</a>'
            + '<a href="https://site.example/base/docs/">Own</a>'
            + '<a href="/outside.html">Outside</a><a href="%2e%2e/escape.html">Escape</a>',
            encoding="utf-8",
        )

        findings = checker.check_links(self.root, "https://site.example/base/", self.site.evidence)
        text = "\n".join(findings)

        self.assertNotIn("space%20name", text)
        self.assertIn("outside.html", text)
        self.assertIn("escape.html", text)

    def test_symlink_escape_is_a_finding(self):
        checker = load_checker()
        outside = Path(self.temp.name).parent / "outside-site-check.html"
        outside.write_text("outside", encoding="utf-8")
        self.addCleanup(lambda: outside.unlink(missing_ok=True))
        try:
            (self.root / "linked.html").symlink_to(outside)
        except OSError:
            self.skipTest("symlinks unavailable")
        index = self.root / "index.html"
        index.write_text(index.read_text(encoding="utf-8") + '<a href="linked.html">Linked</a>', encoding="utf-8")

        findings = checker.check_links(self.root, "https://site.example/base/", self.site.evidence)

        self.assertTrue(any("linked.html" in finding for finding in findings))

    def test_project_comparison_uses_visible_text_and_exact_area_order(self):
        checker = load_checker()
        self.assertEqual([], checker.check_evidence(self.root, self.site.evidence))
        self.site.evidence["projects"][0]["area"] = "Security and compliance"

        findings = checker.check_evidence(self.root, self.site.evidence)

        self.assertTrue(any("area" in finding for finding in findings))

    def test_project_rows_detect_missing_extra_and_reordered_entries(self):
        checker = load_checker()
        second = dict(self.site.evidence["projects"][0], name="beta")
        second["readme_url"] = second["readme_url"].replace("/alpha/", "/beta/")
        self.site.evidence["projects"].append(second)
        findings = checker.check_evidence(self.root, self.site.evidence)
        self.assertTrue(any("row" in finding for finding in findings))

    def test_project_pages_must_exist_with_every_section(self):
        checker = load_checker()
        self.assertEqual([], checker.check_project_pages(self.root, self.site.evidence))

        (self.root / "projects" / "alpha" / "index.html").unlink()
        findings = checker.check_project_pages(self.root, self.site.evidence)
        self.assertEqual(["projects/alpha/index.html: project page is missing"], findings)

        self.site.write_project_page("alpha", omit=("How it works",))
        findings = checker.check_project_pages(self.root, self.site.evidence)
        self.assertEqual(["projects/alpha/index.html: missing section 'How it works'"], findings)

    def test_project_pages_reject_thin_sections_and_empty_link_lists(self):
        checker = load_checker()
        self.site.write_project_page("alpha", short=("Key features",))
        findings = checker.check_project_pages(self.root, self.site.evidence)
        self.assertEqual(1, len(findings))
        self.assertIn("'Key features' has 3 words", findings[0])

        page = self.root / "projects" / "alpha" / "index.html"
        page.write_text(page.read_text(encoding="utf-8").replace("<a href", "<span data-x"), encoding="utf-8")
        findings = checker.check_project_pages(self.root, self.site.evidence)
        self.assertTrue(any("'Links' has no links" in finding for finding in findings))

    def test_footer_links_and_text_outside_article_do_not_satisfy_sections(self):
        checker = load_checker()
        body = []
        for title in checker.PROJECT_SECTIONS:
            if title == "Links":
                body.append(f'<h2 id="links">{title}</h2><ul></ul>')
            elif title == "Limits and next steps":
                body.append(f"<h2>{title}</h2><p>only five words are here</p>")
            else:
                body.append(f"<h2>{title}</h2><p>{'word ' * 20}</p>")
        page = self.root / "projects" / "alpha" / "index.html"
        # Wrapped in <article> followed by <footer> with links and text.
        page.write_text(
            "<!doctype html><html><body><article>"
            + "".join(body)
            + '</article><footer><p>'
            + "footer " * 20
            + '</p><a href="https://code.example/owner/alpha">Footer link</a></footer></body></html>',
            encoding="utf-8",
        )
        findings = checker.check_project_pages(self.root, self.site.evidence)
        self.assertIn("projects/alpha/index.html: section 'Links' has no links", findings)
        self.assertTrue(any("'Limits and next steps' has 5 words" in f for f in findings))

        # Without <article> wrapper, <footer> still terminates section collection.
        page.write_text(
            "<!doctype html><html><body>"
            + "".join(body)
            + '<footer><a href="https://code.example/owner/alpha">Footer link</a></footer></body></html>',
            encoding="utf-8",
        )
        findings = checker.check_project_pages(self.root, self.site.evidence)
        self.assertIn("projects/alpha/index.html: section 'Links' has no links", findings)

    def test_article_footer_does_not_hide_following_sections(self):
        checker = load_checker()
        parser = checker.SectionParser()
        parser.feed(
            '<article><h2>First</h2><p>one</p>'
            '<footer><a href="/unused/">footer link</a></footer>'
            '<h2>Second</h2><p>two</p></article>'
        )
        self.assertEqual(["First", "Second"], [section["title"] for section in parser.sections])
        self.assertEqual(0, parser.sections[0]["links"])

    def test_link_check_compares_host_case_insensitively(self):
        checker = load_checker()
        index = self.root / "index.html"
        index.write_text(
            index.read_text(encoding="utf-8") + '<a href="https://SITE.EXAMPLE/base/docs/">Docs upper</a>',
            encoding="utf-8",
        )
        findings = checker.check_links(self.root, "https://site.example/base/", self.site.evidence)
        self.assertEqual([], findings)

    def test_main_reports_a_missing_project_page(self):
        checker = load_checker()
        evidence_path = self.site.write_evidence()
        (self.root / "projects" / "alpha" / "index.html").unlink()
        stderr = io.StringIO()
        with contextlib.redirect_stderr(stderr):
            result = checker.main([str(self.root), str(evidence_path), "--base-url", "https://site.example/base/"])
        self.assertEqual(1, result)
        self.assertIn("project page is missing", stderr.getvalue())

    def test_bad_inputs_return_two_and_findings_return_one(self):
        checker = load_checker()
        evidence_path = self.site.write_evidence()
        cases = [
            [],
            [str(self.root), str(evidence_path)],
            [str(self.root), str(evidence_path), "--base-url", "not-a-url"],
            [str(self.root / "absent"), str(evidence_path), "--base-url", "https://site.example/base/"],
        ]
        for args in cases:
            with self.subTest(args=args), contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(2, checker.main(args))

        (self.root / "index.html").write_text("<html><body></body></html>", encoding="utf-8")
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(
                1,
                checker.main([str(self.root), str(evidence_path), "--base-url", "https://site.example/base/"]),
            )

    def test_invalid_utf8_json_xml_and_empty_build_return_two(self):
        checker = load_checker()
        evidence_path = self.site.write_evidence()
        invalid_json = self.root / "bad.json"
        invalid_json.write_bytes(b"\xff")
        (self.root / "index.xml").write_text("<rss>", encoding="utf-8")
        for path in [invalid_json, evidence_path]:
            with self.subTest(path=path), contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(
                    2,
                    checker.main([str(self.root), str(path), "--base-url", "https://site.example/base/"]),
                )

        empty = self.root / "empty"
        empty.mkdir()
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(2, checker.main([str(empty), str(evidence_path), "--base-url", "https://site.example/base/"]))

    def test_schema_rejects_duplicates_unknown_fields_bool_numbers_and_bad_values(self):
        checker = load_checker()
        valid = json.dumps(self.site.evidence)
        mutations = [
            valid.replace('"schema": 1', '"schema": 1, "schema": 1'),
            valid.replace('"schema": 1', '"schema": 1, "unknown": 1'),
            valid.replace('"schema": 1', '"schema": true'),
            valid.replace('"status": 200', '"status": 300'),
            valid.replace('"status": 200', '"status": true'),
            valid.replace('2026-12-05', '2026-02-30'),
            valid.replace("a" * 40, "A" * 40),
            valid.replace('"summary": ["Checks one and two"]', '"summary": []'),
            valid.replace("https://code.example/owner/alpha/blob/", "https://user@code.example/owner/alpha/blob/"),
        ]
        for raw in mutations:
            path = self.root / "invalid.json"
            path.write_text(raw, encoding="utf-8")
            with self.subTest(raw=raw[:80]), contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(
                    2,
                    checker.main([str(self.root), str(path), "--base-url", "https://site.example/base/"]),
                )

    def test_schema_accepts_boundary_status_and_leap_day(self):
        checker = load_checker()
        self.site.evidence["projects"][0]["public_checked_on"] = "2024-02-29"
        self.site.evidence["external_links"][0]["status"] = 200
        self.site.evidence["external_links"][1]["status"] = 299
        path = self.site.write_evidence()
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(
                0,
                checker.main([str(self.root), str(path), "--base-url", "https://site.example/base/"]),
            )

    def test_diagnostics_are_deterministic_deduplicated_and_input_errors_win(self):
        checker = load_checker()
        index = self.root / "index.html"
        index.write_text(
            index.read_text(encoding="utf-8")
            + '<a href="missing.html">One</a><a href="missing.html">Two</a>',
            encoding="utf-8",
        )
        first = checker.check_links(self.root, "https://site.example/base/", self.site.evidence)
        second = checker.check_links(self.root, "https://site.example/base/", self.site.evidence)
        self.assertEqual(first, second)
        self.assertTrue(any(finding.startswith("index.html: missing.html: missing local target") for finding in first))
        self.assertEqual(1, sum("missing.html" in finding for finding in first))

        bad = self.root / "bad.json"
        bad.write_text("{}", encoding="utf-8")
        stderr = io.StringIO()
        with contextlib.redirect_stderr(stderr):
            result = checker.main([str(self.root), str(bad), "--base-url", "https://site.example/base/"])
        self.assertEqual(2, result)
        self.assertNotIn("missing.html", stderr.getvalue())


class RepositoryContractTests(unittest.TestCase):
    def test_workflow_is_pinned_and_checks_before_upload(self):
        workflow = (Path(__file__).parents[1] / ".github" / "workflows" / "pages.yml").read_text(encoding="utf-8")
        uses = [line.strip() for line in workflow.splitlines() if line.strip().startswith("uses:") or line.strip().startswith("- uses:")]
        self.assertEqual(3, len(uses))
        for line in uses:
            self.assertRegex(line, r"@[0-9a-f]{40}$")
        self.assertLess(workflow.index("python3 -m unittest"), workflow.index("name: Build"))
        self.assertLess(workflow.index("scripts/check_site.py"), workflow.index("name: Upload Pages artifact"))
        self.assertNotIn("continue-on-error", workflow)

    def test_required_documentation_and_claim_removals(self):
        root = Path(__file__).parents[1]
        self.assertTrue((root / "CHANGELOG.md").is_file())
        self.assertTrue((root / "docs" / "designs" / "DECISIONS.md").is_file())
        self.assertIn("## Entscheidungen", (root / "docs" / "designs" / "2026-12-05-site.md").read_text(encoding="utf-8"))
        home = (root / "content" / "_index.md").read_text(encoding="utf-8")
        about = (root / "content" / "about.md").read_text(encoding="utf-8")
        self.assertNotIn("Every tool below", home)
        self.assertNotIn("Every repository has", about)


if __name__ == "__main__":
    unittest.main()
