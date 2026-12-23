import os as _os
_REPO = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
"""A text shows in Messages as soon as it's sent: once, also after the
reply, and not at all if the AI call failed. Runs the real source order."""
import re
src = open(_REPO + "/src/llamafone/phone.py", encoding="utf-8").read()
fails = 0
for fn, end in (("def generate_reply(", "def send_text("), ("def send_text(", "def send_call(")):
    body = src[src.index(fn):src.index(end, src.index(fn))]
    ok = body.count("messages.sending(") == 1 and body.count("messages.sent(on_its_way)") == 2 \
        and body.index("journal.add_entry(") < body.rindex("messages.sent(on_its_way)") \
        and re.search(r"if error or not text:\n\s+messages\.sent\(on_its_way\)", body)
    print(("PASS " if ok else "FAIL ") + fn)
    fails += not ok
print("RESULT: ALL PASS" if not fails else f"RESULT: {fails} FAIL")
