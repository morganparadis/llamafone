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
  - anyone in a bad mood is left out until it lifts, unless the game says the
    two came away closer.

It's written down, with a pop-up, as soon as they've been at it long enough.
A feeling the game adds after that goes into the same memory.

A few feelings are a memory on their own (saving someone's life, comfort
after a death, trust regained). interactions.py passes on every feeling
("sentiment") the game adds.

All timing is the game clock.
"""
import datetime
import os
import re
import threading
import time

from . import save_id as _save_id

_POLL_SECONDS = 5.0
_MINUTE = 1500             # ticks in a sim minute
_DAY = _MINUTE * 60 * 24
_MAX_STEP = 60            # sim minutes one look can add (fast-forward skips a lot)
_GAP = 60                 # sim minutes apart that end a moment; feelings that late still count
_NEAR = 15.0              # meters
_MAX_GROUP = 8

# key: (interaction names, sim minutes needed, "went ... together", "took X ...")
# {k} is the child or children. The names were checked against every
# interaction in the game and its packs (2026-12-22). Socials and mixers with
# similar names never show up as running, so they aren't here.
_ACTIVITIES = (
    ("fishing", r"go_?fishing_|gofishing$|bow_?fishing(_child)?$|^mentor_fishing", 45, "went fishing together", "took {k} fishing"),
    ("campfire", r"^campfire_(gatheraround|play|roastmarsh|singsong)|^bonfire_(hangout|dance|firedance|play|listen_story|tellexagg)|"
                 r"_story(_social)?_campfire|groupstory_\w+_campfire", 30, "sat around a fire together", "sat around a fire with {k}"),
    ("stargazing", r"stargaz(e|ing)", 30, "watched the stars together", "took {k} stargazing"),
    ("cloudgazing", r"(?!)", 30, "watched the clouds together", "watched the clouds with {k}"),      # see _by_day
    ("sledding", r"^generic_snowsportsslope_sled|^snowsportsslope_(start_sled|godownhill_sled$|sledtogether)", 20,
     "went sledding together", "took {k} sledding"),
    ("skiing", r"^generic_snowsportsslope_(ski|snowboard)$|^snowsportsslope_(start_(skiing|snowboarding)|godownhill_(skis|snowboard))", 30,
     "hit the slopes together", "took {k} to the slopes"),
    ("skating", r"^generic_(ice|roller)skate$|^waypoint_skatingrink_skate|^skatingrink_tricks_", 30, "went skating together", "took {k} skating"),
    ("snowpal", r"^snowpal_building", 20, "built a snowpal together", "built a snowpal with {k}"),
    ("snowballs", r"^seasonal_throwing_snowball$", 15, "had a snowball fight", "had a snowball fight with {k}"),
    ("water balloons", r"^seasonal_throwing_waterballoon$", 15, "had a water balloon fight", "had a water balloon fight with {k}"),
    ("swimming", r"^sim-swim$|^(pool|ocean)-swim|^pool-floatonback$|^swim-laps|^terrain-swim(here|around|$|_andchat)|^mentor_swimming", 45,
     "went swimming together", "took {k} swimming"),
    ("treehouse", r"^generic_treehouse$|^super_(social_)?treehouse_(play|enclosure_(play|tellspooky))", 30,
     "played in the treehouse together", "played in the treehouse with {k}"),
    ("treehouse building", r"^super_treehouse_build", 45, "built a treehouse together", "built a treehouse with {k}"),
    ("pumpkins", r"^carving_makerecipe_pumpkin_staging$", 20, "carved pumpkins together", "carved pumpkins with {k}"),
    ("holiday tree", r"^holidaytree_(decorate|lighttree)", 15, "decorated the holiday tree together", "decorated the holiday tree with {k}"),
    ("sand", r"^sandactivities_sandsculpture_(build|joinbuild)", 20, "built a sand sculpture together", "built a sand sculpture with {k}"),
    ("fireworks", r"^festivalfireworks_(watchfireworks|handsparkler_(hold|play))", 15, "watched fireworks together", "watched fireworks with {k}"),
    ("ferris wheel", r"^generic_ferriswheel_ride$", 15, "rode the Ferris wheel together", "took {k} on the Ferris wheel"),
    ("hiking", r"^hikingtrail_(headtosign_(?!solo)|hikearoundwith)", 30, "went hiking together", "took {k} hiking"),
    ("chess", r"^chess_(social|pondermoves)$|^mentor_chess", 45, "played chess together", "played chess with {k}"),
    ("bowling", r"^bowlinglane_(bowl$|playgame|waitforturn|picked_sim)", 30, "went bowling together", "took {k} bowling"),
    ("basketball", r"^basketball_(takeshots|dunks)|^si_basketball_(challenge|dunks|shots|freethrow|practice|dreambig)|^mentor_basketball", 30,
     "played basketball together", "played basketball with {k}"),
    ("karaoke", r"^generic_karaokemachine$|^karaoke_(social_duet|duet_listen|nontieredmenu)|^si_karaokemachine_(solo|tieredmenu)", 20,
     "sang karaoke together", "sang karaoke with {k}"),
    ("dancing", r"^generic_(groupdanc|paireddanc|ballroomdanc)|^(dancetogether|groupdancing|countrydancing|ballroomdancing)_"
                r"(sequence|jigpart|paireddancing_jig|noconstraints)|^social_(paireddancing|ballroomdancing)(_listen|_teens|_group)?$", 20,
     "danced together", "danced with {k}"),
    ("cooking", r"^groupcooking_(join_(start|continue)|mentor|situationholder)", 30, "cooked together", "cooked with {k}"),
    ("riding", r"^(waypoint_)?horseriding_ridearound_|^terrain-horseriding_\w+_horse$", 45,
     "went horseback riding together", "took {k} horseback riding"),
    ("climbing", r"^climbingroute_(average|master|novice)_(climb|practice|meticulous|hitbreaking)", 45, "went climbing together", "took {k} climbing"),
    # One does it for the other: told only when it's known who (see _LEADS).
    ("reading", r"^book_social_(toddlerbed_)?read_?to_?(children|toddleronly)|^book_social_(bed_relax_)?listen_to_reader(_toddler)?$", 15,
     None, "read {k} a story"),
    ("homework", r"^mentor_(child|teen)homework", 20, None, "helped {k} with homework"),
    ("biking", r"^kidsbike_mentor$|^social_kidsbike_teach$", 15, None, "taught {k} to ride a bike"),
)
_ACTIVITIES = tuple((k, re.compile(rx, re.IGNORECASE), m, a, b) for k, rx, m, a, b in _ACTIVITIES)
# Running one of these makes a sim the reader, helper, or teacher.
_LEADS = re.compile(r"read_?to_?(children|toddleronly)|^mentor_|_teach$|kidsbike_mentor", re.IGNORECASE)
# Same words, not the activity.
_NOT = re.compile(r"clean|repair|upgrade|(?<!fireworks_)watch|woohoo|tryforbaby|debug|automation|disabled|autosolve|(?<!auto)picker|chooser|"
                  r"reaction|teleport|rally|_reaper|_dog|mermaid_(sleep|sunbathe)|_fire$|soccerteam|mannequin", re.IGNORECASE)
_LOOKS = 3                # seen together at least this often, however fast time runs

_BAD_MOODS = ("angry", "sad", "tense", "stressed", "embarrassed", "uncomfortable", "bored", "dazed", "scared")
_MOOD_WORDS = {"happy": "happy", "playful": "playful", "flirty": "flirty", "inspired": "inspired", "energized": "energized",
               "confident": "confident"}
_KIDS, _GROWN = ("TODDLER", "CHILD", "TEEN"), ("YOUNGADULT", "ADULT", "ELDER")

# Feelings that are a memory by themselves. The first sim has the feeling
# about the second.
_BIG_FEELINGS = (
    ("lifesaver", r"adoring.*lifesaver", "{b} saved {a}'s life."),
    ("comfort", r"adoring.*console_?death", "{a} and {b} comforted each other after a death."),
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
    human = getattr(si, "is_human", None)
    if human is None:
        # The game's text for a human is just "1".
        species = str(getattr(si, "species", "") or "").upper()
        human = species in ("", "1") or "HUMAN" in species
    return bool(human) and _age(si) in _KIDS + _GROWN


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


def _by_day(key, name, now):
    """Outdoors, the game uses one interaction for both: it's called
    Cloudgaze from 6 AM to 8 PM. Telescopes always look at the stars."""
    hour = now // (_MINUTE * 60) % 24
    return "cloudgazing" if key == "stargazing" and 6 <= hour < 20 and "telescope" not in name.lower() else key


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


def _look(now_ticks):
    """{activity: ({sim_id: sim}, [pairs of ids side by side], {ids leading})}"""
    import services
    doing, leads = {}, {}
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
            key = _by_day(key, name, now_ticks)
            if name not in _seen_names:
                _seen_names.add(name)
                _log(f"{name} counts as {key}")
            doing.setdefault(key, {})[sim.sim_id] = sim
            if _LEADS.search(name):
                leads.setdefault(key, set()).add(sim.sim_id)
            if other is not None and _is_person(other.sim_info):
                doing[key][other.sim_id] = other
    out = {}
    for key, sims in doing.items():
        pairs = [(a, b) for a in sims for b in sims if a < b and _distance(sims[a], sims[b]) <= _NEAR]
        if pairs:
            out[key] = ({i: s for i, s in sims.items() if any(i in p for p in pairs)}, pairs, leads.get(key, set()))
    return out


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
        ready = []
        for key, (sims, pairs, leads) in _look(now).items():
            m = _open.get((zone, key))
            if m is None or m["save"] != save:
                m = _open[(zone, key)] = {"save": save, "zone": zone, "key": key, "start": now, "last": now,
                                          "pairs": {}, "mood": {}, "leads": set()}
            m["last"] = now
            m["leads"] |= leads
            for p in pairs:        # minutes each two spent at it side by side, and in how many looks
                minutes, looks = m["pairs"].get(p, (0, 0))
                m["pairs"][p] = (minutes + (step if looks else 0), looks + 1)
            for i, sim in sims.items():
                m["mood"][i] = _mood(sim.sim_info)
            if "made" not in m and _long(m):
                ready.append(m)
        over = [k for k, m in _open.items() if m["save"] != save or now < m["last"]
                or k[0] != zone or now - m["last"] > _GAP * _MINUTE]
        ended = [_open.pop(k) for k in over]
        _feelings[:] = [f for f in _feelings if 0 <= now - f[0] <= _DAY]
    for m in ready:
        _write_down(m)
    for m in sorted(ended, key=lambda m: m["last"]):
        if m["save"] == save and m["last"] <= now:      # otherwise another save or an earlier time was loaded
            _retell(m) if "made" in m else _write_down(m, over=True)


def on_feeling(actor_id, target_id, bit_name):
    """interactions.py: the game just gave the first sim a feeling about the
    second."""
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
    lead = [s for s in sis if s.sim_id in m["leads"]]
    if not together:           # who read, and to whom?
        others = [s for s in sis if s not in lead]
        if len(lead) != 1 or not others or any(_age(s) not in _KIDS for s in others):
            return None
        what = f"{names[lead[0].sim_id]} {took.format(k=_join([names[s.sim_id] for s in others]))}"
    elif len(grown) == 1 and kids:
        what = f"{names[grown[0].sim_id]} {took.format(k=_join([names[s.sim_id] for s in kids]))}"
    else:
        what = f"{_join([names[s.sim_id] for s in sis])} {together}"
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


def _need(m):
    return next(a[2] for a in _ACTIVITIES if a[0] == m["key"])


def _long(m, share=1):
    """{pair: minutes} who've been at it together long enough."""
    return {p: minutes for p, (minutes, looks) in m["pairs"].items() if minutes >= _need(m) * share and looks >= _LOOKS}


