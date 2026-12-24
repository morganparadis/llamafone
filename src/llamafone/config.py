"""
Configuration loader for Llamafone mod.
Reads from llamafone.cfg in the Mods folder.

Runtime settings (set via in-game commands) are stored separately in
Llamafone_Settings.json alongside the config file so that the config
file stays clean and user-edited. Settings in the JSON override config.
"""
import json
import os
import threading
import configparser

_config = None
_config_lock = threading.RLock()
_CONFIG_FILENAME = "llamafone.cfg"
_SETTINGS_FILENAME = "Llamafone_Settings.json"
_SECTION = "llamafone"


# Default llamafone.cfg contents. Written to the Mods folder on first
# mod load if no cfg exists yet -- users don't need to include a cfg
# in the download anymore, dropping just the .ts4script + .package
# into Mods is enough to get a working default config on first launch.
# The api_key stays "YOUR_API_KEY_HERE" so is_configured() correctly
# reports "not configured yet" and the mod's error notifications tell
# the user to open the file and add their key.
_DEFAULT_CONFIG_TEMPLATE = """[llamafone]
; ── AI provider ────────────────────────────────────────────────────────────
; Which AI service does the mod talk to? Pick one:
;   claude      -- Anthropic (default, what the mod was built on)
;   openai      -- OpenAI's chat completions API (GPT-4, GPT-4o, etc.)
;   gemini      -- Google Gemini
;   openrouter  -- OpenRouter aggregator (one key, dozens of models: Claude,
;                  GPT, Llama, Mistral, DeepSeek, etc. -- pick per model name)
;   ollama      -- A local Ollama server (no API key required)
;   lmstudio    -- LM Studio's local server (no API key required)
provider = claude

; API key for whichever provider you picked above. Only the matching one
; is read -- the others can stay blank. Get a key:
;   claude      -> https://console.anthropic.com/
;   openai      -> https://platform.openai.com/api-keys
;   gemini      -> https://aistudio.google.com/apikey
;   openrouter  -> https://openrouter.ai/keys
;   ollama      -> not needed; runs locally
;   lmstudio    -> not needed; runs locally
api_key = YOUR_API_KEY_HERE

; If using Ollama, set provider = ollama above, set Context length to 16k in
; Ollama's settings (its default is too small), then point at your local server:
ollama_endpoint = http://localhost:11434

; If using LM Studio, set provider = lmstudio above, then:
;   1. In LM Studio, load a model with Context Length 16384 (12288 at the
;      very least). Llamafone's prompts run about 8,000 tokens.
;   2. Developer tab -> switch the server on.
;   3. Put the model's name (as LM Studio shows it) in model
;      below. llama.testconnection lists the names.
; Local models (Ollama, LM Studio) are free, but slower and less capable than
; the cloud options: each reply takes ~15 seconds with a decent graphics card
; to a minute or more without one, and small models sometimes mix up details
; (when an event is, what to call a family member).
lmstudio_endpoint = http://localhost:1234

; ── Model ──────────────────────────────────────────────────────────────────
; The AI model that writes everything: texts, calls, replies, Llamagram.
; You can also change it in game: Llamafone Settings > AI settings.
; Model names change: AI companies retire old models and release new ones
; every few months. These were current as of October 2026 -- check your
; provider's model list for the latest. "Model not found" usually means a
; model was retired. Empty, cut-off, or very slow replies? Try a model that
; doesn't "think" (reason) first, like gpt-4o-mini or, locally, llama3.2.
; Examples per provider:
;   claude      -> claude-haiku-5-5 (default), claude-sonnet-5-5, claude-opus-5-5
;   openai      -> gpt-4o-mini, gpt-4o
;   gemini      -> a current Flash model: see ai.google.dev/gemini-api/docs/models
;   openrouter  -> anthropic/claude-haiku-4.5, openai/gpt-4o-mini,
;                  meta-llama/llama-3.1-8b-instruct, deepseek/deepseek-chat
;                  (browse full catalog at https://openrouter.ai/models)
;   ollama      -> llama3.1, mistral, qwen2.5 (whatever you've `ollama pull`-ed)
;   lmstudio    -> the model's name in LM Studio, e.g. llama-3.2-3b-instruct

model = claude-haiku-5-5

; Max tokens: the longest a reply can be (a token is about 3/4 of a word).
; It doesn't make sims write more. Raise it if messages get cut off or come
; back empty, which happens most with local models and OpenRouter.
max_tokens = 1024

; How hard Claude thinks before it replies (Claude only). More thinking =
; fewer mix-ups, but slower replies and a bit more cost.
;   auto   = recommended. Haiku 5.5 uses xhigh; other models use their default.
;   low    = fastest and cheapest, but more mix-ups (like who's new in town)
;   medium = quick, occasional mix-ups
;   high   = a little slower, a little better
;   xhigh  = most careful. On Haiku 5.5: texts ~8 seconds, calls ~18 seconds,
;            about 1.5x the cost (still a fraction of a cent per message)
; (max isn't offered: it thinks so long the reply comes back empty. A cfg
; that says max uses xhigh.) Models that don't support this (Haiku 4.5)
; ignore it. You can also change it in game: Llamafone Settings > AI settings.
thinking_effort = auto

; The language sims write in. Portuguese also switches Llamafone's menus to
; Brazilian Portuguese (llama.translation in the cheat console: other languages)
language = English

; ── Misc ───────────────────────────────────────────────────────────────────

; Allow ghosts to call/text your sim? (true or false)
phone_allow_ghosts = true

; How far apart are the game's worlds? Changes how sims in a DIFFERENT world
; from your sim talk about meeting up. Sims in the same world always make
; in-person plans. You can also change it in game: Llamafone Settings >
; Texts & replies.
;   near = a short trip (default). Sims in other worlds invite you to
;          dinner, dates, and hangouts and say yes to yours, with no travel
;          excuses. They just don't "run into" you by chance.
;   far  = long-distance. Sims in other worlds stick to calls, texts, and
;          video chats, and only meet up when you plan a visit.
;   same = one big town. Worlds don't matter at all: meetups and chance
;          run-ins with anyone, anywhere.
world_distance = near

; ── Reply delays ──────────────────────────────────────────────────────────
; When you text a sim (via Reply or llama.sendtext), how long should they
; "think" before responding? Instant replies feel uncanny -- this adds a small
; realistic delay scaled by friendship + traits.
;   - Best friends + outgoing traits reply faster (often near the minimum)
;   - Enemies + lazy/loner traits drag (often 2x or more the max)
;   - Set reply_delay_enabled = false to restore instant replies
reply_delay_enabled = true
reply_delay_min_seconds = 15
reply_delay_max_seconds = 90


; ── Message relationship impact (v3.6) ───────────────────────────────────
; When true, phone messages nudge the ACTUAL friendship / romance
; tracks between the two sims. Warm exchanges lift friendship, hostile
; ones drop it, flirty texts lift romance, etc. Both directions of the
; pair get the same delta. Default on -- makes messages feel like they
; matter. Turn off to keep AI messages purely narrative.
message_relationship_impact_enabled = true

; Hard cap on how much friendship or romance can change per message.
; Applied to both directions independently. Default 5 keeps a single
; message well below the game's own casual-social action deltas (3-8),
; so a text nudges relationships without reshaping them. Set to 0 to
; disable without touching the enabled flag above.
message_relationship_max_delta = 5


; ── Auto-events ────────────────────────────────────────────────────────────
; Randomly fires events/content while you play without you having to ask.
; Uses real-world time (not Sims game speed).

; Set to true to turn on random auto-events
auto_events_enabled = false

; How many real-world minutes between each check
; (actual firing also depends on the chance below)
auto_event_interval_minutes = 20

; Percent chance (1-100) that something fires each check
; 40 = fires roughly every 50 real minutes on average
auto_event_chance = 40

; What can arrive on its own: call, text (comma-separated). Calls and texts
; can also be switched on/off in game (Llamafone Settings).
; Older extras, still supported but no longer developed: event, goals,
; story, drama -- they pop up as notifications instead of phone messages.
auto_event_types = call, text

; Weight per event type -- higher = more likely to be picked.
; Format: type:weight, type:weight  (leave blank for equal chance)
; Example: call:40, text:30, event:20, goals:10
auto_event_weights = call:50, text:50


; ── Dating (v3.5) ─────────────────────────────────────────────────────────
; Optional inbound + outbound dating layer:
;   INBOUND  -- opted-in sims occasionally receive texts from unmet
;               sims who explain how they got the number (mutual
;               friend if one exists, else a fun made-up reason based
;               on the sender's traits/career/hobbies).
;   OUTBOUND -- new "Send Intro" interaction on the Llamafone app.
;               Player picks an eligible unmet sim from a filtered
;               picker and writes their own intro text. The mod never
;               generates outbound intros.
;
; Feature is opt-in PER PLAYED SIM. Turn it on inside the game via
; Llamafone Settings > Dating > (per-sim toggle). Opt-in state lives
; in <save>/DatingOptIns.json so it travels with the save.

; Frequency weight for cold-outreach texts inside the auto_events pool.
; 0 = off globally (even if sims are opted in). This is added on TOP
; of auto_event_weights above -- so with call:50, text:50 and
; dating_cold_outreach_weight = 20, roughly 17% (20 / 120) of
; auto-events will be dating. Also toggleable in-game as
; Off / Rarely / Sometimes / Often under Llamafone Settings > Dating.
dating_cold_outreach_weight = 20


; ── Birth announcements (v3.7) ───────────────────────────────────────────
; When a sim who is family or a close friend of someone in your household
; has a baby, the new parent (or their partner) texts your sim about it
; shortly after the birth. Set to false to turn these off -- births are
; still recorded and will come up naturally in later conversations.
birth_announcements = true


; ── Llamagram (v3.8) ─────────────────────────────────────────────────────
; Llamafone > Llamagram Post lets your sim post to Friends or Public; sims from
; your save may comment (or not), batched into notifications, and big
; accounts get fan comments too. Friends also post on their own through
; the auto-event timer. Set to false to turn the whole feature off.
social_enabled = true

; How often friends post on their own, relative to the auto-event call /
; text weights (call:50, text:50 by default). 0 = friends never post.
social_npc_post_weight = 25

; Pop-ups. Off = it still happens, quietly: find it in Llamafone >
; Llamagram Notifications. Muted contacts never post to you or comment on your posts.
;   social_post_popups:    friends' new posts pop up with Comment / Scroll past
;   social_comment_popups: comments, likes, and follower updates on YOUR posts
social_post_popups = true
social_comment_popups = true


; ── Core memories (v4.0) ────────────────────────────────────────────────
; The big moments between two sims never fade: weddings, births, breakups,
; deaths, trips together, and life-changing conversations. They stay in
; every call and text between the sims who were there. View, edit, pin,
; remove, or write your own in Llamafone > Settings > Manage contacts.
core_memories_enabled = true

; A small notification when a new core memory is made.
core_memory_popups = true


; ── Photos (v4.0) ───────────────────────────────────────────────────────
; Text a photo your sim took, or post it on Llamagram: the AI looks at the
; picture. Needs a model that can see images (Claude, GPT, and Gemini
; models can; many local ones can't).
; After you take a photo, offer to text or post it. Off = use
; Llamafone > Photos instead.
photo_popup = true
"""


