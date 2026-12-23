import os as _os
_REPO = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
"""The stand-in game: a made-up world is rebuilt, copied again by the in-game
capture script, and has to come out the same; real files can't be touched;
and the feature run finds nothing wrong, but does notice planted faults."""
import json, os, shutil, sys, tempfile, types

sys.path[:0] = [_REPO + "/tools/dev", _REPO + "/src"]
sys.modules["llamafone_dev_world_test"] = types.ModuleType("x")   # don't start its watcher
outside = tempfile.mkdtemp()
decoy = outside + "/llamafone.cfg"
open(decoy, "w").write("untouched")
import llamafone_dev_world as capture
import simgame, simtest
fails = []


def chk(label, cond, extra=""):
    print(("PASS " if cond else "FAIL ") + label + ("" if cond else f"  -> {str(extra)[:900]}"))
    if not cond:
        fails.append(label)


E = lambda t, v=1: {"text": t, "value": v}
DAY = 1500 * 60 * 24


def sim(i, first, last, hh, age="YOUNGADULT", male=False, **k):
    d = {"id": i, "first_name": first, "last_name": last, "household_id": hh, "zone_id": 0, "is_dead": False, "is_ghost": False,
         "is_pregnant": False, "spouse_sim_id": None, "is_human": True, "is_male": male, "is_female": not male, "age_progress": 3.5,
         "allow_fame": True, "age": E("Age." + age, 16), "gender": E("Gender.MALE" if male else "Gender.FEMALE", 4096), "species": E("1"),
         "death_type": None, "has_household": hh == 100, "here": None, "mood": "Mood_Happy", "buffs": [], "fame": 0, "aspiration": "aspiration_Track_Love_B",
         "personality_traits": [["trait_Cheerful", 0, "TraitType.PERSONALITY"]], "traits": [["trait_Cheerful", 0, "TraitType.PERSONALITY"]], "skills": [["statistic_Skill_AdultMajor_Guitar", 4]],
         "careers": [], "family": {"mother": None, "father": None, "children": []}, "relationships": {}}
    d.update(k)
    return d


S = [sim(1, "Ada", "Bright", 100, spouse_sim_id=2, here=9, careers=[{"class": "career_Adult_Astronaut", "title_hash": None, "guid64": 5, "level": 3,
                                                                      "currently_at_work": False, "is_work_time": True}]),
     sim(2, "Ben", "Bright", 100, male=True, spouse_sim_id=1), sim(3, "Cleo", "Bright", 100, "TODDLER", family={"mother": 1, "father": 2, "children": []}),
     sim(4, "Dot", "Field", 200, "ELDER", family={"mother": None, "father": None, "children": [1]}), sim(5, "Eli", "Stone", 300, male=True),
     sim(6, "Fay", "Stone", 300, is_pregnant=True, pregnancy={"partner": 5, "state_buffs": [], "progress": 0.0, "visibility": "hidden"}),
     sim(7, "Gus", "Moor", 400, male=True), sim(8, "Hal", "Gone", 400, male=True, is_ghost=True, death_type=E("DeathType.FIRE", 2))]
S[0]["family"] = {"mother": 4, "father": None, "children": [3]}
S[1]["family"]["children"] = [3]
SIMS = {str(s["id"]): s for s in S}


def know(a, b, friends, romance=0, *bits):
    for x, y in ((a, b), (b, a)):
        SIMS[str(x)]["relationships"][str(y)] = {"bits": list(bits), "tracks": [["LTR_Friendship_Main", friends], ["LTR_Romance_Main", romance]], "score": friends}


