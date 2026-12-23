"""Dev-only Sims 4 script: saves a copy of the game world as Llamafone sees
it, so tools/dev/simgame.py can rebuild it and run the mod without the game.
NOT part of the Llamafone release. Only reads; changes nothing in the game.

Use:
  1. python tools/dev/make_dev_mod.py world
  2. Play. A copy is made 90 seconds after a save loads (a pop-up says so),
     then with the texts, calls, and posts that follow, at most every 20 minutes.
     The game may pause for a moment each time.
  -> Documents/Llamafone_Recordings/worlds/<time>/ (world.json + a copy of
     that save's Llamafone data). llamafone.cfg, with the API key, is never read.
  It also keeps a list of the names of what sims do, for moments.py:
  Documents/Llamafone_Recordings/activity_names.txt.
  3. Delete Mods/llamafone_dev_world.ts4script when done.
"""
import datetime
import json
import os
import shutil
import sys
import threading
import time

OUT = os.path.join(os.path.expanduser("~"), "Documents", "Llamafone_Recordings", "worlds")
EVERY = 1200   # a copy of a big save freezes the game for about 20 seconds
PLAIN = ("first_name", "last_name", "household_id", "zone_id", "_zone_id", "is_dead", "is_ghost", "is_pregnant",
         "spouse_sim_id", "fiance_sim_id", "is_human", "is_male", "is_female", "is_npc", "is_selectable", "is_pet", "is_dog", "is_cat", "is_horse",
         "is_baby", "is_toddler", "is_child", "is_teen", "is_young_adult", "is_adult", "is_elder",
         "is_teen_or_older", "is_young_adult_or_older", "is_child_or_younger", "age_progress", "pregnancy_progress",
         "allow_fame")
ENUMS = ("age", "gender", "species", "death_type", "extended_species")


