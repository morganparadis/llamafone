"""
Photos: text a photo your sim took, or post it on Llamagram, and the AI
looks at the actual picture.

  1. The game calls Photography.create_photo_from_photo_data once per photo
     kept when photo mode closes. We note who's in it (the game knows) and
     offer Text it / Post it / Not now. "Not now" leaves the photo in the
     sim's inventory; Llamafone > Photos lists those for later.
  2. The picture: a photo is stored as a plain JPEG resource, type
     0xE88DB35F, whose instance id is the photo's canvas texture id. We ask
     the game's resource loader first, then look in this save's file on disk
     (the game writes the picture there when it saves), then have the game
     draw it to a file (_make_copy). If none of that works, the photo waits
     for the next save.
  3. The JPEG goes to the AI with the message (api_client "images"), plus
     facts about who's in it, from the viewer's side: sims the viewer has
     never met are described, never named.
  4. The AI adds one line describing the photo. That line is what later
     prompts and the message history show; the picture is sent once.

If the model can't see images, nothing is sent and the player is told why.

Per save: Photos.json {"v":1, "photos": {texture_hex: {"by", "subjects":
{sim_id: {"name","age"}}, "ticks", "selfie", "desc"}}} and Photos/<hex>.jpg
for photos that were sent or posted. Nothing is pruned. The game's ids are a
plain counter: quit without saving and the next photo gets the same id
again. The earlier photo then moves to "<hex>~1" (_set_aside).
"""
import base64
import datetime
import json
import os
import re
import struct
import threading
import time
import zlib

from . import config
from . import save_id as _save_id
from .i18n import Written, tr

_FILENAME = "Photos.json"
_IMG_TYPE, _IMG_GROUP = 0xE88DB35F, 0x00800000
_PROMPT_DELAY = 1.5        # the game hands photos over one by one
_ONE_DELAY = 0.2
_LIST_MAX = 30
_MAX_DESC = 220

_lock = threading.RLock()
_hook_installed = False
_new = {}                  # (load, photographer id) -> [texture ids] not offered yet
_taken_at = {}             # (load, texture id) -> clock time (file check only)
_from_tile = {}      # (load number, sim id): (when we opened the camera, who the photo is for or None)
_TILE_LASTS = 600    # seconds; after that, a photo is just a photo
_given_key = {}            # (load, texture id) -> the game's own resource key

_PHOTO_RE = re.compile(r"^[\s*_>\-]*PHOTO\s*:\s*(.*)$", re.IGNORECASE)
_AGE_WORDS = {"BABY": "newborn baby", "INFANT": "baby", "TODDLER": "toddler", "CHILD": "child", "TEEN": "teen",
              "YOUNGADULT": "young adult", "ADULT": "adult", "ELDER": "elderly"}


def _log(msg):
    try:
        path = os.path.join(os.path.expanduser("~"), "Documents", "Llamafone_Log.txt")
        ts = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        with open(path, "a", encoding="utf-8") as f:
            f.write(f"[{ts}] [photos] {msg}\n")
    except Exception:
        pass


# ---------------------------------------------------------------------------
# Storage
# ---------------------------------------------------------------------------

def _load():
    """The save's photo notes; None when there's no save or the file can't
    be read (never overwrite a file we couldn't read)."""
    p = _save_id.data_path(_FILENAME)
    if not p:
        return None
    try:
        with open(p, "r", encoding="utf-8") as f:
            data = json.load(f)
        if isinstance(data, dict) and isinstance(data.get("photos"), dict):
            return data
        _log("load failed (unexpected contents); not overwriting")
        return None
    except FileNotFoundError:
        return {"v": 1, "photos": {}}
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


def _load_number():
    from . import phone
    return phone._load_epoch


def session():
    """Which loaded game this is; pass it to switched() later."""
    return _load_number(), _save_id.get_current_save_id()


def switched(began):
    """Has the player gone to another save since session()? Answers that
    arrive then belong to the save they left. A Save As isn't a switch: the
    same game goes on under a new id."""
    load, sid = began
    now = _save_id.get_current_save_id()
    gone = load != _load_number() or (now is not None and now != sid
                                      and now != getattr(_save_id, "_last_handled_save_id", None))
    if gone:
        _log("save switched while an answer was on its way; dropped, nothing written")
    return gone


def _set_aside(data, h):
    """A new picture got an id we already have notes or a kept picture for:
    the earlier one moves to its own name, so neither shows as the other."""
    kept = _kept_path(h)
    has_file = bool(kept) and os.path.exists(kept)
    if h not in data["photos"] and not has_file:
        return False
    n = 1
    while f"{h}~{n}" in data["photos"] or os.path.exists(_kept_path(f"{h}~{n}") or ""):
        n += 1
    ref = f"{h}~{n}"
    if has_file:
        os.replace(kept, _kept_path(ref))
    if h in data["photos"]:
        data["photos"][ref] = data["photos"].pop(h)
    for item in [w for w in data.get("waiting") or () if w["tex"] == h]:      # its picture was never saved
        data["waiting"].remove(item)
        _lost(item)
    from . import social
    social.move_photo(h, ref)
    from . import journal
    journal.move_photo(h, ref)
    _log(f"photo id {h} was used before (quit without saving?); the earlier photo is now {ref}")
    return True


def _hex(tex):
    return tex if isinstance(tex, str) else f"{int(tex):016x}"


def get(tex):
    """What we noted about this photo, or None (taken before Llamafone)."""
    return ((_load() or {}).get("photos") or {}).get(_hex(tex))


def set_desc(tex, desc):
    if not desc:
        return
    with _lock:
        data = _load()
        if data is None:
            return
        rec = data["photos"].setdefault(_hex(tex), {})
        if rec.get("desc") and rec["desc"] != desc:
            # Texts from before v4.0.1 are matched to their photo by these words.
            rec["was"] = [d for d in rec.get("was") or () if d != desc] + [rec["desc"]]
        rec["desc"] = desc
        _save(data)


# ---------------------------------------------------------------------------
# The picture itself
# ---------------------------------------------------------------------------

def _is_jpeg(b):
    return bool(b) and b[:3] == b"\xff\xd8\xff"


