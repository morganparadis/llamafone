import os as _os
_REPO = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
"""Several requests at once, just as the settings load or reload: each one
gets the real settings. A half-loaded file looked like no API key."""
import os, sys, tempfile, threading, time, types

tmp = tempfile.mkdtemp()
os.environ["USERPROFILE"] = os.environ["HOME"] = tmp
os.makedirs(tmp + "/Documents")
pkg = types.ModuleType("llamafone"); pkg.__path__ = [_REPO + "/src/llamafone"]; sys.modules["llamafone"] = pkg
import llamafone.config as c

PATH = tmp + "/llamafone.cfg"
with open(PATH, "w", encoding="utf-8") as f:
    f.write("[" + c._SECTION + "]\napi_key = test-key\nprovider = openai\n")
def find():
    time.sleep(0.05)           # a slow disk
    return PATH
c._find_config_file = find
got = []
def ask(): got.append((c.get_api_key(), c.get_provider()))
def round_(first=None):
    ts = [threading.Thread(target=ask) for _ in range(8)]
    if first: ts.insert(0, threading.Thread(target=first))
    for t in ts: t.start(); time.sleep(0.005)
    for t in ts: t.join()
round_()
c.get_config()
round_(c.reload_config)
bad = [g for g in got if g != ("test-key", "openai")]
with open(PATH, "w", encoding="utf-8") as f:
    f.write("[" + c._SECTION + "]\napi_key = second\n")
c.reload_config()
new = c.get_api_key()
print("answers", len(got), "wrong", bad, "after a reload", new)
print("RESULT: ALL PASS" if len(got) == 16 and not bad and new == "second" else "RESULT: FAIL")
