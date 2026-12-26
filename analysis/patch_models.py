import pathlib, re

# 1. Update app/ai_analyst.py to auto-discover enabled Gemini models + try gemini-3.5-flash-lite / gemini-2.5-flash
p_ai = pathlib.Path("app/ai_analyst.py")
code = p_ai.read_text(encoding="utf-8-sig").replace("\ufeff", "")

old_loop = r'for model_name in \([^)]+\):'
new_loop = '''discovered = []
    try:
        for m in client.models.list():
            m_id = m.name.split("/")[-1]
            if "gemini" in m_id and "flash" in m_id and "image" not in m_id and "audio" not in m_id:
                discovered.append(m_id)
    except Exception:
        pass
    models_to_try = list(dict.fromkeys(["gemini-3.5-flash-lite", "gemini-2.5-flash", "gemini-flash-latest"] + discovered))
    for model_name in models_to_try:'''

code, n = re.subn(old_loop, new_loop, code, count=1)
p_ai.write_text(code, encoding="utf-8")
print("Updated model selector in app/ai_analyst.py (replacements:", n, ")")

# 2. Wrap POST /api/ask in try/except in app/main.py so API errors never crash with HTTP 500
p_main = pathlib.Path("app/main.py")
mcode = p_main.read_text(encoding="utf-8-sig").replace("\ufeff", "")
target = "def api_ask(payload: AskRequest):\n    return answer_question(payload.question)"
replacement = '''def api_ask(payload: AskRequest):
    try:
        return answer_question(payload.question)
    except Exception as e:
        return {"answer": f"The AI service is temporarily unavailable: {e}", "value": None, "sql": "", "rows": [], "chart": None}'''

if target in mcode:
    mcode = mcode.replace(target, replacement, 1)
    p_main.write_text(mcode, encoding="utf-8")
    print("Wrapped POST /api/ask with safe JSON error handler in app/main.py")
