"""
Special everyday moments: "Walt Hansen took Miley Hansen fishing."

Watches what the sims on the current lot are doing. When sims who are close
(family or good friends, at least one from the played household) spend a good
while on something memorable together, side by side, it becomes a core memory
(core_memories.py). Every word comes from what the game reports: who, what,
where, what part of the day, and how they felt. The AI writes none of it.

Kept rare on purpose:
  - each pair remembers each activity once;
  - a sim gets at most one everyday moment per in-game day;
  - anyone in a bad mood at the end is left out, unless the game says the two
    came away closer.

A few feelings are a memory on their own (saving someone's life, comfort
after a death, trust regained). interactions.py passes on every feeling
("sentiment") the game adds.

All timing is the game clock. Nothing here is stored until a moment is over.
"""
import datetime
import os
import re
import threading
import time

from . import save_id as _save_id

_POLL_SECONDS = 10.0
_MINUTE = 1500             # ticks in a sim minute
_DAY = _MINUTE * 60 * 24
_MAX_STEP = 60            # sim minutes one look can add (fast-forward skips a lot)
_GAP = 60                 # sim minutes apart that end a moment; feelings that late still count
_NEAR = 15.0              # meters
_MAX_GROUP = 8

# key: (interaction names, sim minutes needed, "went ... together", "took X ...")
# {k} is the child or children.
_ACTIVITIES = (
    ("fishing", r"fishing", 45, "went fishing together", "took {k} fishing"),
    ("campfire", r"campfire_(?!light|exting|addlog)|bonfire_(hang|firedance|dance)|roast_?marshmallow", 30,
     "sat around a fire together", "sat around a fire with {k}"),
    ("stargazing", r"stargaz", 30, "watched the stars together", "took {k} stargazing"),
    ("cloudgazing", r"cloud_?gaz", 30, "watched the clouds together", "watched the clouds with {k}"),
    ("sledding", r"sledding|sled_", 20, "went sledding together", "took {k} sledding"),
    ("skiing", r"skiing|snowboarding", 30, "hit the slopes together", "took {k} to the slopes"),
    ("skating", r"(ice|roller)_?skat|skating|skate_around", 30, "went skating together", "took {k} skating"),
    ("snowpal", r"snow_?(pal|man)", 20, "built a snowpal together", "built a snowpal with {k}"),
    ("snowballs", r"throwing_?snowball|snowball_?fight", 15, "had a snowball fight", "had a snowball fight with {k}"),
    ("water balloons", r"water_?balloon", 15, "had a water balloon fight", "had a water balloon fight with {k}"),
    ("swimming", r"swim", 45, "went swimming together", "took {k} swimming"),
    ("treehouse", r"treehouse_?play|play.*treehouse", 30, "played in the treehouse together", "played in the treehouse with {k}"),
    ("pumpkins", r"carve.*pumpkin|pumpkin.*carve", 20, "carved pumpkins together", "carved pumpkins with {k}"),
    ("chess", r"chess", 45, "played chess together", "played chess with {k}"),
    ("bowling", r"bowling", 30, "went bowling together", "took {k} bowling"),
    ("basketball", r"basketball", 30, "played basketball together", "played basketball with {k}"),
    ("karaoke", r"karaoke", 20, "sang karaoke together", "sang karaoke with {k}"),
    ("dancing", r"(slow|group)_?dance|dance_?together", 20, "danced together", "danced with {k}"),
    ("cooking", r"group_?cooking", 30, "cooked together", "cooked with {k}"),
    ("riding", r"(ride|riding).*horse|horse.*(ride|riding)", 45, "went horseback riding together", "took {k} horseback riding"),
    ("climbing", r"(rock|mountain)_?climb", 45, "went climbing together", "took {k} climbing"),
    ("reading", r"read_?to_?(child|toddler|infant|sleep)|be_?read_?to|bedtime_?story", 15, None, "read {k} a story"),
    ("homework", r"help.*homework|homework.*help", 20, None, "helped {k} with homework"),
)
_ACTIVITIES = tuple((k, re.compile(rx, re.IGNORECASE), m, a, b) for k, rx, m, a, b in _ACTIVITIES)
# Same words, not the activity.
_NOT = re.compile(r"swim_?(wear|suit)|change_?into|sledgehammer|fish_?bowl|read_?book|_?skill_?book|watch_|discuss|"
                  r"practice_?writing|clean|repair|upgrade|sell|view|browse|picker|mount_fish|bait|teleport", re.IGNORECASE)