class Capture:
    """One pass over the world. A read that fails is counted, never raised."""

    def __init__(self):
        self.errors = {}

    def get(self, what, fn, default=None):
        try:
            return fn()
        except Exception as e:
            k = "{}: {}: {}".format(what, type(e).__name__, str(e)[:80])
            self.errors[k] = self.errors.get(k, 0) + 1
            return default

    @staticmethod
    def plain(v):
        v = v() if callable(v) else v
        return v if v is None or isinstance(v, (bool, int, float, str)) else str(v)

    @staticmethod
    def enum(v):
        if v is None:
            return None
        try:
            n = int(getattr(v, "value", v))
        except Exception:
            n = None
        return {"text": str(v), "value": n}

    @staticmethod
    def ticks(t):
        for a in ("absolute_ticks", "value", "ticks"):
            f = getattr(t, a, None)
            if f is not None:
                try:
                    return int(f() if callable(f) else f)
                except Exception:
                    pass
        return None

    def sim(self, si, mods):
        g, ctx, ms = self.get, mods["sim_context"], mods["milestones"]
        out = {"id": si.sim_id}
        for a in PLAIN:
            if hasattr(si, a):
                out[a] = g("sim." + a, lambda: self.plain(getattr(si, a)))
        for a in ENUMS:
            if hasattr(si, a):
                out[a] = g("sim." + a, lambda: self.enum(getattr(si, a)))
        out["has_household"] = g("household", lambda: getattr(si, "household", None) is not None, False)
        out["here"] = g("instance", lambda: (lambda s: None if s is None else getattr(s, "zone_id", None))(si.get_sim_instance()))
        out["mood"] = g("mood", lambda: ctx._get_trait_name(si.get_mood()) if si.get_mood() else None)
        out["buffs"] = g("buffs", lambda: ms._active_buff_names(si), [])
        out["fame"] = g("fame", lambda: mods["social"].fame_rank(si), 0)
        asp = g("aspiration", lambda: si.primary_aspiration)
        out["aspiration"] = getattr(asp, "__name__", None) if asp else None

        def traits(where):
            return [[ctx._get_trait_name(t), g("trait name", lambda: int(getattr(t.display_name, "_string_id", 0) or 0), 0),
                     g("trait type", lambda: str(t.trait_type), None)]
                    for t in list(getattr(si.trait_tracker, where))]
        out["personality_traits"] = g("personality traits", lambda: traits("personality_traits"), [])
        out["traits"] = g("traits", lambda: traits("equipped_traits"), [])
        out["skills"] = g("skills", lambda: [[type(s).__name__, int(s.get_user_value())] for s in si.all_skills()], [])

        careers = []
        for c in g("careers", lambda: ctx._careers_of(si), []):
            d = {"class": type(c).__name__, "title_hash": ctx._title_hash(c, si), "guid64": getattr(c, "guid64", None)}
            for a in ("level", "_level", "user_level", "current_level"):
                if hasattr(c, a):
                    d[a] = g("career." + a, lambda: self.plain(getattr(c, a)))
            for a in ("currently_at_work", "is_work_time"):
                d[a] = ctx._get_bool_attr_or_call(c, a)
            careers.append(d)
        out["careers"] = careers

        def family():
            import services
            gen, out = si.genealogy, {"mother": None, "father": None}
            for pid in list(gen.get_parent_sim_ids_gen()):
                parent = services.sim_info_manager().get(pid)
                first, other = ("mother", "father") if parent is None or parent.is_female else ("father", "mother")
                out[first if out[first] is None else other] = pid
            return {"mother": out["mother"], "father": out["father"],
                    "children": list(gen.get_children_sim_ids_gen())}
        out["family"] = g("family", family, {})
        if out.get("is_pregnant"):
            out["pregnancy"] = {
                "partner": g("pregnancy partner", lambda: si.pregnancy_tracker.get_partner_id()),
                "state_buffs": g("pregnancy state", lambda: list(ms._pregnancy_commodity_state_buff_names(si) or ()), []),
                "progress": g("pregnancy progress", lambda: ms._pregnancy_progress_from_commodity(si)),
                "visibility": g("pregnancy visibility", lambda: ms._get_pregnancy_visibility(si))}
        out["relationships"] = self.relationships(si, ctx)
        return out

    def relationships(self, si, ctx):
        g, rt, out = self.get, self.get("relationship tracker", lambda: si.relationship_tracker), {}
        if rt is None:
            return None
        for tid in g("relationship targets", lambda: list(rt.target_sim_gen()), []):
            out[str(tid)] = {
                "bits": g("bits", lambda: [ctx._get_trait_name(b) for b in list(rt.get_all_bits(tid) or ())], []),
                # The game's RelationshipTracker has no find_relationship
                # (checked in relationship_tracker.pyc); this is its own way in.
                "tracks": g("tracks", lambda: [[type(t).__name__, t.get_value()] for t in list(rt.relationship_tracks_gen(tid))], []),
                "score": g("score", lambda: rt.get_relationship_score(tid))}
        return out

    def world(self):
        import services
        import llamafone
        from llamafone import events, milestones, phone, sim_context, social
        g, mods = self.get, {"sim_context": sim_context, "milestones": milestones, "social": social}
        out = {"format": 1, "version": getattr(llamafone, "MOD_VERSION", None)}

        def now():
            t = services.time_service().sim_now
            return {"ticks": self.ticks(t), "text": str(t), "hour": self.plain(t.hour), "minute": self.plain(t.minute),
                    "absolute_days": g("days", lambda: self.plain(t.absolute_days))}
        out["now"] = g("time", now)
        out["active_household"] = g("active household", lambda: services.active_household().id)
        out["active_sim"] = g("active sim", lambda: services.client_manager().get_first_client().active_sim.sim_info.sim_id)
        zone = g("zone", services.current_zone)
        out["zone"] = g("zone id", lambda: zone.id)
        out["lot_name"] = g("lot name", lambda: self.plain(zone.lot.lot_name))

        sims = {}
        for si in g("sims", lambda: list(services.sim_info_manager().get_all()), []):
            sims[str(si.sim_id)] = g("sim", lambda: self.sim(si, mods), {"id": si.sim_id})
        out["sims"] = sims
        out["households"] = {}
        for hh in g("households", lambda: list(services.household_manager().values()), []):
            out["households"][str(hh.id)] = {
                "name": g("hh name", lambda: self.plain(hh.name)), "home_zone_id": g("hh home", lambda: hh.home_zone_id),
                "hidden": g("hh hidden", lambda: bool(getattr(hh, "hidden", False))),
                "funds": g("hh funds", lambda: self.plain(hh.funds.money)),
                "sims": g("hh sims", lambda: [s.sim_id for s in hh.sim_info_gen()], [])}

        def zone_facts(z):
            from world.region import get_region_instance_from_zone_id
            r = get_region_instance_from_zone_id(z)
            p = services.get_persistence_service().get_zone_proto_buff(z)
            return {"region": getattr(r, "__name__", None) if r else None, "lot": str(getattr(p, "name", "") or "")}
        zones = {out["zone"]} | {h["home_zone_id"] for h in out["households"].values()} \
            | {s.get(k) for s in sims.values() for k in ("zone_id", "_zone_id")}
        out["zones"] = {str(z): g("zone facts", lambda: zone_facts(z)) for z in zones if z}

        def weather():
            ws = services.weather_service()
            if ws is None:
                return None
            trans = {}
            for k, v in dict(getattr(ws, "_trans_info", None) or {}).items():
                trans[str(int(getattr(k, "value", k)))] = {
                    "start_value": v.start_value, "end_value": v.end_value,
                    "start_time": self.ticks(v.start_time), "end_time": self.ticks(v.end_time)}
            return {"types": [str(t) for t in ws.get_current_weather_types()], "trans": trans}
        out["weather"] = g("weather", weather)

        def season():
            ss = services.season_service()
            if ss is None:
                return None
            return {"season": self.enum(getattr(ss, "season", None)),
                    "start": g("season start", lambda: self.ticks(ss._season_content.start_time)),
                    "length": g("season length", lambda: self.ticks(ss._season_length_span) or int(ss._season_length_span.in_ticks()))}
        out["season"] = g("season", season)

        def clubs():
            cs = services.get_club_service()
            return [] if cs is None else [
                {"name": sim_context._resolve_localized_string(c.name),
                 "members": [getattr(m, "sim_id", None) or m.sim_info.sim_id for m in c.members]} for c in list(cs.clubs)]
        out["clubs"] = g("clubs", clubs, [])

        def group():
            t = services.travel_group_manager().get_travel_group_by_household(services.active_household())
            return None if t is None else {
                "class": type(t).__name__, "id": t.id, "zone_id": getattr(t, "zone_id", None),
                "start": self.ticks(getattr(t, "create_timestamp", None)), "end": self.ticks(getattr(t, "end_timestamp", None)),
                "sims": g("travel sims", lambda: [s.sim_id for s in t.sim_info_gen()], [])}
        out["travel_group"] = g("travel group", group)

        def calendar():
            rows = []
            for ref in list((getattr(services.calendar_service(), "_event_data_map", None) or {}).values()):
                e = g("calendar entry", lambda: ref() if callable(ref) else ref)
                if e is None:
                    continue
                rows.append(g("calendar event", lambda: {
                    "name": events._resolve_event_name(e), "classes": [b.__name__ for b in type(e).__mro__],
                    "start": self.ticks(e.get_calendar_start_time()), "end": self.ticks(e.get_calendar_end_time()),
                    "honored": g("honored", lambda: list(events._get_honored_sims(e) or ()), []),
                    "sims": [s.sim_id for s in e.get_calendar_sims() or ()]}))
            return [r for r in rows if r]
        out["calendar"] = g("calendar", calendar, [])
        out["answers"] = g("answers", lambda: self.answers(phone, sim_context), {})
        out["errors"] = self.errors
        return out

    def answers(self, phone, ctx):
        """What the mod itself says about the active household and the people
        they know, in the real game. simgame.py asks the rebuilt world the
        same questions: every answer has to match."""
        import services
        out = {"pairs": {}, "sims": {}, "weather": ctx.get_current_weather(), "season": ctx.get_current_season(),
               "world": ctx.get_current_world(), "clock": list(ctx.get_current_sim_time() or ())}
        for main in list(services.active_household().sim_info_gen()):
            home, others = ctx.get_sim_network(main)
            for c in home + others[:25]:
                si, key = c["sim_info"], "{}>{}".format(main.sim_id, c["sim_id"])
                out["pairs"][key] = [c["status"], c["friendship"], c["romance"],
                                     self.get("family label", lambda: phone._get_family_relationship(si, c, recipient=main)),
                                     self.get("met", lambda: ctx.has_met_in_person(main, si.sim_id))]
                if str(c["sim_id"]) not in out["sims"]:
                    out["sims"][str(c["sim_id"])] = [
                        ctx.get_sim_traits(si), ctx.get_sim_career(si), ctx.get_sim_work_status(si), ctx.get_sim_aspiration(si),
                        ctx.get_sim_mood(si), ctx.get_sim_skills(si), ctx.get_sim_clubs(si), ctx._is_sim_ghost(si),
                        self.get("home world", lambda: phone._get_sim_home_world(si))]
        return out