def _is_picture(b):
    return _is_jpeg(b) or bool(b) and b[:4] == b"\x89PNG"


def _from_game(tex):
    """Ask with the key the game gave us for this photo, then with the type
    and group photos have in a save file."""
    try:
        import sims4.resources as r
        keys = [_given_key.get((_load_number(), _hex(tex))), r.Key(_IMG_TYPE, int(_hex(tex), 16), _IMG_GROUP)]
    except Exception as e:
        _log(f"game loader: {type(e).__name__}: {e}")
        return None
    for key in keys:
        if key is None:
            continue
        try:
            data = bytes(r.ResourceLoader(key).load_raw(silent_fail=True) or b"")
        except Exception as e:
            _log(f"game loader, {key}: {type(e).__name__}: {e}")
            continue
        if _is_jpeg(data):
            return data
        if data:
            _log(f"game loader, {key}: {len(data)} bytes, not a JPEG (starts {data[:8]!r})")
    return None


def _from_package(path, tex):
    """One JPEG out of a .save file (a DBPF package) by its exact id."""
    want = int(_hex(tex), 16)
    with open(path, "rb") as f:
        head = f.read(96)
        if head[:4] != b"DBPF":
            return None
        count = struct.unpack_from("<I", head, 36)[0]
        pos = struct.unpack_from("<Q", head, 64)[0] or struct.unpack_from("<I", head, 40)[0]
        f.seek(pos)
        flags = struct.unpack("<I", f.read(4))[0]
        const = [struct.unpack("<I", f.read(4))[0] if flags >> k & 1 else None for k in range(3)]
        for _ in range(count):
            v = [c if c is not None else struct.unpack("<I", f.read(4))[0] for c in const]
            low, offset, size, _mem = struct.unpack("<IIII", f.read(16))
            packed = struct.unpack("<HH", f.read(4))[0] if size >> 31 else 0
            if v[0] == _IMG_TYPE and (v[2] << 32 | low) == want:
                f.seek(offset)
                data = f.read(size & 0x7FFFFFFF)
                if packed == 0x5A42:
                    data = zlib.decompress(data)
                return data if _is_jpeg(data) else None
    return None


def _from_save_file(tex):
    """This save's own file; also any save written since the photo was taken
    (a Save As or autosave)."""
    try:
        folder, mine = _save_id._saves_folder(), f"{_save_id.get_current_save_id()}.save".lower()
        since = _taken_at.get((_load_number(), _hex(tex)))
        paths = []
        for fn in os.listdir(folder):
            if fn.lower().endswith(".save"):
                p = os.path.join(folder, fn)
                t = os.path.getmtime(p)
                if fn.lower() == mine or (since is not None and t >= since):
                    paths.append((fn.lower() != mine, -t, p))
        for _a, _b, p in sorted(paths)[:3]:
            try:
                data = _from_package(p, tex)
            except Exception as e:
                _log(f"reading {os.path.basename(p)}: {type(e).__name__}: {e}")
                continue
            if data:
                return data
    except Exception as e:
        _log(f"save file lookup: {type(e).__name__}: {e}")
    return None


_copying = threading.Lock()
_COPY_WAIT = 6.0


def _make_copy(si, tex, obj):
    """A photo the game hasn't saved yet: have the game draw it to a file, as
    its own Make Memory action does (crafting/create_photo_memory), and read
    that. None if no file comes. Never call it on the game's thread."""
    if obj is None or "~" in _hex(tex):
        return None
    try:
        from . import shots
        from distributor.ops import GenericProtocolBufferOp
        from distributor.system import Distributor
        from objects import ALL_HIDDEN_REASONS
        from protocolbuffers import DistributorOps_pb2
        sim, canvas = si.get_sim_instance(allow_hidden_flags=ALL_HIDDEN_REASONS), obj.canvas_component
        if sim is None or canvas is None:
            return None
        ask = DistributorOps_pb2.MakeMemoryFromPhoto()
        ask.household_id = si.household_id
        ask.sim_ids.append(si.sim_id)
        ask.texture_id = canvas.painting_state.texture_id
        if canvas.painting_effect is not None:
            ask.filter_style = canvas.painting_effect
        if canvas.time_stamp:
            ask.time_stamp = canvas.time_stamp
        root = os.path.dirname(_save_id._saves_folder().rstrip("/\\"))
        with _copying:
            before, began = shots.on_disk(root), time.monotonic()
            Distributor.instance().add_op(sim, GenericProtocolBufferOp(DistributorOps_pb2.Operation.MAKE_MEMORY_FROM_PHOTO, ask))
            while time.monotonic() - began < _COPY_WAIT:
                time.sleep(0.2)
                new = shots.on_disk(root) - before
                if len(new) == 1 and shots.finished(min(new)):
                    data = shots.picture(min(new))
                    _log(f"photo {_hex(tex)}: copy from the game, {os.path.getsize(min(new))} bytes, ready after {time.monotonic() - began:.1f}s, {len(data or b'')} to send")
                    return data
        _log(f"photo {_hex(tex)}: asked the game for a copy, {len(new)} files came")
    except Exception as e:
        _log(f"photo {_hex(tex)}: no copy: {type(e).__name__}: {e}")
    return None


def _kept_path(tex):
    d = _save_id.data_path("Photos")
    return os.path.join(d, _hex(tex) + ".jpg") if d else None


def image(tex):
    """The photo's JPEG bytes, or None if it can't be read yet."""
    p = _kept_path(tex)
    if p and os.path.exists(p):
        try:
            with open(p, "rb") as f:
                data = f.read()
            if _is_picture(data):
                return data
        except Exception:
            pass
    if "~" in _hex(tex):
        _log(f"photo {_hex(tex)}: the kept picture is gone")
        return None                # the game's id belongs to a newer photo
    for source, fn in (("game", _from_game), ("save file", _from_save_file)):
        data = fn(tex)
        if data:
            _log(f"photo {_hex(tex)}: {len(data)} bytes from the {source}")
            return data
    _log(f"photo {_hex(tex)}: not readable yet")
    return None


