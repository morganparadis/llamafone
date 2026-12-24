import os as _os
_REPO = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
"""Llamafone's menus in another language: every on-screen text has a
Portuguese translation, English players see no change, and what players and
sims write is never touched."""
import ast, glob, itertools, os, re, sys, tempfile, types

SRC = _REPO + "/src/llamafone/"
sys.path.insert(0, _REPO + "/src")
FAILS = []


def check(what, ok, detail=""):
    print(("  ok    " if ok else "  FAIL  ") + what + (f": {detail}" if detail and not ok else ""))
    if not ok:
        FAILS.append(what)


# ---- load i18n with a stand-in config ---------------------------------------
TMP = tempfile.mkdtemp()
STATE = {"language": "English"}
pkg = types.ModuleType("llamafone"); pkg.__path__ = [_REPO + "/src/llamafone"]; sys.modules["llamafone"] = pkg
cfg = types.ModuleType("llamafone.config")
cfg.get_language = lambda: STATE["language"]
cfg.config_path = lambda: os.path.join(TMP, "llamafone.cfg")
sys.modules["llamafone.config"] = cfg; pkg.config = cfg
loc = types.ModuleType("sims4.localization")
loc.LocalizationHelperTuning = types.SimpleNamespace(get_raw_text=lambda t: t)
sys.modules["sims4"] = types.ModuleType("sims4"); sys.modules["sims4.localization"] = loc
from llamafone import i18n, lang_pt
from llamafone.i18n import tr, tr_sentences, Written

FIELD = re.compile(r"\{\w+[!*]*\}")


# ---- 1. every on-screen text is in the catalog ------------------------------
def variants(node):
    """Every text this expression can be, with {} for what's filled in."""
    if isinstance(node, ast.Str):
        return [node.s]
    if isinstance(node, ast.JoinedStr):
        parts = []
        for v in node.values:
            inner = v.value if isinstance(v, ast.FormattedValue) else v
            got = variants(inner) if isinstance(inner, (ast.Str, ast.IfExp)) else None
            parts.append(got if got and "{}" not in got else ["{}"])
        return ["".join(p) for p in itertools.product(*parts)]
    if isinstance(node, ast.IfExp):
        return variants(node.body) + variants(node.orelse)
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
        return [a + b for a in variants(node.left) for b in variants(node.right)]
    return ["{}"]


_NOT_SHOWN = {"_log", "_log_exc", "_log_error", "getattr", "setattr", "hasattr", "get_setting", "startswith", "endswith", "print",
              "Thread", "Timer", "module", "compile", "sub", "split", "add_entry", "get", "strftime", "execute", "join"}


def texts(path, only=None, skip=()):
    out = []

    def go(node, fn, inside):
        if isinstance(node, (ast.FunctionDef, ast.ClassDef)):
            fn = fn or node.name
            if node.name in skip or (only is not None and fn not in only):
                return
            body = node.body[1:] if node.body and isinstance(node.body[0], ast.Expr) and isinstance(node.body[0].value, ast.Str) else node.body
            for c in body:
                go(c, fn, True)
            return
        if isinstance(node, ast.Call):
            f = node.func.attr if isinstance(node.func, ast.Attribute) else getattr(node.func, "id", "")
            if f in _NOT_SHOWN and not (f == "join" and isinstance(node.func.value, ast.Str)):
                return
        if isinstance(node, (ast.Compare, ast.Subscript)):
            return
        if isinstance(node, (ast.Str, ast.JoinedStr)) or (isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add)):
            for t in variants(node):
                if re.search(r"[A-Za-z]{2}", t.replace("{}", "")) and (" " in t.strip() or t.strip()[:1].isupper()):
                    out.append((node.lineno, t))
            if isinstance(node, ast.Str):
                return
            for c in ast.walk(node):          # f-strings and calls filled in
                if isinstance(c, ast.Call) and c is not node:
                    go(c, fn, True)
            return
        if only is not None and not inside and not isinstance(node, (ast.Module, ast.Assign, ast.Tuple, ast.List)):
            return
        for c in ast.iter_child_nodes(node):
            go(c, fn, inside)

    tree = ast.parse(open(path, encoding="utf-8").read())
    body = tree.body[1:] if isinstance(tree.body[0], ast.Expr) else tree.body
    for n in body:
        if only is None or isinstance(n, (ast.FunctionDef, ast.ClassDef)):
            go(n, "", False)
    return out


