"""
Llamafone for The Sims 4
Brings AI-powered dialogue, storytelling, and dynamic events to your game.

Commands (open cheat console with Ctrl+Shift+C):
  llama.status     -- check setup and see all commands
  llama.dialogue   -- generate sim dialogue
  llama.story      -- household narrative update
  llama.storyline  -- 3-act storyline
  llama.event      -- surprise random event
  llama.challenge  -- gameplay challenge
  llama.call       -- incoming call from a relationship sim
  llama.text       -- text message from a relationship sim
  llama.chat <msg> -- chat about your game
"""

MOD_NAME = "Llamafone"
MOD_VERSION = "4.0.1"

# Captured at module-load time -- the moment Sims 4 imported this build.
# Used in prompts so a llama.dumpprompt definitively shows which load
# generated the prompt (no more "did the new code load" guessing games).
import datetime as _dt
LOAD_TIMESTAMP = _dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def _log(message):
    """Write to a log file in Documents -- the only reliable way to surface errors."""
    import os, datetime
    try:
        path = os.path.join(os.path.expanduser("~"), "Documents", "Llamafone_Log.txt")
        with open(path, "a", encoding="utf-8") as f:
            ts = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            f.write(f"[{ts}] {message}\n")
    except Exception:
        pass


def _parse_semver(v):
    """Parse 'v1.2.3' or '1.2.3' into a tuple for comparison. Bad input -> (0,0,0)."""
    try:
        parts = v.strip().lstrip("v").split(".")
        return tuple(int(p) for p in parts[:3])
    except (ValueError, AttributeError):
        return (0, 0, 0)


def _check_for_update():
    """Hit the GitHub Releases API and return the latest version tag string
    (e.g. '1.0.1') if it's newer than MOD_VERSION. Returns None if up-to-date,
    network fails, or anything else goes wrong -- never raises."""
    import subprocess, json, sys
    try:
        startupinfo = None
        if sys.platform == "win32":
            startupinfo = subprocess.STARTUPINFO()
            startupinfo.dwFlags |= subprocess.STARTF_USESHOWWINDOW
            startupinfo.wShowWindow = 0
        result = subprocess.run(
            [
                "curl", "-s", "-L",
                "-H", "Accept: application/vnd.github+json",
                "-H", "User-Agent: Llamafone-Sims4-Mod",
                "https://api.github.com/repos/morganparadis/llamafone/releases/latest",
            ],
            capture_output=True,
            text=True,
            timeout=5,
            startupinfo=startupinfo,
        )
        if result.returncode != 0:
            _log(f"Update check: curl exited {result.returncode}")
            return None
        data = json.loads(result.stdout)
        tag = data.get("tag_name", "")
        if not tag:
            return None
        latest = _parse_semver(tag)
        current = _parse_semver(MOD_VERSION)
        if latest > current:
            _log(f"Update check: newer version available ({tag} vs current {MOD_VERSION}).")
            return tag.lstrip("v")
        _log(f"Update check: up to date ({MOD_VERSION}).")
        return None
    except Exception as e:
        _log(f"Update check failed: {type(e).__name__}: {e}")
        return None


