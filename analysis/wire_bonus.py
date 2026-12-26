import pathlib

p = pathlib.Path("app/main.py")
code = p.read_text(encoding="utf-8-sig").replace("\ufeff", "")

code = code.replace(
    '<a href="/ask" style="color:#f9fafb;text-decoration:none;padding:6px 12px;border-radius:6px;background:{ask_bg};">AI Analyst</a>',
    '<a href="/ask" style="color:#f9fafb;text-decoration:none;padding:6px 12px;border-radius:6px;background:{ask_bg};">AI Analyst</a>\n    <a href="/bonus" style="color:#f9fafb;text-decoration:none;padding:6px 12px;border-radius:6px;background:transparent;">Decision Suite</a>'
)
code = code.replace(
    '<a href="/ask" style="background:#e11d48;">AI Analyst</a>',
    '<a href="/ask" style="background:#e11d48;">AI Analyst</a>\n    <a href="/bonus">Decision Suite</a>'
)

if "build_bonus_page" not in code:
    code += """

from app.bonus_features import build_bonus_page

@app.get("/bonus", response_class=HTMLResponse)
def bonus_dashboard():
    return HTMLResponse(content=build_bonus_page())
"""

p.write_text(code, encoding="utf-8")
print("Wired /bonus route into app/main.py successfully.")