_BAD_MOODS = ("angry", "sad", "tense", "embarrassed", "uncomfortable", "bored", "dazed", "scared")
_MOOD_WORDS = {"happy": "happy", "playful": "playful", "flirty": "flirty", "inspired": "inspired", "energized": "energized",
               "confident": "confident"}
_KIDS, _GROWN = ("TODDLER", "CHILD", "TEEN"), ("YOUNGADULT", "ADULT", "ELDER")

# Feelings that are a memory by themselves. The first sim has the feeling
# about the second.
_BIG_FEELINGS = (
    ("lifesaver", r"adoring.*lifesaver", "{b} saved {a}'s life."),
    ("comfort", r"adoring.*console_?death", "{b} comforted {a} after a death, and {a} never forgot it."),
    ("trust", r"close.*regained_?trust", "{a} learned to trust {b} again."),
)

_lock = threading.RLock()
_open = {}                 # (zone, activity key) -> moment under way
_feelings = []             # [(ticks, a_id, b_id, "close" | "adoring")]
_last_look = None
_seen_names = set()
_started = False


def _log(msg):
    try:
        path = os.path.join(os.path.expanduser("~"), "Documents", "Llamafone_Log.txt")
        ts = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        with open(path, "a", encoding="utf-8") as f:
            f.write(f"[{ts}] [moments] {msg}\n")
    except Exception:
        pass


# ---------------------------------------------------------------------------
# What the game says
# ---------------------------------------------------------------------------

def _now():
    from . import core_memories
    return core_memories._now_ticks()


def _zone():
    """The lot being played, or None while loading."""
    try:
        import services
        zone = services.current_zone()
        return zone.id if zone is not None and zone.is_zone_running else None
    except Exception:
        return None


def _age(si):
    return str(getattr(si, "age", "")).replace("Age.", "").upper().replace("_", "")


def _is_person(si):
    species = str(getattr(si, "species", "") or "").upper()
    return (not species or "HUMAN" in species) and _age(si) in _KIDS + _GROWN


def _mood(si):
    try:
        m = si.get_mood()
        return (getattr(m, "__name__", "") or type(m).__name__).lower().replace("mood_", "") if m is not None else ""
    except Exception:
        return ""


def activity_of(name):
    """The memorable activity an interaction belongs to, or None."""
    if not name or _NOT.search(name):
        return None
    for key, rx, _m, _a, _b in _ACTIVITIES:
        if rx.search(name):
            return key
    return None


def running(sim):
    """[(interaction name, the sim it's aimed at or None)] right now."""
    out = []
    for si in list(getattr(sim, "si_state", None) or ()):
        name = getattr(si, "__name__", None) or type(si).__name__
        target = getattr(si, "target", None)
        out.append((name, target if getattr(target, "is_sim", False) else None))
    return out


def _distance(a, b):
    try:
        p, q = a.position, b.position
        return ((p.x - q.x) ** 2 + (p.y - q.y) ** 2 + (p.z - q.z) ** 2) ** 0.5
    except Exception:
        return 0.0             # can't tell: the same lot is close enough


