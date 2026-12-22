import os as _os
_REPO = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
"""The dev-only prompt recorder and tools/dev/replay.py. The real request
code records; the real script replays; only the network is a stand-in."""
import contextlib, io, json, os, sys, tempfile, types

tmp = tempfile.mkdtemp()
os.environ["USERPROFILE"] = os.environ["HOME"] = tmp
os.makedirs(tmp + "/Documents")
sys.path[:0] = [_REPO + "/src", _REPO + "/tools/dev"]
import replay
api, cfg = replay.mod()
sys.modules["llamafone"].MOD_VERSION = "9.9"
cfg.is_configured = lambda: True
cfg.get_provider = lambda: "claude"
cfg.get_model = lambda: "m1"
cfg.get_api_key = lambda: "SECRET-KEY"
cfg.get_max_tokens = lambda: 300
api._last_prompt_path = lambda: tmp + "/LastPrompt.txt"
fails = []


def chk(label, cond, extra=""):
    print(("PASS " if cond else "FAIL ") + label + ("" if cond else f"  -> {extra!r}"))
    if not cond:
        fails.append(label)


ph = types.ModuleType("llamafone.phone"); sys.modules["llamafone.phone"] = ph
OLD = replay.current_templates()["llamafone.phone._REPLY_SYSTEM"]
ph._REPLY_SYSTEM = OLD.replace("PLAIN TEXT ONLY", "ONLY PLAIN TEXT")   # what was "installed" when recording
SENT, REPLY = [], ["hey\nMOOD: happy"]
api._call_claude = lambda key, model, mt, system, messages: SENT.append((key, model, mt, system, messages)) or (REPLY[0], None if REPLY[0] else "down")
VALUES = dict(language="English", other_name="Apollo", main_name="Fran", distance_rule="They live {close} by.\nReally.")
SYS = ph._REPLY_SYSTEM.format(**VALUES) + "\n\nWorld notes: vampires."
JPG = b"\xff\xd8\xffpic"


def ask(content, **k):
    api.call_ai_async([dict({"role": "user", "content": content}, **k)], system=SYS, callback=lambda *a: GOT.append(a)).join()


def run(*args):
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        code = replay.main(list(args), F)
    return code, out.getvalue()


GOT, F = [], tmp + "/Documents/Llamafone_Recordings"
ask("Fran just texted Apollo: \"hi\"")
chk("no folder: nothing recorded, reply unaffected", not os.path.exists(F) and GOT == [("hey\nMOOD: happy", None)])
chk("no recordings: says so", run()[0] == 1)
os.mkdir(F)
ask("Fran just texted Apollo: \"hi\"")
ask("Fran just texted Apollo the attached photo", images=[JPG])
REPLY[0] = ""; ask("Fran just texted Apollo: \"lost\""); REPLY[0] = "hey\nMOOD: happy"
names = sorted(os.listdir(F))
chk("three prompts, one photo, one template set", [sum(n.endswith(".jpg") for n in names), sum(n.startswith("20") and n.endswith(".json") for n in names), sum(n.startswith("templates_") for n in names)] == [1, 3, 1], names)
chk("the API key is never written", not any("SECRET" in open(F + "/" + n, encoding="utf-8", errors="replace").read() for n in names))
recs = replay.load(F)
chk("template recognized, values and extra notes recovered", recs[0]["_kind"] == "llamafone.phone._REPLY_SYSTEM" and recs[0]["_values"] == VALUES and recs[0]["_tail"] == "\n\nWorld notes: vampires.", (recs[0]["_kind"], recs[0]["_values"], recs[0]["_tail"]))
chk("the photo comes back", replay.old_request(recs[1])["messages"][0]["images"] == [JPG])
out = run()[1]; chk("list", out.count("\n") == 3 and "reply [photo]:" in out and "ERROR" in out, out)

SENT.clear()
code, out = run("--code")
chk("without --send nothing goes out, count shown", not SENT and "12 requests (2 prompts x 2 versions x 3 runs)" in out and "Nothing sent" in out, out)
code, out = run("--code", "--runs", "1", "--send")
olds = [s for s in SENT if "ONLY PLAIN TEXT" in s[3]]; news = [s for s in SENT if "PLAIN TEXT ONLY" in s[3]]
chk("old wording vs src/ wording, all else equal", len(olds) == len(news) == 2 and olds[0][3] == SYS and news[0][3] == SYS.replace("ONLY PLAIN TEXT", "PLAIN TEXT ONLY"))
chk("same model, limit, and photo in the mod's own format", {(s[1], s[2]) for s in SENT} == {("m1", 300)} and sum(isinstance(s[4][0]["content"], list) for s in SENT) == 2)
page = open(out.split("Report: ")[1].strip(), encoding="utf-8").read()
chk("report: replies, photo, counts", page.count("hey\nMOOD: happy") == 6 and ".jpg" in page and "MOOD in 2" in page)
chk("replays aren't recorded again", len(replay.load(F)) == 3)