SCREENS = [
    ("phone_ui_interactions.py", None, ("_log", "_log_exc", "_test")),
    ("thread_send.py", None, ("_send_group",)),
    ("notifications.py", None, ("_open_url_in_browser",)),
    ("save_id.py", ("_show_dormant_notice", "_on_real_save", "off_notice"), ()),
    ("messages.py", ("_photos_waiting", "_when", "render"), ()),
    ("photos.py", ("_label", "_offer", "_open_camera", "open_photos", "send_picture", "_choose_photo", "_ready", "_compose", "_lost", "no_vision_message", "_go"), ()),
    ("core_memories.py", ("open_list", "_tell_if_failed", "_open_one", "_write", "sync"), ()),
    ("social.py", ("_settle_reception", "player_post", "_failure_reason", "_notify_comments_failed", "_show_resume_digest", "_deliver_batch", "start_post_flow",
                   "show_post_dialog", "_inbox_row", "open_inbox", "_open_own_post", "_open_item", "_stats_line", "_text_input", "_picker", "_ok_cancel"), ()),
    ("phone.py", ("_show_reply_input_dialog", "_show_phone_dialog"), ()),
    ("api_client.py", ("_friendly_ollama_error", "_friendly_lmstudio_error", "_explain_model_gone", "_explain_busy", "_clean_lmstudio_error", "_call_claude",
                       "_call_openai", "_call_gemini", "_call_openrouter", "_call_ollama", "_call_lmstudio"), ()),
]
# Not on screen, or shown as they are.
NOT_TEXT = re.compile("|".join((
    r"Llamafone$|Llamagram$|Llamadate$|Documents$|Llamafone_Log\.txt$", r"\[\{\}\] ", r"Llamafone-\w+$",
    r"(Claude|OpenAI|Gemini|OpenRouter|Ollama|LM Studio)$", r"(AEIOU|TEEN|CHILD|YOUNGADULT)$",
    r"Sent Llamadate intro to ", r"Reply with the single word: pong|You are a test ping",
    r"<p align|Content-Type|Bearer |application/json|MAX_TOKENS|SAFETY|HTTP-Referer|X-Title|Authorization|Context-Length", r"https?://\S+$",
    r"no active (client|sim on client)", r"cannot|Save As", r"The AI$",
)))
# Built from parts that part 2 checks whole, or not on screen after all.
PARTS = re.compile("|".join((
    r"Can't reach (Ollama|LM Studio) at \{\}\.$", r"\{\} (Is |The (hostname|request|address)|\(LM Studio: )", r"Needs an? \{\} API key|Needs \{\} running",
    r"\{\} After switching|Which AI service writes the messages", r"Provider set to \{\}\.", r", and \{\}$", r"Llamafone remembered ", r"While you were away, ",
    r", \{\}-star celebrity$", r"\. (No new notifications|\{\} new)\.$", r"thinking_effort=", r"Llamafone \(Sims 4\)$", r"<font size", r"\[Llamafone\]|\[Llamafone - ",
    r"Slot_\{\}$", r"high demand$|too busy$",
)))
have = {FIELD.sub("{}", k) for k in lang_pt.TEXT}
have_rx = [re.compile(re.escape(k).replace(r"\{\}", "(?s:.*)")) for k in have if "{}" in k and len(re.sub("[^A-Za-z]", "", k)) >= 4]
missing = []
for name, only, skip in SCREENS:
    for line, t in texts(SRC + name, only, skip):
        t = t.strip()
        if NOT_TEXT.match(t) or PARTS.match(t) or t in have or FIELD.sub("{}", t) in have or any(rx.fullmatch(t) for rx in have_rx):
            continue
        missing.append(f"{name}:{line} {t!r}")
check("every on-screen text has a Portuguese translation", not missing, "\n" + "\n".join(sorted(set(missing))))

said = {n.value.s for n in ast.walk(ast.parse(open(SRC + "phone.py", encoding="utf-8").read()))
        if isinstance(n, ast.Assign) and isinstance(n.value, ast.Str) and getattr(n.targets[0], "id", "") == "msg"}
check("so do the messages about calls and texts", len(said) > 10 and said <= set(lang_pt.TEXT), str(said - set(lang_pt.TEXT)))