def keep(tex, data):
    """Save a sent photo next to the save's other data, so a retried comment
    pass can still show it."""
    p = _kept_path(tex)
    if not p or os.path.exists(p):
        return
    try:
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p + ".tmp", "wb") as f:
            f.write(data)
        os.replace(p + ".tmp", p)
    except Exception as e:
        _log(f"keeping {_hex(tex)} failed: {type(e).__name__}: {e}")


# ---------------------------------------------------------------------------
# Can the chosen model see images?
# ---------------------------------------------------------------------------

_vision_cache = {}         # (provider, model) -> bool


def no_vision_message(model):
    return (f"{model} can't look at pictures, so the photo wasn't sent. Pick a model that can see images "
            "(Llamafone > Settings > AI settings), then try again from Llamafone > Photos.")


def vision_problem():
    """None when photos can be sent, else what to tell the player. Asks the
    provider where one says; when it can't tell, lets the request decide.
    May wait on the network: never call it on the game's own thread."""
    provider, model = config.get_provider(), config.get_model()
    key = (provider, model)
    if key not in _vision_cache:
        try:
            sees = _ask_vision(provider, model)
        except Exception as e:
            _log(f"vision check for {provider}/{model}: {type(e).__name__}: {e}")
            sees = None
        if sees is None:
            return None
        _vision_cache[key] = sees
        _log(f"vision check: {provider}/{model} {'sees' if sees else 'cannot see'} images")
    return None if _vision_cache[key] else no_vision_message(model)


def _ask_vision(provider, model):
    from . import api_client
    if provider == "openrouter":
        out, err, _ = api_client._curl("https://openrouter.ai/api/v1/models", {}, None, timeout=15, method="GET")
        if err:
            return None
        for m in json.loads(out).get("data") or []:
            if m.get("id") == model:
                return "image" in ((m.get("architecture") or {}).get("input_modalities") or [])
    elif provider == "ollama":
        base = (config.get_ollama_endpoint() or "http://localhost:11434").rstrip("/")
        out, err, _ = api_client._curl(f"{base}/api/show", {"content-type": "application/json"},
                                       json.dumps({"model": model}), timeout=10)
        caps = None if err else json.loads(out).get("capabilities")
        return None if caps is None else "vision" in caps
    elif provider == "lmstudio":
        base = api_client._lmstudio_base(config.get_lmstudio_endpoint())
        out, err, _ = api_client._curl(f"{base}/api/v0/models", {}, None, timeout=10, method="GET")
        if err:
            return None
        for m in json.loads(out).get("data") or []:
            if m.get("id") == model and m.get("type"):
                return m["type"] == "vlm"
    return None


# ---------------------------------------------------------------------------
# Who's in it
# ---------------------------------------------------------------------------

def _sim(sim_id):
    try:
        import services
        return services.sim_info_manager().get(int(sim_id))
    except Exception:
        return None


def _name(si):
    return f"{getattr(si, 'first_name', '') or ''} {getattr(si, 'last_name', '') or ''}".strip()


def _age_key(si):
    return str(getattr(si, "age", "")).replace("Age.", "").upper().replace("_", "")


def _looks(si, age):
    """'young adult woman', 'toddler', 'dog': enough to tell people apart."""
    species = str(getattr(si, "species", "") or "").replace("Species.", "").upper()
    if species and species not in ("HUMAN", "INVALID", "1"):
        return {"SMALLDOG": "dog", "LARGEDOG": "dog", "DOG": "dog"}.get(species, species.lower())
    word = _AGE_WORDS.get(age, "")
    if age in ("BABY", "INFANT", "TODDLER"):
        return word
    male = bool(getattr(si, "is_male", False))
    if age in ("CHILD", "TEEN"):
        return f"{word} {'boy' if male else 'girl'}"
    return f"{word} {'man' if male else 'woman'}".strip()


def _a(looks):
    return ("an " if looks[:1] in "aeiou" else "a ") + looks


def _household_ids(si):
    try:
        return {str(m.sim_id) for m in si.household.sim_info_gen()}
    except Exception:
        return set()


def knows(viewer_si, sim_id):
    """Has this viewer met that sim? Themselves, their household, their own
    child, or anyone they have a relationship or a shared history with. For
    a baby or toddler a relationship isn't enough: the game gives relatives
    one before they've ever seen the child."""
    from . import phone, sim_context, social
    sim_id, me = str(sim_id), str(viewer_si.sim_id)
    if sim_id == me or sim_id in _household_ids(viewer_si):
        return True
    if _own_child(viewer_si, sim_id) or phone._have_clearly_met(sim_id, me) or phone._have_clearly_met(me, sim_id) \
            or sim_context.has_met_in_person(viewer_si, sim_id):
        return True
    if _age_key(_sim(sim_id)) in ("BABY", "INFANT", "TODDLER"):
        return False
    # The network lists everyone in the PLAYED household for any viewer,
    # with empty fields when the two have no relationship.
    return any(str(e.get("sim_id")) == sim_id and (not e.get("in_household") or e.get("status")
                                                   or e.get("friendship") or e.get("romance"))
               for e in social._network(viewer_si))


def _own_child(parent_si, sim_id):
    try:
        from . import social
        return str(sim_id) in {str(c) for c in social._children_ids(parent_si)}
    except Exception:
        return False


def _subjects(tex):
    """[(sim_id, name, age)] for a photo, or None when we never saw it taken."""
    rec = get(tex)
    if not rec or "subjects" not in rec:
        return None
    return [(i, _name(_sim(i)) or s.get("name") or "someone", s.get("age") or "")
            for i, s in (rec["subjects"] or {}).items()]


def _when(tex):
    try:
        from . import milestones
        rec, now = get(tex) or {}, milestones._now_sim_ticks()
        t = rec.get("ticks")
        return milestones.in_game_when(t, now) if t is not None and now is not None and t <= now else None
    except Exception:
        return None


