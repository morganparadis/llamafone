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
  - The player, who can also edit, pin, and remove them (Settings > Manage
    contacts > a sim > Core memories).

Only the sims who were part of it (`members`) have the memory. Everyone else
still hears about events the way news spreads (phone._heard_after_days).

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
import re
import threading
import uuid

from . import config
from . import save_id as _save_id

_FILENAME = "CoreMemories.json"
_TICKS_PER_DAY = 1500 * 60 * 24
_PROMPT_MAX = 8            # per pair in a prompt, pinned first
_MAX_CHARS = 240
_SAME_EVENT_DAYS = 3.0     # same people + same kind this close = one event
_POPUP_DAYS = 1.0          # older events are added quietly
_CLOSE_FRIENDSHIP = 60

_lock = threading.RLock()

_TAG_RE = re.compile(r"^[\s*_>\-]*CORE[ _]MEMORY\s*:\s*(.*)$", re.IGNORECASE)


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

def _load():
    """The save's memories, or None when no save is identified or the file
    can't be read (never overwrite a file we couldn't read)."""
    p = _save_id.data_path(_FILENAME)
    if not p:
        return None
    try:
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


def _save(data):
    p = _save_id.data_path(_FILENAME)
    if not p:
        return False
    try:
        tmp = p + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
        os.replace(tmp, p)
        return True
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
    """Names of this sim's newborns, once they've been named."""
    try:
        from . import milestones
        out = []
        for i in milestones._young_child_ids(_sim(parent_id)) or ():
            si = _sim(i)
            if str(getattr(si, "age", "")).replace("Age.", "") == "BABY" and getattr(si, "first_name", ""):
                out.append(si.first_name)
        return sorted(out)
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
    t = re.sub(r"\s+", " ", (text or "").replace("*", "")).strip().strip("\"'“”").strip()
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


def _already_have(data, new):
    """The same event already stored (removed ones count, so removing sticks).
    Sessions played again without saving record an event twice, a little
    apart: same people + same kind within a few in-game days is one event."""
    for m in data["memories"]:
        if m.get("kind") != new["kind"]:
            continue
        if new["kind"] == "trip":
            if m.get("source") == new["source"]:
                return True
            continue
        if m.get("core_ids") != new["core_ids"]:
            continue
        a, b = m.get("ticks"), new.get("ticks")
        if a is not None and b is not None:
            if abs(a - b) / _TICKS_PER_DAY <= _SAME_EVENT_DAYS:
                return True
        elif new["kind"] == "birth":
            # Undated (recorded before events had a game time): the same
            # entry again, not a different baby.
            if a is None and b is None and m.get("timestamp") == new.get("timestamp"):
                return True
        else:
            return True
    return False


def _event_candidates(data, household_ids, first_run):
    """Core memories the recorded events support, for this household."""
    from . import milestones, trips
    out = []
    since = data.get("since_ticks")
    try:
        events = milestones._load_milestones()
        snaps = milestones._load_snapshots()
    except Exception as e:
        _log(f"reading milestones failed: {type(e).__name__}: {e}")
        events, snaps = [], {}

    for ev in events:
        kind, sid, ticks = ev.get("type"), str(ev.get("sim_id") or ""), ev.get("sim_ticks")
        if not sid:
            continue
        name = _name_of(sid, ev.get("sim_name")) or ev.get("sim_name")
        stamp = ev.get("timestamp")

        if kind in ("marriage", "remarriage"):
            # Events recorded before v3.10 don't say who they married; the
            # snapshot does, as long as they're still together.
            other = ev.get("spouse_id") or (snaps.get(sid) or {}).get("spouse_id")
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
                if t.get("how") == "present" and _name_of(t.get("to")):
                    members[str(t["to"])] = _name_of(t["to"])
            if len(members) < 2 or not household_ids & set(members):
                continue
            who = " and ".join(parents.values())
            babies = _newborn_names(sid) if not first_run else []
            there = [n for i, n in members.items() if i not in parents]
            text = (f"{who} had {'a baby, ' if len(babies) == 1 else ''}{' and '.join(babies)}." if babies
                    else f"{who} had a baby.") + (f" {', '.join(there)} {'was' if len(there) == 1 else 'were'} there." if there else "")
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
        added = []
        with _lock:
            save = _save_id.get_current_save_id()
            data = _load()
            if save is None or data is None:
                return 0
            first_run = data.get("since_ticks") is None
            for new in _event_candidates(data, household, first_run):
                if new["ticks"] is not None and new["ticks"] > now:
                    continue   # from a session that was rolled back
                if not _already_have(data, new):
                    data["memories"].append(new)
                    added.append(new)
            if first_run:
                data["since_ticks"] = now
            if not added and not first_run:
                return 0
            if _save_id.get_current_save_id() != save:
                _log("save changed mid-sync; nothing written")
                return 0
            if not _save(data):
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
        notifications.show(title, text)
    except Exception as e:
        _log(f"popup failed: {type(e).__name__}: {e}")


# ---------------------------------------------------------------------------
# Conversations
# ---------------------------------------------------------------------------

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
    keep, found = [], None
    for line in text.split("\n"):
        m = _TAG_RE.match(line)
        if m:
            s = _clean(m.group(1))
            if s and s.lower().strip(".") not in ("none", "n/a", "no", "<none>"):
                found = found or s
            continue
        keep.append(line)
    return "\n".join(keep).rstrip(), found


