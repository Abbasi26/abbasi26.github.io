# abbasi26.github.io

Source for <https://abbasi26.github.io>: project overview, one in-depth page per project and write-ups for the tools in [github.com/Abbasi26](https://github.com/Abbasi26).

Built with [Hugo](https://gohugo.io) (no theme, no JavaScript). RSS: `/index.xml` (all posts) and `/posts/index.xml`.

## Local preview

```sh
hugo server
```

## Local checks

Requires Hugo 0.169.0 and Python 3.11 or newer. The checks are offline and use only the Python standard library.

```sh
python3 -m unittest discover -s tests -v
hugo --gc --minify --panicOnWarning
SITE_BASE_URL="$(python3 -c 'import tomllib; print(tomllib.load(open("hugo.toml", "rb"))["baseURL"])')"
python3 scripts/check_site.py public data/site-evidence.json --base-url "$SITE_BASE_URL"
```

## Deploy

`.github/workflows/pages.yml` builds on every push and pull request. It deploys to GitHub Pages only after Pages is enabled under **Settings → Pages → Build and deployment → Source: GitHub Actions**; before that the deploy job is skipped.

## Writing a post

Add `content/posts/<slug>.md` with `title`, `date`, `description`, `tags` and `repo`. The canonical URL for cross-posts is `https://abbasi26.github.io/posts/<slug>/`.

## Writing a project page

Project pages live in `content/projects/<repo>.md` and are listed in `data/projects.yaml`. Each page needs the front matter keys `repo`, `lang`, `area`, `version`, `post` and `weight`, and the sections `The problem`, `Who it is for`, `How it works`, `Key features`, `Standards and platforms`, `Tech stack, tests and CI` and `Limits and next steps`; the layout adds `Links`. `scripts/check_site.py` fails when a page or section is missing or nearly empty, and when a link is not listed in `data/site-evidence.json`. Write only what the repository's README, code, tests or CI show, and re-pin `readme_url` to the commit you read.