def facts_for(tex, sender_si, viewer_si):
    """Who's in the photo, as this one viewer would know them."""
    sender, viewer = getattr(sender_si, "first_name", "?"), getattr(viewer_si, "first_name", "?")
    subs = _subjects(tex)
    lines = [f"ABOUT THE ATTACHED PHOTO (what {viewer} can tell):"]
    if subs is None:
        lines.append(f"- It's an older photo and nobody noted who's in it. {viewer} goes by what the picture shows "
                     f"and what {sender} wrote. Don't guess names.")
    elif not subs:
        lines.append("- No particular sim is the subject. Go by what the picture shows.")
    for sid, name, age in subs or ():
        si = _sim(sid)
        looks = _looks(si, age)
        if sid == str(viewer_si.sim_id):
            lines.append(f"- {viewer}, in it themselves ({looks})")
        elif sid == str(sender_si.sim_id):
            lines.append(f"- {name}, who sent it ({looks})")
        elif knows(viewer_si, sid):
            lines.append(f"- {name} ({looks}), who {viewer} knows")
        elif _own_child(sender_si, sid):
            lines.append(f"- {_a(looks)} {viewer} hasn't met: {sender}'s own child. If {viewer} didn't know about "
                         f"the child, this photo is how they find out. {viewer} doesn't know the name unless "
                         f"{sender} says it or already told them.")
        else:
            lines.append(f"- {_a(looks)} {viewer} has never met and can't name")
    when = _when(tex)
    if when and when not in ("just now", "a few hours ago", "earlier today"):
        lines.append(f"- Taken {when}.")
    lines.append(f"{viewer} really looks at the picture and reacts to what's visible: where it is, expressions, "
                 "clothes, what people are doing. Never invent what isn't there. People in the background who "
                 "aren't listed are strangers.")
    return "\n".join(lines)


def facts_for_crowd(tex, poster_si, viewers):
    """Who's in a posted photo, and which commenters know each of them."""
    subs = _subjects(tex)
    lines = ["THE POST HAS A PHOTO (attached). Everyone commenting looked at it: react to what it shows, "
             "and never invent what isn't there."]
    if subs is None:
        lines.append("Nobody noted who's in it. Don't guess names.")
    for sid, name, age in subs or ():
        looks = _looks(_sim(sid), age)
        if sid == str(poster_si.sim_id):
            lines.append(f"- In it: {name}, the poster ({looks})")
            continue
        who = [_name(v) for v in viewers if knows(v, sid)]
        child = f", {getattr(poster_si, 'first_name', '?')}'s own child" if _own_child(poster_si, sid) else ""
        if who:
            lines.append(f"- In it: {name} ({looks}{child}), known by {', '.join(who)}; to everyone else, just "
                         f"{_a(looks)} they can't name")
        else:
            lines.append(f"- In it: {_a(looks)}{child} none of the commenters have met or can name")
    return "\n".join(lines)


def unmet_names(tex, sender_si, viewers, heard=""):
    """{viewer: [first names of sims in the photo they haven't met]}, without
    names already in `heard`. For checking recorded replies in development;
    never part of a prompt. "*" is for viewers who know nobody here (fans)."""
    try:
        taken = {getattr(s, "first_name", "") for s in [sender_si] + list(viewers)}
        subs = [(sid, name.split(" ")[0]) for sid, name, _age in _subjects(tex) or ()
                if name and name != "someone" and sid != str(sender_si.sim_id)]
        subs = [(sid, n) for sid, n in subs if n not in taken and not re.search(rf"\b{re.escape(n)}\b", heard or "")]
        out = {_name(v): [n for sid, n in subs if not knows(v, sid)] for v in viewers}
        out["*"] = [n for _sid, n in subs] if len(viewers) != 1 else []
        return {k: v for k, v in out.items() if v}
    except Exception as e:
        _log(f"unmet_names: {type(e).__name__}: {e}")
        return {}


def name_hider(tex, sender_si, viewers, heard=""):
    """A function that takes the names of sims in the photo whom no viewer
    has met out of the rest of the prompt (the sender's household list and
    recent news name them). A name already in `heard`, what these two said
    to each other before, stays."""
    taken = {getattr(s, "first_name", "") for s in [sender_si] + list(viewers)}
    swaps = []
    for sid, name, age in _subjects(tex) or ():
        first = name.split(" ")[0]
        if not first or name == "someone" or sid == str(sender_si.sim_id) or any(knows(v, sid) for v in viewers) \
                or re.search(rf"\b{re.escape(first)}\b", heard or ""):
            continue
        label = f"[the {_looks(_sim(sid), age)} in the photo]"
        swaps.append((re.compile(rf"\b{re.escape(name)}\b"), label))
        if first not in taken:
            # Not when a surname follows: that's a different sim.
            swaps.append((re.compile(rf"\b{re.escape(first)}\b(?! [A-Z])"), label))

    def hide(text):
        for pattern, label in swaps:
            text = pattern.sub(lambda _m: label, text or "")
        return text
    return hide


def _from_latest_birth(tex, parent_si, child_id, siblings):
    """Baby news is kept on the parent's LATEST birth. A photo of an older
    baby, or one taken before that birth, says nothing about it."""
    from . import milestones

    def age(si):
        ap = getattr(si, "age_progress", None)
        try:
            return _age_key(si) == "INFANT", float(ap() if callable(ap) else ap)
        except Exception:
            return _age_key(si) == "INFANT", 0.0
    mine = age(_sim(child_id))
    for other in siblings:
        o = age(_sim(other))
        if o[0] < mine[0] or (o[0] == mine[0] and o[1] < mine[1] - 0.5):
            return False
    taken, now = (get(tex) or {}).get("ticks"), milestones._now_sim_ticks()
    if taken is None or now is None:
        return False
    since = milestones.days_since_milestone(parent_si.sim_id, "pregnancy_end")
    # The birth can be noted a little after the baby arrives.
    return since is None or (now - taken) / float(milestones._TICKS_PER_DAY) <= since + 0.25


def note_seen(tex, sender_si, viewer_si):
    """A photo of the sender's own new baby is baby news: this viewer now
    knows. Same record a birth announcement makes."""
    try:
        from . import milestones
        young = {int(y) for y in milestones._young_child_ids(sender_si) or () if y is not None}
        for sid, _n, age in _subjects(tex) or ():
            if age in ("BABY", "INFANT") and int(sid) in young \
                    and _from_latest_birth(tex, sender_si, int(sid), young - {int(sid)}):
                milestones.record_told(sender_si.sim_id, sender_si.sim_id, viewer_si.sim_id, how="photo")
                return True
    except Exception as e:
        _log(f"note_seen: {type(e).__name__}: {e}")
    return False


