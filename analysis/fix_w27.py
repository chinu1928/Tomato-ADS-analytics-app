import pathlib
p = pathlib.Path("app/bonus_features.py")
code = p.read_text(encoding="utf-8-sig").replace("\ufeff", "")
code = code.replace('"week":,', '"week": [27],')
p.write_text(code, encoding="utf-8")
print("Fixed Week 27 list syntax cleanly!")
