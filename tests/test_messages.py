import os as _os
_REPO = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
"""Llamafone > Messages and Relationships panel > Llamafone > Messages:
text threads (one-on-one from the journal, groups from GroupTexts.json)
for the active sim only, newest first on the game clock, each opened as a
chat with the oldest line at the top. Calls, posts, and other household
sims' texts stay out. Texting from the list, from a thread, and from the
empty screen; canceling goes back. Reading writes nothing, and there is no
delete anywhere. Real messages.py, thread_send.py, and
phone_ui_interactions.py run; the game's dialogs, phone.py, and the save
files are stand-ins (test_thread_send.py runs the real phone.py)."""
import sys, types, os, re, threading

REPO = _REPO
sys.path.insert(0, REPO + "/src")
fails = []


def chk(label, cond):
    print(("PASS " if cond else "FAIL ") + label)
    if not cond:
        fails.append(label)


def mod(name, **attrs):
    m = types.ModuleType(name); m.__dict__.update(attrs); sys.modules[name] = m; return m


class LHT:
    @staticmethod
    def get_raw_text(t): return t


SHOWN = []


class Row:
    def __init__(self, option_id, name, row_description="", is_enable=True, **k):
        self.option_id, self.name, self.desc = option_id, name, row_description


class Extra:
    """A third button."""
    UiDialogUiRequest = types.SimpleNamespace(NO_REQUEST=0)
    def __init__(self, dialog_response_id, text, ui_request): self.id, self.text = dialog_response_id, text()


class Dialog:
    extra = ()
    def set_responses(self, r): self.extra = r
    def __init__(self, sim, title, text, text_ok, text_cancel):
        self.sim, self.accepted, self.text_input_responses = sim, None, {}
        self.title, self.text, self.ok, self.cancel = title(), text(), text_ok(), text_cancel()
        self.rows, self.listeners = [], []
    def add_row(self, r): self.rows.append(r)
    def add_listener(self, f): self.listeners.append(f)
    def show_dialog(self, **k): SHOWN.append(self)
    def build_msg(self, **k):
        class Fields:
            items = []
            def add(self):
                self.items = self.items + [types.SimpleNamespace()]
                return self.items[-1]
        return types.SimpleNamespace(text_input=Fields())
    @classmethod
    def TunableFactory(cls):
        return types.SimpleNamespace(default=lambda *a, **k: cls(*a, **k))


def last(): return SHOWN[-1]


def press(d, ok, picked=None, typed=None):
    for f in d.listeners:
        f(types.SimpleNamespace(accepted=ok, picked_results=picked or [],
                                text_input_responses={"message": typed} if typed is not None else {}))


def earlier(d, typed=None):
    """Press the third button."""
    for f in d.listeners:
        f(types.SimpleNamespace(accepted=False, response=d.extra[0].id, picked_results=[],
                                text_input_responses={"message": typed} if typed is not None else {}))


def has_box(d): return len(getattr(d.build_msg().text_input, "items", [])) == 1


def initial(d):
    """What the message box starts with."""
    ti = d.build_msg().text_input.items[0]
    return getattr(ti, "initial_value", "")


def pick(d, name):
    row = [r for r in d.rows if r.name == name][0]
    press(d, True, [row.option_id])


mod("sims4"); mod("sims4.localization", LocalizationHelperTuning=LHT); mod("sims4.commands"); mod("sims4.log")
mod("services", sim_info_manager=lambda: types.SimpleNamespace(get=lambda i: SIMS.get(i)))
mod("interactions"); mod("interactions.base")


class _BaseSI:
    def __init__(self, sim, interaction_parameters=None):
        self.sim, self.interaction_parameters = sim, interaction_parameters or {}
    @classmethod
    def _test(cls, target, context, **kwargs): return True
    def _run_interaction_gen(self, timeline):
        if False:
            yield
        return True