def _write_down(m, over=False):
    """Make the memory if it's one by now. Tried at every look, and once more
    when the moment is over."""
    from . import core_memories
    try:
        long, there = _long(m), _long(m, 0.5)       # someone who joined in later belongs in it too
        sis = {i: core_memories._sim(i) for p in there for i in p}
        sis = {i: s for i, s in sis.items() if s is not None}
        household = core_memories._household_ids()
        felt = _felt(set(sis), m["start"], m["last"] + _GAP * _MINUTE)
        warm = {i for a, b, _w in felt for i in (a, b)}
        sis = {i: s for i, s in sis.items() if i in warm or not any(x in m["mood"].get(i, "") for x in _BAD_MOODS)}

        def _together(a, b):
            return there.get((min(a, b), max(a, b)), 0)

        def _close(a, b):          # one of the two from the played household
            return (str(a) in household or str(b) in household) and (
                core_memories._is_close(sis[a], sis[b]) or core_memories._is_close(sis[b], sis[a])
                or any({x, y} == {a, b} for x, y, _w in felt))
        close = [p for p in long if p[0] in sis and p[1] in sis and _close(*p)]
        if not close:
            if over:
                _log(f"{m['key']} over, no memory: longest {max([mi for mi, _l in m['pairs'].values()] or [0]):.0f} of {_need(m)} min side by side, "
                     f"{len(long)} pair(s) long enough, moods {sorted(m['mood'].values())}")
            return False
        # The two who spent longest, then whoever was there with all of them.
        ids = list(max(close, key=lambda p: (long[p], -p[0], -p[1])))
        for i in sorted(sis):
            if i not in ids and len(ids) < _MAX_GROUP and all(_together(i, j) for j in ids) and any(_close(i, j) for j in ids):
                ids.append(i)
        group = sorted((sis[i] for i in ids), key=lambda s: (_age(s) in _KIDS, -max(_together(s.sim_id, j) for j in ids), s.sim_id))
        keep = set(ids)
        if m.get("tried") == keep:
            return False           # turned down already: they have this one, or one today
        text = _describe(m, group, [f for f in felt if f[0] in keep and f[1] in keep])
        if not text:
            return False
        made = core_memories.add_moment(text, {s.sim_id: core_memories._name(s) for s in group}, m["last"], m["key"])
        _log(f"{m['key']}: {'memory made' if made else 'no memory (already have one, or one today)'}")
        if made:
            m["made"] = (m["last"], text, group)
        else:
            m["tried"] = keep
        return made
    except Exception as e:
        _log(f"writing down {m.get('key')}: {type(e).__name__}: {e}")
        return False


def _retell(m):
    """It's over: add how they came away from it, if the game said so since."""
    from . import core_memories
    try:
        ticks, old, group = m["made"]
        felt = _felt({s.sim_id for s in group}, m["start"], m["last"] + _GAP * _MINUTE)
        new = _describe(m, group, felt) if felt else None
        if new and new != old and core_memories.retell_moment(m["key"], ticks, old, new):
            _log(f"{m['key']}: how they felt was added")
    except Exception as e:
        _log(f"retelling {m.get('key')}: {type(e).__name__}: {e}")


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
