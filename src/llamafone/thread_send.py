"""
Sending from the Messages screen: who a thread can be texted at, and the
send itself. Nothing here writes a prompt or a journal line of its own; it
picks which of phone.py's existing paths a thread uses:

  - a sim yours knows: phone.send_text, the Send Text tile's path
  - a sim yours has no relationship with (a Llamadate match or intro): the
    Reply button's path, phone.generate_reply. An ordinary text would skip
    the match step and could put a stranger in the Relationships panel.
  - a group: phone.generate_group_reply on that same group thread

The sender is always the sim whose messages are open, not the active sim.
"""
from . import phone


def _first(name):
    return (name or "").strip().split(" ")[0] or "This sim"


def _reachable(si):
    return si is not None and phone._is_phone_eligible(si) and not phone._is_ghost(si)


def target(anchor_si, thread):
    """{"label": button text or None, "note": why not, or None,
    "sims": [(sim_info, name)] who would get it, "skip": group members who
    can't}. Checked again on send: a sim can die while you type."""
    out = {"label": None, "note": None, "sims": [], "skip": set()}
    if thread["kind"] == "group":
        from . import config, group_texts
        group = group_texts.get_group(thread.get("group_id")) or {}
        names = group.get("participant_names") or []
        for i, sid in enumerate(group.get("participant_sim_ids") or []):
            si = phone._resolve_sim_info(sid)
            if _reachable(si):
                out["sims"].append((si, names[i] if i < len(names) else si.first_name))
            else:
                out["skip"].add(int(sid))
        if not config.get_setting("group_text_enabled", True):
            out["note"] = "Group texts are turned off in Settings."
        elif not out["sims"]:
            out["note"] = "Nobody in this group can get texts anymore."
        else:
            out["label"] = "Text the group"
        return out

    first = _first(thread["title"])
    if not thread.get("other_id"):
        out["note"] = f"This thread is from an older version. To text {first}, use New text."
        return out
    si = phone._resolve_sim_info(thread["other_id"])
    if si is None:
        out["note"] = f"{first} isn't in this save anymore."
    elif phone._is_ghost(si):
        out["note"] = f"{first} has died and can't get texts."
    elif not phone._is_phone_eligible(si):
        out["note"] = f"{first} can't use a phone."
    else:
        out["label"] = f"Text {first}"
        out["sims"].append((si, thread["title"]))
    return out


def send(anchor_si, thread, message, failed=None):
    """Send `message` to the thread. None when it's on its way, otherwise
    a line for the player saying why it isn't. `failed` is called if no
    answer could be written: a one-to-one text is only kept with its reply
    (a group text is saved right away)."""
    def _done(text, error):
        if failed and (error or not text):
            failed()
    to = target(anchor_si, thread)
    if not to["label"]:
        return to["note"]
    if thread["kind"] == "group":
        _send_group(thread["group_id"], message, to["skip"])
        return None
    si = to["sims"][0][0]
    contact = phone.contact_for_sim_info(anchor_si, si)
    if not contact:
        return f"Couldn't text {_first(thread['title'])}. Try again."

    from . import dating, messages
    # Read again: a reply may have come in while the player was typing.
    last = (messages.direct_thread(anchor_si, si.sim_id) or thread).get("last_entry")
    if last and (dating.has_pending_new_relationship(anchor_si.sim_id, si.sim_id)
                 or dating.is_stranger(anchor_si, si)):
        _reply_to_stranger(anchor_si, contact, last, message, _done)
    else:
        phone.send_text(contact, message, sender_si=anchor_si, callback=_done)
    return None


def _reply_to_stranger(anchor_si, contact, last_entry, message, done=None):
    """What pressing Reply on their last message does, also after a
    restart: the conversation picks up from the thread's last entry, and
    everything before it reaches the prompt as past interactions."""
    timestamp, last_messages = last_entry
    phone._start_conversation(contact, "", recipient_sim=anchor_si)
    convo = phone._conversations[phone._conv_key(anchor_si, contact)]
    convo["history"] = [{"role": "you" if speaker == anchor_si.first_name else "them", "text": text}
                        for speaker, text in last_messages]
    if timestamp:
        convo["started_at"] = timestamp
    convo["stranger"] = True
    phone._mark_reply_intent(anchor_si, caller_sim_info=contact["sim_info"])
    phone.generate_reply(message, callback=done)


def _send_group(group_id, message, skip):
    with phone._group_runtime_lock:
        state = phone._group_runtime_state.setdefault(
            group_id, {"round_num": 0, "in_progress": False, "queued_player_msg": None})
        state["skip"] = skip
        if not state.get("in_progress"):
            # A new text, not the next beat of an old exchange: everyone
            # answers, as when the Send Text tile resumes this group.
            state["round_num"] = 0
    phone.generate_group_reply(message, group_id=group_id)
