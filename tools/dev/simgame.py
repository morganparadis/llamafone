"""Dev-only: a stand-in for the game, rebuilt from a copy made by
llamafone_dev_world.py. The mod's real code runs on it: contact lists,
prompts, replies, journal, posts, timers. No game, and no AI unless asked.

    game = simgame.Game("…/worlds/2026-12-23_190000")      # or a dict, for tests
    game.phone.generate_text_for(game.sim("Fran Hansen"), game.contact(...))
    game.run()                # lets threads and timers finish, on a fake clock
    game.shown, game.requests # what popped up; what went to the AI

One world per process (the mod's modules are loaded once). Everything the
mod writes goes to a temporary copy; the real save is never touched.

Can't stand in for: how pop-ups and menus look, clicking through them, the
camera, or whether a game patch renamed something.
"""
import builtins
import copy
import heapq
import itertools
import json
import os
import random
import re
import shutil
import sys
import tempfile
import threading
import time
import types

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
TICKS_PER_MINUTE = 1500
MISSING = {}   # what the mod asked the game for that the copy doesn't have


def _missing(what):
    MISSING[what] = MISSING.get(what, 0) + 1


class RealFileTouched(BaseException):
    """Not an Exception, so none of the mod's own handlers can swallow it."""


def fence(home):
    """From here on, this process can only write inside `home`. The mod finds
    the Mods folder through the Windows registry, not just the home folder:
    without this, pressing buttons in a test changed the real llamafone.cfg."""
    home = os.path.normcase(os.path.realpath(home)) + os.sep

    def check(path):
        if isinstance(path, int):
            return
        p = os.path.normcase(os.path.realpath(os.fspath(path)))
        if not (p + os.sep).startswith(home):
            raise RealFileTouched(f"the mod tried to change a real file: {p}")
    real_open, real_os_open = builtins.open, os.open

    def safe_open(file, mode="r", *a, **k):
        if set(mode) & set("wax+"):
            check(file)
        return real_open(file, mode, *a, **k)

    def safe_os_open(path, flags, *a, **k):
        if flags & (os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND):
            check(path)
        return real_os_open(path, flags, *a, **k)
    import io
    builtins.open = io.open = safe_open
    os.open = safe_os_open

    def guard(name, both=False):
        real = getattr(os, name)

        def safe(path, *a, **k):
            check(path)
            if both and a:
                check(a[0])
            for wait in (0.05, 0.2, 0.5):   # Windows locks new files for a moment (virus scan)
                try:
                    return real(path, *a, **k)
                except PermissionError:
                    time.sleep(wait)
            return real(path, *a, **k)
        setattr(os, name, safe)
    for name in ("remove", "unlink", "rmdir", "mkdir", "makedirs", "utime", "chmod"):
        guard(name)
    for name in ("replace", "rename"):
        guard(name, both=True)
    import subprocess

    def refuse(*a, **k):
        raise RealFileTouched("the mod tried to start another program")
    subprocess.run = refuse
    if hasattr(os, "startfile"):
        os.startfile = refuse


class Thing:
    """A game object. Asking for something the copy doesn't have acts as if
    the game didn't have it either, and is reported in MISSING."""
    _known_absent = ()

    def __init__(self, _kind, **k):
        self.__dict__.update(k, _kind=_kind)

    def __getattr__(self, name):
        if not name.startswith("__") and name not in type(self)._known_absent:
            _missing(f"{self.__dict__.get('_kind', type(self).__name__)}.{name}")
        raise AttributeError(name)


class Span:
    def __init__(self, t): self.t = int(t)
    def in_ticks(self): return self.t
    def in_minutes(self): return self.t / TICKS_PER_MINUTE
    def in_hours(self): return self.in_minutes() / 60
    def in_days(self): return self.in_hours() / 24


