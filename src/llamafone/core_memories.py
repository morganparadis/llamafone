"""
Core memories: the moments that define a relationship and never fade.

Journal messages, life events, and trips drop out of prompts after about a
week of game time. A core memory stays in every call and text between the
sims who were part of it, permanently.

Where they come from:
  - Recorded events: weddings, births, marriages ending, deaths
    (Milestones.json) and finished trips (Trips.json). sync() reads those
    files; it never changes them.
  - Conversations the player's sim took part in (a text or call they sent,
    or a reply). The AI may add one CORE_MEMORY line when the exchange was
    life-changing; at most one per pair per in-game day. Messages sims send
    on their own never create one: the AI sometimes invents details in
    those, and an invention must not become permanent history.
  - Everyday moments the game shows happening: close sims fishing together,
    a bedtime story (moments.py). Written from game facts, not by the AI.
  - The player, who can also edit, pin, and remove them (Settings > Manage
    contacts > a sim > Core memories).

Only the sims who were part of it (`members`) have the memory. Everyone else
still hears about events the way news spreads (phone._heard_after_days).
Memories go into one-to-one calls and texts only, never group texts or
Llamagram, where other sims would read them.

Stored per save in CoreMemories.json, hand-editable:
  {"v": 1, "since_ticks": when this save started collecting,
   "memories": [{"id", "kind", "text", "ticks" (None = undated),
                 "members": {sim_id: "First Last"}, "core_ids": [sim ids],
                 "source", "pinned", "removed", "edited", "timestamp"}]}
Nothing is ever deleted: Remove sets "removed", which also keeps the same
event from being added back. All timing is the game clock.
"""
import datetime
import json
import os
import random
import re
import threading
import time
import uuid

from . import config
from . import save_id as _save_id
from .i18n import Written, tr, tr_sentences

_FILENAME = "CoreMemories.json"
_TICKS_PER_DAY = 1500 * 60 * 24
_BIG = ("wedding", "birth", "death", "marriage_ended", "trip")   # in every prompt, however many there are
_PROMPT_MAX = 8            # of the others, per pair in a prompt, pinned first
_LOOK_BACK_CHANCE = 0.1    # a text or call a sim starts may bring up an old memory this often...
_LOOK_BACK_AFTER = 7.0     # ...once the memory is this many in-game days old
_LOOK_BACK_EVERY = 14.0    # ...and this long since the last time, per pair
_LOOK_BACK_KINDS = ("wedding", "birth", "trip", "moment")
_MAX_CHARS = 240
_SAME_EVENT_DAYS = 3.0     # same people + same kind this close = one event
_POPUP_DAYS = 1.0          # older events are added quietly
_BIRTH_DAYS = 1.0          # a birth's witnesses and newborns belong to it only this close
_CLOSE_FRIENDSHIP = 60
_SAVE_TRIES = 12           # about a third of a second in all

_lock = threading.RLock()

# On its own line in any dressing the model adds (bold, brackets, a full-width
# colon), or tacked onto the end of a sentence (underscore form only there).
_TAG_RE = re.compile(r"^(?:[\s*_>`#\[(<\-]*CORE[ _]MEMORY|(.*?)[\s*_`\[(<]*\bCORE_MEMORY)[\s*_`]*[:\uff1a]\s*(.*)$",
                     re.IGNORECASE)
_NOTHING_RE = re.compile(r"^\W*(?:(?:none|n/?a|no|nothing|not applicable|no core memory)\W*|none\b.*)$", re.IGNORECASE)


def _log(msg):
    try:
        path = os.path.join(os.path.expanduser("~"), "Documents", "Llamafone_Log.txt")
        ts = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        with open(path, "a", encoding="utf-8") as f:
            f.write(f"[{ts}] [memories] {msg}\n")
    except Exception:
        pass


def enabled():
    try:
        return bool(config.get_core_memories_enabled())
    except Exception:
        return True


def _popups():
    try:
        return bool(config.get_core_memory_popups())
    except Exception:
        return True


# ---------------------------------------------------------------------------
# Storage
# ---------------------------------------------------------------------------

