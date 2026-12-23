"""
A sim who agrees to come over really comes.

When the player invites someone over (or says yes when a sim asked to come),
the reply may end in a hidden line, "COMING: soon" or "COMING: 7 PM". That
puts a visit on a short list, Visits.json, kept with the save so it survives
quitting. When it's time, the game's own "bring this sim here" call
(Venue.summon_npcs) sends them to the lot the player's
sim is on, and the game picks how they arrive there.

Only for today: plans for other days are just talk. Everything runs on the
game clock, and the game's own call is only made on the game's thread, from
Zone.update.
"""
import datetime
import json
import os
import re
import threading

from . import config
from . import save_id as _save_id

_FILENAME = "Visits.json"
_MINUTE = 1500                     # ticks in a sim minute
_HOUR = _MINUTE * 60
_DAY = _HOUR * 24
_SOON = 25 * _MINUTE
_LATEST = 14 * _HOUR               # "today": a time farther off isn't
_GIVE_UP = 6 * _HOUR               # the player's sim never was anywhere they could come to
_LOOK_EVERY = 5 * _MINUTE
_TOO_YOUNG = ("BABY", "INFANT", "TODDLER")

_lock = threading.RLock()
_hooked = False
_next_look = [0]                   # ticks; the game's thread only
_waiting = {}                      # save id -> number of visits on the list, to keep Zone.update cheap
_arriving = {}                     # (save id, visit id) -> ticks: asked the game, not seen yet

_TAG_RE = re.compile(r"^[\s*_>\-]*COMING(?:[ _]OVER)?\s*:\s*(.*)$", re.IGNORECASE)


def _log(msg):
    try:
        path = os.path.join(os.path.expanduser("~"), "Documents", "Llamafone_Log.txt")
        ts = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        with open(path, "a", encoding="utf-8") as f:
            f.write(f"[{ts}] [visits] {msg}\n")
    except Exception:
        pass


def _now():
    from . import milestones
    return milestones._now_sim_ticks()


# ---------------------------------------------------------------------------
# The list
# ---------------------------------------------------------------------------

def _load():
    p = _save_id.data_path(_FILENAME)
    if not p:
        return None
    try:
        with open(p, "r", encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, dict) and isinstance(data.get("visits"), list) else None
    except FileNotFoundError:
        return {"v": 1, "visits": []}
    except Exception as e:
        _log(f"load failed ({type(e).__name__}: {e}); not overwriting")
        return None


