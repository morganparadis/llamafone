"""Dev-only: run the mod's features on a copy of your game, without the game.

  simtest.py                    try every feature with the people in the newest
                                copy, and report anything wrong. Free: the AI
                                is a stand-in with canned replies.
  simtest.py --against main     also run the code from another branch, tag, or
                                commit on the same situations, and show every
                                prompt that came out differently.
  simtest.py --send             send the prompts to the real AI and check the
                                replies. Shows the count and stops; add --yes
                                to go ahead (uses your API key).
Options: --world FOLDER  another copy (default: the newest)
         --sims N        contacts to try per household sim (default 6)
         --pick TEXT     only situations whose name has this in it
         --show N        print situation N's full prompt
Run with tools/python37/python.exe. Copies are made by llamafone_dev_world.py.
"""
import argparse
import concurrent.futures
import difflib
import glob
import io
import json
import os
import random
import re
import subprocess
import sys
import tarfile
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
WORLDS = os.path.join(os.path.expanduser("~"), "Documents", "Llamafone_Recordings", "worlds")
PHONE_AGES = ("CHILD", "TEEN", "YOUNGADULT", "ADULT", "ELDER")
JPG = b"\xff\xd8\xff\xe0" + b"0" * 64
# Log lines that mean the mod caught an error and carried on.
_ERROR = re.compile(r"Traceback|\b[A-Z]\w*(?:Error|Exception)\b: |\bcrashed\b")


def age(si):
    return str(getattr(si, "age", "")).split(".")[-1]


def prompt_problems(g, r, people):
    """What's wrong with one finished prompt, whatever the feature."""
    out, both = [], r["system"] + "\n" + r["prompt"]
    m = re.search(r"\{[a-z_]+\}", both)
    if m:
        out.append(f"a blank wasn't filled in: {m.group(0)}")
    m = re.search(r".{0,30}(?:<[\w.]+ object at|\bNone None\b|: None\b|\(None\)|\bNone's\b).{0,20}", both)
    if m:
        out.append(f"an empty or raw value: {m.group(0).strip()!r}")
    m = re.search(r"\b(?:trait|buff|career|statistic|relationship|romantic|sentimentBit|aspiration)_\w+", r["prompt"], re.I)
    if m:
        out.append(f"an internal game name: {m.group(0)}")
    for si in people:
        if (si.raw.get("pregnancy") or {}).get("visibility") == "hidden" and re.search(
                rf"\b{re.escape(si.first_name)}\b[^.\n]{{0,60}}\bpregnan|\bpregnan[^.\n]{{0,60}}\b{re.escape(si.first_name)}\b", r["prompt"]):
            out.append(f"gives away that {si.first_name} is pregnant before anyone knows")
    return out


def phone_owners(world):
    """The household sims old enough for Llamafone (teens and up), alive."""
    home = world["households"][str(world["active_household"])]["sims"]
    sims = [world["sims"][str(i)] for i in home if str(i) in world["sims"]]
    return [s["id"] for s in sims if (s.get("age") or {}).get("text", "").split(".")[-1] in PHONE_AGES[1:]
            and not s.get("is_dead") and not s.get("is_ghost")]


