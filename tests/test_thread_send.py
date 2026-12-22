import os as _os
_REPO = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
"""Texting from Messages through the real phone.py, journal, group_texts,
dating, and messages: the text comes from the sim whose messages are open
even when another sim is active, a Llamadate stranger gets the Reply path
and never a relationship from it, and a group continues its own thread.
The game and the AI are stand-ins."""
import os, sys, tempfile, types

sys.path.insert(0, _REPO + "/src")
tmp = tempfile.mkdtemp()
os.environ["USERPROFILE"] = os.environ["HOME"] = tmp
os.makedirs(tmp + "/Documents"); DATA = tmp + "/Slot"; os.makedirs(DATA)
pkg = types.ModuleType("llamafone"); pkg.__path__ = [_REPO + "/src/llamafone"]; sys.modules["llamafone"] = pkg
sid = types.ModuleType("llamafone.save_id")
sid.data_path = lambda n: os.path.join(DATA, n)
sid.data_dir = lambda: DATA
sid.get_current_save_id = lambda: "Slot"
sys.modules["llamafone.save_id"] = sid; pkg.save_id = sid
POP = []
nt = types.ModuleType("llamafone.notifications"); nt.show = lambda t, b, **k: POP.append(b); nt.show_error = lambda e, **k: POP.append("ERR " + str(e))
sys.modules["llamafone.notifications"] = nt; pkg.notifications = nt
fails = []


def chk(label, cond, extra=""):
    print(("PASS " if cond else "FAIL ") + label + ("" if cond else f"  -> {extra!r}"))
    if not cond:
        fails.append(label)


class SI:
    def __init__(self, i, f, l, hh):
        self.sim_id, self.first_name, self.last_name, self.age, self.species = i, f, l, "YOUNGADULT", "Species.HUMAN"
        self.household = types.SimpleNamespace(id=hh)
        self.relationship_tracker = types.SimpleNamespace(_relationships={}, target_sim_gen=lambda: iter(()))


FRAN, AKS = SI(1, "Francesca", "Hansen", "H"), SI(2, "Aksel", "Hansen", "H")
LUCA, MARTHA, BEA, CY = SI(4, "Luca", "Woodruff", "W"), SI(5, "Martha", "Woodruff", "W"), SI(6, "Bea", "Stranger", "S"), SI(7, "Cy", "Match", "C")
SIMS = {s.sim_id: s for s in (FRAN, AKS, LUCA, MARTHA, BEA, CY)}
FRAN.relationship_tracker._relationships = {4: 1, 5: 1}
svc = types.ModuleType("services")
svc.sim_info_manager = lambda: types.SimpleNamespace(get=SIMS.get, values=SIMS.values)
svc.active_household = lambda: types.SimpleNamespace(sim_info_gen=lambda: iter([FRAN, AKS]))
svc.client_manager = lambda: types.SimpleNamespace(get_first_client=lambda: types.SimpleNamespace(active_sim=types.SimpleNamespace(sim_info=AKS)))
sys.modules["services"] = svc

import llamafone.api_client as api
api._last_prompt_path = lambda: tmp + "/LastPrompt.txt"
import llamafone.config as config
SET = {}
config.get_setting = lambda k, d=None: SET.get(k, d)
import llamafone.phone as phone
import llamafone.journal as journal
import llamafone.group_texts as gt
import llamafone.dating as dating
import llamafone.messages as messages
import llamafone.relationship_impact as impact
import llamafone.thread_send as ts

DAY = 1500 * 60 * 24
journal._now_ingame_ticks = lambda: 100 * DAY
ASKED, HELD, REPLY = [], [], ["ok"]


def ai(msgs, system=None, use_fast_model=False, callback=None, **k):
    ASKED.append(msgs[0]["content"])
    if HELD is not None and SET.get("hold"):
        HELD.append(callback)
    else:
        callback(REPLY[0], None)


api.call_ai_async = ai
DIALOGS, IMPACT, MADE, MUTUALS = [], [], [], []
phone._show_phone_dialog = lambda si, t, b, **k: DIALOGS.append((si.first_name, k["recipient_sim_info"].first_name, b)) or True
phone._calculate_reply_delay = lambda c: 0
phone._refresh_milestones_for = lambda *a: None
phone._describe_relationship = lambda *a, **k: "REL"
phone._describe_recipient = lambda si, **k: "ABOUT " + si.first_name
phone._get_mutual_contacts = lambda c, recipient=None, **k: MUTUALS.append(recipient) or []
for f in ("_location_context", "_weather_context", "_season_context", "_time_context"):
    setattr(phone, f, lambda *a: "")
impact.apply_from_mood = lambda a, b, m: IMPACT.append((a.first_name, b.first_name, m))
dating._bump_relationship = lambda si, other, delta=0: MADE.append((si.sim_id, int(other)))
mood_tag = "MOOD: happy"
chk("(the mood tag is one phone.py reads)", phone.moodlets.extract_mood_tag("hi\n" + mood_tag)[1] == "happy")


def send(thread, msg):
    for l in (ASKED, DIALOGS, IMPACT, MADE, MUTUALS): l.clear()
    return ts.send(FRAN, thread, msg)


# ---- someone they know; Aksel is the active sim ----
journal.add_entry("text", "Text from Luca Woodruff (to Francesca):\nyou up?", "Luca Woodruff", "Francesca", 4, 1)
REPLY[0] = "sure\n" + mood_tag
th = messages.direct_thread(FRAN, 4)
chk("sends", send(th, "dinner?") is None)
chk("from Francesca, not the active sim", 'Francesca just texted Luca Woodruff: "dinner?"' in ASKED[0] and "ABOUT Francesca" in ASKED[0]
    and "Aksel" not in ASKED[0] and MUTUALS == [FRAN], ASKED)