# ---- 2. each entry works, and gives its own translation ----------------------
STATE["language"] = "Portuguese"
bad = [e for e, t in lang_pt.TEXT.items() if not i18n._good(e, t)]
from llamafone import save_id
check("the Save As warning has one too", save_id.SAVE_AS_FAILED in lang_pt.TEXT)
check("no translation names an unknown {placeholder}", not bad, str(bad))
bad = []
for english, translated in lang_pt.TEXT.items():
    values = {m.group(1): "7" if m.group(1) in ("n", "stars", "low", "high", "code") else {"where": " at home", "part": "night"}.get(m.group(1), "Zoe") for m in re.finditer(r"\{(\w+)[!*]*\}", english)}
    fill = lambda t: re.sub(r"\{(\w+)[!*]*\}", lambda m: values[m.group(1)], t)
    want, got = fill(translated).replace(" at home", " em casa").replace("numa night", "numa noite"), tr(fill(english), inner=True)
    if got != want:
        bad.append(f"{english[:70]!r} -> {got[:90]!r}")
check("every entry shows its own translation", not bad, "\n" + "\n".join(bad))
check("line breaks are kept", all(e.count("\n") == t.count("\n") for e, t in lang_pt.TEXT.items()))

for english, want in (
    ("Ghost sims on phone: ON", "Sims fantasmas no telefone: LIGADO"),
    ("Sims in other worlds: A SHORT TRIP", "Sims em outros mundos: VIAGEM CURTA"),
    ("'x' isn't a number. Nothing changed: Group text max size: 4.", "'x' não é um número. Nada mudou: Tamanho máximo do grupo: 4."),
    ("Group text with Ana, Bob, and Cy", "Mensagem em grupo com Ana, Bob e Cy"),
    ("Reply to group: Ana and Bob", "Responder ao grupo: Ana e Bob"),
    ("Ana posted (on Bob's feed)", "Post de Ana (no feed de Bob)"),
    ("Ana commented on Bob's post", "Ana comentou no post de Bob"),
    ("Someone replied to your comment", "Alguém respondeu ao comentário seu"),
    ("Ana: 312,000 followers, 4-star celebrity. 3 new.", "Ana: 312.000 seguidores, celebridade 4 estrelas. Novas: 3."),
    ("+1,117 followers", "+1.117 seguidores"),
    ("Ana: 5 followers. No new notifications.", "Ana: 5 seguidores. Nenhuma notificação nova."),
    ("+1,204 followers (13,000 total).", "+1.204 seguidores (13.000 no total)."),
    ("Current state: muted", "Estado atual: silenciado"),
    ("State set: 3 in-game days ago", "Estado definido: há 3 dias no jogo"),
    ("  [bio]", "  [bio]"), (" Your fame went up.", " Sua fama aumentou."),
    ("Selfie with Ana, Bob and Cy", "Selfie com Ana, Bob e Cy"),
    ("This sim can't use a phone.", "Este Sim não pode usar o telefone."),
    ("Comments on Ana's post are delayed. Claude says it's too busy right now. Trying again in a couple of minutes.",
     "Os comentários no post de Ana vão demorar. Claude diz que está com muita demanda agora. Vou tentar de novo em alguns minutos."),
    ("Connection test failed (Claude / m): API error: bad key\nline 2", "O teste de conexão falhou (Claude / m): Erro da API: bad key\nline 2"),
    ("Can't reach Ollama at http://localhost:11434. connection reset. (curl exit code 56)",
     "Não foi possível falar com o Ollama em http://localhost:11434. a conexão foi interrompida. (código 56 do curl)"),
    ("Can't reach LM Studio at http://localhost:1234. The request timed out. Without a graphics card, long prompts can be very slow; try a smaller model.",
     "Não foi possível falar com o LM Studio em http://localhost:1234. O pedido demorou demais. Sem placa de vídeo, textos longos podem ser muito lentos; tente um modelo menor."),
    ("The post wasn't saved. New game? Save it once to turn Llamafone on.\n\nIf you loaded an existing save, DON'T SAVE. The game didn't load it properly, and "
     "relationships may be missing. Quit without saving, restart the game, and load it again.",
     "O post não foi salvo. " + lang_pt.TEXT["New game? Save it once to turn Llamafone on.\n\nIf you loaded an existing save, DON'T SAVE. The game didn't load it properly, and "
     "relationships may be missing. Quit without saving, restart the game, and load it again."]),
):
    check(repr(english[:60]), tr(english) == want, repr(tr(english)))