class Runner:
    def __init__(self, game, per_sim=6, pick=None):
        self.g, self.per_sim, self.pick, self.results = game, per_sim, (pick or "").lower(), []

    def situation(self, name, people, do, after=None, expect=1):
        """Do one thing in the game, let everything it starts finish, check it."""
        if self.pick and self.pick not in name.lower():
            return
        g, problems = self.g, []
        random.seed(name)
        g.shown.clear(); g.requests.clear(); g.crashes.clear(); g.screen.clear()
        before = len(g.log())
        try:
            do()
            g.run()
        except Exception:
            import traceback
            problems.append("crashed: " + traceback.format_exc().strip().split("\n")[-1])
        problems += ["crashed in the background: " + c.strip().split("\n")[-1] for c in g.crashes]
        problems += sorted({"logged: " + l.strip()[:160] for l in g.log()[before:].split("\n") if _ERROR.search(l)})
        if len(g.requests) < expect:
            problems.append(f"{len(g.requests)} AI requests, expected {expect} or more")
        for r in g.requests:
            problems += prompt_problems(g, r, people)
        for s in g.shown:
            if re.search(r"\b(?:MOOD|CORE_MEMORY|PHOTO|COMING)\s*:", s["text"] or ""):
                problems.append("a hidden tag shows in a pop-up")
            if re.search(r"\{[a-z_]+\}", s["title"] + (s["text"] or "")):
                problems.append("a pop-up has a blank that wasn't filled in: " + (s["text"] or s["title"])[:120])
            if s["title"].endswith("Error") and expect:
                problems.append("error pop-up: " + (s["text"] or "")[:120])
        try:
            problems += list((after() if after else None) or ())
        except Exception as e:
            problems.append(f"couldn't check the result: {type(e).__name__}: {e}")
        self.results.append({"name": name, "problems": list(dict.fromkeys(problems)), "requests": [dict(r) for r in g.requests],
                             "shown": [dict(s) for s in g.shown]})

    def choose(self, main):
        """Closest, most distant, family, partner, and little-known: the
        people most likely to need different rules."""
        g, fine = self.g, []
        for c in g.contacts(main):
            if g.phone._is_age_appropriate_contact(c, main) and age(c["sim_info"]) in PHONE_AGES and not g.sim_context._is_sim_ghost(c["sim_info"]):
                fine.append(c)
        order = sorted(fine, key=lambda c: (c["friendship"] or 0))
        firsts = [max(fine, key=lambda c: c["romance"] or 0)] if fine else []
        seen_family = set()
        for c in fine:
            label = g.phone._get_family_relationship(c["sim_info"], c, recipient=main)
            if label and label not in seen_family:
                seen_family.add(label)
                firsts.append(c)
        mixed = firsts[:max(1, self.per_sim // 2)] + [c for pair in zip(order, reversed(order)) for c in pair]
        out = []
        for c in mixed:
            if c["sim_id"] not in [o["sim_id"] for o in out]:
                out.append(c)
        return out[:self.per_sim]

    def shown_check(self, words="hey, just saw this"):
        return lambda: [] if any(words in (s["text"] or "") for s in self.g.shown) else ["the message never showed up"]

    def saved_check(self, main, contact):
        def check():
            text = self.g.journal.format_sim_history_for_prompt(
                contact["name"], recipient_name=main.first_name, sim_id=contact["sim_id"], recipient_id=main.sim_id) or ""
            return self.shown_check()() + ([] if "just saw this" in text else ["the conversation wasn't saved"])
        return check

    def photo(self, by, subjects):
        """A photo as the phone camera would leave it."""
        ph, tex = self.g.photos, "%016x" % random.getrandbits(62)
        data = ph._load()
        data["photos"][ph._hex(tex) if not isinstance(tex, str) else tex] = {
            "by": str(by.sim_id), "selfie": False, "ticks": self.g.ticks, "desc": None,
            "subjects": {str(s.sim_id): {"name": s.full_name, "age": age(s)} for s in subjects}}
        ph._save(data)
        ph.image = lambda t: JPG
        return tex

    def run(self, part=None):
        """`part` is one household sim's number, or "taps<number>"."""
        g = self.g
        people = list(g.sims.values())
        for n, main in enumerate(phone_owners(g.world)):
            main = g.sims[main]
            if part not in (None, str(n), f"taps{n}"):
                continue
            g.switch_to(main)
            if part is None or part.startswith("taps"):
                self.press_everything(main, 150)
            if part is not None and part.startswith("taps"):
                continue
            chosen = self.choose(main)
            me = main.first_name
            for c in chosen:
                other, who, both = c["sim_info"], c["name"], [main, c["sim_info"]]
                done = self.saved_check(main, c)
                self.situation(f"{who} texts {me}", both, lambda: g.phone.generate_text_for(main, c), done)
                self.situation(f"{me} answers {who}", both, lambda: g.phone.generate_reply("haha ok, tell me more"), self.shown_check())
                self.situation(f"{who} calls {me}", both, lambda: g.phone.generate_call_for(main, c), done)
                self.situation(f"{me} texts {who}", both, lambda: g.phone.send_text(c, "hey! how have you been?"), done)
                self.situation(f"{me} calls {who}", both, lambda: g.phone.send_call(c, "catching up"), self.shown_check())
            if len(chosen) >= 3:
                three = chosen[:3]
                self.situation(f"{me} texts a group", [main] + [c["sim_info"] for c in three],
                               lambda: g.phone.send_group_text(three, "dinner at mine this weekend?"), self.shown_check(), expect=3)
            for audience in ("friends", "public"):
                self.situation(f"{me} posts ({audience})", people, lambda: g.social.player_post(main, "best day in ages", audience))
            for c in [c for c in chosen if age(c["sim_info"]) != "CHILD"][:2]:
                self.situation(f"{c['name']} posts, {me} sees it", [main, c["sim_info"]],
                               lambda: g.social.generate_npc_post(author_si=c["sim_info"], viewer_si=main))
            if hasattr(g, "photos"):
                self.photos(main, chosen)
            if hasattr(g, "core_memories") and chosen:
                self.memory(main, chosen[0])
                if hasattr(g, "moments"):
                    self.everyday(main, chosen)
                self.other_save(main, chosen[0])
        return self.results

    def photos(self, main, chosen):
        g = self.g
        for c in chosen[:3]:
            other = c["sim_info"]
            strangers = [s for s in g.sims.values() if s not in (main, other) and not g.photos.knows(other, s.sim_id)
                         and s.first_name and age(s) in PHONE_AGES + ("BABY", "INFANT", "TODDLER")]
            if not strangers:
                continue
            # Someone the texter knows but the other sim doesn't, when there is one.
            near = [s for s in strangers if g.photos.knows(main, s.sim_id)] or strangers
            random.seed(c["name"])
            who = random.choice(near)

            def named():
                said = " ".join(r["prompt"] for r in g.requests)
                return ([] if g.requests and g.requests[0]["photo"] else ["the picture wasn't sent"]) + (
                    [f"tells {other.first_name} the name of {who.full_name}, who they haven't met"]
                    if re.search(rf"\b{re.escape(who.full_name)}\b", said) else [])
            tex = self.photo(main, [main, who])
            self.situation(f"{main.first_name} texts {c['name']} a photo with a stranger", [main, other], lambda: g.phone.send_text(
                c, "look at this", photo={"tex": tex, "bytes": JPG}), named)
        tex = self.photo(main, [main])
        self.situation(f"{main.first_name} posts a photo", [main], lambda: g.social.player_post(main, "", "friends", photo=tex),
                       lambda: [] if any(r["photo"] for r in g.requests) else ["the picture wasn't sent"])

    def memory(self, main, c):
        """A life-changing reply is kept, and the tag never shows."""
        g, usual = self.g, self.g.ai
        line = f"{main.first_name} and {c['name'].split()[0]} promised to never lose touch again."
        g.ai = lambda r: usual(r) + ("\nCORE_MEMORY: " + line if "CORE_MEMORY" in r["system"] else "")

        def kept():
            path = os.path.join(g.data, "CoreMemories.json")
            text = open(path, encoding="utf-8").read() if os.path.exists(path) else ""
            return self.shown_check()() + ([] if "never lose touch" in text else ["the core memory wasn't kept"])
        self.situation(f"{main.first_name} and {c['name']} share a big moment", [main, c["sim_info"]],
                       lambda: g.phone.send_text(c, "I missed you so much"), kept)
        g.ai = usual

    def everyday(self, main, chosen):
        """Two who are close watch the clouds for an hour: a memory."""
        g = self.g
        for c in chosen:
            other = c["sim_info"]
            if g.moments._is_person(other) and g.core_memories._is_close(main, other):
                break
        else:
            return
        path, were = os.path.join(g.data, "CoreMemories.json"), {s: s.raw.get("here") for s in (main, other)}

        def do():
            for s in were:
                s.raw["here"], s.raw["doing"], s.raw["mood"] = g.world["zone"], ["generic_Stargaze"], "Mood_Fine"
            for _ in range(13):
                g.moments.poll()
                g.pass_game_time(5 / 60)
            for s in were:
                s.raw["doing"] = []
            for _ in range(3):
                g.pass_game_time(0.5)
                g.moments.poll()

        def kept():
            text = open(path, encoding="utf-8").read() if os.path.exists(path) else ""
            return [] if "watched the clouds" in text or "watched the stars" in text else ["no memory was made"]
        self.situation(f"{main.first_name} and {c['name']} cloudgaze together", list(were), do, kept, expect=0)
        for s, here in were.items():
            s.raw["here"] = here

    def other_save(self, main, c):
        """The player loads another save while a reply is on its way."""
        g, real = self.g, self.g.data
        other = real + "_other"

        def switch():
            g.phone.send_text(c, "did you get home ok?")
            g.load_save("Slot_00000002", other)

        def clean():
            wrote = [f for f in os.listdir(other) if "just saw this" in open(os.path.join(other, f), encoding="utf-8").read()]
            return [f"the reply landed in the other save ({', '.join(wrote)})"] if wrote else []
        self.situation(f"{main.first_name} loads another save before {c['name']} answers", [main], switch, clean)
        g.load_save("Slot_00000001", real)
        g.run()

        def group():
            g.phone.send_group_text(three, "movie night?")
            g.load_save("Slot_00000002", other)
        three = self.choose(main)[:3]
        if len(three) == 3:
            self.situation(f"{main.first_name} loads another save during a group text", [main], group, clean)
            g.load_save("Slot_00000001", real)
            self.situation(f"{main.first_name} is back, and texts the group again", [main],
                           lambda: g.phone.send_group_text(three, "still on?"), self.shown_check(), expect=3)

    TILES = ("LlamafoneMessagesInteraction", "LlamafoneTextInteraction", "LlamafoneCallInteraction", "LlamafoneSettingsInteraction",
             "LlamafonePictureInteraction", "LlamafonePhotosInteraction", "LlamafonePostInteraction", "LlamafoneNotificationsInteraction", "LlamafoneDatingInteraction")

    def press_everything(self, main, taps):
        """Open each phone tile and press buttons at random, `taps` times,
        looking for errors and for buttons that do nothing."""
        g = self.g
        for tile in self.TILES:
            if not hasattr(g.phone_ui_interactions, tile):
                continue
            stuck, trail = [], []

            def go():
                for _ in range(taps):
                    if not g.screen:
                        trail[:] = [tile]
                        g.press_tile(tile, main)
                        if not g.screen:
                            if not g.shown:
                                stuck.append("the tile opened nothing")
                            return
                    d = g.screen[-1]
                    count, ok = (len(g.shown), len(g.requests)), random.random() < 0.8
                    row = random.randrange(len(d.rows)) if d.rows and ok else None
                    typed = random.choice(["hello there", "hello there", "7", ""]) if d.inputs else None
                    extra = random.randrange(len(d.extra)) if d.extra and random.random() < 0.4 else None
                    ok = ok and extra is None
                    trail.append(f"{d.title[:40]!r} > " + (d.extra[extra].text if extra is not None else d.cancel if not ok else d.ok + (f" [{d.rows[row].name[:40] or 'a sim'}]" if d.rows else "")
                                                           + (f" [types {typed!r}]" if d.inputs else "")))
                    d.press(ok, row, typed, extra)
                    g.run(30)
                    if ok and (row is not None or typed) and not g.screen and (len(g.shown), len(g.requests)) == count:
                        stuck.append("nothing happened after " + " | ".join(trail[-3:]))
            self.situation(f"{main.first_name} taps around {tile[9:-11]}", [main], go, lambda: sorted(set(stuck))[:5], expect=0)


def one_run(a):
    """In its own process: one code version, one world."""
    sys.path.insert(0, HERE)
    import simgame
    g = simgame.Game(a.world, code=a.code)
    try:
        # Before the features run: they change scores.
        differences = g.differences() if a.part in (None, "0") and not a.code else []
        results = Runner(g, a.sims, a.pick).run(a.part)
        return {"results": results, "missing": simgame.MISSING, "differences": differences,
                "errors": g.world.get("errors") or {}, "world": {"sims": len(g.sims), "version": g.world.get("version")}}
    finally:
        g.close()


def run_all(a, codes):
    """Every part for each code version, a few at a time (separate processes)."""
    with open(os.path.join(a.world, "world.json"), encoding="utf-8") as f:
        owners = len(phone_owners(json.load(f)))
    parts = [p + str(n) for p in ("", "taps") for n in range(owners)]
    with concurrent.futures.ThreadPoolExecutor(max(2, min(4, (os.cpu_count() or 4) - 2))) as pool:
        waiting = [[pool.submit(child, a, code, p) for p in parts if not (code and p.startswith("taps"))] for code in codes]
        out = []
        for futures in waiting:
            done = [f.result() for f in futures]
            whole = done[0]
            for d in done[1:]:
                whole["results"] += d["results"]
                whole["missing"].update(d["missing"])
            out.append(whole)
    return out


def child(a, code=None, part=None):
    with tempfile.TemporaryDirectory() as tmp:
        out = os.path.join(tmp, "out.json")
        cmd = [sys.executable, os.path.abspath(__file__), "--world", a.world, "--sims", str(a.sims), "--out", out]
        cmd += ["--code", code] if code else []
        cmd += ["--pick", a.pick] if a.pick else []
        cmd += ["--part", part] if part else []
        p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        text = p.communicate()[0].decode("utf-8", "replace")
        if p.returncode:
            raise SystemExit("The run stopped:\n" + text[-3000:])
        with open(out, encoding="utf-8") as f:
            return json.load(f)


def compare(old, new):
    """[(situation, diff lines)] for every prompt that changed."""
    then, out = {r["name"]: r for r in old["results"]}, []
    for r in new["results"]:
        if " taps around " in r["name"]:
            continue
        o = then.get(r["name"])
        if o is None:
            out.append((r["name"], ["(only in the new code)"]))
            continue
        lines = []
        for n in range(max(len(o["requests"]), len(r["requests"]))):
            a, b = [(x["requests"][n:n + 1] or [{"system": "", "prompt": ""}])[0] for x in (o, r)]
            for part in ("system", "prompt"):
                lines += [l for l in difflib.unified_diff(a[part].split("\n"), b[part].split("\n"), lineterm="", n=0)
                          if not l.startswith(("---", "+++", "@@"))]
        if lines:
            out.append((r["name"], lines))
    return out


def send(a, results):
    import replay
    import reply_checks
    jobs = [(r["name"], q) for r in results for q in r["requests"] if not q["photo"]]
    size = sum(len(q["system"]) + len(q["prompt"]) for _n, q in jobs) // 4
    print(f"\n{len(jobs)} requests, roughly {size:,} input tokens plus replies. Photos are left out: these have no real picture.")
    if not a.yes:
        print("Nothing sent. Add --yes to send them.")
        return 0
    api, config = replay.mod()
    code, bad = replay.current_templates(), 0
    recs = []
    for name, q in jobs:
        kind, values, tail = replay.match(q["system"], code)
        recs.append({"_kind": kind, "_values": values, "system": q["system"], "provider": config.get_provider(), "max_tokens": q["max_tokens"],
                     "messages": [{"role": "user", "content": q["prompt"]}]})
    with concurrent.futures.ThreadPoolExecutor(4) as pool:
        replies = list(pool.map(lambda r: replay.send(api, config, r, {"model": config.get_model(), "system": r["system"], "messages": r["messages"]}), recs))
    for (name, _q), rec, r in zip(jobs, recs, replies):
        fails, looks = ([r["error"]], []) if "error" in r else reply_checks.check(rec, r["text"])
        bad += bool(fails)
        print(f"\n{'FAIL' if fails else 'ok  '} {name}: {'; '.join(fails + looks)}\n    " + (r.get("text") or "").replace("\n", "\n    "))
    print(f"\n{len(jobs) - bad} of {len(jobs)} replies pass.")
    return 1 if bad else 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for name in ("--world", "--pick", "--against", "--code", "--out", "--part"):
        ap.add_argument(name)
    ap.add_argument("--sims", type=int, default=6)
    ap.add_argument("--show", type=int)
    ap.add_argument("--send", action="store_true")
    ap.add_argument("--yes", action="store_true")
    a = ap.parse_args(argv)
    if not a.world:
        found = sorted(glob.glob(os.path.join(WORLDS, "*", "world.json")))
        if not found:
            print(f"No copies of the game in {WORLDS}. Install llamafone_dev_world.py and play once.")
            return 1
        a.world = os.path.dirname(found[-1])
    if a.out:
        with open(a.out, "w", encoding="utf-8") as f:   # opened first: nothing outside the temporary folder opens later
            json.dump(one_run(a), f)
        return 0
    old = None
    if a.against:
        blob = subprocess.Popen(["git", "-C", ROOT, "archive", a.against, "src", "llamafone.cfg"], stdout=subprocess.PIPE).communicate()[0]
        if not blob:
            print(f"git doesn't know {a.against}")
            return 1
        with tempfile.TemporaryDirectory() as tmp:
            tarfile.open(fileobj=io.BytesIO(blob)).extractall(tmp)
            old, new = run_all(a, [tmp, None])
    else:
        new = run_all(a, [None])[0]
    results = new["results"]
    if a.show:
        for q in results[a.show - 1]["requests"]:
            print(q["system"], "\n\n=====\n\n" + q["prompt"], "\n\n=====\n\n" + q["reply"], "\n")
        return 0
    known = {(r["name"], p) for r in (old or {"results": []})["results"] for p in r["problems"]}
    bad = 0
    for n, r in enumerate(results, 1):
        for p in r["problems"]:
            bad += 1
            print(f"FAIL #{n} {r['name']}: {p}{'  (the old code too)' if (r['name'], p) in known else ''}")
    print(f"{sum(not r['problems'] for r in results)} of {len(results)} situations fine; "
          f"{sum(len(r['requests']) for r in results)} prompts; copy of {new['world']['sims']} sims from v{new['world']['version']}.")
    for d in new["differences"][:20]:
        print("NOT LIKE THE GAME:", d)
    if new["differences"]:
        print(f"{len(new['differences'])} answers differ from the real game, so results that depend on them can't be trusted.")
    if new["errors"]:
        print("Couldn't be copied from the game: " + "; ".join(f"{k} (x{v})" for k, v in sorted(new["errors"].items(), key=lambda x: -x[1])[:12]))
    if new["missing"]:
        print("Asked for but not in the copy: " + ", ".join(sorted(new["missing"])))
    if old:
        changed = compare(old, new)
        print(f"\n{len(changed)} of {len(results)} situations have a different prompt than {a.against}.")
        groups = {}
        for name, lines in changed:
            groups.setdefault("\n".join(lines), []).append(name)
        for text, names in sorted(groups.items(), key=lambda x: -len(x[1]))[:12]:
            print(f"\n== {len(names)} situations, such as: {names[0]}\n" + "\n".join("  " + l[:220] for l in text.split("\n")[:14]))
    if a.send:
        return send(a, results)
    return 1 if bad or new["differences"] else 0


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    sys.exit(main())