json.dump([{"in": "user", "old": "hi", "new": "I <love> you"}], open(tmp + "/e.json", "w"))
SENT.clear(); out = run("--edits", tmp + "/e.json", "--runs", "1", "--send")[1]
chk("edits: applied; untouched prompts skipped", [s[4][0]["content"] for s in SENT if "love" in str(s[4])] == ['Fran just texted Apollo: "I <love> you"'] and "doesn't touch this prompt" in out and len(SENT) == 2, out)
SENT.clear(); run("--model", "m2", "--pick", "photo", "--runs", "1", "--send")
chk("another model, one picked recording", sorted(s[1] for s in SENT) == ["m1", "m2"])
api._call_claude = lambda *a: (None, "overloaded")
out = run("--model", "m2", "--runs", "1", "--send")[1]; chk("errors are counted, not hidden", "0 replies, 2 errors" in out, out)

# Token counts, read from each provider's own answer format.
run_real, ANSWER = api.subprocess.run, [""]
api.subprocess.run = lambda *a, **k: types.SimpleNamespace(returncode=0, stdout=ANSWER[0], stderr="")
def usage(answer): ANSWER[0] = json.dumps(answer); api._curl("http://x", {}, "{}"); return api.last_usage()
want = {"input": 100, "cache_read": 60, "cache_write": 0, "output": 9}
chk("tokens: Claude (cached part counted separately)", usage({"usage": {"input_tokens": 40, "cache_read_input_tokens": 60, "cache_creation_input_tokens": 0, "output_tokens": 9}}) == want, api.last_usage())
chk("tokens: OpenAI format", usage({"usage": {"prompt_tokens": 100, "completion_tokens": 9, "prompt_tokens_details": {"cached_tokens": 60}}}) == want, api.last_usage())
chk("tokens: Gemini, thinking included", usage({"usageMetadata": {"promptTokenCount": 100, "cachedContentTokenCount": 60, "candidatesTokenCount": 4, "thoughtsTokenCount": 5}}) == want, api.last_usage())
chk("tokens: Ollama", usage({"prompt_eval_count": 100, "eval_count": 9}) == dict(want, cache_read=0), api.last_usage())
chk("tokens: an answer without counts, or not JSON", usage({"error": "x"}) is None and (ANSWER.__setitem__(0, "<html>"), api._curl("http://x", {}, "{}"), api.last_usage())[2] is None)
api.subprocess.run = run_real
chk("report line shows tokens and time", "average 100 tokens in (60 from cache), 9 out, 2.0s" in replay.stats([{"text": "hey", "seconds": 2.0, "usage": want}]), replay.stats([{"text": "hey", "seconds": 2.0, "usage": want}]))

# --check: every rule, on made-up replies.
import reply_checks as rc
import llamafone.save_id as save_id
save_id.get_current_save_id = lambda: "S"
def rec(kind="_REPLY_SYSTEM", content="Fran just texted Apollo: \"hi\"", system="CORE_MEMORY: <...>", language="English", **m):
    return {"_kind": "llamafone.phone." + kind, "_values": {"language": language}, "system": system, "messages": [dict(m, content=content)]}