mod("interactions.base.super_interaction", SuperInteraction=_BaseSI)
class SimRow:
    def __init__(self, sid): self.name = sid


mod("ui"); mod("ui.ui_dialog_picker", UiItemPicker=Dialog, BasePickerRow=Row, UiSimPicker=Dialog, SimPickerRow=SimRow)
mod("ui.ui_dialog", UiDialogOkCancel=Dialog, UiDialogResponse=Extra)
mod("ui.ui_dialog_generic", UiDialogTextInputOkCancel=Dialog)
mod("distributor"); mod("distributor.shared_messages", IconInfoData=lambda **k: None)
mod("event_testing"); mod("event_testing.results", TestResult=lambda ok, reason="": ok)


class SI:
    def __init__(self, sid, first, last):
        self.sim_id, self.first_name, self.last_name = sid, first, last
        self.sim_info = self


FRAN = SI(1, "Francesca", "Hansen")
AKSEL = SI(2, "Aksel", "Hansen")          # same household, plays too
OLIVIA = SI(3, "Olivia", "Eriksen")
LUCA = SI(4, "Luca", "Woodruff")
DAWN = SI(5, "Dawn", "Woods")
STRANGER = SI(6, "Bea", "Nobody")
MARTHA = SI(7, "Martha", "Woodruff")
SIMS = {s.sim_id: s for s in (FRAN, AKSEL, OLIVIA, LUCA, DAWN, STRANGER, MARTHA)}

DAY = 1500 * 60 * 24
NOW = 100 * DAY


def E(type_, sim, sid, content, ticks, recipient="Francesca", rid="1"):
    e = {"timestamp": "2026-01-01T00:00:00", "type": type_, "content": content, "sim": sim, "recipient": recipient}
    if ticks is not None:
        e["ticks"] = ticks
    if sid is not None:
        e["sim_id"] = sid
    if rid is not None:
        e["recipient_id"] = rid
    return e


# Shapes copied from a real save's Journal.json, in file (time) order.
JOURNAL = [
    E("text", "Dawn Woods", None, "Text from Dawn Woods (to Francesca):\nhey, coffee sometime?", None, rid=None),
    E("text", "Olivia Eriksen", "3", "Text conversation with Olivia Eriksen:\nFrancesca: drinks later?\n"
      "Olivia Eriksen: Yes!\n\nWhat time works?", None),
    E("group_text", "Luca Woodruff", "4", "Group text from Luca Woodruff (to Francesca, group grp_1):\nhey all", None),
    E("call", "Olivia Eriksen", "3", "Call with Olivia Eriksen:\nFrancesca: call line\nOlivia Eriksen: on the phone", 90 * DAY),
    E("text", "Olivia Eriksen", "3", "Text from Olivia Eriksen (to Francesca):\nyou up?", 95 * DAY - 20),
    E("text", "Olivia Eriksen", "3", "Conversation with Olivia Eriksen:\nFrancesca: barely\nOlivia Eriksen: same lol", 95 * DAY - 10),
    E("post_comment", "Luca Woodruff", "4", "Luca Woodruff commented on Francesca Hansen's post (\"x\"):\nnice", 96 * DAY),
    E("text", "Olivia Eriksen", "3", "Text from Olivia Eriksen (to Aksel):\nfound my whistle?", 97 * DAY,
      recipient="Aksel", rid="2"),
    E("dating_outreach", "Luca Woodruff", "4", "Text from Luca Woodruff (to Francesca):\nsaw you on llamadate", 98 * DAY),
    E("text", "Dawn Woods", "5", "Text conversation with Dawn Woods:\nFrancesca: sure!\nDawn Woods: great", 99 * DAY),
]
GROUPS = [
    {"group_id": "grp_1", "anchor_sim_id": 1, "participant_names": ["Luca Woodruff", "Martha Woodruff"], "participant_sim_ids": [4, 7],
     "last_activity_ticks": 96 * DAY, "history": [
         {"role": "you", "text": "hey all", "ticks": 96 * DAY},
         {"role": "them", "from_id": 4, "from_name": "Luca Woodruff", "text": "hi!", "ticks": 96 * DAY},
         {"role": "them", "from_id": 7, "from_name": "Martha Woodruff", "text": "hello\n\nlove you", "ticks": 96 * DAY}]},
    {"group_id": "grp_old", "anchor_sim_id": 1, "participant_names": ["Apollo Woodruff", "Vivian Woodruff"], "participant_sim_ids": [98, 99],
     "history": [{"role": "you", "text": "old group", "ts": "2026-07-12"}]},
    {"group_id": "grp_aksel", "anchor_sim_id": 2, "participant_names": ["Luca Woodruff"],
     "last_activity_ticks": 99 * DAY, "history": [{"role": "you", "text": "aksel's group", "ticks": 99 * DAY}]},
]