# ---------------------------------------------------------------------------
# The AI's one-line description
# ---------------------------------------------------------------------------

def describe_rule(viewer):
    return ("\n\n# The photo\nThe message comes with a real photo. Look at it. As your very last line, after any "
            "other tag, add:\nPHOTO: <one neutral sentence, under 25 words, saying what the picture shows>\n"
            f"Name only people {viewer} knows; otherwise describe them. This line isn't part of the reply.")


def take_tag(text):
    """(text without the PHOTO line, the description or None)."""
    keep_lines, desc = [], None
    for line in (text or "").split("\n"):
        m = _PHOTO_RE.match(line)
        if m:
            desc = desc or clean_desc(m.group(1))
        else:
            keep_lines.append(line)
    return "\n".join(keep_lines).rstrip(), desc


def clean_desc(text):
    d = str(text or "").replace("*", "").replace("[", "(").replace("]", ")")      # [ ] mark the photo in a message
    d = re.sub(r"\s+", " ", d).strip().strip("\"'<>[]").strip().rstrip(".")
    return d if len(d) <= _MAX_DESC else d[:_MAX_DESC - 1].rsplit(" ", 1)[0] + "…"


def with_caption(desc, caption):
    """How a photo message reads in history and later prompts."""
    return f"[photo{': ' + desc if desc else ''}]" + (f" {caption}" if caption else "")


# ---------------------------------------------------------------------------
# The hook
# ---------------------------------------------------------------------------

def _swapped_photographer():
    """Some photo interactions name another sim as the photographer, and
    the game puts the photo in THAT sim's inventory
    (crafting/photography_loots.RotateTargetPhotoLoot)."""
    try:
        import services
        for loot in services.get_photography_service().get_loots_for_photo():
            if loot._AUTO_FACTORY.FACTORY_TYPE.__name__ == "RotateTargetPhotoLoot":
                return loot.photographer.sim_info
    except Exception:
        pass
    return None


def _on_photo(args):
    """args: create_photo_from_photo_data's own, in order (after cls)."""
    tex, reference = getattr(args[5], "instance", None), False
    mode, photographer_id, targets, key, si = args[0], args[2], args[4], args[5], args[10]
    try:
        from crafting.photography_enums import CameraMode
        reference = CameraMode.is_for_reference(mode)
        selfie = mode in (CameraMode.SELFIE_PHOTO, CameraMode.TWO_SIM_SELFIE_PHOTO)
    except Exception:
        selfie = "SELFIE" in str(mode)
    if reference:                  # for a painting, not a photo; it uses up an id all the same
        with _lock:
            data = _load() if tex else None
            if data is not None and _set_aside(data, _hex(tex)):
                _save(data)
        return
    si = _swapped_photographer() or si or _sim(photographer_id)
    if si is None or not tex:
        return
    ids = ([si.sim_id] if selfie else []) + [t for t in (targets or ()) if t]
    subjects = {}
    for i in ids:
        s = _sim(i)
        if s is not None:
            subjects[str(i)] = {"name": _name(s), "age": _age_key(s)}
    load = _load_number()
    _taken_at[(load, _hex(tex))] = time.time() - 2
    _given_key[(load, _hex(tex))] = key
    from . import milestones
    with _lock:
        data = _load()
        if data is not None:
            _set_aside(data, _hex(tex))
            data["photos"][_hex(tex)] = {"by": str(si.sim_id), "subjects": subjects, "selfie": selfie,
                                         "ticks": milestones._now_sim_ticks(), "desc": None}
            if getattr(key, "type", None) and getattr(key, "group", None) is not None:
                data["photos"][_hex(tex)]["key"] = [int(key.type), int(key.group)]
            _save(data)
        first = not _new.get((load, si.sim_id))
        _new.setdefault((load, si.sim_id), []).append(_hex(tex))
    _log(f"photo {_hex(tex)} key {key} by {_name(si)}: {[s['name'] for s in subjects.values()]}")
    if first:
        from . import social
        only = len(_from_tile.get((load, si.sim_id)) or ()) > 3        # Send Picture: no more are coming
        social._timer(_ONE_DELAY if only else _PROMPT_DELAY, lambda: _offer(si))


def install_hook():
    """Wrap Photography.create_photo_from_photo_data. Idempotent. True when
    in place, False when the class isn't importable yet."""
    global _hook_installed
    if _hook_installed:
        return True
    try:
        from crafting.photography import Photography
    except Exception as e:
        _log(f"install_hook: Photography not importable: {type(e).__name__}: {e}")
        return False
    if not getattr(Photography, "_llamafone_photos_hooked", False):
        original = Photography.create_photo_from_photo_data.__func__

        def _patched(cls, *args, **kwargs):
            result = original(cls, *args, **kwargs)
            try:
                _on_photo(args)
            except Exception as e:
                _log(f"photo hook handler raised: {type(e).__name__}: {e}")
            return result

        Photography.create_photo_from_photo_data = classmethod(_patched)
        Photography._llamafone_photos_hooked = True
        _log("install_hook: create_photo_from_photo_data patched")
    _hook_camera()
    _hook_installed = True
    return True


def _on_camera(sims, op):
    """The camera is opening. op: what the game is about to tell it."""
    who = (_load_number(), getattr(sims[0], "sim_id", None))
    ours = _from_tile.get(who)
    if ours is None:
        return
    if len(ours) > 2:              # that one was closed without a photo; this is another
        _from_tile.pop(who, None)
        return
    _from_tile[who] = ours + ("open",)
    if ours[1] is not None and time.monotonic() - ours[0] < _TILE_LASTS:
        op.num_photos_per_session = 1       # Send Picture: one photo, for one sim
        op.single_shot_mode = True
        _from_tile[who] += ("one",)
        _log("camera: one photo")


