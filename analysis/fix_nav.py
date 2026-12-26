import pathlib
p = pathlib.Path("app/main.py")
code = p.read_text(encoding="utf-8-sig").replace("\ufeff", "")
old_nav = '<a href="/restaurant" style="color:#f9fafb;text-decoration:none;padding:6px 12px;border-radius:6px;background:{rest_bg};">Restaurant Partner View</a>'
new_nav = old_nav + '\n    <a href="/ask" style="color:#f9fafb;text-decoration:none;padding:6px 12px;border-radius:6px;background:transparent;">AI Analyst</a>\n    <a href="/bonus" style="color:#f9fafb;text-decoration:none;padding:6px 12px;border-radius:6px;background:transparent;">Decision Suite</a>'
if "Decision Suite" not in code.split("def ads_dashboard")[0]:
    code = code.replace(old_nav, new_nav, 1)
    p.write_text(code, encoding="utf-8")
    print("Added AI Analyst & Decision Suite links to top nav bar!")