def _save(data):
    p = _save_id.data_path(_FILENAME)
    if not p:
        return False
    try:
        with open(p + ".tmp", "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
        os.replace(p + ".tmp", p)
        _waiting[_save_id.get_current_save_id()] = len(data["visits"])
        return True
    except Exception as e:
        _log(f"save failed: {type(e).__name__}: {e}")
        return False


# ---------------------------------------------------------------------------
# What the AI is told, and what it answers
# ---------------------------------------------------------------------------

def _age(si):
    return str(getattr(si, "age", "")).split(".")[-1].upper().replace("_", "")


def _in_zone(si):
    """This sim, on the lot being played right now."""
    try:
        return si.get_sim_instance() is not None
    except Exception:
        return False


def can_come(si, host):
    """Someone who could come by on their own, and isn't here already."""
    try:
        from . import phone
        return (si is not None and host is not None and si.household_id != host.household_id
                and _age(si) not in _TOO_YOUNG and phone._is_human_sim(si) and not phone._is_ghost(si)
                and not getattr(si, "is_dead", False) and not _in_zone(si))
    except Exception as e:
        _log(f"can_come: {type(e).__name__}: {e}")
        return False


def _too_far(si, host):
    if config.get_world_distance() != "far":
        return False
    from . import phone
    a, b = phone._get_sim_home_world(si), phone._get_sim_home_world(host)
    return bool(a and b and a != b)


def rule(si, host):
    """Added to the reply prompts. Empty when it doesn't apply."""
    if _save_id.get_current_save_id() is None or not can_come(si, host):
        return ""
    who, me = si.first_name, host.first_name
    if _too_far(si, host):
        return (f"\n\n# Coming over\n{who} lives too far away to come over today. If {me} asks, {who} says so in "
                f"their own way. Never say {who} is on the way.")
    return (
        "\n\n# Coming over\n"
        f"In this game {who} can really come to where {me} is. If {me} invites {who} over for now or later today, or "
        f"says yes after {who} asked to come, decide the way {who} would: how close they are, {who}'s mood, what "
        f"{who} is doing. Someone at work or school can't come before it ends.\n"
        f"Only when it's settled that {who} IS coming today, add one more final line:\n"
        "COMING: soon\n"
        "or, for a time later today, for example:\n"
        "COMING: 7 PM\n"
        f"If {who} had said yes earlier and now it's off, add COMING: no\n"
        f"No such line for other days, for meeting somewhere else, for {me} coming to {who}, or while it's still a "
        f"maybe. Without that line {who} won't show up, so don't say \"on my way\" without it. The line isn't part "
        "of the message.")


def ask_rule(who):
    """For texts and calls the sim starts."""
    return (f"\n\nIf {who} wants to come over, {who} ASKS and waits for an answer. Never say {who} is on the way, "
            "outside, or coming over already.")


def take_tag(text):
    """(text without any COMING line, what it said or None)."""
    if not text:
        return text, None
    keep, said = [], None
    for line in text.split("\n"):
        m = _TAG_RE.match(line)
        # In capitals it can only be the tag, even if what follows makes no sense.
        if m and (_means(m.group(1)) is not None or "COMING:" in line.replace(" ", "")):
            said = m.group(1)
        else:
            keep.append(line)
    return ("\n".join(keep).rstrip(), said) if said is not None else (text, None)


def _means(said):
    """"soon", "tonight", "no", ticks from now, (hour, minute, sure of the
    half of the day), or None when it's just a sentence."""
    s = re.sub(r"[*_<>\[\]\"'.]", "", said or "").strip().lower()
    if s in ("soon", "now", "right now", "yes", "on my way"):
        return "soon"
    if s in ("no", "none", "not coming", "never") or s.startswith("cancel"):
        return "no"
    if s in ("tonight", "this evening", "later", "later today", "after work", "after school"):
        return "tonight"
    m = re.match(r"^in (?:about |~)?(\d{1,3}|an?|half an) ?(min|h)", s)
    if m:
        n = {"a": 1, "an": 1, "half an": 0.5}.get(m.group(1)) or int(m.group(1))
        return n * (_HOUR if m.group(2) == "h" else _MINUTE)
    m = re.match(r"^(?:at |around |today at |tonight at )?(\d{1,2})(?:[:h](\d{2}))?\s*(am|pm)?$", s)
    if not m or int(m.group(1)) > 23 or int(m.group(2) or 0) > 59:
        return None
    h, half = int(m.group(1)), m.group(3)
    if half:
        if not 1 <= h <= 12:
            return None
        h = h % 12 + (12 if half == "pm" else 0)
    return h, int(m.group(2) or 0), bool(half) or h > 12 or h == 0


def _due(meaning, now):
    """When to come, or None when that isn't today."""
    if meaning == "soon":
        return now + _SOON
    if meaning == "tonight":
        return max(now + _SOON, now - now % _DAY + 19 * _HOUR)
    if not isinstance(meaning, tuple):
        return now + int(meaning) if meaning <= _LATEST else None
    h, minute, sure = meaning
    today = now - now % _DAY
    times = [today + h * _HOUR + minute * _MINUTE]
    if not sure:
        times.append(times[0] + 12 * _HOUR)              # "7": whichever comes next
    times += [t + _DAY for t in times]                   # 1 AM, said at 10 PM
    due = min(t for t in times if t >= now - 30 * _MINUTE)
    return max(due, now + 5 * _MINUTE) if due - now <= _LATEST else None


def note(said, si, host, save):
    """The reply said they're coming (or not any more). `save`: the save the
    message was sent in."""
    meaning = _means(said) if said else None
    if said and meaning is None:
        _log(f"can't tell what {said!r} means")
    if meaning is None or save is None or save != _save_id.get_current_save_id():
        return
    try:
        now = _now()
        if now is None or (meaning != "no" and (not can_come(si, host) or _too_far(si, host))):
            return
        due = None if meaning == "no" else _due(meaning, now)
        with _lock:
            data = _load()
            if data is None:
                return
            pair = (str(si.sim_id), str(host.sim_id))
            before = len(data["visits"])
            data["visits"] = [v for v in data["visits"] if (v["who"], v["to"]) != pair]
            if due is not None:
                data["visits"].append({"id": f"{pair[0]}-{now}", "who": pair[0], "to": pair[1], "made": now, "due": due})
            if due is None and len(data["visits"]) == before:
                return
            _save(data)
        _log(f"{si.first_name} to {host.first_name}: {said!r}, " + (f"in {(due - now) // _MINUTE} min" if due else "off"))
    except Exception as e:
        _log(f"note: {type(e).__name__}: {e}")


# ---------------------------------------------------------------------------
# Arriving (the game's thread)
# ---------------------------------------------------------------------------

def _at_work(si):
    try:
        return bool(si.career_tracker.currently_at_work)
    except Exception:
        return False


def _bring(si, host):
    import services
    from venues.venue_constants import NPCSummoningPurpose
    services.get_current_venue().summon_npcs((si,), NPCSummoningPurpose.DEFAULT, host)


def look():
    """Anyone due? True while there's someone to wait for."""
    import services
    save, now = _save_id.get_current_save_id(), _now()
    if save is None or now is None:
        return False
    with _lock:
        data = _load()
        if data is None or not data["visits"]:
            _waiting[save] = 0
            return False
        keep, changed, manager = [], False, services.sim_info_manager()
        for v in data["visits"]:
            who, host, key = manager.get(int(v["who"])), manager.get(int(v["to"])), (save, v["id"])
            asked = _arriving.get(key)
            done = None
            if who is None or host is None or getattr(who, "is_dead", False) or getattr(host, "is_dead", False):
                done = "one of them is gone"
            elif v["made"] > now + _HOUR:
                done = "made after this save was last saved"       # quit without saving
            elif now > v["due"] + _GIVE_UP:
                done = "too late now"
            elif now >= v["due"] and _in_zone(who):
                done = "here"
            elif not getattr(who, "is_npc", True):
                done = "played now"
            elif now < v["due"] or not _in_zone(host) or _at_work(who) or getattr(who, "lives_here", False):
                pass      # (someone who lives on this lot gets home by themselves; the game would switch lots instead)
            elif asked is None:
                _arriving[key] = now
                try:
                    _bring(who, host)
                    _log(f"{who.first_name}: asked the game to bring them")
                except Exception as e:
                    done = f"the game couldn't: {type(e).__name__}: {e}"
            elif now - asked > _HOUR:
                done = "the game never brought them"
            if done:
                _arriving.pop(key, None)
                changed = True
                _log(f"visit {v['who']} to {v['to']}: {done}")
            else:
                keep.append(v)
        if changed:
            data["visits"] = keep
            _save(data)
        _waiting[save] = len(keep)
        return bool(keep)


def _on_update(zone):
    save = _save_id.get_current_save_id()
    if save is None or _waiting.get(save) == 0 or not zone.is_zone_running:
        return
    now = _now()
    if now is None or 0 <= _next_look[0] - now <= _LOOK_EVERY:
        return
    _next_look[0] = now + _LOOK_EVERY
    look()


def install_hook():
    """Wrap Zone.update. Idempotent. True when in place."""
    global _hooked
    if _hooked:
        return True
    try:
        from zone import Zone
    except Exception as e:
        _log(f"install_hook: {type(e).__name__}: {e}")
        return False
    if not getattr(Zone, "_llamafone_visits_hooked", False):
        original = Zone.update
        failed = [False]

        def _patched(self, *args, **kwargs):
            result = original(self, *args, **kwargs)
            try:
                _on_update(self)
            except Exception as e:
                if not failed[0]:              # many times a second: say it once
                    failed[0] = True
                    _log(f"update hook: {type(e).__name__}: {e}")
            return result

        Zone.update = _patched
        Zone._llamafone_visits_hooked = True
        _log("install_hook: Zone.update patched")
    _hooked = True
    return True