def _hook_camera():
    try:
        from crafting.take_photo import _BasePhotoMode
    except Exception as e:
        _log(f"camera hook: {type(e).__name__}: {e}")
        return
    if getattr(_BasePhotoMode, "_llamafone_camera_hooked", False):
        return
    original = _BasePhotoMode._populate_take_photo_op

    def _patched(self, sims, interaction, take_photo_proto, *args, **kwargs):
        result = original(self, sims, interaction, take_photo_proto, *args, **kwargs)
        try:
            _on_camera(sims, take_photo_proto)
        except Exception as e:
            _log(f"camera hook raised: {type(e).__name__}: {e}")
        return result

    _BasePhotoMode._populate_take_photo_op = _patched
    _BasePhotoMode._llamafone_camera_hooked = True


# ---------------------------------------------------------------------------
# Photos in a sim's inventory
# ---------------------------------------------------------------------------

def _photo_def_ids():
    out = set()
    try:
        from crafting.photography import Photography
        for size in ("SMALL", "MEDIUM", "LARGE"):
            for turn in ("PORTRAIT", "LANDSCAPE"):
                d = getattr(Photography, f"{size}_{turn}_OBJ_DEF", None)
                out.add(getattr(d, "id", d))
    except Exception:
        pass
    out.discard(None)
    return out


def inventory(si):
    """[(texture hex, object)], newest first. Paintings have a canvas too, so
    only the game's photo objects and photos we saw taken count."""
    try:
        from objects import ALL_HIDDEN_REASONS
        sim = si.get_sim_instance(allow_hidden_flags=ALL_HIDDEN_REASONS)
        objs = list(getattr(sim, "inventory_component", None) or ())
    except Exception as e:
        _log(f"inventory: {type(e).__name__}: {e}")
        return []
    defs, known, out = _photo_def_ids(), (_load() or {}).get("photos") or {}, []
    for n, o in enumerate(objs):
        try:
            canvas = getattr(o, "canvas_component", None)
            tex = canvas.get_canvas_texture_id() if canvas is not None else None
            if not tex:
                continue
            h = _hex(tex)
            if h in known or getattr(getattr(o, "definition", None), "id", None) in defs:
                out.append(((known.get(h) or {}).get("ticks") or -1, n, h, o))
        except Exception:
            continue
    out.sort(key=lambda x: (x[0], x[1]), reverse=True)
    return [(h, o) for _t, _n, h, o in out]


def _icon(obj):
    try:
        if obj is not None:
            from distributor.shared_messages import IconInfoData
            return IconInfoData(obj_instance=obj)
    except Exception:
        pass
    return None


def _custom(obj, field):
    """The name or description the player gave this photo in the game. Only
    ever read: Llamafone never writes on the photo itself."""
    try:
        return re.sub(r"\s+", " ", str(getattr(obj, field, None) or "")).strip()
    except Exception:
        return ""


def _label(tex, obj=None):
    """(name, detail) for the player's own list. Never the AI's description:
    in a list it looks like a caption the player didn't write."""
    rec, subs = get(tex) or {}, _subjects(tex)
    names = [n.split(" ")[0] for i, n, _a in subs or () if not (rec.get("selfie") and i == rec.get("by"))]
    who = " and ".join([", ".join(names[:-1]), names[-1]] if len(names) > 1 else names)
    if rec.get("selfie"):
        title = f"Selfie with {who}" if who else "Selfie"
    else:
        title = f"Photo of {who}" if who else "Photo"
    when = _when(tex)
    title = _custom(obj, "custom_name") or tr(title)
    return Written(title), Written(" · ".join(x for x in (tr(when[:1].upper() + when[1:]) if when else None, _custom(obj, "custom_description")) if x))


# ---------------------------------------------------------------------------
# UI
# ---------------------------------------------------------------------------

def _can_text(si):
    from . import phone
    return _age_key(si) in {a.replace("_", "") for a in phone._PHONE_ELIGIBLE_AGES}


def _offer(si):
    """After photo mode closes: straight to the box that sends it."""
    with _lock:
        taken = _new.pop((_load_number(), si.sim_id), [])
        opened, to = _from_tile.pop((_load_number(), si.sim_id), (float("-inf"), None))[:2]
        asked = time.monotonic() - opened < _TILE_LASTS
        to = to if asked else None
    if not taken or not (asked or config.get_photo_popup()) or not config.is_configured() \
            or _save_id.get_current_save_id() is None or not _can_text(si):
        return
    if len(taken) == 1:
        _ready(si, taken[0], dict(inventory(si)).get(taken[0]), to)
    else:
        _choose_photo(si, [(t, dict(inventory(si)).get(t)) for t in reversed(taken)], "New photos",
                      "They all stay in the inventory." if to else
                      "Pick one to text or post on Llamagram. They all stay in the inventory.", "Not now", to=to)


_CAMERA = (("Take a selfie", "photography_TakeSelfie_CellPhone"), ("Take a photo", "photography_TakePhoto_CellPhone"))


def _open_camera(si, tuning_name, to=None):
    """The phone's own camera action, as if picked from the phone. `to`: who
    the next photo is for."""
    from . import notifications
    try:
        from interactions.context import InteractionContext
        from interactions.priority import Priority
        from . import phone_ui_injection
        sim = si.get_sim_instance()
        found = [a for a in getattr(sim, "_phone_affordances", None) or () if getattr(a, "__name__", "") == tuning_name]
        action = found[0] if found else None
        if action is None and sim is not None:
            action = phone_ui_injection._find_interaction_tuning(tuning_name)
        who = (_load_number(), si.sim_id)
        _from_tile[who] = (time.monotonic(), to)       # first: the camera may open at once
        threading.Thread(target=vision_problem, daemon=True, name="Llamafone-Vision").start()    # so it's known by then
        result = sim.push_super_affordance(action, sim, InteractionContext(
            sim, InteractionContext.SOURCE_SCRIPT_WITH_USER_INTENT, Priority.High)) if action is not None else None
        _log(f"camera {tuning_name}: {'opened' if result else result}")
        if result:
            return
        _from_tile.pop(who, None)
    except Exception as e:
        _log(f"camera {tuning_name}: {type(e).__name__}: {e}")
    notifications.show("Llamafone", f"{si.first_name} can't open the camera from here right now. Use the phone's own "
                                    "camera. You can text or post the photo as soon as you've taken it.")


