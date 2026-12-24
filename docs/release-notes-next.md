# v4.0.1: Notes that stay put, and menus in Portuguese

Drop-in over v4.0.0. If you're on v3.8.2 through v3.9.0, please update: see the first fix.

**YOUR NOTES, BIOS, AND CONTACTS**
Some players found their save notes, contact notes, and sim bios empty the next time they loaded a save.
- **Fixed here: saves can't take each other's notes.** If you have 10 or more saves, opening one could pick up another save's notes, bios, and contacts, and leave that other save without them.
- **Fixed here: new games.** Notes, contact settings, and bios typed before a new game's first save weren't kept. Llamafone now tells you to save the game once first.
- **Fixed in v4.0.0, worth repeating:** on v3.8.2 through v3.9.0, waiting at the main menu before loading a save could make it load blank, with no notes and no relationships. If a save ever looks blank, don't save. Quit, restart the game, and load it again.
- **Fixed here: Save As.** If another program, like an antivirus or OneDrive, was using a file at that moment, your notes, bios, and messages could stay behind in the old save. Llamafone now tries again, and tells you if the copy didn't work.
- **Fixed here: photos in Messages.** A photo you texted could turn into just the word "Photo" in that conversation, if you used the same photo again or the AI didn't describe it. Each text now keeps its own picture.
- If your text couldn't be saved, Llamafone now says so and shows it, so you can copy it.

**MENUS IN BRAZILIAN PORTUGUESE**
Llamafone's settings, buttons, and pop-ups now come in Brazilian Portuguese.
- Set **Language** to Portuguese in Llamafone Settings > AI settings. If your sims already write in Portuguese, the menus switch by themselves.
- The buttons on the phone and in the Relationships panel follow the game's own language.
- **Fix a translation, or add your own language:** type `llama.translation` in the cheat console. It writes `Llamafone_Translation.txt` next to your `llamafone.cfg`. Edit it, then type `llama.reload`.

**Install:** download `Llamafone_v4.0.1.zip` and put `Llamafone.ts4script` and `Llamafone.package` in your Mods folder, replacing the old ones. Your `llamafone.cfg` and API key stay as they are.

FOR HELP WITH COMMON ERRORS: https://llamafone.com/#errors
