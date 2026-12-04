from pathlib import Path

html = Path("docs/statistics_rendered.html").read_text(encoding="utf-8")
css = Path("app/static/app/style.css").read_text(encoding="utf-8")
html = html.replace(
    '<link rel="stylesheet" href="/static/app/style.css">',
    f"<style>{css}</style>",
)
Path("docs/statistics_snapshot.html").write_text(html, encoding="utf-8")
print("inlined", len(html))