def _look():
    """{activity: {sim_id: sim}}, only sims with company."""
    import services
    doing = {}
    for sim in list(services.sim_info_manager().instanced_sims_gen()):
        if not _is_person(sim.sim_info):
            continue
        try:
            now = running(sim)
        except Exception:
            continue           # the list changed while it was read
        for name, other in now:
            key = activity_of(name)
            if key is None:
                continue
            if name not in _seen_names:
                _seen_names.add(name)
                _log(f"{name} counts as {key}")
            doing.setdefault(key, {})[sim.sim_id] = sim
            if other is not None and _is_person(other.sim_info):
                doing[key][other.sim_id] = other
    return {key: near for key, sims in doing.items()
            for near in [{i: s for i, s in sims.items()
                          if any(j != i and _distance(s, o) <= _NEAR for j, o in sims.items())}] if near}


# ---------------------------------------------------------------------------
# Watching
# ---------------------------------------------------------------------------

def poll():
    """One look. A moment ends when nobody's been at it for an hour, or the
    player leaves the lot."""
    global _last_look
    from . import core_memories
    if not core_memories.enabled():
        return
    zone, save = _zone(), None
    if zone is not None:
        save = _save_id.get_current_save_id()
    now = _now() if save is not None else None
    if now is None:
        return
    with _lock:
        step = 0
        if _last_look is not None and _last_look[:2] == (save, zone) and now >= _last_look[2]:
            step = min(_MAX_STEP, (now - _last_look[2]) / _MINUTE)
        _last_look = (save, zone, now)
        for key, sims in _look().items():
            m = _open.get((zone, key))
            if m is None or m["save"] != save:
                m = _open[(zone, key)] = {"save": save, "zone": zone, "key": key, "start": now, "last": now,
                                          "minutes": {}, "mood": {}}
            m["last"] = now
            for i, sim in sims.items():
                m["minutes"][i] = m["minutes"].get(i, 0) + (step if i in m["minutes"] else 0)
                m["mood"][i] = _mood(sim.sim_info)
        over = [k for k, m in _open.items() if m["save"] != save or now < m["last"]
                or k[0] != zone or now - m["last"] > _GAP * _MINUTE]
        ended = [_open.pop(k) for k in over]
        _feelings[:] = [f for f in _feelings if 0 <= now - f[0] <= _DAY]
    for m in ended:
        if m["save"] == save and m["last"] <= now:      # otherwise another save or an earlier time was loaded
            _finish(m)


def on_feeling(actor_id, target_id, bit_name):
    """interactions.py: the game just gave one sim a feeling about another."""
    from . import core_memories
    n = (bit_name or "").lower()
    if "sentiment" not in n or not core_memories.enabled():
        return
    now = _now()
    if now is None or _zone() is None:       # feelings put back while loading aren't new
        return
    word = "close" if "close to" in n else "adoring" if "adoring" in n else None
    if word is None:
        return
    with _lock:
        _feelings.append((now, int(actor_id), int(target_id), word))
    for key, rx, text in _BIG_FEELINGS:
        if re.search(rx, n.replace(" ", "")):
            a, b = core_memories._sim(actor_id), core_memories._sim(target_id)
            if a is not None and b is not None and _is_person(a) and _is_person(b):
                an, bn = core_memories._name(a), core_memories._name(b)
                core_memories.add_moment(text.format(a=an, b=bn), {a.sim_id: an, b.sim_id: bn}, now, "feeling:" + key)
            return


# ---------------------------------------------------------------------------
# Writing it down
# ---------------------------------------------------------------------------

def _join(names):
    return names[0] if len(names) == 1 else ", ".join(names[:-1]) + " and " + names[-1]


def _where(zone, sis):
    """' at home', " at Walt's place", ' at Lakeside in Granite Falls'"""
    from . import core_memories, trips
    household = core_memories._household_ids()
    for si in sorted(sis, key=lambda s: str(s.sim_id) not in household):
        if zone and getattr(getattr(si, "household", None), "home_zone_id", None) == zone:
            return " at home" if str(si.sim_id) in household else f" at {si.first_name}'s place"
    lot, world = trips._lot_name(zone), trips._world_name(zone)
    if lot and world:
        return f" at {lot} in {world}"
    return f" at {lot}" if lot else f" in {world}" if world else ""