e = journal._load()[-1]
chk("journal line is the Text tile's, under Francesca", e["content"] == "Text conversation with Luca Woodruff:\nFrancesca: dinner?\nLuca Woodruff: sure"
    and (e["sim_id"], e["recipient_id"]) == ("4", "1"), e)
chk("reply pops up for Francesca", DIALOGS == [("Luca", "Francesca", "sure")])
chk("a known sim's mood still counts", IMPACT == [("Francesca", "Luca", "happy")], IMPACT)
chk("the thread now ends with both", [m[2] for m in messages.direct_thread(FRAN, 4)["messages"]] == ["you up?", "dinner?", "sure"])

# ---- a Llamadate stranger who wasn't interested: no relationship, ever ----
journal.add_entry("text", "Sent Llamadate intro to Bea Stranger:\nFrancesca: hi there", "Bea Stranger", "Francesca", 6, 1)
journal.add_entry("text", "Text conversation with Bea Stranger:\nFrancesca: hi there\nBea Stranger: not for me", "Bea Stranger", "Francesca", 6, 1)
chk("Bea is a stranger, Luca and Aksel aren't", dating.is_stranger(FRAN, BEA) and not dating.is_stranger(FRAN, LUCA) and not dating.is_stranger(FRAN, AKS))
send(messages.direct_thread(FRAN, 6), "are you sure?")
chk("stranger: the Reply path, picking up the last exchange",
    "Conversation so far:\nFrancesca: hi there\nBea Stranger: not for me\nFrancesca: are you sure?" in ASKED[0], ASKED)
chk("the last exchange isn't repeated as history", ASKED[0].count("not for me") == 1, ASKED)
chk("journal line is Reply's", journal._load()[-1]["content"].startswith("Conversation with Bea Stranger:\nFrancesca: are you sure?"))
chk("no relationship made, by match or by mood", MADE == [] and IMPACT == [], (MADE, IMPACT))
phone._mark_reply_intent(FRAN, caller_sim_info=BEA); phone.generate_reply("ok bye")
chk("nor by pressing Reply on the answer", MADE == [] and IMPACT == [])
FRAN.relationship_tracker._relationships[6] = 1
phone._mark_reply_intent(FRAN, caller_sim_info=BEA); phone.generate_reply("met you at the bar!")
chk("once they've met, moods count", IMPACT == [("Francesca", "Bea", "happy")], IMPACT)

# ---- a match who texted first ----
journal.add_entry("dating_outreach", "Text from Cy Match (to Francesca):\nloved your profile", "Cy Match", "Francesca", 7, 1)
send(messages.direct_thread(FRAN, 7), "thanks!")
chk("match from before a restart: a reply, no relationship", "Cy Match: loved your profile\nFrancesca: thanks!" in ASKED[0] and MADE == [] and IMPACT == [], (ASKED, MADE))
dating._stash_pending_new_relationship(FRAN, CY)
send(messages.direct_thread(FRAN, 7), "hello again")
chk("match waiting for an answer: connects exactly like Reply", sorted(MADE) == [(1, 7), (7, 1)], MADE)

# ---- groups ----
REPLY[0] = "hey"
gid = gt.create_group(1, [4, 5], ["Luca Woodruff", "Martha Woodruff"])
gt.set_briefing(gid, "friends"); gt.add_player_turn(gid, "hi all")
phone._group_runtime_state[gid] = {"round_num": 4, "in_progress": False, "queued_player_msg": None}
phone.random.random = lambda: 0.0  # every drop-off roll says "drop out"
group = lambda: [t for t in messages.list_threads(FRAN) if t["kind"] == "group"][0]
send(group(), "party?")
chk("group: same thread, everyone answers Francesca", len(gt.list_active_groups(1)) == 1 and [d[:2] for d in DIALOGS] == [("Luca", "Francesca"), ("Martha", "Francesca")], DIALOGS)
chk("group thread has the text and both replies", [m[1:] for m in group()["messages"]][-3:] == [("Francesca", "party?"), ("Luca", "hey"), ("Martha", "hey")], group())
MARTHA.is_dead = True
send(group(), "you there?")
chk("a dead member doesn't answer", [d[0] for d in DIALOGS] == ["Luca"], DIALOGS)
MARTHA.is_dead = False
SET["hold"] = True; SET["group_text_dropoff_enabled"] = False
send(group(), "one"); send(group(), "two"); send(group(), "three")
SET["hold"] = False
HELD.pop(0)("hey", None)
said = [m[2] for m in group()["messages"] if m[1] == "Francesca"]
chk("texts sent while they're answering all go out", said[-2:] == ["one", "two\nthree"], said)

# ---- a new group from the picker ----
phone.send_group_text([{"sim_info": LUCA, "name": "Luca Woodruff"}, {"sim_info": BEA, "name": "Bea Stranger"}], "new", sender_si=FRAN)
chk("new group belongs to Francesca, not the active sim", len(gt.list_active_groups(1)) == 2 and not gt.list_active_groups(2))
chk("no errors shown", not [p for p in POP if p.startswith("ERR")], POP)

print("RESULT:", "ALL PASS" if not fails else f"{len(fails)} FAIL: {fails}")