know(1, 2, 90, 80, "romantic-Married"); know(1, 3, 60, 0, "family_parent"); know(2, 3, 50); know(1, 4, 70); know(2, 4, 30)
know(1, 5, 40, 0, "friendship-friend"); know(1, 6, 55, 0, "friendship-good_friends"); know(2, 5, -45, 0, "friendship-despised"); know(1, 8, 35); know(2, 7, 20, 50, "friendship-friend", "romantic-Dating")
NOW = 100 * DAY + 10 * 90000
SIMS["1"]["relationships"]["5"]["bits"].append("sentimentBit_Actor_FuriousAt_Target_LT_generic")      # Eli is furious with Ada
WORLD = {"format": 1, "version": "test", "now": {"ticks": NOW}, "active_household": 100, "active_sim": 1, "zone": 9, "lot_name": "Bright House", "sims": SIMS,
         "households": {str(h): {"name": n, "home_zone_id": z, "hidden": False, "funds": 500, "sims": [s["id"] for s in S if s["household_id"] == h]}
                        for h, n, z in ((100, "Bright", 9), (200, "Field", 10), (300, "Stone", 11), (400, "Moor", 12))},
         "zones": {"9": {"region": "Region_Willowcreek", "lot": "Bright House"}, "10": {"region": "Region_Willowcreek", "lot": "Field"},
                   "11": {"region": "Region_Oasissprings", "lot": "Stone"}, "12": {"region": "Region_Newcrest", "lot": "Moor"}},
         "weather": {"types": ["WeatherType.COOL"], "trans": {"1000": {"start_value": 0.4, "end_value": 0.4, "start_time": NOW - 10, "end_time": NOW + 10}}},
         "season": {"season": E("SeasonType.WINTER", 3), "start": NOW - DAY, "length": 7 * DAY}, "clubs": [{"name": "Book Club", "members": [1, 5]}],
         "travel_group": None, "calendar": [{"name": "Dinner Party", "classes": ["PartyNode", "object"], "start": NOW + DAY, "end": NOW + DAY + 9000, "honored": [], "sims": [1, 5]}]}

g = simgame.Game(WORLD)
ctx, ada, ben = g.sim_context, g.sim("Ada Bright"), g.sim("Ben Bright")

# --- 1. It behaves like the game ---
chk("weather, season, world", (ctx.get_current_weather(), ctx.get_current_season(), ctx.get_current_world()) == ("raining, cool", "Winter", "Willowcreek"), ctx.get_current_weather())
chk("family, from the genealogy", g.phone._get_family_relationship(g.sim("Dot Field"), {}, recipient=ada) == "Mother")
kid = g.phone._get_family_relationship
cleo = g.sim("Cleo Bright")
chk("married now beats the tree", kid(ben, {}, recipient=ada) == "Husband" and kid(ada, {}, recipient=ben) == "Wife")
chk("grandparent, both ways", (kid(g.sim("Dot Field"), {}, recipient=cleo), kid(cleo, {}, recipient=g.sim("Dot Field"))) == ("Grandmother", "Granddaughter"))
chk("in-law through the current spouse", kid(g.sim("Dot Field"), {}, recipient=ben) == "Mother-in-law")
_ages = cleo.age, ada.age
cleo.age, ada.age = ada.age, cleo.age
chk("a child who's older than their parent is still the child", (kid(cleo, {}, recipient=ada), kid(ada, {}, recipient=cleo)) == ("Daughter", "Mother"), (kid(cleo, {}, recipient=ada), kid(ada, {}, recipient=cleo)))
cleo.age, ada.age = _ages
fay, bits = g.sim("Fay Stone"), lambda *n: [simgame._named(x) for x in n]
for b, want in (("sentimentBit_Actor_AdoringTo_Target_LT_ChildhoodSentiment_GrownUpsCool", None), ("sentimentBit_Actor_EnamoredBy_Target_LT_Family_InLaw", None),
                ("relbit_Pregnancy_Birthparent", None), ("family_Target_IsSonOrDaughterOf_Actor", "Daughter"), ("familyRelationshipBitsAcquired_Target_IsChildOf_Actor_NeutralRel_LowAuth", "Daughter"),
                ("family_Target_IsStepchildOf_Actor", "Daughter"), ("family_Target_IsCousinOf_Actor", "Cousin"), ("family_Target_IsParentInLawOf_Actor", "Mother-in-law"), ("romantic-Married", "Wife")):
    _was, fay.age = fay.age, simgame.Enum({"text": "Age.CHILD", "value": 4})
    _tr, ada.relationship_tracker = ada.relationship_tracker, types.SimpleNamespace(get_all_bits=lambda _i, b=b: bits("friendship-good_friends", b))
    got_ = kid(fay, {}, recipient=ada)
    fay.age, ada.relationship_tracker = _was, _tr
    chk(f"family or not: {b}", got_ == want, got_)