def _felt(ids, start, end):
    """[(a, b, word)] feelings between these sims from this moment."""
    out = []
    for t, a, b, word in _feelings:
        if start <= t <= end and a in ids and b in ids and (a, b, word) not in out:
            out.append((a, b, word))
    return out


def _describe(m, sis, felt):
    """The sentence, or None if it can't be told truthfully."""
    from . import milestones
    _k, _rx, _min, together, took = next(a for a in _ACTIVITIES if a[0] == m["key"])
    full = {si.sim_id: f"{si.first_name} {si.last_name}".strip() for si in sis}
    names = full if len(sis) == 2 else {si.sim_id: si.first_name for si in sis}
    grown, kids = [s for s in sis if _age(s) in _GROWN], [s for s in sis if _age(s) in _KIDS]
    if len(grown) == 1 and kids:
        what = f"{names[grown[0].sim_id]} {took.format(k=_join([names[s.sim_id] for s in kids]))}"
    elif together:
        what = f"{_join([names[s.sim_id] for s in sis])} {together}"
    else:
        return None            # two adults around one child: who read the story?
    part = milestones._part_of_day(m["start"])
    text = f"{what}{_where(m['zone'], sis)} one {part}."
    first = {si.sim_id: si.first_name for si in sis}
    if felt:
        a, b, word = felt[0]
        if word == "close":
            both = (b, a, "close") in felt
            text += (f" {first[a]} and {first[b]} came away feeling close to each other." if both
                     else f" {first[a]} came away feeling close to {first[b]}.")
        else:
            text += f" {first[a]} came away adoring {first[b]}."
    else:
        moods = {_MOOD_WORDS.get(m["mood"].get(si.sim_id)) for si in sis}
        if len(moods) == 1 and None not in moods:
            text += f" {'Both' if len(sis) == 2 else 'All'} of them were {moods.pop()}."
    return text


def _finish(m):
    from . import core_memories
    try:
        need = next(a[2] for a in _ACTIVITIES if a[0] == m["key"])
        ids = {i for i, minutes in m["minutes"].items() if minutes >= need}
        sis = {i: core_memories._sim(i) for i in ids}
        sis = {i: s for i, s in sis.items() if s is not None}
        household = core_memories._household_ids()
        felt = _felt(set(sis), m["start"], m["last"] + _GAP * _MINUTE)
        warm = {i for a, b, _w in felt for i in (a, b)}
        sis = {i: s for i, s in sis.items() if i in warm or not any(x in m["mood"].get(i, "") for x in _BAD_MOODS)}
        ours = [s for i, s in sis.items() if str(i) in household]

        def _belongs(s):       # close to somebody here, one of the two from the played household
            others = sis.values() if s in ours else ours
            return any(o is not s and (core_memories._is_close(s, o) or core_memories._is_close(o, s)
                                       or any({a, b} == {s.sim_id, o.sim_id} for a, b, _w in felt)) for o in others)
        group = [s for s in sis.values() if _belongs(s)]
        if len(group) < 2 or not any(s in ours for s in group):
            return False
        group.sort(key=lambda s: (_age(s) in _KIDS, -m["minutes"][s.sim_id], s.sim_id))
        group = group[:_MAX_GROUP]
        keep = {s.sim_id for s in group}
        text = _describe(m, group, [f for f in felt if f[0] in keep and f[1] in keep])
        if not text:
            return False
        return core_memories.add_moment(text, {s.sim_id: core_memories._name(s) for s in group}, m["last"], m["key"])
    except Exception as e:
        _log(f"finishing {m.get('key')}: {type(e).__name__}: {e}")
        return False


def _loop():
    while True:
        time.sleep(_POLL_SECONDS)
        try:
            poll()
        except Exception as e:
            _log(f"poll: {type(e).__name__}: {e}")


def start_watcher():
    global _started
    if _started:
        return
    _started = True
    threading.Thread(target=_loop, daemon=True, name="Llamafone-Moments").start()
    _log("watcher started")