def open_photos(si):
    """The Photos tile: the camera, then every photo in this sim's inventory."""
    from . import notifications
    if _save_id.get_current_save_id() is None:
        notifications.show("Llamafone", _save_id.off_notice())
        return
    photos = inventory(si)
    more = f"Showing the newest {_LIST_MAX} of {len(photos)}." if len(photos) > _LIST_MAX else ""
    _choose_photo(si, photos[:_LIST_MAX], f"{si.first_name}'s photos", more, "Close", camera=True)


def send_picture(si, to):
    """Send Picture: a new photo (or one already taken) for this one sim."""
    from . import notifications
    if _save_id.get_current_save_id() is None:
        notifications.show("Llamafone", _save_id.off_notice())
        return
    _choose_photo(si, inventory(si)[:_LIST_MAX], f"Picture for {to.first_name}", "", "Cancel", camera=True, to=to)


def _choose_photo(si, photos, title, text, cancel, camera=False, to=None):
    from . import social
    shots = _CAMERA if camera else ()
    rows = [(name, f"Then add a message for {to.first_name}." if to else "Then text it or post it.") for name, _t in shots] + [_label(t, o) + (_icon(o),) for t, o in photos]

    def _picked(i):
        if i < len(shots):
            _open_camera(si, shots[i][1], to)
        else:
            _ready(si, *photos[i - len(shots)], to=to)
    social._picker(si, title, text, rows, _picked, ok="Choose", cancel=cancel)


class _Fetch:
    """Getting the picture while the player writes: that takes the game a few
    seconds, and the box shouldn't wait for it."""

    def __init__(self, si, tex, obj):
        self.data, self.began, self._done = None, session(), threading.Event()
        threading.Thread(target=lambda: self._work(si, tex, obj), daemon=True, name="Llamafone-Picture").start()

    def _work(self, si, tex, obj):
        try:
            # Just taken: it can't be in a save, so don't search one first.
            new = _not_saved_since(tex) and not os.path.exists(_kept_path(tex) or "")
            self.data = (new and _make_copy(si, tex, obj)) or image(tex) or (None if new else _make_copy(si, tex, obj))
        except Exception as e:
            _log(f"photo {_hex(tex)}: fetching failed: {type(e).__name__}: {e}")
        finally:
            self._done.set()

    def ready(self):
        return self._done.is_set()

    def wait(self):
        self._done.wait(30)
        return self.data


def _not_saved_since(tex):
    """True for a photo taken this session when no save was written since."""
    taken, saves = _taken_at.get((_load_number(), _hex(tex))), _saves_stamp()
    return taken is not None and saves is not None and all(t < taken for _n, t, _s in saves)


def _ready(si, tex, obj=None, to=None):
    """Start getting the picture, check that the model can see it, off the
    game's thread, and open the box."""
    began = session()
    data = _Fetch(si, tex, obj)

    def _work():
        from . import notifications
        try:
            problem = vision_problem()
            if switched(began):
                return
            if problem:
                notifications.show("Llamafone", problem)
                return
            _compose(si, tex, data, obj, to=to)
        except Exception as e:
            _log(f"photo flow failed: {type(e).__name__}: {e}")
            notifications.show("Llamafone", "Something went wrong with that photo. The details are in Llamafone_Log.txt.")
    threading.Thread(target=_work, daemon=True, name="Llamafone-Photo").start()


def _compose(si, tex, data, obj=None, typed="", to=None):
    """One box: something to say with the photo (or nothing), and where it
    goes; just Send when it's already known who it's for (`to`). `data`: the
    _Fetch that's getting the picture."""
    from . import social
    title, detail = _label(tex, obj)
    if to is not None:
        def _send(words):
            from . import notifications, phone, thread_send
            contact = phone.contact_for_sim_info(si, to) if thread_send._reachable(to) else None
            if contact:
                _go(si, tex, data, words, contact=contact)
            else:
                notifications.show("Llamafone", f"{to.first_name} can't get texts right now. The photo stays in the inventory.")
        social._text_input(si, f"To {to.first_name}: {title}", "Send", obj if obj is not None else si, _send, text=detail,
                           initial=typed, allow_empty=True, cancel="Not now")
        return

    def _text(words):
        from . import phone_ui_interactions
        opened = phone_ui_interactions._show_recipient_picker(
            "text", si, lambda contact: _go(si, tex, data, words, contact=contact),
            on_cancel=lambda: _compose(si, tex, data, obj, words))
        if opened is False:
            _compose(si, tex, data, obj, words)

    def _post(audience):
        return lambda words: _go(si, tex, data, words, audience=audience)
    extra = [("Post to friends", _post("friends")), ("Post publicly", _post("public"))] if social.enabled() else []
    social._text_input(si, title, "Text it", obj if obj is not None else si, _text, text=detail, initial=typed,
                       allow_empty=True, cancel="Not now", extra=extra)


_HOLD_CHECK = 5.0
_watch = [0]          # the newest watcher; older ones stop
_held = set()         # (load number, id): put on hold since this save was loaded
_WENT_WRONG = "Something went wrong with that photo. The details are in Llamafone_Log.txt."


def _saves_stamp():
    """Changes whenever the game writes a save."""
    try:
        with os.scandir(_save_id._saves_folder()) as files:
            return sorted((f.name, f.stat().st_mtime, f.stat().st_size) for f in files if f.name.lower().endswith(".save"))
    except Exception:
        return None


def _playing():
    """False on the main menu and on loading screens."""
    if _save_id.get_current_save_id() is None:
        return False
    try:
        import services
        zone = services.current_zone()
        return zone is not None and bool(zone.is_zone_running)
    except Exception:
        return True


