"""
A sim who agrees to come over really comes.

When the player invites someone over (or says yes when a sim asked to come),
the reply may end in a hidden line: "COMING: soon", "COMING: 7 PM", or
"COMING: Friday 6 PM". That
puts a visit on a short list, Visits.json, kept with the save so it survives
quitting. When it's time, the game's own "bring this sim here" call
(Venue.summon_npcs) sends them to the lot the player's
sim is on, and the game picks how they arrive there.

Up to a week ahead. Each two sims have at most one visit for today and one plan
for another day; prompts mention it, so nobody forgets. Everything runs on the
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
_LATEST = 14 * _HOUR               # a time alone means today: farther off isn't
_AHEAD = 7 * _DAY + _HOUR
_WEEK = ("sunday", "monday", "tuesday", "wednesday", "thursday", "friday", "saturday")    # the game's day 0 is a Sunday
_PARTS = {"morning": (10, 0, True), "noon": (12, 0, True), "lunch": (12, 0, True), "lunchtime": (12, 0, True), "afternoon": (14, 0, True),
          "evening": (19, 0, True), "dinner": (18, 0, True), "night": (20, 0, True), "midnight": (24, 0, True)}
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


def _able(si, host):
    """Someone who could come by on their own."""
    try:
        from . import phone
        return (si is not None and host is not None and si.household_id != host.household_id
                and _age(si) not in _TOO_YOUNG and phone._is_human_sim(si) and not phone._is_ghost(si)
                and not getattr(si, "is_dead", False))
    except Exception as e:
        _log(f"_able: {type(e).__name__}: {e}")
        return False


def can_come(si, host):
    """...today: they aren't here already, and it isn't too far."""
    return _able(si, host) and not _in_zone(si) and not _too_far(si, host)


def _too_far(si, host):
    if config.get_world_distance() != "far":
        return False
    from . import phone
    a, b = phone._get_sim_home_world(si), phone._get_sim_home_world(host)
    return bool(a and b and a != b)


def _day_index(ticks):
    return int(ticks // _DAY)


def _other_day(due, now):
    """Not today, nor the small hours of tonight."""
    days = _day_index(due) - _day_index(now)
    return days > 1 or (days == 1 and due % _DAY >= 5 * _HOUR)


def _say(due, now):
    """"today at 7 PM", "tomorrow at 6:30 PM", "Friday at 6 PM (in 3 days)"."""
    minutes = int(due % _DAY // _MINUTE)
    h, m = divmod(minutes, 60)
    clock = f"{h % 12 or 12}" + (f":{m:02d}" if m else "") + (" AM" if h < 12 else " PM")
    days = _day_index(due) - _day_index(now)
    if days <= 1:
        return ("today" if days <= 0 else "tomorrow") + " at " + clock
    return f"{_WEEK[_day_index(due) % 7].capitalize()} at {clock} (in {days} days)"


def _plans(si, now):
    """[(host's first name, due)], everything this sim agreed to."""
    import services
    out = []
    with _lock:
        data = _load() or {"visits": []}
    for v in data["visits"]:
        if v["who"] == str(si.sim_id) and v["made"] <= now + _HOUR and v["due"] + _GIVE_UP >= now:
            host = services.sim_info_manager().get(int(v["to"]))
            if host is not None:
                out.append((host.first_name, v["due"]))
    return sorted(out, key=lambda p: p[1])


def _planned(si, now):
    """What's already on the list, for a prompt."""
    try:
        plans = _plans(si, now)
    except Exception as e:
        _log(f"plans: {type(e).__name__}: {e}")
        return ""
    if not plans:
        return ""
    said = "; ".join(f"to see {name} {_say(due, now)}" for name, due in plans)
    return (f"\nAlready agreed: {si.first_name} is coming {said}. {si.first_name} knows this and won't double-book. It's "
            "background: bring it up only if it fits, or on the day.")


def rule(si, host):
    """Added to the reply prompts. Empty when it doesn't apply."""
    now = _now()
    if _save_id.get_current_save_id() is None or now is None or not _able(si, host):
        return ""
    who, me = si.first_name, host.first_name
    today = _WEEK[_day_index(now) % 7].capitalize()
    text = f"\n\n# Coming over\nToday is {today}. In this game {who} can really come to where {me} is."
    if can_come(si, host):
        text += (f" If {me} invites {who} over, or says yes after {who} asked to come, decide the way {who} would: how "
                 f"close they are, {who}'s mood, what {who} is doing. Someone at work or school can't come before it ends.\n"
                 f"Only when it's settled that {who} IS coming to {me}, add one more final line, with the day unless it's today:\n"
                 "COMING: soon\nCOMING: 7 PM\nCOMING: tomorrow 2 PM\nCOMING: Friday 6 PM\n(whichever one fits).")
    else:
        why = (f"{who} is already at the same place as {me} right now" if _in_zone(si)
               else f"{who} lives too far away to come today, and says so if {me} asks, but a planned visit is fine")
        text += (f" {why}. If {me} invites {who} for another day and it's settled that {who} IS coming, add one more "
                 "final line with the day and time, for example:\nCOMING: tomorrow 2 PM\nor\nCOMING: Friday 6 PM\n")
    return text + (
        " Up to a week ahead; if no time was said, pick one that fits and say it in the message.\n"
        "If an agreed visit is called off, add its day: COMING: no today, or COMING: no Friday. If it moves, add that "
        "line and then the new one.\n"
        f"No such line for meeting somewhere else, for {me} coming to {who}, or while it's still a maybe. Without that "
        f"line {who} won't show up, so don't promise to come without it. The line isn't part of the message."
        + _planned(si, now))


def ask_rule(who, si=None, host=None):
    """For texts and calls the sim starts."""
    text = (f"\n\nIf {who} wants to come over, {who} ASKS and waits for an answer. Never say {who} is on the way, "
            "outside, or coming over already.")
    now = _now() if si is not None and _save_id.get_current_save_id() is not None else None
    return text + (_planned(si, now) if now is not None else "")


def take_tag(text):
    """(text without any COMING lines, what they said or None)."""
    if not text:
        return text, None
    keep, said = [], []
    for line in text.split("\n"):
        m = _TAG_RE.match(line)
        # In capitals it can only be the tag, even if what follows makes no sense.
        if m and (_means(m.group(1)) is not None or "COMING:" in line.replace(" ", "")):
            said.append(m.group(1))
        else:
            keep.append(line)
    return ("\n".join(keep).rstrip(), said) if said else (text, None)


def _means(said):
    """"soon", ("no", day), ("in", ticks), (day, time), or None when it's just a
    sentence. day: None, days from now, or a weekday's name. time: None, or
    (hour, minute, sure of the half of the day)."""
    s = re.sub(r"[*_<>\[\]\"'.,()]", " ", (said or "").lower().replace("a.m.", "am").replace("p.m.", "pm"))
    s = " ".join(s.split())
    if s in ("soon", "now", "right now", "yes", "on my way"):
        return "soon"
    if s in ("none", "not coming", "never") or re.match(r"^(no|not|cancel\w*)( |$)", s):
        rest = _means(s.partition(" ")[2])
        return "no", rest[0] if isinstance(rest, tuple) and rest[0] not in ("no", "in") else None
    if s in ("later", "later today", "after work", "after school"):
        return 0, _PARTS["evening"]
    m = re.match(r"^in (?:about |~)?(\d{1,3}|an?|half an) ?(min|h|day)", s)
    if m:
        n = {"a": 1, "an": 1, "half an": 0.5}.get(m.group(1)) or int(m.group(1))
        if m.group(2) == "day":
            return int(n), None
        return "in", int(n * (_HOUR if m.group(2) == "h" else _MINUTE))
    day = clock = None
    words = re.sub(r"(\d)\s*(am|pm)\b", r"\1\2", s).split()
    for w in words:
        d = {"today": 0, "tonight": 0, "tomorrow": 1}.get(w)
        if d is None:
            d = next((name for name in _WEEK if w in (name, name[:3], name[:4], name[:5])), None)
        t = re.match(r"^(\d{1,2})(?:[:h](\d{2}))?(am|pm)?$", w)
        if d is not None and day is None:
            day = d
            if w == "tonight" and clock is None:
                clock = _PARTS["evening"]
        elif t:
            h, minute, half = int(t.group(1)), int(t.group(2) or 0), t.group(3)
            if h > 23 or minute > 59 or (half and not 1 <= h <= 12):
                return None
            if half:
                h = h % 12 + (12 if half == "pm" else 0)
            elif words[0] == "tonight" and 5 <= h < 12:
                h, half = h + 12, "pm"
            clock = (h, minute, bool(half) or h > 12 or h == 0)
        elif w in _PARTS:
            if clock is None or w == "midnight":
                clock = _PARTS[w]
            elif not clock[2]:                 # "7 in the evening"
                clock = (clock[0] + (12 if w != "morning" and clock[0] < 12 else 0), clock[1], True)
        elif w not in ("at", "around", "about", "on", "this", "next", "the", "in", "for", "~"):
            return None
    return None if day is None and clock is None else (day, clock)


def _due(meaning, now):
    """When to come, or None when that isn't in the week ahead."""
    if meaning == "soon":
        return now + _SOON
    day, clock = meaning
    if day == "in":
        return now + clock if clock <= _LATEST else None
    today = now - now % _DAY
    if day == 0 and clock == _PARTS["evening"]:
        return max(today + clock[0] * _HOUR, now + _SOON)
    if day is None or (day == 0 and clock):
        h, minute, sure = clock
        times = [today + h * _HOUR + minute * _MINUTE]
        if not sure:
            times.append(times[0] + 12 * _HOUR)          # "7": whichever comes next
        times += [t + _DAY for t in times]               # 1 AM, said at 10 PM
        due = min(t for t in times if t >= now - 30 * _MINUTE)
        return max(due, now + 5 * _MINUTE) if due - now <= _LATEST else None
    h, minute, sure = clock or _PARTS["dinner"]
    if not sure and h <= 8:
        h += 12                                          # "Friday at 6"
    at = h * _HOUR + minute * _MINUTE
    if isinstance(day, str):
        day = (_WEEK.index(day) - _day_index(now)) % 7
        if day == 0 and today + at < now - 30 * _MINUTE:
            day = 7                                      # said on a Friday night: next Friday
    due = today + day * _DAY + at
    return max(due, now + 5 * _MINUTE) if due - now <= _AHEAD else None


def note(said, si, host, save):
    """The reply said they're coming (or not any more). `save`: the save the
    message was sent in."""
    if not said or save is None or save != _save_id.get_current_save_id():
        return
    try:
        now = _now()
        if now is None:
            return
        pair, done = (str(si.sim_id), str(host.sim_id)), []
        with _lock:
            data = _load()
            if data is None:
                return
            visits = data["visits"]
            for line in said:
                meaning = _means(line)
                mine = sorted((v for v in visits if (v["who"], v["to"]) == pair), key=lambda v: v["due"])
                if isinstance(meaning, tuple) and meaning[0] == "no":
                    day = meaning[1]
                    if isinstance(day, str):
                        day = (_WEEK.index(day) - _day_index(now)) % 7
                    that = [v for v in mine if day is not None and _day_index(v["due"]) - _day_index(now) == day]
                    if mine:
                        visits.remove((that or mine)[0])  # no day said: the next one; a later plan stands
                        done.append("off")
                    continue
                due = _due(meaning, now) if meaning is not None else None
                if due is None:
                    _log(f"{si.first_name}: can't use {line!r}")
                    continue
                later = _other_day(due, now)
                if not (_able(si, host) if later else can_come(si, host)):
                    _log(f"{si.first_name}: can't come {line!r}")
                    continue
                for v in mine:
                    if _other_day(v["due"], now) == later:
                        visits.remove(v)
                visits.append({"id": f"{pair[0]}-{now}-{int(later)}", "who": pair[0], "to": pair[1], "made": now, "due": due})
                done.append(_say(due, now))
            if done:
                _save(data)
        if done:
            _log(f"{si.first_name} to {host.first_name}: {said!r} = {', '.join(done)}")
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
