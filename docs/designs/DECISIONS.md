# Entscheidungen

## 2026-12-05: Belegte Projektseite

- `data/projects.yaml` remains the sole selection and ordering source; the public source check validates only those entries.
- Evidence links bind each README to a full commit and retain the path returned for that repository.
- The generated-site check is offline, read-only and compares rendered visible text while preserving Markdown in source data.
- External targets are recorded after a separate editorial check; the generated-site check performs no requests.
- Exit codes are 0 for success, 1 for findings and 2 for arguments or invalid input.
- Workflow references use complete commit identifiers and run tests and site checks before upload.

## 2026-12-05: Projektseiten

- Each project in `data/projects.yaml` has a page under `content/projects/` with a fixed set of sections; the site check requires the page and its sections.
- Statements on those pages come from the repository README, roadmap, changelog, code, tests or CI workflows at the commit pinned in `data/site-evidence.json`. Statements the repositories do not support are left out.
- Site-wide principles on the About page are scoped to the eight listed repositories and carry the check date instead of claiming a promise for every future tool.

