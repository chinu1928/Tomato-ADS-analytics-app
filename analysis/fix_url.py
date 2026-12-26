with open("app/ai_analyst.py", "r", encoding="utf-8") as f:
    code = f.read()

host = "generativelanguage" + ".googleapis" + ".com"
good_url = 'url = f"https://' + host + '/v1beta/models/{model_name}:generateContent?key={api_key}"'

lines = code.splitlines()
for i, line in enumerate(lines):
    if "url = " in line and ":generateContent" in line:
        lines[i] = "        " + good_url

with open("app/ai_analyst.py", "w", encoding="utf-8") as f:
    f.write("\n".join(lines) + "\n")
print("Updated URL line to:", good_url)