def _load(path=None):
    """The save's memories, or None when no save is identified or the file
    can't be read (never overwrite a file we couldn't read). Locked: on
    Windows a file that's open for reading can't be replaced, so a read
    during a save would make the save fail and lose the memory."""
    p = path or _save_id.data_path(_FILENAME)
    if not p:
        return None
    try:
        with _lock:
            with open(p, "r", encoding="utf-8") as f:
                data = json.load(f)
        if isinstance(data, dict) and isinstance(data.get("memories"), list):
            return data
        _log("load failed (unexpected contents); not overwriting")
        return None
    except FileNotFoundError:
        return {"v": 1, "since_ticks": None, "memories": []}
    except Exception as e:
        _log(f"load failed ({type(e).__name__}: {e}); not overwriting")
        return None


def _save(data, path=None):
    """`path`: where `data` was loaded from, so a save switch in between
    can't write one save's memories into another."""
    p = path or _save_id.data_path(_FILENAME)
    if not p:
        return False
    try:
        tmp = p + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
        # Antivirus or indexing can hold the file for a moment on Windows.
        for tries_left in range(_SAVE_TRIES - 1, -1, -1):
            try:
                os.replace(tmp, p)
                return True
            except PermissionError:
                if not tries_left:
                    raise
                time.sleep(0.03)
    except Exception as e:
        _log(f"save failed: {type(e).__name__}: {e}")
        return False


# ---------------------------------------------------------------------------
# Game reads
# ---------------------------------------------------------------------------

def _now_ticks():
    try:
        from . import journal
        return journal._now_ingame_ticks()
    except Exception:
        return None


def _name(si):
    return f"{getattr(si, 'first_name', '') or ''} {getattr(si, 'last_name', '') or ''}".strip()


def _sim(sim_id):
    try:
        import services
        return services.sim_info_manager().get(int(sim_id))
    except Exception:
        return None


def _name_of(sim_id, fallback=None):
    si = _sim(sim_id)
    return (_name(si) if si is not None else "") or fallback


def _household_ids():
    try:
        import services
        hh = services.active_household()
        return {str(s.sim_id) for s in hh.sim_info_gen()} if hh is not None else set()
    except Exception:
        return set()


def _newborn_names(parent_id):
    """Names of this sim's babies under a day old (not an older sibling
    who's still a baby)."""
    try:
        from . import births
        return sorted(si.first_name for si in births._newborns(_sim(parent_id), max_age_days=_BIRTH_DAYS,
                                                               require_parent=True)
                      if getattr(si, "first_name", ""))
    except Exception:
        return []


def _is_dead(si):
    try:
        v = getattr(si, "is_dead", False)
        return bool(v() if callable(v) else v)
    except Exception:
        return False


def _is_close(si, other_si):
    """Family of, or a good friend of, other_si."""
    try:
        from . import phone, sim_context
        import services
        entry = sim_context._read_relationship_for_target(
            si.relationship_tracker, other_si.sim_id, services.sim_info_manager()) or {}
        if (entry.get("friendship") or 0) >= _CLOSE_FRIENDSHIP:
            return True
        contact = dict(entry, sim_info=other_si, name=_name(other_si))
        return bool(phone._get_family_relationship(other_si, contact, recipient=si))
    except Exception:
        return False


def _mourners(dead_si, household_ids):
    """{id: name} of living sims close to the one who died."""
    out = {}
    ids = set(household_ids)
    try:
        ids |= {str(t) for t in dead_si.relationship_tracker.target_sim_gen()}
    except Exception:
        pass
    ids.discard(str(dead_si.sim_id))
    for sid in ids:
        si = _sim(sid)
        if si is not None and not _is_dead(si) and _is_close(si, dead_si):
            out[sid] = _name(si)
    return out


# ---------------------------------------------------------------------------
# Adding
# ---------------------------------------------------------------------------

def _clean(text):
    t = re.sub(r"\s+", " ", (text or "").replace("*", "")).strip()
    # Quotes around the whole sentence go; a quote inside it keeps both ends.
    if len(t) > 1 and (t[0], t[-1]) in (('"', '"'), ("'", "'"), ("“", "”")) and t[0] not in t[1:-1] and t[-1] not in t[1:-1]:
        t = t[1:-1].strip()
    if len(t) > _MAX_CHARS:
        t = t[:_MAX_CHARS - 1].rsplit(" ", 1)[0] + "…"
    return t


def _entry(kind, text, members, ticks, core_ids=None, source="event", timestamp=None):
    return {
        "id": "mem_" + uuid.uuid4().hex[:10],
        "kind": kind,
        "text": _clean(text),
        "ticks": ticks,
        "members": {str(k): v for k, v in members.items()},
        "core_ids": sorted(str(i) for i in (core_ids or members)),
        "source": source,
        "pinned": False,
        "removed": False,
        "edited": False,
        "timestamp": timestamp or datetime.datetime.now().isoformat(),   # identity only
    }