chk("work", ctx.get_sim_work_status(ada) == "scheduled for work right now", ctx.get_sim_work_status(ada))
chk("contacts have scores", {c["name"]: c["friendship"] for c in g.contacts(ada)}.get("Eli Stone") == 40, g.contacts(ada))
again = json.loads(json.dumps(capture.Capture().world()))
by_name = {c["name"]: c for c in g.contacts(ada)}
chk("romance is read, and only where there is some", (by_name["Ben Bright"]["romance"], by_name["Eli Stone"]["romance"]) == (80, 0), by_name)
chk("a married couple's status", "Married" in by_name["Ben Bright"]["status"], by_name["Ben Bright"])
gus = {c["name"]: c for c in g.contacts(ben)}["Gus Moor"]
said = g.phone._describe_relationship(gus, recipient=ben)
chk("a dating couple: status and feelings reach the prompt", "Dating" in gus["status"] and "Romantic feelings: strong romantic attraction" in said, said)
st = {c["name"]: c for c in g.contacts(ada)}["Eli Stone"]["status"], {c["name"]: c for c in g.contacts(g.sim("Eli Stone"))}["Ada Bright"]["status"]
import llamafone.messages as _msgs
chk("work hours are background", "background only" in g.phone._describe_relationship({c["name"]: c for c in g.contacts(ben)}["Ada Bright"], recipient=ben))
_eli = g.sim("Eli Stone")
_i = _msgs.sending(ada.sim_id, _eli.sim_id, "Eli Stone", "on my way!")
_t = _msgs.direct_thread(ada, _eli.sim_id)
chk("a text shows in Messages before its reply", _t is not None and _t["messages"][-1][1:] == ("Ada", "on my way!"), _t)
_msgs.sent(_i); _t = _msgs.direct_thread(ada, _eli.sim_id)
chk("...once: the journal has it from then on", _t is None or "on my way!" not in str(_t["messages"]), _t)
chk("a feeling is told the right way around: the game files it under who it's about", "They feel Furious" in st[0] and "You feel Furious" not in st[0]
    and "Furious" not in st[1], st)
L = g.phone._romance_label
chk("a slightly negative score isn't an ex; a clearly bad one is", L(-6) is None and "post-breakup" in L(-20) and "bitter" in L(-60), [L(-6), L(-20), L(-60)])
c = dict(by_name["Fay Stone"], romance=-6); d = dict(c, romance=-40)
says = [("former OR strained" in g.phone._describe_relationship(x, recipient=ada)) for x in (c, d)]
chk("the 'former romance' note follows the same line", says == [False, True], says)
chk("captures without errors", again["errors"] == {}, again["errors"])
bad = []
for part in ("active_household", "active_sim", "zone", "lot_name", "households", "zones", "weather", "season", "clubs", "travel_group", "calendar"):
    if again[part] != WORLD[part]:
        bad.append((part, again[part]))
for i, s in SIMS.items():
    bad += [(i, k, again["sims"][i].get(k), v) for k, v in s.items() if again["sims"][i].get(k) != v]
chk("a copy of the rebuilt world is the same world", not bad, bad[:4])
chk("the mod answers the same questions the same way", (g.world.update(answers=again["answers"]), g.differences())[1] == [] and len(again["answers"]["pairs"]) >= 9, again["answers"])
g.world["answers"] = json.loads(json.dumps(again["answers"])); g.world["answers"]["season"] = "Summer"
chk("a wrong answer is noticed", g.differences() == ["season: game 'Summer', here 'Winter'"], g.differences())