def _log(msg):
    """Best-effort log write to Documents/Llamafone_Log.txt. Config is
    load-critical; we can't rely on the package's `_log` back here."""
    try:
        import datetime
        path = os.path.join(os.path.expanduser("~"), "Documents", "Llamafone_Log.txt")
        ts = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        with open(path, "a", encoding="utf-8") as f:
            f.write(f"[{ts}] [config] {msg}\n")
    except Exception:
        pass


def _write_default_config(target_path):
    """Materialize the default llamafone.cfg at `target_path`. Called
    when no cfg exists anywhere yet -- lets users just drop the two
    mod files into their Mods folder and have a working config the
    first time they launch. Non-destructive: only fires when nothing
    else was found."""
    try:
        os.makedirs(os.path.dirname(target_path), exist_ok=True)
        with open(target_path, "w", encoding="utf-8") as f:
            f.write(_DEFAULT_CONFIG_TEMPLATE)
        _log(f"wrote default cfg to {target_path}")
        return True
    except Exception as e:
        _log(f"could not write default cfg to {target_path}: {type(e).__name__}: {e}")
        return False


_mods_folder_cache = None
_last_config_path = None


def _documents_folders():
    """Where Windows actually keeps this user's Documents folder, most
    authoritative first. Documents is often NOT <profile>/Documents:
    OneDrive backup moves it to <profile>/OneDrive/Documents, and players
    can move it to another drive (Properties > Location). The game follows
    the move, so we ask Windows (registry) instead of assuming."""
    found = []
    try:
        import winreg
        key_path = r"Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders"
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key_path) as k:
            val, _t = winreg.QueryValueEx(k, "Personal")
        if val:
            found.append(os.path.expandvars(val))
    except Exception:
        pass
    try:
        import winreg
        key_path = r"Software\Microsoft\Windows\CurrentVersion\Explorer\Shell Folders"
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key_path) as k:
            val, _t = winreg.QueryValueEx(k, "Personal")
        if val:
            found.append(val)
    except Exception:
        pass
    found.append(os.path.join(os.path.expanduser("~"), "Documents"))
    out = []
    for p in found:
        p = os.path.normpath(p)
        if p.lower() not in [o.lower() for o in out]:
            out.append(p)
    return out


