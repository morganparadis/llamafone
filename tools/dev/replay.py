"""Dev-only: send recorded prompts through the AI again with changed wording,
and compare the replies side by side. Never opens the game.

Record:  make the folder Documents/Llamafone_Recordings, then play. Every
         prompt and reply is saved there. Delete or rename it to stop.

Replay (run with tools/python37/python.exe):
  replay.py                     list the recordings
  replay.py --code              old = the wording that was recorded,
                                new = the prompt templates now in src/
  replay.py --edits FILE        new = your find-and-replace edits:
                                [{"in": "system" or "user", "old": "...", "new": "..."}]
                                (for wording that isn't in a template)
  replay.py --model NAME        new = same wording, another model
  replay.py --check             pass/fail every recorded reply. Free: nothing
                                is sent. Add --send to get fresh replies to
                                the same prompts and check those, or combine
                                it with --code, --edits, or --model.
                                Exits with 1 if anything failed.
Options: --pick TEXT   only recordings whose number, kind, or text match
         --last N      only the newest N (default 10; all of them for a
                       free --check)
         --runs N      times to run each version (default 3: replies vary)
         --send        actually send. Without it, only the count is shown.

Uses the provider, API key, and model in your llamafone.cfg, so sending
costs money. The report goes to Llamafone_Recordings/reports/.
"""
import argparse
import ast
import concurrent.futures
import datetime
import glob
import html
import json
import os
import re
import string
import sys
import time
import types

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SRC = os.path.join(ROOT, "src", "llamafone")
FOLDER = os.path.join(os.path.expanduser("~"), "Documents", "Llamafone_Recordings")


def load(folder):
    out = []
    for p in sorted(glob.glob(os.path.join(folder, "20*.json"))):
        try:
            with open(p, encoding="utf-8") as f:
                rec = json.load(f)
            with open(os.path.join(folder, rec["templates"]), encoding="utf-8") as f:
                rec["_templates"] = json.load(f)
        except Exception as e:
            print(f"skipped {os.path.basename(p)}: {type(e).__name__}: {e}")
            continue
        rec["_n"], rec["_folder"] = len(out) + 1, folder
        rec["_kind"], rec["_values"], rec["_tail"] = match(rec["system"] or "", rec["_templates"])
        out.append(rec)
    return out


def current_templates():
    """The *_SYSTEM prompt texts in src/ right now, read without running it."""
    out = {}
    for p in glob.glob(os.path.join(SRC, "*.py")):
        with open(p, encoding="utf-8") as f:
            tree = ast.parse(f.read())
        for node in tree.body:
            if isinstance(node, ast.Assign) and getattr(node.targets[0], "id", "").endswith("_SYSTEM"):
                try:
                    out[f"llamafone.{os.path.basename(p)[:-3]}.{node.targets[0].id}"] = ast.literal_eval(node.value)
                except ValueError:
                    pass
    return out


def match(system, templates):
    """Which template made this prompt: (name, the values filled in, whatever
    was added after it). (None, {}, "") when none fits."""
    best = (None, {}, "")
    size = 0
    for name, t in templates.items():
        try:
            parts = list(string.Formatter().parse(t))
        except ValueError:
            continue
        rx, seen = "", set()
        for lit, field, _spec, _conv in parts:
            rx += re.escape(lit)
            if field:
                rx += f"(?P={field})" if field in seen else f"(?P<{field}>.*?)"
                seen.add(field)
        try:
            m = re.match(rx, system, re.S)
        except re.error:
            continue
        if m and len(t) > size:
            best, size = (name, m.groupdict(), system[m.end():]), len(t)
    return best


def images(rec, name):
    with open(os.path.join(rec["_folder"], name), "rb") as f:
        return f.read()


def old_request(rec):
    msgs = []
    for m in rec["messages"]:
        m = dict(m)
        files = m.pop("image_files", None)
        if files:
            m["images"] = [images(rec, n) for n in files]
        msgs.append(m)
    return {"model": rec["model"], "system": rec["system"], "messages": msgs}


def new_request(rec, code=None, edits=None, model=None):
    """(request, None), or (None, why this recording doesn't apply)."""
    req = old_request(rec)
    before = json.dumps([req["system"], [m["content"] for m in req["messages"]], req["model"]])
    if code is not None:
        if rec["_kind"] is None or rec["_kind"] not in code:
            return None, "its prompt template wasn't recognized"
        try:
            req["system"] = code[rec["_kind"]].format(**rec["_values"]) + rec["_tail"]
        except KeyError as e:
            return None, f"the new template needs {e}, which wasn't recorded"
    for e in edits or ():
        if e["in"] == "system":
            req["system"] = (req["system"] or "").replace(e["old"], e["new"])
        else:
            for m in req["messages"]:
                m["content"] = m["content"].replace(e["old"], e["new"])
    if model:
        req["model"] = model
    if json.dumps([req["system"], [m["content"] for m in req["messages"]], req["model"]]) == before:
        return None, "the change doesn't touch this prompt"
    return req, None