def _separated(data, events, new, a, b):
    """Did this couple's status change the other way between a and b (a
    divorce between two weddings, a wedding between two divorces)?"""
    lo, hi = min(a, b), max(a, b)
    other_kind = "marriage_ended" if new["kind"] == "wedding" else "wedding"
    types, key = ((("divorce_or_widowed",), "ex_id") if new["kind"] == "wedding"
                  else (("marriage", "remarriage"), "spouse_id"))
    pair = set(new["core_ids"])
    if any(m.get("kind") == other_kind and m.get("core_ids") == new["core_ids"]
           and m.get("ticks") is not None and lo < m["ticks"] < hi for m in data["memories"]):
        return True
    return any(e.get("type") in types and str(e.get("sim_id")) in pair
               and (not e.get(key) or str(e[key]) in pair)
               and e.get("sim_ticks") is not None and lo < e["sim_ticks"] < hi for e in events)


def _find_same(data, events, new):
    """The same event already stored, or None (removed ones count, so
    removing sticks). One event can be recorded more than once:
      - sessions played again without saving record it a little apart, so
        same people + same kind within a few in-game days is one event;
      - each spouse is scanned separately, sometimes days apart, so a second
        wedding needs a divorce in between (and the other way around)."""
    for m in data["memories"]:
        if m.get("kind") != new["kind"]:
            continue
        if new["kind"] == "trip":
            if m.get("source") == new["source"]:
                return m
            continue
        if m.get("core_ids") != new["core_ids"]:
            continue
        a, b = m.get("ticks"), new.get("ticks")
        if a is not None and b is not None and abs(a - b) / _TICKS_PER_DAY <= _SAME_EVENT_DAYS:
            return m
        if new["kind"] in ("wedding", "marriage_ended"):
            # Undated = recorded before events had a game time, so oldest.
            if not _separated(data, events, new, float("-inf") if a is None else a,
                              float("-inf") if b is None else b):
                return m
        elif a is None or b is None:
            # Undated births: the same entry again, not a different baby.
            if new["kind"] != "birth" or (a is None and b is None and m.get("timestamp") == new.get("timestamp")):
                return m
    return None


def _there(names):
    return f" {', '.join(names)} {'was' if len(names) == 1 else 'were'} there." if names else ""


def _catch_up(m, new, now):
    """Bring a stored memory up to date with its event: who was at a birth
    is written a few seconds after the birth itself, a trip closed too early
    is reopened, and an event replayed after going back to an older save
    happens at the new time. Wording the player changed is kept. Returns
    True if anything changed."""
    before = json.dumps(m, sort_keys=True)
    if m.get("ticks") is not None and new["ticks"] is not None and m["ticks"] > now:
        m["ticks"] = new["ticks"]
    same_record = new["kind"] == "trip" or m.get("timestamp") == new["timestamp"]
    joined = {k: v for k, v in new["members"].items() if k not in m["members"]}
    if new["kind"] == "trip":
        m["ticks"] = new["ticks"]
        m["members"].update(joined)
        if not m.get("edited"):
            m["text"] = new["text"]
    elif new["kind"] == "birth" and same_record and joined:
        old = _there([n for i, n in m["members"].items() if i not in m["core_ids"]])
        m["members"].update(joined)
        if not m.get("edited"):
            text = m["text"][:-len(old)] if old and m["text"].endswith(old) else m["text"]
            m["text"] = _clean(text + _there([n for i, n in m["members"].items() if i not in m["core_ids"]]))
    return json.dumps(m, sort_keys=True) != before


def _read_events():
    """(milestone events, sim snapshots)"""
    from . import milestones
    try:
        return milestones._load_milestones(), milestones._load_snapshots()
    except Exception as e:
        _log(f"reading milestones failed: {type(e).__name__}: {e}")
        return [], {}