ada.relationship_tracker.add_relationship_score(5, 7, types.SimpleNamespace(__name__="LTR_Friendship_Main"))
chk("the mod's own changes to a relationship count, both ways", [g.sims[a].relationship_tracker.get_relationship_score(b) for a, b in ((1, 5), (5, 1))] == [47, 47])

# --- 2. It can't touch real files ---
for label, fn in (("write", lambda: open(decoy, "a")), ("delete", lambda: os.remove(decoy)), ("replace", lambda: os.replace(g.mods + "/llamafone.cfg", decoy)),
                  ("copy over", lambda: shutil.copy(g.mods + "/llamafone.cfg", decoy)), ("run a program", lambda: __import__("subprocess").run(["cmd"]))):
    try:
        fn(); chk("blocked: " + label, False)
    except simgame.RealFileTouched:
        chk("blocked: " + label, True)
chk("the file outside is untouched", open(decoy).read() == "untouched")
chk("settings and the debug prompt go to the temporary Mods folder", g.config._find_config_file().startswith(g.home) and g.api_client._last_prompt_path().startswith(g.home))

# --- 3. The feature run ---
r = simtest.Runner(g, 3)
res = r.run("0")
names = [x["name"] for x in res]
chk("every feature is tried", all(any(w in n for n in names) for w in ("texts Ada", "Ada answers", "calls Ada", "Ada texts", "Ada calls", "a group", "(public)", "sees it", "posts a photo", "big moment", "another save")), names)
wrong = [(x["name"], x["problems"]) for x in res if x["problems"]]
chk("nothing wrong, including replies that arrive after loading another save", not wrong and sum("another save" in n for n in names) >= 1, wrong)
got = []
g.api_client.call_ai_async([{"role": "user", "content": "x"}], callback=lambda t, e: got.append(t))
g.save_id.get_current_save_id, g.save_id._last_handled_save_id = (lambda: "Slot_00000009"), "Slot_00000009"   # what Save As does
g.run()
chk("Save As isn't a switch: the reply still arrives", len(got) == 1)
g.load_save("Slot_00000001", g.data); g.run()
r.TILES = ("LlamafoneMessagesInteraction", "LlamafoneSettingsInteraction")
r.results = []; r.press_everything(ada, 40)
chk("pressing buttons", len(r.results) == 2 and not any(x["problems"] for x in r.results), [(x["name"], x["problems"]) for x in r.results])

# --- 4. Planted faults are caught ---
eli = g.contact(ada, g.sim("Eli Stone"))


def fault(label, words, do, ai=None, people=()):
    usual, g.ai = g.ai, ai or g.ai
    r.results = []; r.situation(label, list(people), do); g.ai = usual
    chk("caught: " + label, words in "; ".join(r.results[0]["problems"]), r.results[0]["problems"])


ask = lambda text: g.api_client.call_ai_async([{"role": "user", "content": text}], system="s", callback=lambda t, e: None)
fault("a crash in the background", "crashed in the background: ZeroDivisionError", lambda: (ask("hi"), g.threading.Timer(5, lambda: 1 / 0).start()))
fault("an unfilled blank", "wasn't filled in: {name}", lambda: ask("hello {name}"))
fault("an empty value", "empty or raw value", lambda: ask("Career: None\nx"))
fault("an internal name", "internal game name: trait_Foo", lambda: ask("likes trait_Foo"))
fault("a secret pregnancy", "Fay is pregnant before anyone knows", lambda: ask("Fay just found out she's pregnant"), people=[g.sim("Fay Stone")])
fault("no request", "0 AI requests", lambda: None)
chk("a changed prompt shows up in a comparison", simtest.compare({"results": [{"name": "a", "requests": [{"system": "x", "prompt": "one\ntwo"}]}]},
    {"results": [{"name": "a", "requests": [{"system": "x", "prompt": "one\n2"}]}]}) == [("a", ["-two", "+2"])])
g.close()
print("RESULT: ALL PASS" if not fails else f"RESULT: {len(fails)} FAIL: {fails}")