def mod():
    """The mod's own request code and config, without the game."""
    pkg = types.ModuleType("llamafone")
    pkg.__path__ = [SRC]
    sys.modules["llamafone"] = pkg
    sys.path.insert(0, os.path.dirname(SRC))
    import llamafone.api_client as api
    import llamafone.config as config
    return api, config


def send(api, config, rec, req):
    provider = rec["provider"]
    started = time.time()
    where = {"ollama": config.get_ollama_endpoint, "lmstudio": config.get_lmstudio_endpoint}.get(provider, config.get_api_key)()
    try:
        text, err = getattr(api, f"_call_{provider}")(where, req["model"], rec["max_tokens"], req["system"],
                                                      api._attach_images(req["messages"], provider))
    except Exception as e:
        text, err = None, f"{type(e).__name__}: {e}"
    if err or not (text or "").strip():
        return {"error": str(err or "empty reply")}
    return {"text": api._strip_emojis(text), "seconds": time.time() - started, "usage": api.last_usage()}


def add_checks(rec, replies):
    """Mark each reply with what's wrong with it. A failed request isn't a
    bad reply; it's counted as an error."""
    import reply_checks
    for r in replies:
        if "text" in r:
            r["fails"], r["looks"] = reply_checks.check(rec, r["text"])


def verdicts(replies):
    done = [r for r in replies if "fails" in r]
    return (f"{sum(not r['fails'] for r in done)} of {len(done)} replies pass"
            + (f", {sum(bool(r['looks']) for r in done)} to look at" if any(r["looks"] for r in done) else ""))


def print_checks(rec, replies, side=""):
    for r in replies:
        for level in ("fails", "looks"):
            for problem in r.get(level) or ():
                print(f"  {level[:-1].upper()} #{rec['_n']}{side} {short(rec)[:50]}: {problem}")


def stats(replies):
    good = [r["text"] for r in replies if "text" in r]
    n = len(good)
    if not n:
        return f"0 replies, {len(replies)} errors"
    timed = [r for r in replies if "text" in r and r.get("usage")]
    cost = ""
    if timed:
        avg = lambda f: sum(map(f, timed)) / len(timed)
        cost = (f"; average {avg(lambda r: r['usage']['input']):,.0f} tokens in "
                f"({avg(lambda r: r['usage']['cache_read']):,.0f} from cache), "
                f"{avg(lambda r: r['usage']['output']):,.0f} out, {avg(lambda r: r['seconds']):.1f}s")
    has = lambda tag: sum(bool(re.search(rf"^\W*{tag}\W*:", t, re.M | re.I)) for t in good)
    return (f"{n} replies, {len(replies) - n} errors; average {sum(map(len, good)) // n} characters; "
            f"MOOD in {has('MOOD')}; CORE_MEMORY in {has('CORE.MEMORY')}{cost}"
            + (f"; {verdicts(replies)}" if any("fails" in r for r in replies) else ""))


def report(rows, title):
    esc = lambda s: html.escape(str(s or ""))
    box = lambda r: (f"<pre class={'err' if 'error' in r or r.get('fails') else 'ok'}>{esc(r.get('error') or r['text'])}</pre>"
                     + "".join(f"<p><b>{'Fail' if k == 'fails' else 'Look'}:</b> {esc(p)}</p>" for k in ("fails", "looks") for p in r.get(k) or ()))
    out = ["<!doctype html><meta charset=utf-8><title>Prompt replay</title><style>body{font:15px system-ui;margin:24px;"
           "max-width:1300px}table{width:100%;border-collapse:collapse;table-layout:fixed}td,th{vertical-align:top;"
           "padding:6px;text-align:left}pre{white-space:pre-wrap;font:inherit;background:#f3f4f6;padding:10px;"
           "border-radius:6px;margin:0 0 8px}.err{background:#fde8e8}img{max-width:320px}</style>",
           f"<h1>Prompt replay</h1><p>{esc(title)}</p><table><tr><th><th>Old<th>New<tr><th>All"]
    for side in ("old", "new"):
        out.append(f"<td>{esc(stats([r for row in rows for r in row[side]]))}")
    out.append("</table>")
    for row in rows:
        rec = row["rec"]
        out.append(f"<h2>#{rec['_n']} {esc(short(rec))}</h2>")
        for m in rec["messages"]:
            for n in m.get("image_files") or ():
                out.append(f"<img src=\"../{esc(n)}\">")
        out.append(f"<p>In the game:</p>{box({'text': rec['reply']} if rec['reply'] else {'error': rec['error']})}"
                   f"<details><summary>The situation the AI was given</summary><pre>{esc(rec['messages'][-1]['content'])}</pre></details>"
                   f"<table><tr><th>Old<th>New<tr><td>{''.join(map(box, row['old']))}<td>{''.join(map(box, row['new']))}</table>")
    return "\n".join(out)