try:
    _log("Starting mod load...")

    import sims4.commands
    import threading
    from . import commands   # noqa: F401 -- registers all llama.* cheat commands
    from . import auto_events
    from . import save_id
    from . import interactions
    from . import past_events

    auto_events.start()  # starts only if auto_events_enabled = true in config

    # Hook Zone.on_loading_screen_animation_finished so the per-save data
    # folder is materialized and a milestone re-scan is kicked off the
    # moment a save finishes loading (initial load OR quit-to-main-menu
    # then load different save). No polling.
    if not save_id.install_save_load_hook():
        _log("save_id.install_save_load_hook: zone class not ready at mod-load; will retry from startup thread")
    # Learn the real slot id when a save is committed (an in-game-loaded
    # save reports slot_id 0 until then). Same technique MCCC uses.
    if not save_id.install_save_hook():
        _log("save_id.install_save_hook: PersistenceService not importable yet; will retry from startup thread")

    # Hook Relationship.add_relationship_bit so we can log in-game
    # interactions between sims (Just Chatted, Just Kissed, Just Argued,
    # etc.). The next phone prompt for that pair will surface "they were
    # together in person since your last conversation". Idempotent.
    if not interactions.install_hook():
        _log("interactions.install_hook: Relationship class not importable yet; will retry from startup thread")

    # Hook BaseDramaNode._setup so every calendar event (party, funeral,
    # wedding, dinner, holiday-you-hosted) registers an on-complete
    # callback. When the event ends, we record it -- so when the AI
    # writes a text the next day, it can reference the event you both
    # attended even after the calendar has dropped it.
    if not past_events.install_hook():
        _log("past_events.install_hook: BaseDramaNode not importable yet; will retry from startup thread")

    # Hook PregnancyTracker.complete_pregnancy so a birth in a family
    # member's / close friend's household triggers an incoming
    # announcement text a few minutes later.
    from . import births
    if not births.install_hook():
        _log("births.install_hook: PregnancyTracker not importable yet; will retry from startup thread")
    from . import photos
    if not photos.install_hook():
        _log("photos.install_hook: Photography not importable yet; will retry from startup thread")
    # Sims who agreed to come over.
    from . import visits
    if not visits.install_hook():
        _log("visits.install_hook: Zone not importable yet; will retry from startup thread")
    # Belt-and-braces detector for births that bypass the hook (MCCC,
    # off-lot NPC deliveries): polls known-pregnant sims every 2 minutes.
    births.start_watcher()
    # Trip memory: polls the active household's travel group (vacations,
    # getaways) every minute and records who went where.
    from . import trips
    trips.start_watcher()

    # Special everyday moments (fishing with grandpa) become core memories.
    from . import moments
    moments.start_watcher()

    # Wire up phone-UI injection BEFORE object tunings finish loading.
    # The companion .package supplies the interaction tunings (which are
    # PieMenuCategory + SuperInteraction in the game's internal type system,
    # but they target the phone wheel UI); this hook appends them to the
    # sim's affordance list at load complete.
    try:
        from . import phone_ui_injection
        phone_ui_injection.register()
    except Exception as _e:
        _log(f"phone_ui_injection.register failed: {type(_e).__name__}: {_e}")

    _log("All modules imported, commands registered.")

    # Console output fires immediately as a fallback. Wrapped: at mod-load
    # time there is no client yet, and some Sims 4 builds raise
    # `TypeError: output() argument 2 must be int, not None` for a None
    # client_id. That would trigger the outer except and log a scary
    # "FAILED TO LOAD" line even though every module already imported
    # successfully. The cheat-console line is a nice-to-have, not
    # load-critical.
    try:
        sims4.commands.output(
            f"[{MOD_NAME}] v{MOD_VERSION} loaded -- type 'llama.status' to get started.",
            None,
        )
    except Exception as _e:
        _log(f"Startup console line skipped: {type(_e).__name__}: {_e} "
             f"(mod loaded fine; this is cosmetic)")

    # Deferred in-game notification -- waits for the game client to be ready
    def _deferred_startup_notification():
        import time
        last_error = None
        # Up to ~10 minutes -- the player may sit on the main menu before loading a save
        for attempt in range(300):
            time.sleep(2)
            try:
                # Re-import each iteration. On cold start the Sims 4 runtime can
                # bind `services` to None until the world is loaded; once it's
                # ready, the next import resolves to the real module.
                import services as _services
                if _services is None:
                    continue
                cm_fn = getattr(_services, "client_manager", None)
                if cm_fn is None:
                    continue
                cm = cm_fn()
                if cm is None:
                    continue
                client = cm.get_first_client()
                if not client or not getattr(client, "active_sim", None):
                    continue

                # Belt-and-braces: if the Zone hook wasn't installable at
                # mod-load (rare -- the zone module is usually imported by
                # the engine before mods run), install it now.
                save_id.install_save_load_hook()
                save_id.install_save_hook()
                interactions.install_hook()
                past_events.install_hook()
                births.install_hook()
                photos.install_hook()
                visits.install_hook()
                # Trim stale entries on each fresh load so files don't
                # grow forever.
                try:
                    interactions.cleanup_old()
                except Exception:
                    pass
                try:
                    past_events.cleanup_old()
                except Exception:
                    pass

                from . import notifications, config, milestones
                _log(f"Game client ready (attempt {attempt + 1}), showing startup notification.")

                # Scan the household + relationship network for life events
                # that happened since last play session. Runs on its own
                # daemon thread; non-blocking.
                milestones.start_background_scan()

                # Check for a newer release on GitHub. Short timeout so the
                # popup doesn't hang waiting on a slow network.
                latest = _check_for_update()

                if config.is_configured():
                    # The model that writes texts and calls (fast_model;
                    # it falls back to default_model when unset).
                    models = f"Model: {config.get_fast_model()}\n"
                    body = (
                        f"v{MOD_VERSION} ready!\n"
                        f"{models}"
                        f"Type 'llama.status' in the cheat console for all commands."
                    )
                    notifications.show(MOD_NAME, body)
                elif not config.config_path():
                    body = (
                        f"v{MOD_VERSION} loaded but couldn't find llamafone.cfg.\n"
                        f"Put llamafone.cfg in your Mods folder (next to Llamafone.ts4script),\n"
                        f"then type 'llama.reload' in the cheat console."
                    )
                    notifications.show(MOD_NAME, body)
                else:
                    body = (
                        f"v{MOD_VERSION} loaded but NOT configured.\n"
                        f"Edit llamafone.cfg and add your API key,\n"
                        f"then type 'llama.reload' in the cheat console.\n"
                        f"Using: {config.config_path()}"
                    )
                    notifications.show(MOD_NAME, body)

                # If a newer release is out, show the update prompt as
                # a separate dialog so the buttons (Update now / Later)
                # are unambiguous. Points at the CurseForge project
                # page since that's the recommended download source.
                if latest:
                    try:
                        notifications.show_update_prompt(
                            MOD_VERSION,
                            latest,
                            "https://www.curseforge.com/sims4/mods/llamafone",
                        )
                    except Exception as _upd_e:
                        _log(f"show_update_prompt raised: "
                             f"{type(_upd_e).__name__}: {_upd_e}")
                return
            except Exception as inner:
                # Log only when the error message changes -- avoids spamming the
                # log with the same "not ready yet" line every 2 seconds.
                err_sig = f"{type(inner).__name__}: {inner}"
                if err_sig != last_error:
                    _log(f"Startup notification waiting (attempt {attempt + 1}): {err_sig}")
                    last_error = err_sig
        _log("Startup notification gave up after 10 minutes -- no active sim found.")

    threading.Thread(
        target=_deferred_startup_notification,
        daemon=True,
        name="Llamafone-Startup",
    ).start()

except Exception as e:
    _log(f"FAILED TO LOAD: {type(e).__name__}: {e}")
    try:
        import sims4.commands
        sims4.commands.output(f"[{MOD_NAME}] FAILED TO LOAD: {type(e).__name__}: {e}", None)
    except Exception:
        pass