pkg = types.ModuleType("llamafone"); pkg.__path__ = [REPO + "/src/llamafone"]; sys.modules["llamafone"] = pkg
WRITES = []


def ago(e, now):
    t = e.get("ticks")
    if t is None:
        return "a while ago"
    d = int((now - t) // DAY)
    return "today (in-game)" if d == 0 else ("yesterday (in-game)" if d == 1 else f"{d} days ago (in-game)")


journal = mod("llamafone.journal", _load=lambda: JOURNAL, _ago_label=ago, _now_ingame_ticks=lambda: NOW,
              add_entry=lambda *a, **k: WRITES.append(a), _save=lambda *a: WRITES.append(a))
gt = mod("llamafone.group_texts",
         list_active_groups=lambda aid=None: [g for g in GROUPS if aid is None or g["anchor_sim_id"] == int(aid)],
         get_group=lambda gid: next((g for g in GROUPS if g["group_id"] == gid), None),
         _save=lambda *a: WRITES.append(a))
pkg.journal, pkg.group_texts = journal, gt
NOTES = []
pkg.notifications = mod("llamafone.notifications", show=lambda t, m, output=None: NOTES.append(m),
                        show_error=lambda m, *a, **k: NOTES.append("ERROR: " + m))
DONE = []
SENT, DEAD, KIDS, STRANGERS = [], set(), set(), set()
phone = mod("llamafone.phone", _is_phone_eligible=lambda si: si.sim_id not in KIDS, _is_ghost=lambda si: si.sim_id in DEAD,
            _resolve_sim_info=lambda sid: SIMS.get(int(sid)),
            contact_for_sim_info=lambda me, si: {"sim_info": si, "name": f"{si.first_name} {si.last_name}"},
            send_text=lambda c, m, sender_si=None, callback=None: (SENT.append(("text", sender_si.first_name, c["name"], m)), DONE.append(callback)),
            send_group_text=lambda cs, m, sender_si=None: SENT.append(("new group", sender_si.first_name, [c["name"] for c in cs], m)),
            generate_group_reply=lambda m, group_id=None: SENT.append(("group", group_id, m)),
            _group_runtime_lock=threading.RLock(), _group_runtime_state={})
pkg.phone = phone
CONTACTS = []
pkg.sim_context = mod("llamafone.sim_context", get_main_sim_network=lambda si: ([], CONTACTS))
pkg.dating = mod("llamafone.dating", has_pending_new_relationship=lambda a, b: False, is_stranger=lambda a, b: b.sim_id in STRANGERS)
SETTINGS = {}
pkg.config = mod("llamafone.config", get_setting=lambda k, d=None: SETTINGS.get(k, d), is_configured=lambda: True)

import llamafone.messages as M
import llamafone.thread_send as thread_send
import llamafone.phone_ui_interactions as ui
real_ready = ui._mod_ready
ui._log = ui._log_exc = lambda *a, **k: None

# ---- threads -----------------------------------------------------------------
ts = M.list_threads(FRAN)
titles = [t["title"] for t in ts]
print("  threads:", titles)
chk("newest first on the game clock, untimed threads last",
    titles == ["Dawn Woods", "Luca Woodruff", "Group: Luca, Martha", "Olivia Eriksen", "Group: Apollo, Vivian"])
chk("only Francesca's threads (Aksel's text and group stay out)",
    all("whistle" not in m[2] and "aksel's group" not in m[2] for t in ts for m in t["messages"]))
olivia = [t for t in ts if t["title"] == "Olivia Eriksen"][0]
chk("Olivia thread: texts only, oldest first, no call lines",
    [(m[1], m[2]) for m in olivia["messages"]] == [
        ("Francesca", "drinks later?"), ("Olivia", "Yes!\nWhat time works?"),
        ("Olivia", "you up?"), ("Francesca", "barely"), ("Olivia", "same lol")])
dawn = [t for t in ts if t["title"] == "Dawn Woods"][0]
chk("legacy name-only text joins the sim's thread", [m[2] for m in dawn["messages"]] == ["hey, coffee sometime?", "sure!", "great"])
luca = [t for t in ts if t["title"] == "Luca Woodruff"][0]
chk("a Llamadate match's first text counts; comments and old group lines don't",
    [m[2] for m in luca["messages"]] == ["saw you on llamadate"])
grp = [t for t in ts if t["title"] == "Group: Luca, Martha"][0]
chk("group thread from GroupTexts.json, speakers by first name",
    [(m[1], m[2]) for m in grp["messages"]] == [("Francesca", "hey all"), ("Luca", "hi!"), ("Martha", "hello\nlove you")])
chk("row text: when + last line", M.last_when(dawn) == "Yesterday" and M.preview(dawn) == "Dawn: great")
chk("untimed thread says 'A while ago'", M.last_when(ts[-1]) == "A while ago")
chk("Aksel sees his own group", [t["title"] for t in M.list_threads(AKSEL)] == ["Group: Luca", "Olivia Eriksen"])

page = M.render(M.pages(olivia)[0], "Francesca", names=False)
print("  ---\n" + page.replace("</p>", "</p>\n") + "  ---")
DAYLINE = '<p align="center"><font size="11">{}</font></p>'
chk("chat markup: day lines centered, mine right, theirs left, no names with one person, oldest first",
    page == DAYLINE.format("A while ago")
    + '<p align="right">drinks later?</p>'
    + '<p align="left"><br>Yes!<br>What time works?</p>'
    + '<p align="center"><br><font size="11">5 days ago</font></p>'
    + '<p align="left">you up?</p>'
    + '<p align="right"><br>barely</p>'
    + '<p align="left"><br>same lol</p>')
chk("a photo reads as one, without the AI's words", M.render([(DAY, "Francesca", "[photo: a boy] maddox says hi!")], "Francesca", names=False).endswith('<p align="right"><b>Photo</b><br>maddox says hi!</p>'))
import llamafone.journal as _j
_ago = _j._ago_label
_got = []
for _j._ago_label in (lambda e, n: "~2h ago, earlier today", lambda e, n: "last night (~9h ago)", lambda e, n: "~5 min ago", lambda e, n: "3 days ago"): _got.append(M._when(1))
_j._ago_label = _ago
chk("plain day lines", _got == ["Earlier today", "Last night", "5 min ago", "3 days ago"])
two = M.render([(DAY, "Olivia", "one"), (DAY, "Olivia", "two"), (DAY, "Francesca", "three")], "Francesca")
chk("same speaker twice in a row: name once, small gap between the texts",
    two.count("<b>Olivia</b>") == 1 and '<p align="left"><font size="7"> </font><br>two</p>' in two
    and '<p align="right"><br>three</p>' in two)
esc = M.render([(DAY, "Olivia", "love you <3 & A&W <b>")], "Francesca")
chk("message text can't turn into markup", "love you &lt;3 &amp; A&amp;W &lt;b&gt;" in esc and esc.count("<b>") == 1)
grp_page = M.render(M.pages(grp)[0], "Francesca")
chk("group chat: every other sim on the left with their name",
    '<p align="left"><br><b>Luca</b><br>hi!</p>' in grp_page
    and '<p align="left"><br><b>Martha</b><br>hello<br>love you</p>' in grp_page
    and '<p align="right">hey all</p>' in grp_page)
long_t = {"messages": [(i * DAY, "Olivia", f"msg {i}") for i in range(45)]}
ps = M.pages(long_t)
chk("long thread: pages of 12, newest page first", [len(p) for p in ps] == [12, 12, 12, 9]
    and ps[0][-1][2] == "msg 44" and ps[0][0][2] == "msg 33" and ps[3][0][2] == "msg 0")
big = {"messages": [(DAY, "Olivia", "x" * 1000)] * 5}
chk("very long messages split by size too", all(sum(len(m[2]) for m in p) <= M.PAGE_CHARS for p in M.pages(big)))
chk("preview is one line, trimmed", M.preview({"messages": [(0, "Olivia", "a\nb " + "z" * 200)]}).startswith("Olivia: a b z")
    and len(M.preview({"messages": [(0, "Olivia", "z" * 200)]})) <= 100)

# ---- the phone tile ------------------------------------------------------------
SHOWN.clear()
ui._mod_ready = lambda: False          # not set up yet: reading still works
for _ in ui.LlamafoneMessagesInteraction(FRAN)._run_interaction_gen(None):
    pass
lst = last()
chk("Messages tile opens before setup", lst.title == "Messages")
chk("New text first, then threads newest first with when + preview",
    [r.name for r in lst.rows] == ["New text..."] + titles and lst.rows[1].desc == "Yesterday. Dawn: great")
chk("buttons: Open / Close", (lst.ok, lst.cancel) == ("Open", "Close"))
pick(lst, "Olivia Eriksen")
th = last()
chk("opens the chat", th.title == "Olivia Eriksen" and th.text == page)
chk("short thread: a box to type in, Send / Back, no delete", (th.ok, th.cancel) == ("Send", "Back") and has_box(th) and not th.extra)
press(th, False)
chk("Back returns to the thread list", last().title == "Messages")
n = len(SHOWN); press(last(), False)
chk("Close on the list closes", len(SHOWN) == n)

# Long thread paging inside the dialog.
JOURNAL.append(E("text", "Olivia Eriksen", "3", "Conversation with Olivia Eriksen:\n" +
                 "\n".join(f"Olivia Eriksen: line {i}" for i in range(30)), NOW))
SHOWN.clear()
ui._show_threads(FRAN)
pick(last(), "Olivia Eriksen")
p1 = last()
N = 6
total = -(-len([t for t in M.list_threads(FRAN) if t["title"] == "Olivia Eriksen"][0]["messages"]) // N)
chk("long thread: newest page first, Send / Back / Earlier messages in one window",
    p1.title == "Olivia Eriksen" and (p1.ok, p1.cancel, [b.text for b in p1.extra]) == ("Send", "Back", ["Earlier messages"])
    and has_box(p1) and p1.text.endswith("line 29</p>"))
earlier(p1, typed="half a tho")
p2 = last()
chk("Earlier messages: older page, can still text there, draft kept", p2.title == "Olivia Eriksen"
    and p2.ok == "Send" and has_box(p2) and initial(p2) == "half a tho" and p2.text.endswith("line 23</p>"))
press(p2, False, typed="half a thought")
chk("Back from an older page: newer page, draft kept", last().title == "Olivia Eriksen" and initial(last()) == "half a thought")
for _ in range(total - 1):
    earlier(last())
old = last()
chk("oldest page has the start of the thread and no Earlier button", old.title == "Olivia Eriksen"
    and "drinks later?" in old.text and not old.extra and has_box(old))
for _ in range(total - 1):
    press(last(), False)
chk("Back walks to the newest page", last().title == "Olivia Eriksen")
press(last(), False)
chk("Back from the newest page goes to the list", last().title == "Messages")
JOURNAL.pop()

# Many threads -> pages of 25.
for i in range(30):
    JOURNAL.append(E("text", f"Extra Sim{i}", str(1000 + i), f"Text from Extra Sim{i} (to Francesca):\nhi {i}", 50 * DAY + i))
SHOWN.clear()
ui._show_threads(FRAN)
chk("25 threads + 'Older threads...' row", len(last().rows) == 27 and last().rows[-1].name == "Older threads..."
    and last().rows[-1].desc == "10 more")
pick(last(), "Older threads...")
chk("older page has the rest", last().title == "Messages (page 2)" and len(last().rows) == 10 and last().rows[0].name != "New text..."
    and last().cancel == "Back")
press(last(), False)
chk("Back from page 2 goes to page 1", last().title == "Messages")
del JOURNAL[-30:]

# No threads at all.
SHOWN.clear(); NOTES.clear()
ui._show_threads(STRANGER)
chk("no texts yet: offers a new text", last().text.startswith("No texts yet.") and (last().ok, last().cancel) == ("New text", "Close"))
empty = last()
n = len(SHOWN); press(empty, False)
chk("Close closes", len(SHOWN) == n)
press(empty, True)
chk("nobody to text: says so", len(SHOWN) == n and NOTES[-1].startswith("ERROR: You don't have any contacts"))
CONTACTS[:] = [{"sim_info": OLIVIA, "name": "Olivia Eriksen"}, {"sim_info": LUCA, "name": "Luca Woodruff"}]
press(empty, True)
chk("New text opens the contact picker", [r.name for r in last().rows] == [3, 4])

# ---- texting from Messages -------------------------------------------------------
ui._mod_ready = lambda: True


def open_list():
    SHOWN.clear(); NOTES.clear(); SENT.clear(); phone._group_runtime_state.clear()
    ui._show_threads(FRAN)


def open_thread(name):
    open_list(); pick(last(), name)
    return last()


open_list(); pick(last(), "New text...")
picker = last()
press(picker, False)
chk("New text: canceling the picker returns to the list", last().title == "Messages")
press(picker, True, [])
chk("New text: OK with nobody picked returns to the list", last().title == "Messages")
press(picker, True, [0])
chk("one contact: message box", last().title == "Text Olivia Eriksen")
box = last(); press(box, False)
chk("canceling the message returns to the list", last().title == "Messages")
press(box, True, typed="hey")
chk("one contact: sent from Francesca", SENT == [("text", "Francesca", "Olivia Eriksen", "hey")])
press(picker, True, [0, 1]); press(last(), True, typed="hey all")
chk("two contacts: a group text from Francesca", SENT[1] == ("new group", "Francesca", ["Olivia Eriksen", "Luca Woodruff"], "hey all"))
SETTINGS["group_text_enabled"] = False
open_list(); pick(last(), "New text...")
chk("group texts off: the one-sim picker", last().title == "Who to text?")
picker = last(); press(picker, False)
chk("...and cancel returns to the list", last().title == "Messages")
press(picker, True, [1]); press(last(), True, typed="yo")
chk("...and it sends", SENT == [("text", "Francesca", "Luca Woodruff", "yo")])
th = open_thread("Group: Luca, Martha")
chk("group texts off: group thread is read-only and says why", (th.ok, th.cancel) == ("Back", "Close") and "turned off in Settings" in th.text)
SETTINGS.clear()

box = open_thread("Olivia Eriksen")
press(box, False, typed="half typed"); box = open_thread("Olivia Eriksen")
chk("Back to the list and in again: still there", initial(box) == "half typed")
for f in box.listeners: f(types.SimpleNamespace(accepted=False, response=-1, picked_results=[], text_input_responses={}))
chk("X closes, whatever was kept stays", last() is box); box = open_thread("Olivia Eriksen"); chk("...", initial(box) == "half typed")
press(box, False, typed=""); box = open_thread("Olivia Eriksen")
chk("the thread itself is the message box, empty", has_box(box) and initial(box) == "")
press(box, True, typed="  ")
chk("Send with nothing typed keeps the thread open", last().title == "Olivia Eriksen" and last() is not box and not SENT)
press(last(), False)
chk("...whose Back still goes to the list", last().title == "Messages")
press(box, True, typed="lunch?")
sent = list(SENT); DONE[-1](None, "no connection"); chk("the AI call failed: the words are back in the box", initial(open_thread("Olivia Eriksen")) == "lunch?")
press(last(), False, typed="")
SENT[:] = sent
chk("sent from the sim whose messages are open", SENT == [("text", "Francesca", "Olivia Eriksen", "lunch?")])

# Not set up: found out on send, and what they typed is kept.
ui._mod_ready = real_ready; pkg.config.is_configured = lambda: False
open_thread("Olivia Eriksen")
chk("not set up: reading and typing still work", has_box(last()) and not NOTES)
press(last(), True, typed="long message")
chk("not set up: says so on send, keeps the message", not SENT and "isn't set up yet" in NOTES[0]
    and last().title == "Olivia Eriksen" and initial(last()) == "long message")
pkg.config.is_configured = lambda: True
press(last(), True, typed="long message")
chk("...and it sends once set up", len(SENT) == 1)

th = open_thread("Group: Luca, Martha")
chk("group: same window, Send", th.ok == "Send" and has_box(th))
press(th, True, typed="hi")
chk("group: goes to that same group", SENT == [("group", "grp_1", "hi")] and phone._group_runtime_state["grp_1"]["skip"] == set())
DEAD.add(7)
open_thread("Group: Luca, Martha")
chk("group with a dead member: can still text the others", has_box(last()))
press(last(), True, typed="hi")
chk("...and the dead sim won't answer", phone._group_runtime_state["grp_1"]["skip"] == {7})
DEAD.clear()
th = open_thread("Group: Apollo, Vivian")
chk("group with nobody left: read-only", (th.ok, th.cancel) == ("Back", "Close") and "Nobody in this group" in th.text)

DEAD.add(3); th = open_thread("Olivia Eriksen")
chk("dead: read-only and says why", (th.ok, th.cancel) == ("Back", "Close") and "Olivia has died" in th.text)
DEAD.clear(); open_thread("Olivia Eriksen"); DEAD.add(3); press(last(), True, typed="hi")
chk("died while you typed: not sent, says why, back to the thread", not SENT and "has died" in NOTES[0] and last().title == "Olivia Eriksen")
DEAD.clear()
KIDS.add(3); chk("can't use a phone: says why", "can't use a phone" in open_thread("Olivia Eriksen").text); KIDS.clear()
gone = SIMS.pop(3); th = open_thread("Olivia Eriksen")
chk("no longer exists: read-only and says why", th.ok == "Back" and "isn't in this save anymore" in th.text); SIMS[3] = gone
JOURNAL.append(E("text", "Old Friend", None, "Text from Old Friend (to Francesca):\nhey", None, rid=None))
th = open_thread("Old Friend")
chk("old thread with no sim id: points to New text", th.ok == "Back" and "use New text" in th.text); JOURNAL.pop()
SENT.clear()

# ---- Relationships panel > Llamafone > Messages --------------------------------
def rel(sid):
    SHOWN.clear(); NOTES.clear()
    for _ in ui.LlamafoneRelMessagesInteraction(FRAN, {"picked_item_ids": frozenset([sid])})._run_interaction_gen(None):
        pass


rel(3)
chk("pie menu opens the thread with the clicked sim", SHOWN and last().title == "Olivia Eriksen" and last().text == page)
chk("pie-menu thread: Send / Close", (last().ok, last().cancel) == ("Send", "Close") and has_box(last()))
n = len(SHOWN); press(last(), False)
chk("Close on a pie-menu thread just closes", len(SHOWN) == n)
rel(6)
chk("never texted: offers to", last().text == "No texts with Bea yet." and (last().ok, last().cancel) == ("Send", "Close") and has_box(last()))
SENT.clear(); press(last(), True, typed="hi")
chk("first text to them sends", SENT == [("text", "Francesca", "Bea Nobody", "hi")])
rel(99)
chk("vanished sim: friendly error", not SHOWN and NOTES == ["ERROR: Couldn't tell which sim you picked. Try again."])
chk("pie-menu Messages hidden where Call/Text are (same test)",
    ui.LlamafoneRelMessagesInteraction._test.__func__ is ui.LlamafoneRelTextInteraction._test.__func__)

# ---- no writes, no delete --------------------------------------------------------
chk("Messages itself wrote nothing", WRITES == [])
usrc = open(os.path.join(REPO, "src", "llamafone", "phone_ui_interactions.py"), encoding="utf-8").read()
chk("no delete or Message history row left in the UI",
    "delete_entry" not in usrc and "Message history" not in usrc and "_confirm_history_delete" not in usrc)
jsrc = open(os.path.join(REPO, "src", "llamafone", "journal.py"), encoding="utf-8").read()
chk("journal has no delete-entry code", "def delete_entry" not in jsrc and "Journal_Deleted" not in jsrc)

# ---- package + injection -----------------------------------------------------------
import llamafone.phone_ui_injection as inj
chk("Messages tile injected right after Text", list(inj._PHONE_INTERACTION_NAMES[:3]) ==
    ["Llamafone_Call", "Llamafone_Text", "Llamafone_Messages"])
chk("Relationships panel gets Messages", "Llamafone_RelMessages" in inj._RELATION_PANEL_INTERACTION_NAMES)
pb = open(os.path.join(REPO, "tools", "package_builder.py"), encoding="utf-8").read()
chk("'Messages' string in the table", re.search(r'0x00CA2400:\s*"Messages"', pb) is not None)
for xml, cls in (("Llamafone_Messages.xml", "LlamafoneMessagesInteraction"),
                 ("Llamafone_RelMessages.xml", "LlamafoneRelMessagesInteraction")):
    x = open(os.path.join(REPO, "package_src", xml), encoding="utf-8").read()
    chk(f"{xml}: class {cls}, 'Messages' label, Llamafone category",
        f'c="{cls}"' in x and hasattr(ui, cls) and '<T n="display_name">0x00CA2400</T>' in x
        and '<T n="category">13371000010</T>' in x)

chk("'Send Picture' string in the table", re.search(r'0x00CA2600:\s*"Send Picture"', pb) is not None)
for xml, cls in (("Llamafone_Picture.xml", "LlamafonePictureInteraction"), ("Llamafone_RelPicture.xml", "LlamafoneRelPictureInteraction")):
    x = open(os.path.join(REPO, "package_src", xml), encoding="utf-8").read()
    chk(f"{xml}: class {cls}, 'Send Picture' label", f'c="{cls}"' in x and hasattr(ui, cls) and '<T n="display_name">0x00CA2600</T>' in x)
import glob
ids = [re.search(r'<I [^>]*s="(\d+)"', open(p, encoding="utf-8").read()).group(1) for p in glob.glob(os.path.join(REPO, "package_src", "*.xml"))]
chk("every tuning has its own id", len(ids) == len(set(ids)), ids) if chk.__code__.co_argcount > 2 else chk("every tuning has its own id", len(ids) == len(set(ids)))
print("RESULT:", "ALL PASS" if not fails else f"{len(fails)} FAIL: {fails}")