def _event_candidates(data, events, snaps, household_ids, first_run, now):
    """Core memories the recorded events support, for this household."""
    from . import trips
    out = []
    since = data.get("since_ticks")
    # The snapshot's spouse goes with a sim's most recent wedding only.
    last_wedding = {str(e.get("sim_id")): i for i, e in enumerate(events) if e.get("type") in ("marriage", "remarriage")}

    for n, ev in enumerate(events):
        kind, sid, ticks = ev.get("type"), str(ev.get("sim_id") or ""), ev.get("sim_ticks")
        if not sid:
            continue
        name = _name_of(sid, ev.get("sim_name")) or ev.get("sim_name")
        stamp = ev.get("timestamp")

        if kind in ("marriage", "remarriage"):
            # Events recorded before v4.0 don't say who they married; the
            # snapshot does, as long as they're still together.
            other = ev.get("spouse_id")
            if not other and last_wedding[sid] == n:
                other = (snaps.get(sid) or {}).get("spouse_id")
            other_name = _name_of(other) if other else None
            if not other_name or not household_ids & {sid, str(other)}:
                continue
            a, b = sorted(((sid, name), (str(other), other_name)))
            out.append(_entry("wedding", f"{a[1]} and {b[1]} got married.", dict((a, b)), ticks, timestamp=stamp))

        elif kind == "pregnancy_end":
            if "mirror_of" in ev:
                continue   # the other parent's copy of the same birth
            other = next((str(m.get("sim_id")) for m in events
                          if m.get("type") == kind and str(m.get("mirror_of") or "") == sid
                          and m.get("timestamp") == stamp), None)
            parents = {sid: name}
            if other and _name_of(other):
                parents[other] = _name_of(other)
            members = dict(parents)
            for t in ev.get("told") or []:
                # The witness list can hold people from this parent's NEXT birth.
                if (t.get("how") == "present" and _name_of(t.get("to"))
                        and (ticks is None or t.get("ticks") is None
                             or abs(t["ticks"] - ticks) / _TICKS_PER_DAY <= _BIRTH_DAYS)):
                    members[str(t["to"])] = _name_of(t["to"])
            if len(members) < 2 or not household_ids & set(members):
                continue
            who = " and ".join(parents.values())
            babies = _newborn_names(sid) if ticks is not None and 0 <= now - ticks <= _BIRTH_DAYS * _TICKS_PER_DAY else []
            there = [m for i, m in members.items() if i not in parents]
            text = (f"{who} had {'a baby, ' if len(babies) == 1 else ''}{' and '.join(babies)}." if babies
                    else f"{who} had a baby.") + _there(there)
            out.append(_entry("birth", text, members, ticks, core_ids=parents, timestamp=stamp))

        elif kind in ("divorce_or_widowed", "death"):
            # Only from when this save started collecting: an old "no longer
            # married" doesn't say who left or why.
            if first_run or ticks is None or since is None or ticks < since:
                continue
            si = _sim(sid)
            if kind == "death":
                if si is None or not _is_dead(si):
                    continue
                members = _mourners(si, household_ids)
                if len(members) < 2 or not household_ids & set(members):
                    continue
                out.append(_entry("death", f"{name} passed away.", members, ticks, core_ids=[sid], timestamp=stamp))
            else:
                other = ev.get("ex_id")
                ex = _sim(other) if other else None
                if si is None or ex is None or _is_dead(si) or _is_dead(ex) or not household_ids & {sid, str(other)}:
                    continue
                a, b = sorted(((sid, name), (str(other), _name(ex))))
                out.append(_entry("marriage_ended", f"{a[1]} and {b[1]}'s marriage ended.", dict((a, b)), ticks, timestamp=stamp))

    for t in ((trips._load() or {}).get("trips") or []):
        members = {str(k): v for k, v in (t.get("members") or {}).items()}
        if t.get("end_ticks") is None or len(members) < 2 or not household_ids & set(members):
            continue
        noun = "vacation" if t.get("kind") == "vacation" else "getaway"
        names = [n.split(" ")[0] for n in members.values()]
        who = ", ".join(names[:-1]) + " and " + names[-1]
        out.append(_entry("trip", f"{who} went on a {noun} together to {trips._place(t)}.", members,
                          t["end_ticks"], source=f"trip:{t.get('id')}"))
    return out