check("new notifications: the mark and the text are translated separately", "Written(f\"{tr('New:')} {tr(name)}\")" in open(SRC + "social.py", encoding="utf-8").read())
for kind in ("a Claude", "an OpenAI"):
    name = kind.split(" ")[1]
    t = f"Which AI service writes the messages. Tap to choose from the list. Needs {kind} API key in llamafone.cfg. After switching, set Model to a {name} model."
    check(f"provider hint for {name}", tr(t).startswith("Qual serviço") and tr(t).count(name) == 2, tr(t))
    check(f"provider set to {name}", tr(f"Provider set to {name}. Now set Model to {kind} model, then use Test connection.").startswith("Provedor definido: " + name + "."))
for n, p in ((1, 1), (3, 1), (3, 2)):
    t = f"While you were away, {n} new comment{'' if n == 1 else 's'} landed on {p} of your post{'' if p == 1 else 's'}. They're in Llamagram Notifications."
    check(f"while you were away {n}/{p}", tr(t).startswith("Enquanto você"), tr(t))
for n in (1, 4):
    t = f"Llamafone remembered {n} big moment{'s' if n != 1 else ''} from this save. See them in Llamafone > Settings > Manage contacts."
    check(f"remembered {n}", tr(t).startswith("O Llamafone se lembrou"), tr(t))

# ---- 3. core memories Llamafone wrote ---------------------------------------
for english, want in (
    ("Ana Lee and Bob Ray went fishing together at home one evening.", "Ana Lee e Bob Ray foram pescar em casa numa noite."),
    ("Ana took Bob and Cy to the slopes at Peak in Mt. Komorebi one morning. Ana came away adoring Bob.",
     "Ana levou Bob e Cy para as pistas de neve em Peak, Mt. Komorebi numa manhã. Ana passou a adorar Bob."),
    ("Ana and Bob danced together one night. Both of them were happy.", "Ana e Bob dançaram numa noite. O clima entre os dois era de felicidade."),
    ("Ana Lee and Bob Ray got married. Cy, Di were there.", "Ana Lee e Bob Ray se casaram. Também estavam lá: Cy, Di."),
    ("Ana Lee and Bob Ray had a baby, Ivy.", "Ana Lee e Bob Ray tiveram um bebê, Ivy."),
    ("Ana and Bob went on a vacation together to Selvadorada (staying at Hut).", "Ana e Bob viajaram de férias para Selvadorada (hospedagem: Hut)."),
):
    check("memory " + repr(english[:50]), tr_sentences(english) == want, repr(tr_sentences(english)))
own = "Ana and Bob got married. It rained the whole day and nobody cared."
check("a memory is never half translated", tr_sentences(own) == own, tr_sentences(own))
missing = [t for _l, t in texts(SRC + "moments.py", ("_describe",)) if not t.startswith(("{} {}", "{}{}"))
           and not any(rx.fullmatch(t.strip()) for rx in have_rx)]
check("every sentence about a moment has a translation", not missing, str(missing))
src = open(SRC + "moments.py", encoding="utf-8").read()
acts = next(n.value for n in ast.walk(ast.parse(src)) if isinstance(n, ast.Assign) and getattr(n.targets[0], "id", "") == "_ACTIVITIES")
bad = []
for row in acts.elts:
    for i, who in ((3, "Ana and Bob "), (4, "Ana ")):
        if isinstance(row.elts[i], ast.Str):
            for where in ("", " at home", " at Lot in World"):
                t = who + row.elts[i].s.replace("{k}", "Cy") + where + " one afternoon."
                if tr_sentences(t) == t or " at " in tr_sentences(t):
                    bad.append(t)
check("every activity has a translation", len(acts.elts) > 25 and not bad, str(bad))

# ---- 4. what players, sims, and the AI write --------------------------------
for t in ("Save", "Text me later", "Call Bob", "Yesterday", "Ana and Bob"):
    check(f"written {t!r} is left alone", tr(Written(t)) == t)
from llamafone import notifications
SEEN = []
notifications._show_game_notification = lambda title, text: SEEN.append((title, text)) or True
notifications.show("Text from Ana", Written("Call me"), output=lambda t: None)
notifications.show_result("Story Update", "Yesterday", output=lambda t: None)
notifications.show_error("Group text needs a message.", output=lambda t: None)
check("pop-ups: titles translated, a sim's words not", SEEN == [("Mensagem de Ana", "Call me"), ("Novidade na história", "Yesterday"),
                                                               ("Erro", "A mensagem em grupo precisa de um texto.")], str(SEEN))