_last, _lock, _told = [0.0], threading.Lock(), [None]


def _log(msg):
    try:
        os.makedirs(OUT, exist_ok=True)
        with open(os.path.join(OUT, "capture.log"), "a", encoding="utf-8") as f:
            f.write("[{}] {}\n".format(datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"), msg))
    except Exception:
        pass


def capture(why, force=False):
    """Folder written, or None when it's too soon, or no save is loaded."""
    if not _lock.acquire(False):
        return None
    try:
        from llamafone import save_id
        save = save_id.get_current_save_id()
        if save is None or (not force and time.time() - _last[0] < EVERY):
            return None
        _last[0] = started = time.time()
        w = Capture().world()
        w["save"], w["why"] = save, why
        dest = os.path.join(OUT, datetime.datetime.now().strftime("%Y-%m-%d_%H%M%S"))
        os.makedirs(dest, exist_ok=True)
        data = save_id.data_dir()
        if data and os.path.isdir(data):
            shutil.copytree(data, os.path.join(dest, "data"), ignore=shutil.ignore_patterns("*.bak", "*.cfg"))
        with open(os.path.join(dest, "world.json"), "w", encoding="utf-8") as f:
            json.dump(w, f, ensure_ascii=False)
        _log("{}: {} sims, {} calendar events, {} failed reads, {:.1f}s -> {}".format(
            why, len(w["sims"]), len(w["calendar"]), sum(w["errors"].values()), time.time() - started, os.path.basename(dest)))
        return dest
    except Exception:
        import traceback
        _log("capture failed ({}): {}".format(why, traceback.format_exc()))
        return None
    finally:
        _lock.release()


def _after_load():
    """90 seconds after a save loads, once per save: relationships of sims
    who aren't around are only filled in a while after loading."""
    seen = since = None
    while True:
        time.sleep(5)
        try:
            from llamafone import notifications, save_id
            now = save_id.get_current_save_id()
            if now != seen:
                seen, since = now, time.time()
            elif now is not None and since and time.time() - since >= 90:
                since = None
                done = capture("after load", force=True)
                notifications.show("Llamafone testing", "Game copied for testing. Play as usual." if done else
                                   "The test copy FAILED. See Documents/Llamafone_Recordings/worlds/capture.log")
        except Exception as e:
            _log("after load: {}: {}".format(type(e).__name__, e))


def _names():
    """Every interaction name seen running, with the activity moments.py
    takes it for."""
    path, seen = os.path.join(os.path.dirname(OUT), "activity_names.txt"), set()
    while True:
        time.sleep(10)
        try:
            from llamafone import moments
            if moments._zone() is None:
                continue
            import services
            for sim in list(services.sim_info_manager().instanced_sims_gen()):
                try:
                    now = [n for n, _t in moments.running(sim)]
                except Exception:
                    continue
                for n in now:
                    if n not in seen:
                        seen.add(n)
                        os.makedirs(os.path.dirname(path), exist_ok=True)
                        with open(path, "a", encoding="utf-8") as f:
                            f.write("{}\t{}\n".format(n, moments.activity_of(n) or "-"))
        except Exception as e:
            _log("names: {}: {}".format(type(e).__name__, e))


def _install():
    """Llamafone may load after this script, so wait for it."""
    for _ in range(120):
        api = sys.modules.get("llamafone.api_client")
        if api is not None and hasattr(api, "call_ai_async"):
            real = api.call_ai_async

            def call_ai_async(*a, **k):
                capture("before an AI request")
                return real(*a, **k)
            api.call_ai_async = call_ai_async
            _log("ready")
            threading.Thread(target=_names, daemon=True, name="Llamafone-DevNames").start()
            _after_load()
            return
        time.sleep(1)
    _log("Llamafone never loaded")


if "llamafone_dev_world_test" not in sys.modules:
    threading.Thread(target=_install, daemon=True, name="Llamafone-DevWorld").start()