def sync():
    """Turn newly recorded events into core memories. Cheap; called every
    minute by the trip watcher and before each prompt. Returns how many
    were added."""
    if not enabled():
        return 0
    try:
        now = _now_ticks()
        household = _household_ids()
        if now is None or not household:
            return 0
        added, changed = [], False
        with _lock:
            save = _save_id.get_current_save_id()
            path = _save_id.data_path(_FILENAME)
            data = _load(path)
            if save is None or data is None:
                return 0
            first_run = data.get("since_ticks") is None
            events, snaps = _read_events()
            for new in _event_candidates(data, events, snaps, household, first_run, now):
                if new["ticks"] is not None and new["ticks"] > now:
                    continue   # from a session that was rolled back
                same = _find_same(data, events, new)
                if same is None:
                    data["memories"].append(new)
                    added.append(new)
                elif _catch_up(same, new, now):
                    changed = True
            if first_run or data["since_ticks"] > now:   # later than now: went back to an older save
                data["since_ticks"] = now
                changed = True
            if not added and not changed:
                return 0
            if _save_id.get_current_save_id() != save:
                _log("save changed mid-sync; nothing written")
                return 0
            if not _save(data, path):
                return 0
        if not added and not first_run:
            return 0
        _log(f"added {len(added)} core memories from recorded events{' (first run on this save)' if first_run else ''}")
        if added and first_run:
            _popup("Core memories", f"Llamafone remembered {len(added)} big moment{'s' if len(added) != 1 else ''} from this save. "
                                    "See them in Llamafone > Settings > Manage contacts.")
        elif not first_run:
            for m in added:
                if m["ticks"] is not None and (now - m["ticks"]) / _TICKS_PER_DAY <= _POPUP_DAYS:
                    _popup("New core memory", m["text"])
        return len(added)
    except Exception as e:
        _log(f"sync failed: {type(e).__name__}: {e}")
        return 0


def _popup(title, text):
    if not _popups():
        return
    try:
        from . import notifications
        notifications.show(title, tr_sentences(text))
    except Exception as e:
        _log(f"popup failed: {type(e).__name__}: {e}")


def add_moment(text, members, ticks, key):
    """An everyday moment (moments.py). Each pair remembers each activity
    once (removed ones count, so removing sticks), and nobody gets two in
    one in-game day. A moment later than now was undone by going back to an
    older save, so it doesn't count."""
    if not text or len(members) < 2 or ticks is None or not enabled():
        return False
    try:
        household, ids = _household_ids(), {str(i) for i in members}
        if not household & ids:
            return False
        source, big = f"moment:{key}", key.startswith("feeling:")
        with _lock:
            path = _save_id.data_path(_FILENAME)
            data = _load(path)
            if data is None:
                return False
            moments = [m for m in data["memories"] if m.get("kind") == "moment" and m.get("ticks") is not None]
            undone = next((m for m in moments if m["ticks"] > ticks and m.get("source") == source
                           and ids == set(m.get("members") or {})), None)
            if undone is not None and undone.get("removed"):
                return False
            old = [m for m in moments if m["ticks"] <= ticks]
            known = [set(m.get("members") or {}) for m in old if m.get("source") == source]
            pairs = [{a, b} for a in ids for b in ids if a < b and household & {a, b}]
            if all(any(p <= k for k in known) for p in pairs):
                return False
            if not big and any(ids & set(m.get("members") or {}) and ticks - m["ticks"] < _TICKS_PER_DAY
                               and not str(m.get("source")).startswith("moment:feeling:") for m in old):
                _log(f"a second everyday moment in one day, not kept: {text}")
                return False
            if undone is not None:         # it happens again, now for real: one memory, not two
                undone["ticks"] = ticks
                if not undone.get("edited"):
                    undone["text"] = text
            else:
                data["memories"].append(_entry("moment", text, members, ticks, source=source))
            if not _save(data, path):
                return False
        _log(f"moment: {text}")
        _popup("New core memory", text)
        return True
    except Exception as e:
        _log(f"add_moment failed: {type(e).__name__}: {e}")
        return False


def retell_moment(key, ticks, old, new):
    """A feeling the game added after the moment was written down. Never
    touches one the player edited or removed."""
    try:
        with _lock:
            path = _save_id.data_path(_FILENAME)
            data = _load(path)
            m = next((m for m in (data or {}).get("memories", ()) if m.get("source") == f"moment:{key}" and m.get("ticks") == ticks
                      and m.get("text") == old and not m.get("edited") and not m.get("removed")), None)
            if m is None:
                return False
            m["text"] = new
            return bool(_save(data, path))
    except Exception as e:
        _log(f"retell_moment failed: {type(e).__name__}: {e}")
        return False


# ---------------------------------------------------------------------------
# Conversations
# ---------------------------------------------------------------------------

def current_save():
    """Taken when a message is sent and handed to record_conversation: a slow
    AI can answer after the player has loaded a different save."""
    return _save_id.get_current_save_id()