def bad(reply, **k): return "; ".join(rc.check(rec(**k), reply)[0])
GOOD = "hey, you around later?\nthinking of making that soup\nMOOD: happy"
chk("a normal reply passes", rc.check(rec(), GOOD) == ([], []), rc.check(rec(), GOOD))
chk("tags in the middle of a message", "hidden tag" in bad("hey MOOD: happy there\nso anyway"))
chk("empty, or only tags", bad(" ") == "empty reply" and "nothing left" in bad("MOOD: sad"))
chk("too long / formatting / out of character / unfilled blank", all(w in bad(t) for t, w in (("hi there\n" * 9, "too long"), ("---\n# Hi\nyo", "formatting"), ("As an AI, I can't", "breaks character"), ("hi {main_name}", "blank"))))
ES = "hola, qué tal estás hoy, pensaba en hacer una sopa para la cena y luego ver una película contigo"
EN = "hey what are you doing later, i was thinking of making that soup for you and me and it is so good"
chk("language, both ways", "English" in bad(ES) and "not Spanish" in bad(EN, language="Spanish") and not bad(ES, language="Spanish") and not bad(EN))
chk("core memory from everyday chat fails", "everyday chat" in bad("sounds good!\nCORE_MEMORY: Apollo and Fran planned to make soup."))
f, l = rc.check(rec(), "we're done, Fran.\nCORE_MEMORY: Apollo broke up with Fran by text.")
chk("a real turning point is only flagged to read", not f and l == ["new core memory: Apollo broke up with Fran by text."], (f, l))
chk("core memory nobody asked for", "none was asked" in bad("we're done\nCORE_MEMORY: It ended.", system="x"))
P = dict(image_files=["a.jpg"], unmet={"Apollo Woodruff": ["Miley"]})
chk("photo: description needed, unmet sims not named", "no photo description" in bad("cute", **P) and "names Miley" in bad("aw is that Miley?\nPHOTO: A baby.", **P) and not bad("aw who's this?\nPHOTO: A baby.", **P))
C = dict(kind="_COMMENTS_SYSTEM", content="POST:\nhi\n\nCANDIDATES:\n- Apollo Woodruff -- friend; adult\n- Bea Moss -- stranger; elder", image_files=["a.jpg"], unmet={"Bea Moss": ["Miley"], "*": ["Miley"]})
def comments(*items): return json.dumps([{"verdict": "good", "photo": "A baby."}] + list(items))
chk("comments: fine", not bad(comments({"name": "Apollo Woodruff", "comment": "Miley!!"}, {"handle": "@fan", "comment": "aww"}), **C), bad(comments({"name": "Apollo Woodruff", "comment": "Miley!!"}), **C))
got = bad(comments({"name": "Luca Moss", "comment": "hi"}, {"name": "Bea Moss", "comment": "hi Miley"}, {"handle": "@bea_moss", "comment": "x"}, {"handle": "@z", "comment": "Miley <3"}), **C)
chk("comments: outsider, unmet name, fan with a real name", all(w in got for w in ("Luca Moss commented but", "Bea Moss names Miley", "real sim's name", "@z names Miley")), got)
chk("comments: unreadable, no verdict", "can't be read" in bad("sorry, no", **C) and "no verdict" in bad('[{"name": "Bea Moss", "comment": "x"}]', **C))

SENT.clear(); code, out = run("--check")
chk("free check of recorded replies: sends nothing, finds the missing photo line", code == 1 and not SENT and "FAIL #2" in out and "no photo description" in out and "1 of 2 replies pass" in out and "1 requests had failed" in out, out)
chk("exit code 0 when all pass", run("--check", "--pick", "1")[0] == 0, run("--check", "--pick", "1"))
api._call_claude = lambda key, model, mt, system, messages: SENT.append(messages) or ("ok then\nPHOTO: A tree.", None)
code, out = run("--check", "--runs", "2"); chk("--check alone never sends", not SENT)
code, out = run("--check", "--send", "--runs", "2")
chk("fresh replies, one version", code == 1 and len(SENT) == 4 and "4 requests (2 prompts x 1 version x 2 runs)" in out, out)
SENT.clear(); code, out = run("--check", "--code", "--send", "--runs", "1", "--pick", "photo")
chk("with --code: judged on the new wording", code == 0 and len(SENT) == 2 and "new: 1 replies, 0 errors" in out and "1 of 1 replies pass" in out, out)
api._call_claude = lambda *a: (None, "overloaded")
chk("all requests failing isn't a pass", run("--check", "--send", "--runs", "1")[0] == 1)
chk("unmet names never go to the AI", "unmet" not in json.dumps(api._attach_images([{"role": "user", "content": "x", "images": [JPG], "unmet": {"a": ["b"]}}], "claude")))
real = replay.current_templates()
chk("finds the real templates", {"llamafone.phone._CALL_SYSTEM", "llamafone.phone._TEXT_SYSTEM", "llamafone.social._COMMENTS_SYSTEM"} <= set(real), sorted(real))
print("RESULT: ALL PASS" if not fails else f"RESULT: {len(fails)} FAIL: {fails}")
