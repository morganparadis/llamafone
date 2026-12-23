# v4.0.0: Photos, core memories, and sims who come over

Drop-in over v3.9.0.

**PHOTOS**
Take a picture with your sim's phone and text it, or post it on Llamagram. The AI looks at the actual picture and reacts to what's in it.
- **Send Picture** is in the Llamafone app and in the Relationships panel (click a sim > Llamafone > Send Picture). It takes one photo, then you add a message.
- **Photos**, a new tile, lists the photos already in your sim's inventory, so you can text or post an older one.
- Photos show next to their message in the conversation.
- You don't have to save the game first. If the game can't hand over a photo right away, it goes out by itself the next time you save.
- Sims only recognize people they've met. Anyone else gets described, not named, unless you name them in your message.
- **You need an AI model that can see images.** Claude, GPT, and Gemini models can; many local models can't. If yours can't, Llamafone tells you. LM Studio hasn't been tested with photos yet.
- Good to know: sending a brand-new photo also adds a picture to the game's Screenshots folder. Group texts can't carry photos yet, and other sims don't send you photos.

**CORE MEMORIES**
Big moments no longer fade after a week. Weddings, births, marriages ending, deaths, trips together, and life-changing conversations (a first "I love you," a proposal, a betrayal) stay with the sims who were part of them, and can come up later in texts and calls.
- **Special everyday moments count too**: fishing with Grandpa, stargazing, a bedtime story, cooking or dancing together, and more. They're recorded from what really happened in the game, never written by the AI, and only between family and good friends.
- **Sims reminisce, they don't repeat themselves.** A core memory comes up now and then, once it's a while ago, not in every text.
- They're kept rare: each pair remembers each activity once, and a sim gets at most one of these a day.
- See, edit, pin, remove, or write your own in Llamafone Settings > Manage contacts > pick a sim > Core memories.

**SIMS COME OVER**
Invite someone over by text or call. If they agree, they really show up: soon, later today, or on the day you planned, up to a week ahead ("dinner Friday at 6"). They remember the plan, and you can move it or call it off by text or call. They come to wherever your sim is, and someone at work comes after their shift. Group texts don't bring anyone over yet, and if you set other worlds to Far away, sims there only come when it's planned for another day.

**TEXT FROM MESSAGES**
Type right in the conversation window, or start a new text from the list. What you send shows up right away, words you haven't sent are kept if you go back, and the layout is cleaner.

**LESS REPETITIVE**
Sims bring up your Llamagram posts far less often, and stop talking about being at work or on a break unless you ask.

**FIXES**
- **Relationships no longer load empty.** In v3.8.2 through v3.9.0, waiting at the main menu for about a minute before loading a save could make it load with no relationships, and saving then kept it that way. If a save ever does load blank, Llamafone now tells you not to save.
- **Replies stay in their own save.** If you loaded a different save while a reply was on its way, it could land in the new one.
- **Romance counts.** The AI was always told romance was zero, so sims could miss that they were dating or had a crush.
- **Feelings belong to the right sim.** One-sided feelings, like who is furious with whom, were told the wrong way around.
- **Family and birth news.** A friend's kid who looks up to your sim no longer texts them "hi mom." Your current spouse is always your spouse, parents and children are read from the game's family tree even if a child ends up older than their parent, and a housemate's baby no longer gets mixed into someone else's birth news.

**Install:** download `Llamafone_v4.0.0.zip` and put `Llamafone.ts4script` and `Llamafone.package` in your Mods folder, replacing the old ones. Your `llamafone.cfg` and API key stay as they are.

FOR HELP WITH COMMON ERRORS: https://morganparadis.github.io/llamafone/#errors