def conversation_rule(other_name, main_name):
    """Added to the reply prompts. Empty when the feature is off."""
    if not enabled() or _save_id.get_current_save_id() is None:
        return ""
    return (
        "\n\n# Core memory (almost never)\n"
        f"If THIS exchange is a turning point {other_name} and {main_name} will remember for the rest of their "
        "lives, add one more final line:\n"
        "CORE_MEMORY: <one past-tense sentence, under 25 words, naming both of them and saying what happened>\n"
        "That means a first \"I love you,\" a proposal, a breakup, a devastating fight, a confession, a betrayal, "
        "or making up after years. It has to have actually been said in this exchange. NEVER for plans, news, "
        "compliments, flirting, small arguments, or ordinary affection, and never for something already listed "
        "under core memories. Weddings, births, deaths, and trips are recorded separately. "
        "At least 49 out of 50 replies have no CORE_MEMORY line."
    )


def take_tag(text):
    """(text without any CORE_MEMORY line, the sentence or None)."""
    if not text:
        return text, None
    keep, found, waiting = [], None, False
    for line in text.split("\n"):
        m = _TAG_RE.match(line)
        if m:
            if m.group(1):
                keep.append(m.group(1).rstrip())
            s = _clean(m.group(2).strip().strip("<>[]()`_").strip())
            waiting = not s
        elif waiting and line.strip():
            # The sentence came on the line after the tag.
            waiting = False
            if re.match(r"^[\s*_]*MOOD", line, re.IGNORECASE):
                keep.append(line)
                continue
            s = _clean(line)
        else:
            keep.append(line)
            continue
        if s and not _NOTHING_RE.match(s):
            found = found or s
    return "\n".join(keep).rstrip(), found


def record_conversation(sentence, contact_si, household_si, save=None):
    """Store a memory the AI flagged in an exchange. At most one per pair
    per in-game day. `save`: current_save() from when the message was sent."""
    if not sentence or contact_si is None or household_si is None or not enabled():
        return False
    try:
        now = _now_ticks()
        members = {str(contact_si.sim_id): _name(contact_si), str(household_si.sim_id): _name(household_si)}
        if len(members) < 2:
            return False
        with _lock:
            path = _save_id.data_path(_FILENAME)
            if save is not None and current_save() != save:
                _log(f"a different save is loaded now; conversation memory not stored: {sentence}")
                return False
            data = _load(path)
            if data is None:
                return False
            for m in data["memories"]:
                if m.get("kind") != "conversation" or set(m.get("core_ids") or []) != set(members):
                    continue
                if (m.get("text") or "").lower() == sentence.lower():
                    return False
                t = m.get("ticks")
                if t is not None and now is not None and 0 <= now - t < _TICKS_PER_DAY:
                    _log(f"skipped a second conversation memory in one day: {sentence}")
                    return False
            data["memories"].append(_entry("conversation", sentence, members, now, source="conversation"))
            if not _save(data, path):
                return False
        _log(f"conversation memory: {sentence}")
        _popup("New core memory", sentence)
        return True
    except Exception as e:
        _log(f"record_conversation failed: {type(e).__name__}: {e}")
        return False


# ---------------------------------------------------------------------------
# Reading / player edits
# ---------------------------------------------------------------------------

def for_pair(a_id, b_id):
    """Every memory these two share, newest first (undated last)."""
    data = _load()
    if not data:
        return []
    pair = {str(a_id), str(b_id)}
    got = [m for m in data["memories"]
           if not m.get("removed") and m.get("text") and pair <= set(m.get("members") or {})]
    return sorted(got, key=lambda m: -1 if m.get("ticks") is None else m["ticks"], reverse=True)


def _change(mem_id, **fields):
    with _lock:
        path = _save_id.data_path(_FILENAME)
        data = _load(path)
        if data is None:
            return False
        for m in data["memories"]:
            if m.get("id") == mem_id:
                m.update(fields)
                return _save(data, path)
    return False


def edit(mem_id, text):
    text = _clean(text)
    return bool(text) and _change(mem_id, text=text, edited=True)


def set_pinned(mem_id, pinned):
    return _change(mem_id, pinned=bool(pinned))


def remove(mem_id):
    return _change(mem_id, removed=True)