def short(rec):
    kind = (rec["_kind"] or "other").split(".")[-1].strip("_").replace("_SYSTEM", "").lower()
    text = rec["messages"][-1]["content"]
    m = re.search(r"^.*(?:just texted|is calling|just wrote to|replied:).*$", text, re.M)
    line = (m.group(0) if m else text.strip().split("\n")[-1]).strip()
    photo = " [photo]" if any(x.get("image_files") for x in rec["messages"]) else ""
    return f"{kind}{photo}: {line[:110]}"


def main(argv=None, folder=FOLDER):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--code", action="store_true")
    ap.add_argument("--edits")
    ap.add_argument("--model")
    ap.add_argument("--pick")
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--last", type=int)
    ap.add_argument("--runs", type=int, default=3)
    ap.add_argument("--send", action="store_true")
    a = ap.parse_args(argv)
    recs = load(folder)
    if not recs:
        print(f"No recordings in {folder}. Make that folder, then play.")
        return 1
    if a.pick:
        q = a.pick.lower()
        recs = [r for r in recs if q == str(r["_n"]) or q in short(r).lower() or q in r["messages"][-1]["content"].lower()]
    changed = bool(a.code or a.edits or a.model)
    if a.check and not changed and not a.send:
        mod()
        rows = [(r, {"text": r["reply"]}) for r in recs if r["reply"] and not r["error"]]
        rows = rows[-a.last:] if a.last else rows
        for r, reply in rows:
            add_checks(r, [reply])
            print_checks(r, [reply])
        replies = [reply for _r, reply in rows]
        print(f"{verdicts(replies)}; {sum(bool(r['error']) for r in recs)} requests had failed in the game.")
        return 1 if any(x["fails"] for x in replies) else 0 if replies else 1
    if not changed and not a.check:
        for r in recs:
            print(f"#{r['_n']:<3} {r['recorded'][:15]}  {'ERROR ' if r['error'] else ''}{short(r)}")
        return 0
    edits = None
    if a.edits:
        with open(a.edits, encoding="utf-8") as f:
            edits = json.load(f)
        for e in edits:
            if e.get("in") not in ("system", "user") or not e.get("old") or "new" not in e:
                ap.error('each edit needs "in" (system or user), "old", and "new"')
    code, jobs = current_templates() if a.code else None, []
    for r in [r for r in recs if not r["error"]][-(a.last or 10):]:
        if not changed:
            print(f"#{r['_n']:<3} {short(r)}")
            jobs.append((r, old_request(r), None))
            continue
        new, why = new_request(r, code, edits, a.model)
        print(f"#{r['_n']:<3} {'skipped: ' + why if why else short(r)}")
        if new:
            jobs.append((r, old_request(r), new))
    if not jobs:
        print("Nothing to compare.")
        return 1
    versions = 2 if changed else 1
    total = len(jobs) * versions * a.runs
    size = sum(len(q["system"] or "") + sum(len(m["content"]) for m in q["messages"]) for _r, o, n in jobs for q in (o, n) if q) * a.runs // 4
    print(f"\n{total} requests ({len(jobs)} prompts x {versions} version{'s' if changed else ''} x {a.runs} runs), roughly {size:,} input tokens plus replies"
          f"{' and photos' if any(m.get('images') for _r, o, _n in jobs for m in o['messages']) else ''}.")
    if not a.send:
        print("Nothing sent. Add --send to run it.")
        return 0
    api, config = mod()
    local = any(r["provider"] in ("ollama", "lmstudio") for r, _o, _n in jobs)
    with concurrent.futures.ThreadPoolExecutor(1 if local else 4) as pool:
        running = [(r, [pool.submit(send, api, config, r, o) for _ in range(a.runs)],
                    [pool.submit(send, api, config, r, n) for _ in range(a.runs if n else 0)]) for r, o, n in jobs]
        rows = [{"rec": r, "old": [f.result() for f in o], "new": [f.result() for f in n]} for r, o, n in running]
    if a.check:
        for row in rows:
            for side in ("old", "new"):
                add_checks(row["rec"], row[side])
                print_checks(row["rec"], row[side], f" {side}" if changed else "")
    for side in ("old", "new") if changed else ("old",):
        print(f"{side if changed else 'replies'}: {stats([x for row in rows for x in row[side]])}")
    change = ", ".join(x for x in ("templates in src/" if a.code else None, f"edits from {os.path.basename(a.edits)}" if a.edits else None,
                                   f"model {a.model}" if a.model else None) if x)
    os.makedirs(os.path.join(folder, "reports"), exist_ok=True)
    path = os.path.join(folder, "reports", datetime.datetime.now().strftime("replay_%Y-%m-%d_%H%M%S.html"))
    with open(path, "w", encoding="utf-8") as f:
        f.write(report(rows, f"Old = as recorded. New = {change or 'not used'}. {a.runs} runs each."))
    print("Report:", path)
    judged = [x for row in rows for x in row["new" if changed else "old"]]
    if a.check and (any(x.get("fails") for x in judged) or not any("text" in x for x in judged)):
        return 1
    return 0


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    sys.exit(main())
