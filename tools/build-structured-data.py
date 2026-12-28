#!/usr/bin/env python3
"""Add or refresh schema.org JSON-LD in each page's <head>.

Search engines read this to show an article's date and the site's name in
results. Everything comes from tags the pages already carry, so there is
nothing new to keep in sync by hand:

- Articles (any page with `article:published_time`) get a `BlogPosting` built
  from the `<title>`, description, canonical, `og:image` and the published and
  modified times.
- The homepage gets a `WebSite`, which is how Google learns the site's name.

The block sits just before `</head>` and is replaced on every run, so it is
safe to rerun after editing an article or adding one:

    python3 tools/build-structured-data.py [--dry-run]

Run it after `tools/import-blog.py`, which writes pages without it.
"""

import html
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SITE = "https://www.reducemail.org"
SKIP_DIRS = {".git", ".claude", "blog", "tools", "docs", "assets", "content"}

AUTHOR = {"@type": "Person", "name": "Stanford Rosenthal", "url": SITE + "/about/"}
PUBLISHER = {"@type": "Organization", "name": "ReduceMail.org", "url": SITE + "/"}

BLOCK = re.compile(
    r'\n?[ \t]*<script type="application/ld\+json">.*?</script>', re.DOTALL
)


def meta(page, attr, name):
    m = re.search(
        r'<meta\s+%s="%s"\s+content="([^"]*)"' % (attr, re.escape(name)), page
    )
    return html.unescape(m.group(1)) if m else None


def canonical(page):
    m = re.search(r'<link rel="canonical" href="([^"]+)"', page)
    return m.group(1) if m else None


def title(page):
    m = re.search(r"<title>(.*?)</title>", page, re.DOTALL)
    text = html.unescape(m.group(1).strip()) if m else ""
    return re.sub(r"\s+— ReduceMail\.org$", "", text)


def article_data(page):
    url = canonical(page)
    data = {
        "@context": "https://schema.org",
        "@type": "BlogPosting",
        "headline": meta(page, "property", "og:title") or title(page),
        "description": meta(page, "name", "description") or "",
        "url": url,
        "mainEntityOfPage": url,
        "datePublished": meta(page, "property", "article:published_time"),
        "dateModified": meta(page, "property", "article:modified_time")
        or meta(page, "property", "article:published_time"),
        "author": AUTHOR,
        "publisher": PUBLISHER,
        "inLanguage": "en",
        "isAccessibleForFree": True,
    }
    image = meta(page, "property", "og:image")
    if image:
        data["image"] = image
    if not data["description"]:
        del data["description"]
    return data


def website_data(page):
    return {
        "@context": "https://schema.org",
        "@type": "WebSite",
        "name": "ReduceMail.org",
        "alternateName": "Reduce Mail",
        "url": SITE + "/",
        "description": meta(page, "name", "description") or "",
        "inLanguage": "en",
        "publisher": PUBLISHER,
    }


def render(data):
    body = json.dumps(data, indent=2, ensure_ascii=False).replace("</", "<\\/")
    body = "\n".join("      " + line for line in body.split("\n"))
    return '\n    <script type="application/ld+json">\n%s\n    </script>' % body


def pages():
    for dirpath, dirnames, filenames in os.walk(ROOT):
        dirnames[:] = sorted(d for d in dirnames if d not in SKIP_DIRS)
        if "index.html" in filenames:
            yield os.path.join(dirpath, "index.html")


def main():
    dry = "--dry-run" in sys.argv
    changed = 0
    for path in pages():
        with open(path, encoding="utf-8") as f:
            page = f.read()
        if meta(page, "property", "article:published_time"):
            data = article_data(page)
        elif canonical(page) == SITE + "/":
            data = website_data(page)
        else:
            continue
        stripped = BLOCK.sub("", page)
        updated = stripped.replace("\n  </head>", render(data) + "\n  </head>", 1)
        if updated == stripped:
            print("no </head> found, skipped: %s" % os.path.relpath(path, ROOT))
            continue
        if updated != page:
            changed += 1
            print("updated %s" % os.path.relpath(path, ROOT))
            if not dry:
                with open(path, "w", encoding="utf-8") as f:
                    f.write(updated)
    print("%d page(s) %s" % (changed, "would change" if dry else "changed"))


if __name__ == "__main__":
    main()
