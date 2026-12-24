"""
Shows Llamafone's own menus, buttons, and pop-ups in the player's language.

The code is written in English. Text is translated only at the moment it goes
on screen, so save data, AI prompts, and the log stay the same in every
language. The language is the `language` setting (the one sims write in);
anything without a translation shows in English.

A catalog maps the English text to the translation. {placeholders} match
whatever is filled in there (never across a line break):

    "Reply to {name}": "Responder para {name}"

{n} matches only a number. {name!} means the filled-in part is Llamafone's own wording and gets
translated too ("Core memories: {value!}" -> ON/OFF). {text*} may span lines.

Players can add or correct translations in Llamafone_Translation.txt, next to
llamafone.cfg (llama.translation in the cheat console writes one to start
from).
"""
import os
import re
import threading
import unicodedata

TRANSLATION_FILE = "Llamafone_Translation.txt"
_FIELD = re.compile(r"\{(\w+)([!*]*)\}")
_NUMBER = re.compile(r"[+-]?\d{1,3}(,\d{3})+$")
_MAX_CACHE = 2000
# Fields that only match a certain kind of text
_SHAPES = {"n": "[+-]?[0-9,]+", "where": "(?:(?: at| in) .*?)?", "part": "morning|afternoon|evening|night"}


class Written(str):
    """Text a player, a sim, or the AI wrote: never translated."""
    __slots__ = ()

_lock = threading.RLock()
_active = {"key": None, "catalog": None}


def _plain(text):
    text = unicodedata.normalize("NFKD", str(text or "")).encode("ascii", "ignore").decode("ascii")
    return re.sub(r"[^a-z]+", " ", text.lower()).strip()


def built_in(language):
    """The catalog module that ships for this language, or None."""
    words = _plain(language)
    if "portug" in words or "brazil" in words or "brasil" in words or words.split(" ")[0] == "pt":
        from . import lang_pt
        return lang_pt
    return None


class Catalog:
    def __init__(self, texts, thousands=","):
        self.thousands = thousands
        self.exact, self.templates, self.cache = {}, [], {}
        for english, translated in texts.items():
            if not translated:
                continue
            if not _FIELD.search(english):
                self.exact[english] = translated
                continue
            pattern, at, kinds = "", 0, {}
            for m in _FIELD.finditer(english):
                pattern += re.escape(english[at:m.start()])
                name, flags = m.group(1), m.group(2)
                if name in kinds:
                    pattern += f"(?P={name})"
                else:
                    pattern += f"(?P<{name}>{'(?s:.*?)' if '*' in flags else _SHAPES.get(name, '.*?')})"
                    kinds[name] = flags
                at = m.end()
            pattern += re.escape(english[at:])
            letters = len(re.sub(r"[^A-Za-z]", "", _FIELD.sub("", english)))
            self.templates.append((letters, re.compile(pattern), translated, kinds))
        # The most specific one first.
        self.templates.sort(key=lambda t: -t[0])

    def translate(self, text, inner=False):
        """The translation, or None. `inner`: text filled into another one.
        Only there may templates with almost no words of their own
        ("{a} and {b}") match: on their own they'd catch anything."""
        body = text.strip()
        done = self._translate(body, inner) if body else None
        return None if done is None else text.replace(body, done, 1)

    def _translate(self, text, inner):
        if text in self.exact:
            return self.exact[text]
        for letters, rx, translated, kinds in self.templates:
            if letters < 4 and not inner:
                break
            m = rx.fullmatch(text)
            if m:
                return _FIELD.sub(lambda f: self._fill(m.groupdict().get(f.group(1)), kinds.get(f.group(1), "")),
                                  translated)
        return None

    def _fill(self, value, flags):
        value = value or ""
        if "!" in flags:
            value = self.translate(value, inner=True) or value
        if self.thousands != "," and _NUMBER.match(value):
            value = value.replace(",", self.thousands)
        return value


def _file_path():
    from . import config
    cfg = config.config_path()
    return os.path.join(os.path.dirname(cfg), TRANSLATION_FILE) if cfg else None


