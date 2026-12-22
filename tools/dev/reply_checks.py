"""Dev-only: pass/fail checks on one AI reply, for replay.py --check. Uses
the mod's own code to take the hidden tags out, so a tag that would show in
the game shows here too.

FAIL = breaks a rule. LOOK = a person should read it (a script can't tell
whether a talk was life-changing). Neither says whether a reply is any good.
"""
import re

_TAG = re.compile(r"\b(?:MOOD|CORE[ _]?MEMORY|PHOTO)\s*:", re.IGNORECASE)
_BROKEN = re.compile(r"\bas an AI\b|language model|\bthe player(?:'s sim)?\b|\bthe prompt\b|\bI(?:'m| am) Claude\b", re.IGNORECASE)
_MARKDOWN = re.compile(r"\*\*|^#{1,4} |^---+$|^(?:Message \d+|Reply)\s*:", re.MULTILINE)
_ENGLISH = set("the a an and is are was you your i i'm it it's to of in that this for on with my me we be have do so but not what".split())
# Words that turn up when something life-changing is really being said.
_BIG = re.compile(r"love you|marry|propos|engage|wedding|break(?:ing)? up|broke up|over between|we're done|we are done|leav(?:e|ing) you|"
                  r"divorce|cheat|affair|betray|lied|confess|the truth|secret|forgive|hate you|never (?:want|speak|forgive)|"
                  r"pregnan|adopt|died|dying|years ago", re.IGNORECASE)


def _named(name, text):
    return re.search(rf"\b{re.escape(name)}\b", text) is not None


def _language(text, wanted):
    """A problem with the reply's language, or None. Short lines can't be judged."""
    words = re.findall(r"[^\W\d_]+(?:'[^\W\d_]+)?", text.lower().replace("’", "'"))
    if len(words) < 12 or not wanted:
        return None
    share = sum(w in _ENGLISH for w in words) / len(words)
    if wanted.strip().lower().startswith("english"):
        return "doesn't look like English" if share < 0.05 else None
    return f"looks like English, not {wanted}" if share > 0.3 else None


def _comments(rec, text, said):
    """Llamagram comments: a JSON list."""
    from llamafone import photos, social
    prompt = rec["messages"][-1]["content"]
    has_photo = bool(rec["messages"][-1].get("image_files"))
    items = social._parse_json_array(text)
    if items is None:
        return ["the comments can't be read (not a list)"], []
    fails = []
    verdict = next((i for i in items if isinstance(i, dict) and i.get("verdict")), None)
    if verdict is None:
        fails.append("no verdict")
    elif has_photo and not photos.clean_desc(verdict.get("photo")):
        fails.append("no photo description")
    allowed = {n.lower() for n in re.findall(r"^- (.+?) -- ", prompt.split("CANDIDATES:")[-1], re.MULTILINE)}
    for i in items:
        if not isinstance(i, dict) or i.get("verdict"):
            continue
        body, name = str(i.get("comment") or ""), str(i.get("name") or "")
        who = name or str(i.get("handle") or "?")
        said.append(body)
        if not body.strip():
            fails.append(f"empty comment from {who}")
        if name and name.lower() not in allowed:
            fails.append(f"{name} commented but couldn't see the post")
        if not name and str(i.get("handle") or "").lstrip("@").lower().replace("_", " ") in allowed:
            fails.append(f"a made-up fan uses a real sim's name ({who})")
        if len(body) > social._MAX_COMMENT_CHARS:
            fails.append(f"comment from {who} is {len(body)} characters")
        if _TAG.search(body):
            fails.append(f"a hidden tag shows in {who}'s comment")
        unmet = rec["messages"][-1].get("unmet") or {}
        for n in unmet.get(name or "*", []):
            if _named(n, body):
                fails.append(f"{who} names {n}, who they haven't met")
    return fails, []


def check(rec, text):
    """(fails, looks): what's wrong with this reply to this recorded prompt."""
    from llamafone import core_memories, moodlets, photos
    kind = (rec.get("_kind") or "").split(".")[-1]
    if not (text or "").strip():
        return ["empty reply"], []
    message, said = rec["messages"][-1], []
    if kind == "_COMMENTS_SYSTEM":
        fails, looks = _comments(rec, text, said)
        shown = "\n".join(said)
    else:
        fails, looks, desc, body = [], [], None, text
        if message.get("image_files"):
            body, desc = photos.take_tag(body)
            if not desc:
                fails.append("no photo description")
        body, memory = core_memories.take_tag(body)
        shown = moodlets.extract_mood_tag(body)[0]
        if not shown.strip():
            fails.append("nothing left but tags")
        if _TAG.search(shown):
            fails.append("a hidden tag shows in the message")
        for name in {n for names in (message.get("unmet") or {}).values() for n in names}:
            if _named(name, shown) or _named(name, desc or ""):
                fails.append(f"names {name}, who they haven't met")
        if memory:
            if "CORE_MEMORY" not in (rec["system"] or ""):
                fails.append("core memory where none was asked for")
            else:
                last = message["content"].rsplit("\n\n", 2)[-2:]   # what was just said, not the background
                if _BIG.search(shown + " " + memory + " " + " ".join(last)):
                    looks.append(f"new core memory: {memory}")
                elif (rec.get("_values") or {}).get("language", "English").lower().startswith("english"):
                    fails.append(f"core memory from everyday chat: {memory}")
                else:
                    looks.append(f"new core memory: {memory}")
        if kind in ("_CALL_SYSTEM", "_TEXT_SYSTEM", "_REPLY_SYSTEM", "_GROUP_REPLY_SYSTEM"):
            lines = [l for l in shown.split("\n") if l.strip()]
            if len(lines) > 6 or len(shown) > 1000:
                fails.append(f"too long ({len(lines)} messages, {len(shown)} characters)")
            if _MARKDOWN.search(shown):
                fails.append("formatting or a label shows in the message")
    if _BROKEN.search(shown):
        fails.append("breaks character: " + _BROKEN.search(shown).group(0))
    if re.search(r"\{[a-z_]+\}", shown):
        fails.append("a blank wasn't filled in: " + re.search(r"\{[a-z_]+\}", shown).group(0))
    lang = _language(shown, (rec.get("_values") or {}).get("language"))
    if lang:
        fails.append(lang)
    return fails, looks