def _go(si, tex, data, words, contact=None, audience=None):
    """Send or post it now, or once the game has written the picture down: a
    new photo may only exist in the game's memory until the next save. What
    waits is kept with the save, since that save may be the one the game
    makes on the way out."""
    from . import notifications
    if isinstance(data, _Fetch):
        fetch = data

        def _then():
            got = fetch.wait()
            if switched(fetch.began):
                _log(f"photo {_hex(tex)}: another save was loaded, not sent")
                return
            _go(si, tex, got, words, contact, audience)
        if fetch.ready():
            _then()
        else:
            threading.Thread(target=_then, daemon=True, name="Llamafone-PhotoSend").start()
        return
    stamp = _saves_stamp()
    if data is None:
        data = image(tex)
    if data is not None:
        _deliver(si, tex, data, words, contact, audience)
        return
    import uuid
    from . import milestones
    item = {"ticks": milestones._now_sim_ticks(), "id": uuid.uuid4().hex, "tex": _hex(tex), "by": str(si.sim_id), "words": words, "audience": audience,
            "to": str(contact["sim_info"].sim_id) if contact else None}
    with _lock:
        notes = _load()
        kept = notes is not None
        if kept:
            notes.setdefault("waiting", []).append(item)
            kept = _save(notes)
    if not kept:
        notifications.show("Llamafone", _WENT_WRONG)
        return
    _held.add((_load_number(), item["id"]))
    notifications.show("Llamafone", f"{si.first_name}'s photo is ready to go. It sends by itself the next time you save the game.")
    _watch_waiting(stamp)


def _deliver(si, tex, data, words, contact, audience):
    from . import notifications
    try:
        if contact is not None:
            send(si, contact, tex, data, words)
        else:
            post(si, tex, data, words, audience)
    except Exception as e:
        _log(f"photo {_hex(tex)} didn't go out: {type(e).__name__}: {e}")
        notifications.show("Llamafone", _WENT_WRONG)


def find(si, text):
    """The id of the photo this message of si's carries, or None. The
    message knows it, except one from before v4.0.1 (found by the photo's
    description) or one waiting for a save (by the words that go with it)."""
    if not (text or "").startswith("[photo"):
        return None
    from . import messages
    if getattr(text, "tex", None):
        return _hex(text.tex)
    for i in reversed(messages._sending):
        if i.get("tex") and i["anchor"] == str(si.sim_id) and i["text"].strip() == text.strip():
            return i["tex"]
    notes = _load() or {}
    for h, rec in (notes.get("photos") or {}).items():
        if "~" not in h and any(d and text.startswith(with_caption(d, None)) for d in [rec.get("desc")] + (rec.get("was") or [])):
            return h
    for w in notes.get("waiting") or ():
        if w["by"] == str(si.sim_id) and text.startswith(with_caption(None, w.get("words")) + " (goes out"):
            return w["tex"]
    return None


def tag(si, text):
    """Markup that draws the message's photo, or "". The address is the one
    the game's own screens build (ImageUtils.LoadPhotoImage in UI.package):
    img://photo/<id>_g<group>_t<type>."""
    h = find(si, text)
    if not h or "~" in h:
        return ""
    kind, group = (get(h) or {}).get("key") or (_IMG_TYPE, _IMG_GROUP)
    wide = int(h, 16) >> 59 & 1          # in every id the game has made: set for landscape
    w, tall = (160, 120) if wide else (108, 144)
    return f'<img src="img://photo/{int(h, 16)}_g{group}_t{kind}" width="{w}" height="{tall}">'


def waiting_texts(sender_id):
    """[(to, words, ticks)] for this sim's photos that go out at the next save."""
    return [(w["to"], w.get("words") or "", w.get("ticks")) for w in (_load() or {}).get("waiting") or ()
            if w.get("to") and w.get("by") == str(sender_id)]


def resume_waiting():
    """On save load: photos that were still waiting for a save."""
    _watch[0] += 1
    if (_load() or {}).get("waiting"):
        _watch_waiting(None)


def _watch_waiting(tried):
    """Look again each time the game has saved. `tried`: the saves as they
    were at the last look."""
    from . import social
    _watch[0] += 1
    mine, state = _watch[0], {"tried": tried, "seen": tried, "looks": 0}

    def _check():
        if mine != _watch[0]:
            return
        try:
            if _playing():
                notes = _load()
                if notes is not None and not notes.get("waiting"):
                    return
                stamp = _saves_stamp()
                # Unchanged since the last check: the game is done writing it.
                if notes is not None and stamp == state["seen"] and stamp != state["tried"]:
                    state["tried"] = stamp
                    state["looks"] += 1
                    for item in list(notes["waiting"]):
                        _try_waiting(item, state["looks"])
                state["seen"] = stamp
        except Exception as e:
            _log(f"waiting photos: {type(e).__name__}: {e}")
        social._timer(_HOLD_CHECK, _check)
    social._timer(_HOLD_CHECK, _check)


def _try_waiting(item, looks):
    data = image(item["tex"])
    # From an earlier session, and not even in a save written since: it was
    # never saved, and the picture is gone.
    gone = data is None and looks > 1 and (_load_number(), item["id"]) not in _held
    if data is None and not gone:
        return
    with _lock:            # off the list first, so it can't go out twice
        notes = _load()
        rest = [w for w in (notes or {}).get("waiting") or () if w["id"] != item["id"]]
        if notes is None or len(rest) == len(notes.get("waiting") or ()):
            return
        notes["waiting"] = rest
        if not _save(notes):
            return
    from . import phone, thread_send
    si, contact = _sim(item["by"]), None
    if item["to"] and si is not None:
        other = _sim(item["to"])
        contact = phone.contact_for_sim_info(si, other) if thread_send._reachable(other) else None
    if gone or si is None or (item["to"] and not contact):
        _lost(item)
        return
    _log(f"photo {item['tex']}: readable, sending")
    _deliver(si, item["tex"], data, item["words"], contact, item["audience"])


def _lost(item):
    from . import notifications
    _log(f"waiting photo {item['tex']} dropped")
    notifications.show("Llamafone", "A photo that was waiting for a save couldn't be " + ("texted." if item["to"] else "posted.")
                       + (f" You had written: \"{item['words']}\"" if item["words"] else ""))


def send(si, contact, tex, data, caption):
    from . import phone
    keep(tex, data)
    return phone.send_text(contact, caption, sender_si=si, photo={"tex": _hex(tex), "bytes": data})


def post(si, tex, data, caption, audience):
    from . import social
    keep(tex, data)
    return social.player_post(si, caption, audience, photo=_hex(tex))


def encode(data):
    return base64.b64encode(data).decode("ascii")