def add_by_player(a_si, b_si, text):
    """Undated: when it was typed isn't when it happened."""
    text = _clean(text)
    if not text or a_si is None or b_si is None:
        return False
    with _lock:
        path = _save_id.data_path(_FILENAME)
        data = _load(path)
        if data is None:
            return False
        data["memories"].append(_entry(
            "written", text, {str(a_si.sim_id): _name(a_si), str(b_si.sim_id): _name(b_si)}, None, source="player"))
        return _save(data, path)


def _when(m, now):
    try:
        from . import milestones
        if m.get("ticks") is None or now is None or m["ticks"] > now:
            return None
        return milestones.in_game_when(m["ticks"], now)
    except Exception:
        return None


def _undone(m):
    """A death that isn't so: the player went back to before it (or the sim
    was brought back). Kept in the file, left out of prompts."""
    if m.get("kind") != "death":
        return False
    si = _sim((m.get("core_ids") or [None])[0])
    return si is not None and not _is_dead(si)


def _look_back(mems, now, contact_id, recipient_id):
    """Now and then, one old memory the contact may reminisce about, or None.
    Noted in the file, so it stays rare across restarts."""
    if now is None or random.random() >= _LOOK_BACK_CHANCE:
        return None
    pair = f"{contact_id}:{recipient_id}"
    # Later than now: from before the player went back to an older save.
    last = {m["id"]: t for m in mems for t in [(m.get("raised") or {}).get(pair)] if t is not None and t <= now}
    if last and now - max(last.values()) < _LOOK_BACK_EVERY * _TICKS_PER_DAY:
        return None
    ended = any(m.get("kind") == "marriage_ended" for m in mems)
    old = [m for m in mems if m.get("kind") in _LOOK_BACK_KINDS and m.get("ticks") is not None
           and now - m["ticks"] >= _LOOK_BACK_AFTER * _TICKS_PER_DAY and not (ended and m["kind"] == "wedding")]
    if not old:
        return None
    first = min(last.get(m["id"], -1) for m in old)          # ones that never came up go first
    m = random.choice([m for m in old if last.get(m["id"], -1) == first])
    return m if _change(m["id"], raised=dict(m.get("raised") or {}, **{pair: now})) else None


def format_for_prompt(contact_si, recipient_si, unprompted=False):
    """The core memories a contact shares with the household sim, for every
    call / text / reply between them. Weddings, births, deaths, and trips are
    always there; of the rest, pinned first when there are more than fit.
    Listed oldest to newest.
    unprompted: the contact is the one starting this text or call. A sim who's
    handed a nice memory talks about it, so everyday moments stay out, except
    when it's time to look back on one."""
    if not enabled() or contact_si is None or recipient_si is None:
        return ""
    sync()
    now = _now_ticks()
    mems = [m for m in for_pair(contact_si.sim_id, recipient_si.sim_id)
            if (m.get("ticks") is None or now is None or m["ticks"] <= now) and not _undone(m)]
    back = _look_back(mems, now, contact_si.sim_id, recipient_si.sim_id) if unprompted else None
    if unprompted:
        mems = [m for m in mems if m.get("kind") != "moment" or m.get("pinned") or m is back]
    if not mems:
        return ""
    picked = [m for m in mems if m.get("kind") in _BIG]
    picked += sorted((m for m in mems if m.get("kind") not in _BIG), key=lambda m: not m.get("pinned"))[:_PROMPT_MAX]
    picked.sort(key=lambda m: -1 if m.get("ticks") is None else m["ticks"])
    cn, rn = getattr(contact_si, "first_name", "They"), getattr(recipient_si, "first_name", "They")
    lines = [f"Core memories {cn} and {rn} share (both lived these and will never forget them):"]
    for m in picked:
        when = _when(m, now)
        lines.append(f"  - {m['text']}" + (f" ({when})" if when else ""))
    if back is not None:
        lines.append(f"  [Something made {cn} think back to this one: \"{back['text']}\" {cn} can look back on it fondly in a few "
                     "words, as something from a while ago, or not at all. Only what's written here is known about it: no made-up details.]")
    lines.append(f"  [{'The rest are b' if back is not None else 'B'}ackground for how {cn} feels, not a topic: {cn} doesn't bring them up "
                 + ("in this message. " if unprompted else f"unless {rn} does. ")
                 + "If the current relationship status disagrees, the current status is right.]")
    return "\n".join(lines)