def read_file(path):
    """(language, {english: translation}) from a translation file. Pairs of
    lines: `EN: ...` then `TR: ...`; a line break inside a text is \\n."""
    language, texts, english = "", {}, None
    with open(path, encoding="utf-8-sig", errors="replace") as f:
        for line in f:
            line = line.rstrip("\r\n")
            head, _, rest = line.partition(":")
            head, rest = head.strip().upper(), rest.strip().replace("\\n", "\n")
            if head == "LANGUAGE" and not language:
                language = rest
            elif head == "EN":
                english = rest
            elif head == "TR" and english:
                if rest:
                    texts[english] = rest
                english = None
    return language, texts


def _good(english, translated):
    """A translation that names an unknown {placeholder} would show it."""
    return {m.group(1) for m in _FIELD.finditer(translated)} <= {m.group(1) for m in _FIELD.finditer(english)}


def _same_language(a, b):
    return _plain(a) == _plain(b) or (built_in(a) is not None and built_in(a) is built_in(b))


def _load(language):
    module = built_in(language)
    texts, thousands = {}, ","
    if module is not None:
        texts.update(module.TEXT)
        thousands = module.THOUSANDS
    try:
        path = _file_path()
        if path and os.path.isfile(path):
            its_language, own = read_file(path)
            if _same_language(its_language, language):
                texts.update({e: t for e, t in own.items() if _good(e, t)})
    except Exception:
        pass            # an unreadable file: the built-in text still shows
    return Catalog(texts, thousands) if texts else None


def reload():
    """After llamafone.cfg or the translation file changed."""
    with _lock:
        _active["key"] = None


def _catalog():
    from . import config
    language = str(config.get_language() or "")
    with _lock:
        if _active["key"] != language:
            _active["catalog"] = None if _plain(language) in ("", "english") else _load(language)
            _active["key"] = language
        return _active["catalog"]


def tr(text, inner=False):
    """Llamafone's own English text in the player's language. Never raises;
    returns the text itself when there's no translation. `inner`: see
    Catalog.translate."""
    if not text or not isinstance(text, str) or isinstance(text, Written):
        return text
    try:
        catalog = _catalog()
        if catalog is None:
            return text
        key = (text, inner)
        if key in catalog.cache:
            return catalog.cache[key]
        done = catalog.translate(text, inner)
        out = text if done is None else done
        if len(catalog.cache) >= _MAX_CACHE:
            catalog.cache.clear()
        catalog.cache[key] = out
        return out
    except Exception:
        return text


def tr_sentences(text):
    """For a core memory: Llamafone writes the ones for events and activities
    itself, in English, one or more sentences. Text someone else wrote comes
    back unchanged."""
    parts = re.split(r"(?<=[.!]) (?=\S)", text or "")
    done, waiting = [], ""
    for part in parts:
        # "Mt." in a name isn't the end of the sentence.
        waiting = f"{waiting} {part}".strip()
        translated = tr(waiting)
        if translated != waiting:
            done.append(translated)
            waiting = ""
    # All or nothing: never half of a memory.
    return Written(text if waiting or not done else " ".join(done))


def raw(text):
    """Text for the game's dialogs, as is: names, and what players and sims
    wrote."""
    from sims4.localization import LocalizationHelperTuning
    return LocalizationHelperTuning.get_raw_text(str(text) if isinstance(text, Written) else text)


def ui(text):
    """Llamafone's own text for the game's dialogs, in the player's language."""
    return raw(tr(text))


def write_file():
    """Write Llamafone_Translation.txt for the current language, with what's
    translated so far. Never replaces an existing file. (path, made it)"""
    from . import config, lang_pt
    path = _file_path()
    if not path:
        return None, False
    language = str(config.get_language() or "English")
    module = built_in(language)
    known = module.TEXT if module is not None else {}
    lines = ["Llamafone translation. Change the TR lines, save, then type llama.reload in the cheat console.",
             "Keep anything in {braces} as it is: names and numbers go there. \\n is a line break.",
             "An empty TR line shows Llamafone's own text.", "", "LANGUAGE: " + language, ""]
    for english in lang_pt.TEXT:
        lines += ["EN: " + english.replace("\n", "\\n"),
                  "TR: " + known.get(english, "").replace("\n", "\\n"), ""]
    try:
        with open(path, "x", encoding="utf-8-sig", newline="\r\n") as f:
            f.write("\n".join(lines))
    except FileExistsError:
        return path, False
    return path, True