class Time:
    def __init__(self, t): self.t = int(t)
    def absolute_ticks(self): return self.t
    def absolute_minutes(self): return self.t / TICKS_PER_MINUTE
    def absolute_hours(self): return self.absolute_minutes() / 60
    def absolute_days(self): return self.absolute_hours() / 24
    def hour(self): return int(self.absolute_hours() % 24)
    def minute(self): return int(self.absolute_minutes() % 60)
    def day(self): return int(self.absolute_days() % 7)
    def week(self): return int(self.absolute_days() // 7)
    def __sub__(self, o): return Span(self.t - o.t) if isinstance(o, Time) else Time(self.t - o.t)
    def __add__(self, o): return Time(self.t + o.t)
    def __lt__(self, o): return self.t < o.t
    def __le__(self, o): return self.t <= o.t
    def __gt__(self, o): return self.t > o.t
    def __ge__(self, o): return self.t >= o.t
    def __eq__(self, o): return isinstance(o, Time) and self.t == o.t
    def __hash__(self): return hash(self.t)
    def __repr__(self): return f"DateAndTime({self.t})"


class Enum:
    def __init__(self, d): self.text, self.value = d["text"], d["value"]
    name = property(lambda s: s.text.split(".")[-1])
    def __str__(self): return self.text
    def __int__(self): return int(self.value or 0)
    def __eq__(self, o): return str(o) == self.text or (isinstance(o, int) and o == self.value)
    def __hash__(self): return hash(self.text)
    def __bool__(self): return bool(self.value) if self.value is not None else True


def _named(name, **k):
    """A game tuning class: only its name matters."""
    return type(str(name), (), k)


class Relationships:
    def __init__(self, owner, data):
        self.owner = owner
        self.data = data if data is not None else {}
        self.writes = []

    def target_sim_gen(self): return iter([int(t) for t in list(self.data)])

    def get_all_bits(self, tid): return [_named(b) for b in self.data.get(str(tid), {}).get("bits", ())]

    # Only what the game's own RelationshipTracker has: no find_relationship,
    # no relationships / _relationships dict.
    def relationship_tracks_gen(self, tid, track_type=None):
        return iter([_named(n, get_value=lambda s, v=v: v)() for n, v in self.data.get(str(tid), {}).get("tracks", ())])

    def get_relationship_score(self, tid, track=None):
        row = self.data.get(str(tid), {})
        if track is None:
            return row.get("score") or 0
        return next((v for n, v in row.get("tracks", ()) if n == track.__name__), 0)

    def check_and_track_relationship(self, tid):
        self.data.setdefault(str(tid), {"bits": [], "tracks": [], "score": 0})
        self.writes.append((int(tid), "created", 0))

    def add_relationship_score(self, tid, delta, track=None):
        """Both sides move, as in the game."""
        name = getattr(track, "__name__", None) or "LTR_Friendship_Main"
        self.writes.append((int(tid), name, delta))
        other = self.owner.game.sims.get(int(tid))
        for tracker, t in ((self, tid), (other and other.relationship_tracker, self.owner.sim_id)):
            if tracker is None:
                continue
            row = tracker.data.setdefault(str(t), {"bits": [], "tracks": [], "score": 0})
            for pair in row["tracks"]:
                if pair[0] == name:
                    pair[1] = max(-100, min(100, pair[1] + delta))
                    break
            else:
                row["tracks"].append([name, delta])
            if "friendship" in name.lower():
                row["score"] = (row.get("score") or 0) + delta


class Sim(Thing):
    def __init__(self, game, d):
        from llamafone_dev_world import ENUMS, PLAIN
        type(self)._known_absent = set(PLAIN) | set(ENUMS)
        k = {a: d[a] for a in PLAIN if a in d}
        k.update({a: Enum(d[a]) if d[a] else None for a in ENUMS if a in d})
        super().__init__("sim", game=game, raw=d, sim_id=d["id"], id=d["id"], **k)
        name = f"{d.get('first_name', '')} {d.get('last_name', '')}".strip()
        self.full_name = name

        def trait(row):
            return _named(row[0], display_name=types.SimpleNamespace(_string_id=row[1]), trait_type=row[2] if len(row) > 2 else None)
        equipped = [trait(t) for t in d.get("traits", ())]
        self.sim_info = self
        self.trait_tracker = types.SimpleNamespace(personality_traits=[trait(t) for t in d.get("personality_traits", ())],
                                                   equipped_traits=equipped, _equipped_traits=equipped)
        careers = {}
        for n, c in enumerate(d.get("careers", ())):
            obj = type(c["class"], (Thing,), {"_known_absent": {"level", "_level", "user_level", "current_level", "guid64",
                                                                 "get_career_name", "current_track_tuning"}})("career")
            obj.__dict__.update({a: v for a, v in c.items() if a not in ("class", "title_hash") and v is not None})
            obj.current_level_tuning = types.SimpleNamespace(get_title=lambda _s, h=c.get("title_hash"): types.SimpleNamespace(hash=h or 0))
            careers[n] = obj
        self.career_tracker = types.SimpleNamespace(careers=careers, _careers=careers)
        skills = [_named(n, get_user_value=lambda s, v=v: v, get_value=lambda s, v=v: v)() for n, v in d.get("skills", ())]
        self.all_skills = lambda: iter(skills)
        self.statistic_tracker = types.SimpleNamespace(_statistics=dict(enumerate(skills)))
        self.primary_aspiration = _named(d["aspiration"]) if d.get("aspiration") else None
        fam = d.get("family") or {}
        self.genealogy = types.SimpleNamespace(
            get_parent_sim_ids_gen=lambda: iter([i for i in (fam.get("mother"), fam.get("father")) if i]),
            get_children_sim_ids_gen=lambda: iter(fam.get("children") or ()))
        self.relationship_tracker = None if d.get("relationships", {}) is None else Relationships(self, d.get("relationships"))
        self.pregnancy_tracker = types.SimpleNamespace(
            get_partner_id=lambda: (d.get("pregnancy") or {}).get("partner"),
            get_partner=lambda: game.sims.get((d.get("pregnancy") or {}).get("partner")))
        self.get_mood = lambda: _named(d["mood"]) if d.get("mood") else None
        self.get_active_buff_types = lambda: [_named(b) for b in d.get("buffs") or ()]
        self.get_sim_instance = lambda **_k: None if not d.get("here") else types.SimpleNamespace(
            zone_id=d["here"], is_sim=True, position=types.SimpleNamespace(x=0, y=0, z=0),
            si_state=[_named(n)() for n in d.get("doing") or ()], sim_info=self, sim_id=self.sim_id, inventory_component=[],
            _phone_affordances=tuple(type(n, (), {}) for n in ("photography_TakeSelfie_CellPhone", "photography_TakePhoto_CellPhone")),
            push_super_affordance=lambda action, target, context: self._snap())

    def _snap(self):
        """The camera: one photo, taken at once, not yet in any save file."""
        ph = self.game.photos
        ph._new.setdefault((ph._load_number(), self.sim_id), []).append("%016x" % random.getrandbits(62))
        self.game.social._timer(1.5, lambda: ph._offer(self))
        return True

    @property
    def household(self):
        return self.game.households.get(self.household_id) if self.raw.get("has_household", True) else None


class Dialog:
    """Every pop-up, menu, and text box. show_dialog() puts it on
    game.screen; press() answers it as the player would."""
    game = None

    def __init__(self, owner, **k):
        self.owner, self.k, self.rows, self.listeners = owner, k, [], []
        self.text_input_responses, self.picked_results, self.accepted, self.inputs = {}, (), None, []
        self.extra, self.response = (), None

    @classmethod
    def TunableFactory(cls):
        return types.SimpleNamespace(default=lambda owner, **k: cls(owner, **k))

    def _say(self, key):
        v = self.k.get(key)
        return str(v() if callable(v) else v or "")

    title, text = property(lambda s: s._say("title")), property(lambda s: s._say("text"))
    ok, cancel = property(lambda s: s._say("text_ok")), property(lambda s: s._say("text_cancel"))

    def set_responses(self, responses): self.extra = tuple(responses)
    def add_row(self, row): self.rows.append(row)
    def add_listener(self, fn): self.listeners.append(fn)
    def on_text_input(self, text_input_name='', text_input=''): return True

    def build_msg(self, text_input_overrides=None, additional_tokens=(), **k):
        def add():
            self.inputs.append(types.SimpleNamespace(initial_value=""))
            return self.inputs[-1]
        return types.SimpleNamespace(text_input=types.SimpleNamespace(add=add))

    def show_dialog(self, **k):
        self.inputs = []
        self.build_msg()
        ids = [r.option_id for r in self.rows]
        if len(set(ids)) != len(ids):
            self.game.crashes.append(f"menu {self.title!r}: two rows share an id")
        self.game.shown.append({"title": self.title, "text": self.text})
        if self.buttons:
            self.game.screen.append(self)

    buttons = True

    def press(self, ok=True, row=None, text=None, extra=None):
        """OK (with a row picked or something typed), Cancel, or `extra`:
        the number of an extra button."""
        self.game.screen.remove(self)
        self.accepted = ok = ok and extra is None
        self.response = self.extra[extra].id if extra is not None else None
        if ok and row is not None:
            self.picked_results = (self.rows[row].option_id,)
        if ok and self.inputs:
            self.on_text_input(self.inputs[0].text_input_name, self.inputs[0].initial_value if text is None else text)
        for fn in list(self.listeners):
            fn(self)


class _Response:
    """An extra button on a pop-up."""
    UiDialogUiRequest = types.SimpleNamespace(NO_REQUEST=0)

    def __init__(self, dialog_response_id=0, text=None, ui_request=0):
        self.id, self.text = dialog_response_id, str(text())


class _Notification(Dialog):
    buttons = False


class _Row:
    def __init__(self, sim_id=None, option_id=0, name="", row_description="", is_enable=True, **k):
        self.sim_id, self.option_id, self.name, self.row_description, self.is_enable = sim_id, option_id, str(name), str(row_description), is_enable
        self.k = k


class _Interaction:
    """SuperInteraction: enough to press a phone tile."""
    def __init__(self, sim): self.sim = sim

    def _run_interaction_gen(self, timeline):
        return True
        yield


class _Imports:
    """Game modules nobody stood in for: note them, then let the import fail."""
    names = ("sims4", "sims", "world", "relationships", "interactions", "distributor", "ui", "careers", "event_testing",
             "drama_scheduler", "crafting", "objects", "clock", "zone", "buffs", "situations", "server", "protocolbuffers")

    @classmethod
    def find_spec(cls, name, path=None, target=None):
        if name.split(".")[0] in cls.names:
            _missing("import " + name)
        return None


class Game:
    def __init__(self, world, code=None, data=None, ai=None, cfg=None):
        if "llamafone" in sys.modules:
            raise RuntimeError("one world per process")
        if isinstance(world, str):
            with open(os.path.join(world, "world.json"), encoding="utf-8") as f:
                data, world = data or os.path.join(world, "data"), json.load(f)
        self.world = copy.deepcopy(world)
        self.ticks = self.world["now"]["ticks"]
        self.shown, self.requests, self.moods, self.crashes = [], [], [], []
        self.screen = Dialog.game_screen = []
        Dialog.game = self
        self._queue, self._n = [], itertools.count()
        self._clock = self._start = time.time()
        self.ai = ai or default_ai
        self.home = tempfile.mkdtemp(prefix="simgame_")
        os.makedirs(os.path.join(self.home, "Documents"))
        os.environ["USERPROFILE"] = os.environ["HOME"] = self.home
        sys.dont_write_bytecode = True
        self.mods = os.path.join(self.home, "Documents", "Electronic Arts", "The Sims 4", "Mods")
        os.makedirs(self.mods)
        shutil.copy(cfg or os.path.join(code or ROOT, "llamafone.cfg"), os.path.join(self.mods, "llamafone.cfg"))
        self.log_path = os.path.join(self.home, "Documents", "Llamafone_Log.txt")
        self.data = os.path.join(self.home, "Documents", "Electronic Arts", "The Sims 4", "saves", "Llamafone", "Slot_00000001")
        if data and os.path.isdir(data):
            shutil.copytree(data, self.data)
        else:
            os.makedirs(self.data)
        fence(self.home)
        self._fake_threads()
        self._fake_game()
        self._load_mod(os.path.join(code or ROOT, "src", "llamafone"))

    # --- time -------------------------------------------------------------
    def _fake_threads(self):
        game = self

        class Timer:
            daemon, name = True, "timer"

            def __init__(self, delay, fn, args=None, kwargs=None):
                self.delay, self.fn, self.args, self.kwargs, self.off, self.done = delay, fn, args or (), kwargs or {}, False, False

            def start(self): heapq.heappush(game._queue, (game._clock + max(0, self.delay), next(game._n), self))
            def cancel(self): self.off = True
            def is_alive(self): return not self.off and not self.done
            def join(self, timeout=None): game.run(0)
            def setDaemon(self, v): pass

        class Thread(Timer):
            def __init__(self, group=None, target=None, name=None, args=(), kwargs=None, daemon=None):
                Timer.__init__(self, 0, target, args, kwargs)
        fake = types.ModuleType("threading")
        fake.__dict__.update({k: v for k, v in vars(threading).items() if not k.startswith("__")})
        fake.Timer, fake.Thread = Timer, Thread
        self.threading = fake

    def run(self, seconds=3600.0):
        """Let real time pass: runs what the mod started or scheduled, in order."""
        until, count = self._clock + seconds, 0
        while self._queue and self._queue[0][0] <= until:
            when, _n, job = heapq.heappop(self._queue)
            self._clock = max(self._clock, when)
            if job.off:
                continue
            job.done, count = True, count + 1
            if count > 5000:
                self.crashes.append("something keeps rescheduling itself")
                break
            try:
                job.fn(*job.args, **job.kwargs)
            except Exception:
                import traceback
                self.crashes.append(traceback.format_exc())
        self._clock = max(self._clock, until)
        return self

    def pass_game_time(self, hours):
        self.ticks += int(hours * 60 * TICKS_PER_MINUTE)

    # --- the game ---------------------------------------------------------
    def _fake_game(self):
        w = self.world
        self.sims = {}
        self.households = {}
        for d in w["sims"].values():
            self.sims[d["id"]] = Sim(self, d)
        for i, h in w["households"].items():
            self.households[int(i)] = Thing(
                "household", id=int(i), name=h.get("name"), home_zone_id=h.get("home_zone_id"), hidden=h.get("hidden"),
                funds=types.SimpleNamespace(money=h.get("funds")),
                sim_info_gen=lambda h=h: iter([self.sims[s] for s in h["sims"] if s in self.sims]))
        zones = {int(z): f for z, f in w.get("zones", {}).items() if f}
        zone = Thing("zone", id=w.get("zone"), is_zone_running=True, is_in_build_buy=False, lot=types.SimpleNamespace(lot_name=w.get("lot_name")))

        def manager(d): return Thing("manager", get=lambda i, default=None: d.get(i, default), values=lambda: list(d.values()),
                                     get_all=lambda: list(d.values()), keys=lambda: list(d),
                                     instanced_sims_gen=lambda: iter([i for i in (s.get_sim_instance() for s in d.values() if isinstance(s, Sim)) if i]))
        active = self.sims.get(w.get("active_sim"))
        client = types.SimpleNamespace(active_sim=types.SimpleNamespace(sim_info=active, sim_id=active.sim_id if active else None) if active else None,
                                       active_sim_info=active)
        self.client = client
        svc = types.ModuleType("services")
        svc.sim_info_manager = lambda: self._sims
        self._sims, self._hhs = manager(self.sims), manager(self.households)
        svc.household_manager = lambda: self._hhs
        svc.active_household = lambda: self.households.get(w["active_household"])
        svc.active_household_id = lambda: w["active_household"]
        svc.current_zone, svc.current_zone_id = (lambda: zone), (lambda: w.get("zone"))
        self.summoned = []
        self.zone = zone

        def summon_npcs(sims, purpose, host=None):
            self.summoned.append(([s.sim_id for s in sims], purpose, getattr(host, "sim_id", None)))
            for s in sims if self.guests_arrive else ():
                s.raw["here"] = w.get("zone")
        self.guests_arrive = True
        svc.get_current_venue = lambda: types.SimpleNamespace(summon_npcs=summon_npcs)
        svc.client_manager = lambda: types.SimpleNamespace(get_first_client=lambda: client)
        svc.time_service = lambda: types.SimpleNamespace(sim_now=Time(self.ticks))
        svc.game_clock_service = lambda: types.SimpleNamespace(clock_speed=1)
        svc.get_persistence_service = lambda: Thing("persistence", get_zone_proto_buff=lambda z: types.SimpleNamespace(
            name=(zones.get(z) or {}).get("lot", "")))
        wt, sn = w.get("weather"), w.get("season")
        svc.weather_service = lambda: None if not wt else types.SimpleNamespace(
            get_current_weather_types=lambda: set(wt["types"]),
            _trans_info={int(k): types.SimpleNamespace(start_value=v["start_value"], end_value=v["end_value"],
                                                       start_time=Time(v["start_time"] or 0), end_time=Time(v["end_time"] or 0))
                         for k, v in wt["trans"].items()})
        svc.season_service = lambda: None if not sn or not sn.get("season") else types.SimpleNamespace(
            season=Enum(sn["season"]), _season_length_span=Span(sn.get("length") or 0),
            _season_content=types.SimpleNamespace(start_time=Time(sn.get("start") or 0)))
        svc.get_club_service = lambda: types.SimpleNamespace(clubs=[
            types.SimpleNamespace(name=c["name"], members=[types.SimpleNamespace(sim_id=m) for m in c["members"]]) for c in w.get("clubs") or ()])
        tg = w.get("travel_group")
        group = None if not tg else type(tg["class"], (Thing,), {})(
            "travel group", id=tg["id"], zone_id=tg["zone_id"], create_timestamp=Time(tg["start"] or 0),
            end_timestamp=Time(tg["end"] or 0), sim_info_gen=lambda: iter([self.sims[s] for s in tg["sims"] if s in self.sims]))
        svc.travel_group_manager = lambda *a: types.SimpleNamespace(get_travel_group_by_household=lambda hh: group)

        def event(e):
            cls = object
            for n in reversed([c for c in e.get("classes", ()) if c != "object"]):
                cls = type(n, (cls,), {})
            o = cls() if cls is not object else types.SimpleNamespace()
            o.sim_data = e
            o.get_calendar_start_time = lambda: None if e["start"] is None else Time(e["start"])
            o.get_calendar_end_time = lambda: None if e["end"] is None else Time(e["end"])
            o.get_calendar_sims = lambda: [self.sims[s] for s in e["sims"] if s in self.sims]
            return o
        events = {n: event(e) for n, e in enumerate(w.get("calendar") or ())}
        svc.calendar_service = lambda: types.SimpleNamespace(_event_data_map={k: (lambda v=v: v) for k, v in events.items()})
        for quiet in ("get_zone_situation_manager", "situation_manager", "get_service_npc_service", "get_photography_service", "holiday_service"):
            setattr(svc, quiet, lambda: None)

        def unknown(name):
            if not name.startswith("__") and name != "service_npc_service":   # an old name the mod also tries
                _missing("services." + name)
            raise AttributeError(name)
        svc.__getattr__ = unknown

        def module(name, **k):
            m = types.ModuleType(name)
            m.__dict__.update(k)
            m.__path__ = []
            sys.modules[name] = m
            if "." in name:
                setattr(sys.modules[name.rsplit(".", 1)[0]], name.rsplit(".", 1)[1], m)
            return m
        sys.modules["services"] = svc
        self.services = svc
        module("sims4")
        module("sims4.commands", output=lambda text, _c=None: None, execute=lambda *a, **k: None)
        module("sims4.common", get_available_packs=lambda: ())
        raw = types.SimpleNamespace(get_raw_text=lambda s: s if isinstance(s, str) else str(s))
        module("sims4.localization", LocalizationHelperTuning=raw)
        module("ui")
        module("ui.ui_dialog", UiDialogResponse=_Response, UiDialogOkCancel=Dialog, UiDialogOk=Dialog, PhoneRingType=types.SimpleNamespace(RING=1, BUZZ=2))
        module("ui.ui_dialog_notification", UiDialogNotification=_Notification)
        module("ui.ui_dialog_generic", UiDialogTextInputOkCancel=Dialog)
        module("ui.ui_dialog_picker", UiItemPicker=Dialog, UiSimPicker=Dialog, BasePickerRow=_Row, SimPickerRow=_Row)
        module("distributor")
        module("distributor.shared_messages", IconInfoData=lambda **k: types.SimpleNamespace(**k))
        module("objects", ALL_HIDDEN_REASONS=3)
        module("interactions")
        module("interactions.context", InteractionContext=type("InteractionContext", (), {
            "SOURCE_SCRIPT_WITH_USER_INTENT": 10, "__init__": lambda self, *a, **k: None}))
        module("interactions.priority", Priority=types.SimpleNamespace(Low=1, High=2, Critical=3))
        module("interactions.base")
        module("interactions.base.super_interaction", SuperInteraction=_Interaction)
        module("event_testing")
        module("event_testing.results", TestResult=types.SimpleNamespace(TRUE=True))
        module("sims")
        module("sims.genealogy_tracker", FamilyRelationshipIndex=types.SimpleNamespace(MOTHER=1, FATHER=2))
        module("world")
        module("zone", Zone=type("Zone", (), {"is_zone_running": True, "update": lambda self, ticks: ticks}))
        module("venues")
        module("venues.venue_constants", NPCSummoningPurpose=types.SimpleNamespace(DEFAULT=0))

        def region(z):
            n = (zones.get(z) or {}).get("region")
            return _named(n) if n else None
        module("world.region", get_region_instance_from_zone_id=region)
        sys.meta_path.insert(0, _Imports)

    # --- the mod ----------------------------------------------------------
    def _load_mod(self, src):
        import importlib
        pkg = types.ModuleType("llamafone")
        pkg.__path__ = [src]
        with open(os.path.join(src, "__init__.py"), encoding="utf-8") as f:
            m = re.search(r'^MOD_VERSION\s*=\s*["\'](.+?)["\']', f.read(), re.M)
        pkg.MOD_VERSION = m.group(1) if m else "?"
        sys.modules["llamafone"] = pkg
        real = sys.modules["threading"]
        sys.modules["threading"] = self.threading
        try:
            self.config = importlib.import_module("llamafone.config")
            self.config._documents_folders = lambda: [os.path.join(self.home, "Documents")]
            self.config._mods_folder_candidates = lambda: [self.mods]
            for name in ("save_id", "config", "notifications", "sim_context", "milestones", "moodlets", "events", "api_client",
                         "phone", "social", "births", "journal", "group_texts", "relationship_impact", "dating", "trips",
                         "core_memories", "moments", "photos", "messages", "thread_send", "contact_prefs", "phone_ui_interactions", "visits"):
                if os.path.exists(os.path.join(src, name + ".py")):
                    setattr(self, name, importlib.import_module("llamafone." + name))
        finally:
            sys.modules["threading"] = real
        s, c = self.save_id, self.config
        s.get_current_save_id = lambda: "Slot_00000001"
        s.data_dir = lambda: self.data
        s.data_path = lambda n: os.path.join(self.data, n)
        s._saves_folder = lambda: os.path.dirname(os.path.dirname(self.data))
        c.is_configured, c.get_provider, c.get_api_key = (lambda: True), (lambda: "claude"), (lambda: "SIMULATED")

        def fake(_where, _model, max_tokens, system, messages):
            text = messages[-1]["content"]
            if isinstance(text, list):
                text = "".join(b.get("text", "") for b in text)
            r = {"system": system or "", "prompt": text, "photo": isinstance(messages[-1]["content"], list), "max_tokens": max_tokens}
            self.requests.append(r)
            r["reply"] = self.ai(r)
            return r["reply"], None
        self.api_client._call_claude = fake
        self.api_client._curl = lambda *a, **k: ("", "no internet in the stand-in", 1)
        self.notifications._open_url_in_browser = lambda url: True
        self.moodlets.apply_mood = lambda si, mood, reason=None, *a, **k: self.moods.append((getattr(si, "sim_id", None), mood)) or True
        self.relationship_impact._get_tracks = lambda: (_named("LTR_Friendship_Main"), _named("LTR_Romance_Main"))
        # A new photo can't be read at first; the game "saves" soon after.
        asked = set()
        self.photos._from_game = lambda tex: None
        self.photos._from_save_file = lambda tex: b"\xff\xd8\xff\xe0photo" if tex in asked else asked.add(tex)
        self.photos._saves_stamp = itertools.count().__next__
        self.dating._friendship_track_tunable = lambda: _named("LTR_Friendship_Main")
        self.social.fame_rank = lambda si: (getattr(si, "raw", None) or {}).get("fame") or 0
        self.social._add_fame = lambda *a, **k: None
        ms = self.milestones
        ms._pregnancy_commodity_state_buff_names = lambda si: (si.raw.get("pregnancy") or {}).get("state_buffs") or []
        ms._pregnancy_progress_from_commodity = lambda si: (si.raw.get("pregnancy") or {}).get("progress")
        ev = self.events
        ev._resolve_event_name = lambda e: e.sim_data["name"]
        ev._get_honored_sims = lambda e, event_name_for_log="": list(e.sim_data.get("honored") or ())

    # --- for tests --------------------------------------------------------
    def sim(self, name):
        for s in self.sims.values():
            if s.full_name == name:
                return s
        raise KeyError(name)

    def household(self):
        return list(self.services.active_household().sim_info_gen())

    def load_save(self, name, data):
        """Load another save, through the mod's own steps for it."""
        self.data = data
        os.makedirs(data, exist_ok=True)
        self.save_id.get_current_save_id = lambda: name
        self.save_id._on_save_loaded(name)

    def press_tile(self, cls_name, si):
        """Tap a phone tile."""
        tile = getattr(self.phone_ui_interactions, cls_name)(types.SimpleNamespace(sim_info=si, sim_id=si.sim_id, first_name=si.first_name))
        for _ in tile._run_interaction_gen(None) or ():
            pass
        self.run(5)

    def switch_to(self, si):
        self.client.active_sim = types.SimpleNamespace(sim_info=si, sim_id=si.sim_id)
        self.client.active_sim_info = si

    def contacts(self, si):
        home, others = self.sim_context.get_sim_network(si)
        return home + others

    def contact(self, si, other):
        return next((c for c in self.contacts(si) if c["sim_id"] == other.sim_id), None)

    def log(self):
        try:
            with open(self.log_path, encoding="utf-8", errors="replace") as f:
                return f.read()
        except OSError:
            return ""

    def differences(self):
        """Questions the mod answered in the real game, asked again here.
        Empty means the stand-in behaves like the game for all of them."""
        from llamafone_dev_world import Capture
        then = self.world.get("answers") or {}
        now = json.loads(json.dumps(Capture().answers(self.phone, self.sim_context)))
        out = []
        for part, a in then.items():
            b = now.get(part)
            if isinstance(a, dict):
                out += [f"{part} {k}: game {v!r}, here {(b or {}).get(k)!r}" for k, v in a.items() if (b or {}).get(k) != v]
            elif part == "clock" and a and b and abs((a[0] * 60 + a[1]) - (b[0] * 60 + b[1])) <= 1:
                pass                       # the minute changed while the copy was made
            elif a != b:
                out.append(f"{part}: game {a!r}, here {b!r}")
        return out

    def close(self):
        shutil.rmtree(self.home, ignore_errors=True)


def default_ai(r):
    """A plausible canned reply in the format each prompt asks for."""
    if "CANDIDATES:" in r["prompt"]:
        names = re.findall(r"^- (.+?) -- ", r["prompt"].split("CANDIDATES:")[-1], re.M)
        first = {"verdict": "good"}
        if r["photo"]:
            first["photo"] = "Two people smiling outdoors."
        return json.dumps([first] + [{"name": n, "comment": "love this for you"} for n in names[:3]])
    return ("hey, just saw this\nthat honestly made my day" + ("\nPHOTO: Two people smiling outdoors." if r["photo"] else "")
            + ("\nMOOD: happy" if "MOOD:" in r["system"] else ""))