def debug_summary():
    data = _load()
    if data is None:
        return ["No save loaded (or CoreMemories.json can't be read)."]
    now = _now_ticks()
    live = [m for m in data["memories"] if not m.get("removed")]
    if not live:
        return ["No core memories yet."]
    return [f"{'[pinned] ' if m.get('pinned') else ''}{m['text']} -- {_when(m, now) or 'undated'} -- "
            f"{', '.join((m.get('members') or {}).values())}" for m in live]


# ---------------------------------------------------------------------------
# UI: Manage contacts > a sim > Core memories
# ---------------------------------------------------------------------------

def open_list(anchor_si, contact_si, on_back=None):
    from . import notifications, social
    back = on_back or (lambda: None)
    if anchor_si is None or contact_si is None:
        back()
        return
    if _load() is None:
        # No save identified, or its file can't be read.
        notifications.show("Llamafone", _save_id.off_notice() if current_save() is None
                           else "Couldn't read this save's core memories (CoreMemories.json). Nothing was changed.")
        back()
        return
    sync()
    a, b = getattr(anchor_si, "first_name", "?"), getattr(contact_si, "first_name", "?")
    mems, now = for_pair(anchor_si.sim_id, contact_si.sim_id), _now_ticks()
    mems.sort(key=lambda m: not m.get("pinned"))
    rows = [("Write a new one...", f"Something {a} and {b} will always remember.")]
    for m in mems:
        when = _when(m, now)
        bits = [tr(x) for x in ("Pinned" if m.get("pinned") else None, when[:1].upper() + when[1:] if when else None) if x]
        rows.append((Written(social._clip(tr_sentences(m["text"]), 70)), Written(" · ".join(bits))))

    def _pick(i):
        if i == 0:
            _write(anchor_si, contact_si, None, on_back)
        else:
            _open_one(anchor_si, contact_si, mems[i - 1], on_back)

    text = (f"{a} and {b} never forget these. They shape how the two talk, but sims only bring one up now and then. "
            f"The AI sees weddings, births, deaths, and trips, plus up to {_PROMPT_MAX} others, pinned ones first.")
    if not enabled():
        text = "Core memories are turned off in Settings > Texts & replies, so the AI doesn't see these."
    if not social._picker(anchor_si, "Core memories", text, rows, _pick, ok="Open", cancel="Back", on_cancel=back):
        notifications.show("Llamafone", "Couldn't open core memories. Please try again.")
        back()


def _tell_if_failed(ok):
    if not ok:
        from . import notifications
        notifications.show("Llamafone", "Couldn't save that change. Please try again.")


def _open_one(anchor_si, contact_si, m, on_back):
    from . import social
    reopen = lambda: open_list(anchor_si, contact_si, on_back)
    others = [n for i, n in (m.get("members") or {}).items() if i not in (str(anchor_si.sim_id), str(contact_si.sim_id))]
    body = tr_sentences(m["text"])
    if others and m.get("kind") == "trip":     # the text already names everyone who went
        body += "\n\n" + tr("Everyone on the trip remembers it, so changes apply to all of them.")
    elif others:
        body += "\n\n" + tr(f"{', '.join(others)} {'remembers' if len(others) == 1 else 'remember'} this too, so changes apply to them as well.")
    rows = [("Edit...", "Change the wording."),
            ("Unpin" if m.get("pinned") else "Pin", "Pinned memories come first when there are too many to include."),
            ("Remove", "They forget it, and it won't be added again.")]

    def _pick(i):
        if i == 0:
            _write(anchor_si, contact_si, m, on_back)
            return
        _tell_if_failed(set_pinned(m["id"], not m.get("pinned")) if i == 1 else remove(m["id"]))
        reopen()

    social._picker(anchor_si, "Core memory", Written(body), rows, _pick, ok="Choose", cancel="Back", on_cancel=reopen)


def _write(anchor_si, contact_si, m, on_back):
    from . import social
    reopen = lambda: open_list(anchor_si, contact_si, on_back)

    def _submit(text):
        _tell_if_failed(add_by_player(anchor_si, contact_si, text) if m is None else edit(m["id"], text))
        reopen()

    opened = social._text_input(anchor_si, "Edit core memory" if m else "New core memory", "Save", contact_si, _submit,
                                initial=m["text"] if m else "", on_cancel=reopen,
                                text="One sentence, with names. For example: \"Apollo walked Francesca down the aisle.\"")
    if not opened:
        from . import notifications
        notifications.show("Llamafone", "Couldn't open the text box. Please try again.")
        reopen()