def _mods_folder_candidates():
    """Possible Sims 4 Mods folders, best first:
      1. The Mods folder this script is installed in (walk up from the
         .ts4script), when the path looks like one.
      2. <Documents>/Electronic Arts/The Sims 4/Mods for each Documents
         location Windows reports.
      3. <Documents>/Electronic Arts/<any folder>/Mods -- the game's
         folder is localized ("Die Sims 4", "Les Sims 4", ...)."""
    out = []
    try:
        here = os.path.abspath(__file__)
        parts = here.split(os.sep)
        for i in range(len(parts) - 1, 0, -1):
            if parts[i].lower() == "mods":
                out.append(os.sep.join(parts[: i + 1]))
                break
    except Exception:
        pass
    for docs in _documents_folders():
        ea = os.path.join(docs, "Electronic Arts")
        out.append(os.path.join(ea, "The Sims 4", "Mods"))
        try:
            for name in sorted(os.listdir(ea)):
                if "sims 4" in name.lower() or "sims4" in name.lower():
                    out.append(os.path.join(ea, name, "Mods"))
        except Exception:
            pass
    deduped = []
    for p in out:
        if p.lower() not in [d.lower() for d in deduped]:
            deduped.append(p)
    return deduped


def mods_folder():
    """The Sims 4 Mods folder in use, or None when none is found. Cached
    after the first hit; logged once so support can see where it looked."""
    global _mods_folder_cache
    if _mods_folder_cache:
        return _mods_folder_cache
    candidates = _mods_folder_candidates()
    _log(f"script location: {__file__}")
    for p in candidates:
        if os.path.isdir(p):
            _mods_folder_cache = p
            _log(f"Mods folder: {p}")
            return p
    _log("no Mods folder found; looked in: " + " | ".join(candidates))
    return None


