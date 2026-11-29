"""Build index.html: put the engine's results (app_data.json) into the app template.

    python medistock.py --export                                  writes app_data.json
    python build_app.py                                           writes index.html
    python build_app.py https://your-address/   also adds the canonical link,
                                                                  robots.txt and sitemap.xml
"""
import sys
from datetime import date

template = open("app/template.html", encoding="utf-8").read()
data = open("app_data.json", encoding="utf-8").read()

canonical = ""
if len(sys.argv) > 1:
    url = sys.argv[1].rstrip("/") + "/"
    canonical = f'<link rel="canonical" href="{url}">'
    with open("robots.txt", "w") as f:
        f.write(f"User-agent: *\nAllow: /\nSitemap: {url}sitemap.xml\n")
    with open("sitemap.xml", "w") as f:
        f.write('<?xml version="1.0" encoding="UTF-8"?>\n'
                '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
                f"  <url><loc>{url}</loc><lastmod>{date.today()}</lastmod></url>\n</urlset>\n")
    print("Wrote robots.txt and sitemap.xml")

html = template.replace("/*DATA*/", data).replace("<!--CANONICAL-->", canonical)
open("index.html", "w", encoding="utf-8").write(html)
print(f"Wrote index.html ({len(html) // 1024} KB)")