def record_conversation(sentence, contact_si, household_si):
    """Store a memory the AI flagged in an exchange. At most one per pair
    per in-game day."""
    if not sentence or contact_si is None or household_si is None or not enabled():
        return False
    try:
        now = _now_ticks()
        members = {str(contact_si.sim_id): _name(contact_si), str(household_si.sim_id): _name(household_si)}
        if len(members) < 2:
            return False
        with _lock:
            data = _load()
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
            if not _save(data):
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
        data = _load()
        if data is None:
            return False
        for m in data["memories"]:
            if m.get("id") == mem_id:
                m.update(fields)
                return _save(data)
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
        data = _load()
        if data is None:
            return False
        data["memories"].append(_entry(
            "written", text, {str(a_si.sim_id): _name(a_si), str(b_si.sim_id): _name(b_si)}, None, source="player"))
        return _save(data)


def _when(m, now):
    try:
        from . import milestones
        if m.get("ticks") is None or now is None or m["ticks"] > now:
            return None
        return milestones.in_game_when(m["ticks"], now)
    except Exception:
        return None


def format_for_prompt(contact_si, recipient_si):
    """The core memories a contact shares with the household sim, for every
    call / text / reply between them. Pinned first when there are more than
    fit; listed oldest to newest."""
    if not enabled() or contact_si is None or recipient_si is None:
        return ""
    sync()
    now = _now_ticks()
    mems = [m for m in for_pair(contact_si.sim_id, recipient_si.sim_id)
            if m.get("ticks") is None or now is None or m["ticks"] <= now]
    if not mems:
        return ""
    picked = sorted(mems, key=lambda m: not m.get("pinned"))[:_PROMPT_MAX]
    picked.sort(key=lambda m: -1 if m.get("ticks") is None else m["ticks"])
    cn, rn = getattr(contact_si, "first_name", "They"), getattr(recipient_si, "first_name", "They")
    lines = [f"Core memories {cn} and {rn} share (both lived these and will never forget them):"]
    for m in picked:
        when = _when(m, now)
        lines.append(f"  - {m['text']}" + (f" ({when})" if when else ""))
    lines.append(f"  [Background for how {cn} feels. Bring one up only when the conversation touches it; "
                 "don't recite them. If the current relationship status disagrees, the current status is right.]")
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
        notifications.show("Llamafone", "Llamafone is off for this save until you save it once.")
        return
    sync()
    a, b = getattr(anchor_si, "first_name", "?"), getattr(contact_si, "first_name", "?")
    mems, now = for_pair(anchor_si.sim_id, contact_si.sim_id), _now_ticks()
    mems.sort(key=lambda m: not m.get("pinned"))
    rows = [("Write a new one...", f"Something {a} and {b} will always remember.")]
    for m in mems:
        when = _when(m, now)
        bits = [x for x in ("Pinned" if m.get("pinned") else None, when[:1].upper() + when[1:] if when else None) if x]
        rows.append((social._clip(m["text"], 70), " · ".join(bits)))

    def _pick(i):
        if i == 0:
            _write(anchor_si, contact_si, None, on_back)
        else:
            _open_one(anchor_si, contact_si, mems[i - 1], on_back)

    text = "The AI sees up to 8 of these in every call and text between them, pinned ones first."
    if not enabled():
        text = "Core memories are turned off in Settings > Texts & replies, so the AI doesn't see these."
    social._picker(anchor_si, f"Core memories: {a} & {b}", text, rows, _pick, ok="Open", cancel="Back", on_cancel=back)


def _open_one(anchor_si, contact_si, m, on_back):
    from . import social
    reopen = lambda: open_list(anchor_si, contact_si, on_back)
    others = [n for i, n in (m.get("members") or {}).items() if i not in (str(anchor_si.sim_id), str(contact_si.sim_id))]
    body = m["text"] + (f"\n\nAlso remembered by {', '.join(others)}. Changes apply to them too." if others else "")
    rows = [("Edit...", "Change the wording."),
            ("Unpin" if m.get("pinned") else "Pin", "Pinned memories are always included first."),
            ("Remove", "They forget it, and it won't be added again.")]

    def _pick(i):
        if i == 0:
            _write(anchor_si, contact_si, m, on_back)
            return
        if i == 1:
            set_pinned(m["id"], not m.get("pinned"))
        else:
            remove(m["id"])
        reopen()

    social._picker(anchor_si, "Core memory", body, rows, _pick, ok="Choose", cancel="Back", on_cancel=reopen)


def _write(anchor_si, contact_si, m, on_back):
    from . import social
    reopen = lambda: open_list(anchor_si, contact_si, on_back)

    def _submit(text):
        if m is None:
            add_by_player(anchor_si, contact_si, text)
        else:
            edit(m["id"], text)
        reopen()

    social._text_input(anchor_si, "Edit core memory" if m else "New core memory", "Save", contact_si, _submit,
                       initial=m["text"] if m else "", on_cancel=reopen,
                       text="One sentence, with names. For example: \"Apollo walked Francesca down the aisle.\"")