def game_user_folder():
    """The game's user folder (parent of Mods: holds saves, Screenshots).
    None when no Mods folder was found."""
    m = mods_folder()
    return os.path.dirname(m) if m else None


def config_path():
    """The llamafone.cfg path last loaded, or None if none was found."""
    return _last_config_path


def _find_config_file():
    """Search for the config file in the Mods folder (wherever Windows
    keeps Documents), then walk up from the script location as a dev-mode
    fallback. If nothing exists AND a Mods folder is present, materialize
    a default cfg there so a fresh install has a working config without
    the user having to include one in the download. Returns the first
    existing / newly-created file, or None if neither the Mods folder nor
    a dev-mode parent directory is writable."""
    # Called on every get_setting(); reuse the last hit while it exists.
    if _last_config_path and os.path.isfile(_last_config_path):
        return _last_config_path
    # Windows hides extensions by default, so a cfg saved from Notepad
    # can really be "llamafone.cfg.txt" while Explorer shows
    # "llamafone.cfg". Accept that name too, after the real one.
    names = (_CONFIG_FILENAME, _CONFIG_FILENAME + ".txt")
    folders = list(_mods_folder_candidates())
    script_dir = os.path.dirname(os.path.abspath(__file__))
    for up in ("", "..", os.path.join("..", ".."), os.path.join("..", "..", "..")):
        folders.append(os.path.join(script_dir, up))
    for name in names:
        for folder in folders:
            path = os.path.join(folder, name)
            if os.path.isfile(path):
                return os.path.abspath(path)
    # Nothing on disk yet. If the Mods folder exists (real game
    # install), create a default cfg there so the mod comes up
    # configured with placeholders on first launch. Skip when the
    # folder isn't present (headless / dev-only environment).
    folder = mods_folder()
    if folder:
        mods_path = os.path.join(folder, _CONFIG_FILENAME)
        if _write_default_config(mods_path):
            return os.path.abspath(mods_path)
    return None