# The boxes players type in must be filled with their own text.
for name in ("phone_ui_interactions.py", "social.py", "phone.py"):
    code = open(SRC + name, encoding="utf-8").read()
    check(f"{name}: typed text is put back as it was", not re.search(r"initial_value = (?!raw\(|_raw\()", code))
used = re.findall(r"(?<![\w.])LocalizationHelperTuning\.get_raw_text", "".join(open(p, encoding="utf-8").read() for p in glob.glob(SRC + "*.py") if not p.endswith(("i18n.py", "sim_context.py"))))
check("all on-screen text goes through i18n", not used)

# ---- 5. languages -----------------------------------------------------------
for lang in ("Portuguese", "Brazilian Portuguese", "português", "Português (Brasil)", "pt-BR", "PT"):
    STATE["language"] = lang
    check(f"language = {lang}", tr("Cancel") == "Cancelar")
for lang in ("English", "", "Spanish", "Dutch", "Egyptian", "Klingon"):
    STATE["language"] = lang
    check(f"language = {lang!r}: unchanged", all(tr(k) is k for k in lang_pt.TEXT))

# ---- 6. the player's own translation file -----------------------------------
FILE = os.path.join(TMP, i18n.TRANSLATION_FILE)
STATE["language"] = "Spanish"
tr("Cancel")
path, made = i18n.write_file()
check("llama.translation writes a file", made and path == FILE and i18n.read_file(FILE)[0] == "Spanish")
text = open(FILE, encoding="utf-8-sig").read()
text = text.replace("EN: Cancel\nTR: ", "EN: Cancel\nTR: Cancelar!").replace("EN: Reply to {name}\nTR: ", "EN: Reply to {name}\nTR: Responder a {name}")
text = text.replace("EN: Send\nTR: ", "EN: Send\nTR: {oops}")
open(FILE, "w", encoding="utf-8").write(text)
check("not used until llama.reload", tr("Cancel") == "Cancel")
i18n.reload()
check("a new language works", tr("Cancel") == "Cancelar!" and tr("Reply to Ana") == "Responder a Ana" and tr("Save") == "Save")
check("a broken line is skipped", tr("Send") == "Send")
check("an existing file is never replaced", i18n.write_file() == (FILE, False) and open(FILE, encoding="utf-8").read() == text)
STATE["language"] = "Portuguese"
check("a file for another language is ignored", tr("Cancel") == "Cancelar")
os.remove(FILE)
i18n.write_file()
language, own = i18n.read_file(FILE)
check("the Portuguese file has everything, unchanged", own == lang_pt.TEXT, str([k for k in lang_pt.TEXT if own.get(k) != lang_pt.TEXT[k]][:3]))
open(FILE, "w", encoding="utf-8").write("LANGUAGE: pt-br\nEN: Cancel\nTR: Deixa pra lá\n")
i18n.reload()
check("a player's fix wins, the rest stays", tr("Cancel") == "Deixa pra lá" and tr("Save") == "Salvar")
open(FILE, "wb").write(b"\xff\xfe\x00garbage")
i18n.reload()
check("an unreadable file changes nothing", tr("Cancel") == "Cancelar")

# ---- 7. phone buttons -------------------------------------------------------
sys.path.insert(0, _REPO + "/tools")
import package_builder as pb
pt = pb.TRANSLATED_STRINGS[0x11]
check("phone buttons: known keys, no English left", set(pt) <= set(pb.STRINGS) and set(pb.STRINGS) - set(pt) == {0x00CA1E00, 0x00CA1F00})
check("they encode", "Notificações do Llamagram".encode("utf-8") in pb.build_stbl_v5({**pb.STRINGS, **pt}))
check("names in the pop-ups match the buttons", pt[0x00CA2100] == lang_pt.TEXT["Llamagram Notifications"] and pt[0x00CA2000] in
      lang_pt.TEXT["Nothing yet. Post something from Llamafone > Llamagram Post, or wait for your friends to post."])

print("RESULT: ALL PASS" if not FAILS else f"RESULT: {len(FAILS)} FAILED")
