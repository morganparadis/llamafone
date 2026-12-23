import os as _os
_REPO = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
"""Nothing may read the game's save record before the save is loaded. The game
fills the record from outside Python, and an earlier read leaves it blank for
the whole session: no relationships for anyone. This stand-in does the same.
Usage: test_early_save_read.py [another copy of the repo, to test its code]"""
import importlib, re, sys, types

sys.path[:0] = [_REPO + "/tools/dev"]
sys.modules["llamafone_dev_world_test"] = types.ModuleType("x")   # don't start its watcher
import simgame
CODE = _os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else _REPO
fails = []


def chk(label, cond, extra=""):
    print(("PASS " if cond else "FAIL ") + label + ("" if cond else f"  -> {str(extra)[:600]}"))
    if not cond:
        fails.append(label)


class Service:
    """The game's persistence service, with the blank-record behavior."""
    def __init__(self): self.filled, self.broken, self.readers = False, False, []

    def fill(self): self.filled = True

    def _read(self):
        if not self.filled:
            self.broken = True
            self.readers.append(sys._getframe(2).f_code.co_name + " < " + sys._getframe(3).f_code.co_name + " < " + sys._getframe(4).f_code.co_name)

    def get_save_slot_proto_buff(self):
        self._read()
        ok = self.filled and not self.broken
        return types.SimpleNamespace(slot_id=0x1115 if ok else 0, slot_name="My Save" if ok else "",
                                     preferred_manual_slot_id=0x1115 if ok else 0, HasField=lambda n: ok)

    def get_save_slot_proto_guid(self):
        self._read()
        return 1

    def get_zone_proto_buff(self, z):
        self._read()
        return types.SimpleNamespace(name="Home")


E_ = lambda t, v=1: {"text": t, "value": v}
SIM = {"id": 1, "first_name": "Ada", "last_name": "Bright", "household_id": 100, "zone_id": 9, "is_dead": False, "is_ghost": False, "is_pregnant": False,
       "spouse_sim_id": None, "is_human": True, "is_male": False, "is_female": True, "age_progress": 3.5, "allow_fame": True, "age": E_("Age.ADULT", 32),
       "gender": E_("Gender.FEMALE", 8192), "species": E_("Species.HUMAN"), "death_type": None, "has_household": True, "here": 9, "mood": "Mood_Happy",
       "buffs": [], "fame": 0, "aspiration": None, "personality_traits": [], "traits": [], "skills": [], "careers": [],
       "family": {"mother": None, "father": None, "children": []}, "relationships": {}}
WORLD = {"format": 1, "version": "test", "now": {"ticks": 10 ** 10}, "active_household": 100, "active_sim": 1, "zone": 9, "lot_name": "Home", "sims": {"1": SIM},
         "households": {"100": {"name": "Bright", "home_zone_id": 9, "hidden": False, "funds": 5, "sims": [1]}}, "zones": {"9": {"region": "Region_Willowcreek", "lot": "Home"}},
         "weather": None, "season": None, "clubs": [], "travel_group": None, "calendar": []}

g = simgame.Game(WORLD, code=CODE)
sid = importlib.reload(g.save_id)   # the real save lookup, not the simulator's fixed answer
import services
zone = services.current_zone()
created = []


def new_process():
    """The game just started: no service yet, and no save loaded."""
    created[:] = []
    services._persistence_service = None

    def get():
        if services._persistence_service is None:
            services._persistence_service = Service()
            created.append(1)
        return services._persistence_service
    services.get_persistence_service = get
    services.current_zone = lambda: None


import llamafone_dev_world as capture
M = lambda name: importlib.import_module("llamafone." + name)
EARLY = {"trip check, every minute": M("trips").poll_once, "birth check": M("births")._watch_once, "birth report": M("births").watch_report,
         "core memories, every minute": M("core_memories").sync, "which save is it": sid.get_current_save_id, "data folder": sid.data_dir,
         "why it's off": sid.dormant_reason, "save's name": sid._get_current_slot_name, "photo session": M("photos").session,
         "auto events": M("auto_events")._active_game_reason, "situation snapshot": M("past_events")._snapshot_active_situations,
         "lot name": lambda: M("trips")._lot_name(9), "event place": lambda: M("past_events")._lot_name(9) if hasattr(M("past_events"), "_lot_name") else None,
         "journal": M("journal").get_recent_interactions if hasattr(M("journal"), "get_recent_interactions") else lambda: None,
         "milestone scan": M("milestones").scan_and_record, "social resume": M("social").resume_pending,
         "test-copy script": lambda: capture.capture("test", force=True)}

for name, fn in EARLY.items():
    new_process()
    try:
        fn()
    except Exception as e:
        print("     ({} raised {}: {})".format(name, type(e).__name__, e))
    svc = services.get_persistence_service()
    svc.fill()
    services.current_zone = lambda: zone
    chk("before a save is loaded: " + name, not svc.broken and sid.get_current_save_id() == "Slot_00001115", svc.readers)

# Everything together, as at a long wait on the main menu, without even creating the service
new_process()
for fn in EARLY.values():
    try:
        fn()
    except Exception:
        pass
chk("nothing creates the game's save service early", not created)

# Once a save is loaded, travel (no zone for a moment) must not lose the save
new_process()
svc = services.get_persistence_service(); svc.fill(); services.current_zone = lambda: zone
first = sid.get_current_save_id()
services.current_zone = lambda: None
chk("travel: still the same save", (first, sid.get_current_save_id()) == ("Slot_00001115",) * 2, sid.get_current_save_id())

# Back to the main menu, then another load: a new service, so wait again
new_process()
chk("main menu again: nothing read", sid.get_current_save_id() is None and not created)

# Every read goes through the one guarded place
bad = []
for f in _os.listdir(CODE + "/src/llamafone"):
    if f.endswith(".py"):
        t = open(CODE + "/src/llamafone/" + f, encoding="utf-8").read()
        code = re.sub(r'""".*?"""', "", t, flags=re.S)
        n = len(re.findall(r"(?<!# )services\.get_persistence_service\(", code)) + len(re.findall(r"\.get_save_game_data_proto\(", code))
        if n > (1 if f == "save_id.py" else 0):
            bad.append((f, n))
chk("only save_id._persistence() asks for the save service", not bad, bad)
g.close()
print("RESULT:", "ALL PASS" if not fails else f"{len(fails)} FAIL: {fails}")
sys.exit(1 if fails else 0)