def _settings_path():
    cfg = _find_config_file()
    if cfg:
        return os.path.join(os.path.dirname(cfg), _SETTINGS_FILENAME)
    return None


def _load_settings():
    path = _settings_path()
    if path and os.path.exists(path):
        try:
            with open(path, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return {}


def _save_settings(data):
    path = _settings_path()
    if not path:
        return False
    try:
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
        return True
    except Exception:
        return False


def get_setting(key, fallback=None):
    """Read a runtime setting (set by in-game command). Falls back to config file.

    Reads Llamafone_Settings.json for backward compatibility with older
    installs that wrote there; the in-game Settings UI now writes
    changes back to llamafone.cfg directly so the JSON file ends up
    drained over time. Callers should still go through here because the
    JSON might hold values from older versions of the mod.

    Not in the JSON, with a typed `fallback` -> the .cfg value, read as
    that type (the Settings UI writes to the .cfg, so a JSON-only lookup
    showed stale values and ignored in-game changes). With no fallback
    it stays JSON-only: the *_with_config_fallback helpers do their own
    typed .cfg read, and would turn a raw "false" string into True."""
    data = _load_settings()
    if key in data:
        return data[key]
    if fallback is None:
        return None
    try:
        cfg = get_config()
        if cfg.has_option(_SECTION, key):
            if isinstance(fallback, bool):
                return cfg.getboolean(_SECTION, key)
            if isinstance(fallback, int):
                return cfg.getint(_SECTION, key)
            return cfg.get(_SECTION, key)
    except Exception:
        pass
    return fallback


def set_setting(key, value):
    """Persist a setting change. Writes back to llamafone.cfg so the
    .cfg stays the single source of truth -- the comments the player
    added are preserved (we replace just the value on the matching line).
    Any leftover entry for this key in Llamafone_Settings.json is removed
    so the JSON layer doesn't shadow the new .cfg value."""
    cfg_ok = _set_cfg_value(key, value)
    # Drain any stale JSON value for this key so get_setting()'s JSON-
    # first lookup doesn't shadow the .cfg write.
    data = _load_settings()
    if key in data:
        del data[key]
        _save_settings(data)
    # Invalidate the cached configparser so the next get_config() reads
    # the new value off disk.
    if cfg_ok:
        reload_config()
    return cfg_ok


def _format_cfg_value(value):
    """Render a Python value as a string suitable for an INI line."""
    if isinstance(value, bool):
        return "true" if value else "false"
    return str(value)


def _set_cfg_value(key, value, section=None):
    """Update `key = value` in the .cfg under [section], preserving all
    comments and unrelated lines. Appends the key to the end of the
    section if it isn't present. Returns True on success.

    We do this line-by-line instead of using configparser.write() so the
    player's comments / blank lines / inline notes survive untouched.
    """
    if section is None:
        section = _SECTION
    path = _find_config_file()
    if not path:
        return False
    try:
        with open(path, "r", encoding="utf-8-sig") as f:
            lines = f.readlines()
    except Exception:
        return False

    formatted = _format_cfg_value(value)
    target_header = f"[{section}]"
    in_section = False
    saw_target_section = False
    key_replaced = False
    last_section_line_idx = -1

    for i, line in enumerate(lines):
        stripped = line.strip()
        # Section header?
        if stripped.startswith("[") and stripped.endswith("]"):
            if in_section:
                # leaving our section -- if we never found the key, we'll
                # insert it just before this header
                if not key_replaced:
                    insertion_idx = i
                    # Skip back over any trailing blank lines so we
                    # insert before the blank separator, not in it.
                    while insertion_idx > 0 and lines[insertion_idx - 1].strip() == "":
                        insertion_idx -= 1
                    lines.insert(insertion_idx, f"{key} = {formatted}\n")
                    key_replaced = True
                in_section = False
            if stripped == target_header:
                in_section = True
                saw_target_section = True
                last_section_line_idx = i
            continue
        if not in_section or key_replaced:
            continue
        # Comments / blank lines are kept as-is.
        if not stripped or stripped.startswith(";") or stripped.startswith("#"):
            continue
        # key = value line?
        if "=" in stripped:
            line_key = stripped.split("=", 1)[0].strip()
            if line_key == key:
                # Preserve the leading whitespace on the original line.
                leading = line[: len(line) - len(line.lstrip())]
                lines[i] = f"{leading}{key} = {formatted}\n"
                key_replaced = True

    if not key_replaced:
        # Section exists but key wasn't there, OR section didn't exist.
        if saw_target_section:
            # Append after the last line of the section block.
            insert_at = len(lines)
            for i in range(last_section_line_idx + 1, len(lines)):
                if lines[i].lstrip().startswith("["):
                    insert_at = i
                    break
            lines.insert(insert_at, f"{key} = {formatted}\n")
        else:
            # Whole section missing -- append at end.
            if lines and not lines[-1].endswith("\n"):
                lines[-1] = lines[-1] + "\n"
            lines.append(f"\n[{section}]\n{key} = {formatted}\n")

    try:
        with open(path, "w", encoding="utf-8") as f:
            f.writelines(lines)
        return True
    except Exception:
        return False


def get_config():
    return _config or _read_config()


def _read_config(again=False):
    """Other threads never see it half loaded: that looked like no settings,
    so a request made at that moment had no API key."""
    global _config, _last_config_path
    with _config_lock:
        if _config is not None and not again:
            return _config
        cfg = configparser.ConfigParser()
        path = _find_config_file()
        _last_config_path = path
        if path:
            # utf-8-sig: the cfg is UTF-8 (its comments have box-drawing
            # characters) and Notepad may add a BOM. Reading with the
            # Windows default codepage can fail on non-English systems,
            # which silently left every setting at its default.
            try:
                cfg.read(path, encoding="utf-8-sig")
            except UnicodeDecodeError:
                # An older cfg saved as ANSI with an accented character:
                # read it the way earlier versions did.
                cfg = configparser.ConfigParser()
                try:
                    cfg.read(path)
                except Exception as e:
                    _log(f"could not read {path}: {type(e).__name__}: {e}")
            except Exception as e:
                _log(f"could not read {path}: {type(e).__name__}: {e}")
            _log(f"loaded {path} (provider={cfg.get(_SECTION, 'provider', fallback='claude')})")
        else:
            _log("no llamafone.cfg found; using defaults")
        _config = cfg
        return cfg


def reload_config():
    return _read_config(again=True)


def get_api_key():
    return get_config().get(_SECTION, "api_key", fallback="")


def get_provider():
    """Which AI provider the api_client should route to. One of:
      claude (default) -- Anthropic Messages API
      openai           -- OpenAI Chat Completions API
      gemini           -- Google Gemini Generative Language API
      ollama           -- Local Ollama server (no API key needed)
      lmstudio         -- LM Studio's local server (no API key needed)
    """
    raw = get_config().get(_SECTION, "provider", fallback="claude")
    return (raw or "claude").strip().lower()


def get_ollama_endpoint():
    """Base URL for a local Ollama server. Ignored unless provider=ollama."""
    return get_config().get(
        _SECTION, "ollama_endpoint",
        fallback="http://localhost:11434",
    )


def get_lmstudio_endpoint():
    """Base URL for LM Studio's local server. Ignored unless provider=lmstudio."""
    return get_config().get(
        _SECTION, "lmstudio_endpoint",
        fallback="http://localhost:1234",
    )


def get_default_model():
    """Deprecated (3.8.4): the one model is get_model()."""
    return get_model()


def get_model():
    """The one model Llamafone uses for everything (3.8.4+): `model`. Older
    cfgs don't have it, so fall back to fast_model (what texts and calls
    always used), then the deprecated default_model, then Claude Haiku 5.5.
    A player who set only default_model keeps getting it."""
    cfg = get_config()
    for key in ("model", "fast_model", "default_model"):
        v = (cfg.get(_SECTION, key, fallback="") or "").strip()
        if v:
            return v
    return "claude-haiku-5-5"


# Older name, still used around the code.
get_fast_model = get_model


def get_max_tokens():
    return get_config().getint(_SECTION, "max_tokens", fallback=1024)


_EFFORT_LEVELS = ("low", "medium", "high", "xhigh")


def get_thinking_effort():
    """'auto' or one of _EFFORT_LEVELS. Missing or unrecognized -> 'auto'
    (players who installed before this setting existed get auto).
    'max' -> 'xhigh': on Haiku 5.5, max used all 4,608 tokens of room
    thinking and returned an empty reply 10 times out of 10."""
    v = (get_config().get(_SECTION, "thinking_effort", fallback="auto") or "auto").strip().lower()
    if v == "max":
        return "xhigh"
    return v if v in _EFFORT_LEVELS else "auto"


def get_language():
    return get_config().get(_SECTION, "language", fallback="English")


def is_configured():
    """A provider is configured if its credentials are present. Ollama
    and LM Studio need no key (just a reachable endpoint); the cloud
    providers need a non-placeholder api_key."""
    if get_provider() in ("ollama", "lmstudio"):
        return True
    key = get_api_key()
    return bool(key and key != "YOUR_API_KEY_HERE")


def _bool_setting_with_config_fallback(key, cfg_key, cfg_default):
    """Runtime override (Llamafone_Settings.json) takes precedence over the
    static config file, so the in-game settings UI can toggle behavior
    without the player having to edit and reload llamafone.cfg."""
    val = get_setting(key)
    if val is not None:
        return bool(val)
    return get_config().getboolean(_SECTION, cfg_key, fallback=cfg_default)


def _int_setting_with_config_fallback(key, cfg_key, cfg_default):
    val = get_setting(key)
    if val is not None:
        try:
            return int(val)
        except Exception:
            pass
    return get_config().getint(_SECTION, cfg_key, fallback=cfg_default)


def get_phone_allow_ghosts():
    """If False, ghost sims are filtered out of phone contact pickers and
    auto-call/auto-text recipient pools."""
    return _bool_setting_with_config_fallback("phone_allow_ghosts", "phone_allow_ghosts", True)


WORLD_DISTANCES = ("near", "far", "same")


def get_world_distance():
    """How far apart the game's worlds feel, for sims in different worlds:
    'near' (a short trip: in-person plans fine, no chance run-ins), 'far'
    (long-distance), or 'same' (one big town). The in-game setting wins
    over the cfg. Missing or unrecognized -> 'near'."""
    for v in (get_setting("world_distance"),
              get_config().get(_SECTION, "world_distance", fallback="near")):
        v = str(v or "").strip().lower()
        if v in WORLD_DISTANCES:
            return v
    return "near"


def get_reply_delay_enabled():
    """Should the sim 'think' for a few seconds before replying to player texts?"""
    return _bool_setting_with_config_fallback("reply_delay_enabled", "reply_delay_enabled", True)


def get_reply_delay_min_seconds():
    return _int_setting_with_config_fallback("reply_delay_min_seconds", "reply_delay_min_seconds", 15)


def get_reply_delay_max_seconds():
    return _int_setting_with_config_fallback("reply_delay_max_seconds", "reply_delay_max_seconds", 90)


# ---------------------------------------------------------------------------
# Dating (v3.5): opt-in dating-app layer.
#
# The feature is gated per-played-household-sim, not by a global switch.
# Per-sim opt-in state lives in <save>/DatingOptIns.json (see dating.py);
# users who never toggle any sim on see zero behavior change.
#
# The only knob in config is the cold-outreach frequency weight, which
# tunes how often inbound dating texts fire relative to the other
# auto-event types. Set to 0 to keep the feature disabled globally
# without touching individual sim opt-ins.
# ---------------------------------------------------------------------------


def get_dating_cold_outreach_weight():
    """Weight for cold-outreach auto-events relative to call/text. 0
    disables the flow globally even if sims are opted-in. Default 20
    lands at roughly 17% of firings alongside the stock call:50 /
    text:50 weights."""
    val = _int_setting_with_config_fallback("dating_cold_outreach_weight", "dating_cold_outreach_weight", 20)
    return max(0, val)


def get_birth_announcements_enabled():
    """Whether a family member / close friend texts your sim after their
    household has a baby (births.py). Default on. Off still records the
    birth milestone; it just won't trigger a message on its own."""
    return _bool_setting_with_config_fallback(
        "birth_announcements", "birth_announcements", True,
    )


def get_message_relationship_impact_enabled():
    """Whether call/text mood tags nudge the actual friendship / romance
    tracks. Default on -- makes messages feel like they matter. Turn
    off if you want AI messages to be purely narrative and leave
    relationship stats untouched by the mod."""
    return _bool_setting_with_config_fallback(
        "message_relationship_impact_enabled",
        "message_relationship_impact_enabled",
        True,
    )


def get_message_relationship_max_delta():
    """Hard cap on per-message friendship/romance change. Applied to
    both directions independently. Default 5 keeps a single message
    well below Sims 4's own casual-social action deltas (3-8), so the
    feature nudges relationships without one text reshaping them.
    Set to 0 to disable while leaving the enabled flag alone."""
    val = _int_setting_with_config_fallback(
        "message_relationship_max_delta",
        "message_relationship_max_delta",
        5,
    )
    return max(0, val)


def get_core_memories_enabled():
    """Permanent memories shared by the sims who were part of a big moment
    (core_memories.py). Off = none are made and none reach the AI; saved
    ones are kept."""
    return _bool_setting_with_config_fallback("core_memories_enabled", "core_memories_enabled", True)


def get_core_memory_popups():
    """Notification when a new core memory is made."""
    return _bool_setting_with_config_fallback("core_memory_popups", "core_memory_popups", True)


def get_photo_popup():
    """Offer to text or post a photo right after it's taken (photos.py).
    Off = only from Llamafone > Photos."""
    return _bool_setting_with_config_fallback("photo_popup", "photo_popup", True)


def get_social_enabled():
    """Social posts (social.py): player posts, comments, and NPC posts.
    Default on."""
    return _bool_setting_with_config_fallback("social_enabled", "social_enabled", True)


def get_social_npc_post_weight():
    """Auto-event weight for friends posting on their own, relative to
    call/text. 0 disables NPC posts."""
    val = _int_setting_with_config_fallback("social_npc_post_weight", "social_npc_post_weight", 25)
    return max(0, val)


def get_social_post_popups():
    """Friends' new posts pop up as a dialog. Off = inbox only."""
    return _bool_setting_with_config_fallback("social_post_popups", "social_post_popups", True)


def get_social_comment_popups():
    """Comment / likes / follower pop-ups for the player's own posts. Off =
    inbox only."""
    return _bool_setting_with_config_fallback("social_comment_popups", "social_comment_popups", True)
