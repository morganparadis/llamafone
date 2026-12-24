"""Brazilian Portuguese for Llamafone's menus, buttons, and pop-ups. See
i18n.py for how the {placeholders} work. The English side must match the text
in the code exactly; tests/test_translation.py checks that every on-screen
text has an entry here."""

THOUSANDS = "."

TEXT = {
    # --- Buttons and short labels ---
    "Call": "Ligar",
    "Text": "Mensagem",
    "Send": "Enviar",
    "Cancel": "Cancelar",
    "Save": "Salvar",
    "Back": "Voltar",
    "Close": "Fechar",
    "Open": "Abrir",
    "Done": "Pronto",
    "Change": "Mudar",
    "Choose": "Escolher",
    "Apply": "Aplicar",
    "Next": "Avançar",
    "Post": "Postar",
    "OK": "OK",
    "Reply": "Responder",
    "Dismiss": "Dispensar",
    "Not now": "Agora não",
    "Later": "Mais tarde",
    "Update now": "Atualizar agora",
    "Message": "Mensagem",
    "View profile": "Ver perfil",
    "Not tonight": "Hoje não",
    "Error": "Erro",
    "Settings": "Configurações",
    "ON": "LIGADO",
    "OFF": "DESLIGADO",
    "Off": "Desligado",
    "Rarely": "Raramente",
    "Sometimes": "Às vezes",
    "Often": "Com frequência",
    "A SHORT TRIP": "VIAGEM CURTA",
    "FAR AWAY": "LONGE",
    "SAME TOWN": "MESMA CIDADE",
    "Someone": "Alguém",
    "this sim": "este Sim",
    "This sim": "Este Sim",
    "Your sim": "Seu Sim",
    "(this sim)": "(este Sim)",
    "the group": "o grupo",
    "(current)": "(atual)",
    "current": "atual",
    "(not set)": "(não definida)",
    "[bio]": "[bio]",
    "note": "nota",
    "[photo]": "[foto]",
    "{a}, and {b}": "{a} e {b}",
    "{a} and {b}": "{a} e {b}",
    "[See cheat console for full text]": "[Veja o texto completo no console de trapaças]",

    # --- Starting up ---
    "v{version} ready!\nModel: {model}\nType 'llama.status' in the cheat console for all commands.":
        "v{version} pronta!\nModelo: {model}\nDigite 'llama.status' no console de trapaças para ver todos os comandos.",
    "v{version} loaded but couldn't find llamafone.cfg.\nPut llamafone.cfg in your Mods folder (next to Llamafone.ts4script),\n"
    "then type 'llama.reload' in the cheat console.":
        "v{version} carregada, mas o llamafone.cfg não foi encontrado.\nColoque o llamafone.cfg na sua pasta Mods (junto do Llamafone.ts4script)\n"
        "e digite 'llama.reload' no console de trapaças.",
    "v{version} loaded but NOT configured.\nEdit llamafone.cfg and add your API key,\nthen type 'llama.reload' in the cheat console.\nUsing: {path}":
        "v{version} carregada, mas NÃO configurada.\nEdite o llamafone.cfg, adicione sua chave de API\ne digite 'llama.reload' no console de trapaças.\nArquivo em uso: {path}",
    "Llamafone update available": "Atualização do Llamafone disponível",
    "A newer version is available on CurseForge\n(also on Nexus Mods and GitHub).\n\nYou have:   v{current}\nLatest:     v{latest}\n\n"
    "Click Update now to open the download page in your browser.":
        "Há uma versão mais nova no CurseForge\n(também no Nexus Mods e no GitHub).\n\nVocê tem:   v{current}\nMais nova:  v{latest}\n\n"
        "Clique em Atualizar agora para abrir a página de download no navegador.",
    "Llamafone isn't set up yet. Add your API key to llamafone.cfg in your Mods folder, then type llama.reload in the cheat console. "
    "Using Ollama or LM Studio (no key)? Pick it in Llamafone > Settings > AI settings.":
        "O Llamafone ainda não foi configurado. Adicione sua chave de API no llamafone.cfg, na pasta Mods, e digite llama.reload no console de trapaças. "
        "Usa Ollama ou LM Studio (sem chave)? Escolha em Llamafone > Configurações > Configurações de IA.",

    # --- Which save this is ---
    "Llamafone is off: check your save": "Llamafone desligado: verifique seu save",
    "Llamafone: unknown Autosave": "Llamafone: salvamento automático desconhecido",
    "Llamafone: save to enable": "Llamafone: salve para ativar",
    "Llamafone is on": "O Llamafone está ligado",
    "Llamafone is off for this save until you save it once.": "O Llamafone fica desligado neste save até você salvar o jogo uma vez.",
    "Llamafone can't tell which save this Autosave came from: the game didn't record it (this happens with saves last written by an older game patch). "
    "Texts, calls, and memory are OFF until you save this game to a save slot.":
        "O Llamafone não consegue saber de qual save veio este salvamento automático: o jogo não registrou (acontece com saves gravados por uma versão antiga do jogo). "
        "Mensagens, ligações e memória ficam DESLIGADAS até você salvar este jogo em um espaço de save.",
    "Llamafone can't tell which save this is: the game didn't record its save slot (this happens with saves last written by an older game patch). "
    "Texts, calls, and memory are OFF until you save the game once.":
        "O Llamafone não consegue saber qual é este save: o jogo não registrou o espaço dele (acontece com saves gravados por uma versão antiga do jogo). "
        "Mensagens, ligações e memória ficam DESLIGADAS até você salvar o jogo uma vez.",
    "New game? Save it once to turn Llamafone on.\n\nIf you loaded an existing save, DON'T SAVE. The game didn't load it properly, and relationships may be missing. "
    "Quit without saving, restart the game, and load it again.":
        "Jogo novo? Salve uma vez para ligar o Llamafone.\n\nSe você carregou um save que já existia, NÃO SALVE. O jogo não o carregou direito, e pode haver relacionamentos faltando. "
        "Saia sem salvar, reinicie o jogo e carregue de novo.",
    "Saved as a new save: your sims' messages, memories, bios, and notes came along.":
        "Salvo como um novo save: as mensagens, memórias, bios e notas dos seus Sims vieram junto.",
    "Your sims' messages, memories, bios, and notes couldn't all be copied to this new save. "
    "They're safe in the save you came from: load that one and use Save As again.":
        "Nem todas as mensagens, memórias, bios e notas dos seus Sims puderam ser copiadas para este novo save. "
        "Elas estão seguras no save anterior: carregue-o e use Salvar Como de novo.",
    "Saved to a slot, so Llamafone knows this save now. Texts, calls, and memory are on.":
        "Jogo salvo, então o Llamafone já reconhece este save. Mensagens, ligações e memória estão ligadas.",

    # --- Calling and texting ---
    "Who to call?": "Para quem ligar?",
    "Who to text?": "Para quem mandar mensagem?",
    "Call {name}": "Ligar para {name}",
    "Text {name}": "Mandar mensagem para {name}",
    "Text the group": "Mandar mensagem para o grupo",
    "Call from {name}": "Ligação de {name}",
    "Text from {name}": "Mensagem de {name}",
    "Reply from {name}": "Resposta de {name}",
    "Call with {name}": "Ligação com {name}",
    "Reply to {name}": "Responder para {name}",
    "Reply to group: {names!}": "Responder ao grupo: {names}",
    "Group text to {names!}": "Mensagem em grupo para {names}",
    "Group text with {names!}": "Mensagem em grupo com {names}",
    "Group text: {name}": "Mensagem em grupo: {name}",
    "Group: {names}": "Grupo: {names}",
    "Pick 1 for a text, or up to {n} for a group text.": "Escolha 1 para uma mensagem, ou até {n} para uma mensagem em grupo.",
    "You don't have any contacts to call or text yet. Meet some sims first, then come back here.":
        "Você ainda não tem contatos para ligar ou mandar mensagem. Conheça alguns Sims primeiro e volte aqui.",
    "You don't have any contacts to text yet. Meet some sims first, then come back here.":
        "Você ainda não tem contatos para mandar mensagem. Conheça alguns Sims primeiro e volte aqui.",
    "You don't have any contacts yet. Meet some sims first, then come back here.":
        "Você ainda não tem contatos. Conheça alguns Sims primeiro e volte aqui.",
    "Couldn't resolve the selected sim. Try again.": "Não foi possível identificar o Sim escolhido. Tente de novo.",
    "Couldn't resolve the selected sims. Try again.": "Não foi possível identificar os Sims escolhidos. Tente de novo.",
    "Couldn't tell which sim you picked. Try again.": "Não deu para saber qual Sim você escolheu. Tente de novo.",
    "Something went wrong, so that didn't go out. The details are in Llamafone_Log.txt.":
        "Algo deu errado, então não foi enviado. Os detalhes estão no Llamafone_Log.txt.",
    "Couldn't open the message dialog.": "Não foi possível abrir a janela de mensagem.",
    "Couldn't open the group-text message dialog.": "Não foi possível abrir a janela de mensagem em grupo.",
    "Couldn't open the list of people.": "Não foi possível abrir a lista de pessoas.",
    "Couldn't open the text input dialog. Try again, and if it keeps failing, check Llamafone_Log.txt.":
        "Não foi possível abrir a caixa de texto. Tente de novo e, se continuar falhando, veja o Llamafone_Log.txt.",
    "No eligible household members (teen or older) found to receive a call.": "Ninguém da família (adolescente ou mais velho) pode receber uma ligação.",
    "No eligible household members (teen or older) found to receive a text.": "Ninguém da família (adolescente ou mais velho) pode receber uma mensagem.",
    "No household member has any plausible contacts to call them right now.": "Ninguém da família tem um contato que possa ligar agora.",
    "No household member has any plausible contacts to text them right now.": "Ninguém da família tem um contato que possa mandar mensagem agora.",
    "No active conversation. Use llama.call or llama.text first to start one.": "Nenhuma conversa em andamento. Use llama.call ou llama.text para começar uma.",
    "Group texts need at least 2 recipients.": "Mensagens em grupo precisam de pelo menos 2 destinatários.",
    "Group text needs a message.": "A mensagem em grupo precisa de um texto.",
    "No active household sim to send from.": "Nenhum Sim da família está ativo para enviar.",
    "Couldn't resolve the anchor sim's id.": "Não foi possível identificar o Sim que está enviando.",
    "Couldn't resolve enough participants to form a group.": "Não foi possível identificar participantes suficientes para formar um grupo.",
    "Couldn't create the group thread (no save loaded?).": "Não foi possível criar a conversa em grupo (nenhum save carregado?).",
    "No active group text to reply to.": "Nenhuma mensagem em grupo ativa para responder.",
    "That group thread no longer exists.": "Essa conversa em grupo não existe mais.",
    "Type a message to send to the group.": "Digite uma mensagem para enviar ao grupo.",
    "Random Event!": "Evento aleatório!",
    "Today's Goals": "Objetivos de hoje",
    "Story Update": "Novidade na história",
    "Household Drama": "Drama em família",

    # --- Messages ---
    "Messages": "Mensagens",
    "Messages (page {n})": "Mensagens (página {n})",
    "New text": "Nova mensagem",
    "New text...": "Nova mensagem...",
    "Older threads...": "Conversas mais antigas...",
    "Earlier messages": "Mensagens anteriores",
    "{n} more": "mais {n}",
    "Text anyone in your contacts, or start a group.": "Mande mensagem para qualquer contato ou comece um grupo.",
    "Text anyone in your contacts.": "Mande mensagem para qualquer contato.",
    "No texts yet. When {name} texts someone, the thread shows up here.": "Nenhuma mensagem ainda. Quando {name} mandar mensagem para alguém, a conversa aparece aqui.",
    "No texts with {name} yet.": "Nenhuma mensagem com {name} ainda.",
    "Couldn't load your messages. Try again.": "Não foi possível carregar suas mensagens. Tente de novo.",
    "(goes out when you save)": "(será enviada quando você salvar)",
    "Photo": "Foto",
    "Group texts are turned off in Settings.": "As mensagens em grupo estão desligadas nas Configurações.",
    "Nobody in this group can get texts anymore.": "Ninguém deste grupo pode mais receber mensagens.",
    "This thread is from an older version. To text {name}, use New text.": "Esta conversa é de uma versão antiga. Para falar com {name}, use Nova mensagem.",
    "{name!} isn't in this save anymore.": "{name} não está mais neste save.",
    "{name!} has died and can't get texts.": "{name} morreu e não pode receber mensagens.",
    "{name!} can't use a phone.": "{name} não pode usar o telefone.",
    "Couldn't text {name}. Try again.": "Não foi possível mandar mensagem para {name}. Tente de novo.",

    # --- When ---
    "{n} min ago": "Há {n} min",
    "Just now": "Agora mesmo",
    "Earlier": "Antes",
    "Earlier today": "Hoje mais cedo",
    "A few hours ago": "Há algumas horas",
    "Last night": "Noite passada",
    "Late last night": "Ontem, tarde da noite",
    "Yesterday": "Ontem",
    "Yesterday morning": "Ontem de manhã",
    "Yesterday afternoon": "Ontem à tarde",
    "Yesterday evening": "Ontem à noite",
    "Two days ago": "Há dois dias",
    "{n} days ago": "Há {n} dias",
    "Last week": "Semana passada",
    "A couple of weeks ago": "Há umas duas semanas",
    "A while back": "Há um bom tempo",
    "A while ago": "Há algum tempo",
    "earlier today (in-game)": "hoje mais cedo (no jogo)",
    "1 in-game day ago": "há 1 dia no jogo",
    "{n} in-game days ago": "há {n} dias no jogo",
    "about 1 in-game week ago": "há cerca de 1 semana no jogo",
    "{n} in-game weeks ago": "há {n} semanas no jogo",
    "about 1 in-game month ago": "há cerca de 1 mês no jogo",
    "about {n} in-game months ago": "há cerca de {n} meses no jogo",

    # --- Settings ---
    "Llamafone Settings (v{version})": "Configurações do Llamafone (v{version})",
    "AI settings...": "Configurações de IA...",
    "Provider, model, thinking level, max tokens, language, and a connection test.":
        "Provedor, modelo, nível de raciocínio, máximo de tokens, idioma e um teste de conexão.",
    "Incoming calls & texts": "Ligações e mensagens recebidas",
    "Incoming calls & texts...": "Ligações e mensagens recebidas...",
    "Whether sims call and text your sims on their own, how often, and birth announcements.":
        "Se os Sims ligam e mandam mensagem por conta própria, com que frequência, e os anúncios de nascimento.",
    "Texts & replies": "Mensagens e respostas",
    "Texts & replies...": "Mensagens e respostas...",
    "Reply delay, group texts, sims in other worlds, how messages affect relationships, and ghost sims.":
        "Demora nas respostas, mensagens em grupo, Sims em outros mundos, como as mensagens afetam os relacionamentos e Sims fantasmas.",
    "Llamagram...": "Llamagram...",
    "Turn Llamagram on or off, its pop-ups, and how often friends post.":
        "Ligue ou desligue o Llamagram, os avisos dele e a frequência com que os amigos postam.",
    "Auto events: {value!}": "Eventos automáticos: {value}",
    "When on, the mod will spontaneously fire calls/texts/events while you play.":
        "Ligado: o mod cria ligações, mensagens e eventos espontaneamente enquanto você joga.",
    "Incoming calls: {value!}": "Ligações recebidas: {value}",
    "Whether sims call your sims on their own.": "Se os Sims ligam para os seus Sims por conta própria.",
    "Incoming texts: {value!}": "Mensagens recebidas: {value}",
    "Whether sims text your sims on their own.": "Se os Sims mandam mensagem para os seus Sims por conta própria.",
    "Auto-event chance: {value}%": "Chance de evento automático: {value}%",
    "Percent chance each tick fires something (0-100).": "Chance, em porcentagem, de algo acontecer a cada verificação (0-100).",
    "Auto-event interval: {value} min": "Intervalo dos eventos automáticos: {value} min",
    "Real-world minutes between auto-event checks (min 5).": "Minutos do mundo real entre as verificações (mínimo 5).",
    "Llamagram: {value!}": "Llamagram: {value}",
    "Posting, comments, followers, and friends posting on their own.": "Posts, comentários, seguidores e amigos postando por conta própria.",
    "Friends' posts pop up: {value!}": "Avisos de posts dos amigos: {value}",
    "Off = new posts from friends go quietly to Llamagram Notifications.": "Desligado = os novos posts dos amigos vão direto para as Notificações do Llamagram, sem aviso.",
    "Comment / like pop-ups: {value!}": "Avisos de comentários e curtidas: {value}",
    "Off = comments, likes, and follower updates on your posts go quietly to Llamagram Notifications.":
        "Desligado = comentários, curtidas e novos seguidores vão direto para as Notificações do Llamagram, sem aviso.",
    "How often friends post: {value!}": "Frequência dos posts dos amigos: {value}",
    "How often friends post on Llamagram on their own.": "Com que frequência os amigos postam no Llamagram por conta própria.",
    "Birth announcements: {value!}": "Anúncios de nascimento: {value}",
    "When a family member or friend has a baby, the new parent texts your sim about it. Off = births still come up naturally later.":
        "Quando alguém da família ou um amigo tem um bebê, manda mensagem contando para o seu Sim. Desligado = o nascimento ainda aparece nas conversas mais tarde.",
    "Ghost sims on phone: {value!}": "Sims fantasmas no telefone: {value}",
    "When off, ghost sims are filtered out of contact pickers and auto-call/auto-text pools.":
        "Desligado: os Sims fantasmas não aparecem nas listas de contatos nem ligam ou mandam mensagem.",
    "Sims in other worlds: {value!}": "Sims em outros mundos: {value}",
    "Short trip = they'll meet up for dinners and dates, no travel excuses. Far away = mostly calls and texts, visits only when planned. Same town = worlds don't matter at all.":
        "Viagem curta = eles topam jantares e encontros, sem desculpa de distância. Longe = mais ligações e mensagens, visitas só combinadas. Mesma cidade = os mundos não fazem diferença.",
    "Offer to send new photos: {value!}": "Oferecer para enviar fotos novas: {value}",
    "After you take a photo, ask whether to text it or post it. Off = use Llamafone > Photos.":
        "Depois de tirar uma foto, pergunta se você quer mandá-la por mensagem ou postá-la. Desligado = use Llamafone > Fotos.",
    "Core memories: {value!}": "Memórias marcantes: {value}",
    "Big moments never fade between the sims who were there. See or edit them in Manage contacts.":
        "Os grandes momentos nunca se apagam entre os Sims que estavam lá. Veja ou edite em Gerenciar contatos.",
    "New core memory pop-ups: {value!}": "Avisos de nova memória marcante: {value}",
    "A small notification when a new core memory is made.": "Um pequeno aviso quando uma nova memória marcante é criada.",
    "Reply delay: {value!}": "Demora nas respostas: {value}",
    "When on, sims pause a few seconds before replying to texts.": "Ligado: os Sims esperam alguns segundos antes de responder às mensagens.",
    "Reply delay min: {value}s": "Demora mínima: {value}s",
    "Minimum delay before a sim replies (seconds).": "Tempo mínimo antes de um Sim responder (em segundos).",
    "Reply delay max: {value}s": "Demora máxima: {value}s",
    "Maximum delay before a sim replies (seconds).": "Tempo máximo antes de um Sim responder (em segundos).",
    "Group texts: {value!}": "Mensagens em grupo: {value}",
    "When on, Send Text uses a multi-select picker (1 = normal text, 2+ = group text). When off, Send Text is single-select only.":
        "Ligado: ao mandar mensagem, você pode escolher vários Sims (1 = mensagem normal, 2 ou mais = grupo). Desligado: só um Sim por vez.",
    "Group text max size: {value}": "Tamanho máximo do grupo: {value}",
    "Max recipients in a group text (2-8). Each recipient reply is a separate AI call.":
        "Máximo de destinatários em uma mensagem em grupo (2-8). A resposta de cada um é um pedido separado à IA.",
    "Group text dropoff: {value!}": "Silêncio aos poucos no grupo: {value}",
    "When on, participants may silently skip a round after the first (gentle 20/40/60%).":
        "Ligado: depois da primeira rodada, os participantes podem deixar de responder (chance de 20/40/60%).",
    "Messages affect relationships: {value!}": "Mensagens afetam os relacionamentos: {value}",
    "When on, phone messages nudge the actual friendship / romance scores. Warm exchange = small +friendship, hostile = -friendship, flirty = +romance, etc. "
    "Both directions of the pair get the same nudge. Hard-capped per message so no single text reshapes a relationship.":
        "Ligado: as mensagens mexem um pouco na amizade e no romance de verdade. Conversa carinhosa = um pouco de +amizade, hostil = -amizade, flerte = +romance etc. "
        "Vale para os dois lados. Há um limite por mensagem, então nenhuma mensagem muda um relacionamento sozinha.",
    "Relationship impact cap: {value}": "Limite de impacto no relacionamento: {value}",
    "Hard cap on friendship / romance change per message. Default 5 keeps a single message well below the game's own social-action deltas (3-8). "
    "0 disables the effect without touching the toggle above.":
        "Máximo de mudança na amizade ou no romance por mensagem. O padrão 5 mantém uma mensagem no nível das interações do próprio jogo (3-8). "
        "0 desliga o efeito sem mexer na opção acima.",
    "Manage contacts...": "Gerenciar contatos...",
    "Set per-contact preferences: mute, paused ('asked for space'), priority, or freeform notes.":
        "Preferências para cada contato: silenciar, dar um tempo, favoritar ou escrever notas.",
    "Dating...": "Encontros...",
    "Turn dating suggestions on/off per household sim, and set how often they arrive. Dating is off by default for every sim -- you have to opt each one in.":
        "Ligue ou desligue as sugestões de encontros para cada Sim da família e defina a frequência. Vem desligado para todos: você ativa um por um.",
    "Save notes...": "Notas do save...",
    "Free-form world context prepended to EVERY AI prompt in this save. Use for challenge rulesets, ongoing story context, or house rules the AI should treat as universally binding.":
        "Texto livre sobre o seu mundo, incluído em TODOS os pedidos à IA neste save. Use para regras de desafios, a história em andamento ou regras da casa que a IA deve sempre seguir.",
    "Sim bios...": "Bios dos Sims...",
    "Per-sim character notes / backstory. Injected into that sim's descriptor block anywhere they appear in a prompt. "
    "Distinct from the Llamadate bio (dating-facing) and the contact_prefs note (scoped to one relationship).":
        "Personalidade e história de cada Sim. A IA vê a bio sempre que esse Sim aparece. "
        "É diferente da bio do Llamadate (só para encontros) e da nota de contato (só para um relacionamento).",
    "(allowed: {low}-{high})": "(permitido: {low}-{high})",
    "Current: {value}": "Atual: {value}",
    "Enter a new value:": "Digite um novo valor:",
    "'{typed}' isn't a number. Nothing changed: {setting!}.": "'{typed}' não é um número. Nada mudou: {setting}.",
    "Your {what!} couldn't be saved. Copy the text and try again:\n\n{text*}": "Não foi possível salvar: {what}. Copie o texto e tente de novo:\n\n{text}",
    "save notes": "notas do save",
    "sim bio": "bio do Sim",

    # --- AI settings ---
    "AI settings": "Configurações de IA",
    "To change the API key, edit llamafone.cfg, then type llama.reload in the cheat console.":
        "Para trocar a chave de API, edite o llamafone.cfg e digite llama.reload no console de trapaças.",
    "Provider: {name}": "Provedor: {name}",
    "Which AI service writes the messages. Tap to choose from the list. Needs {provider} running on your PC (no API key). After switching, set Model to a {name} model.":
        "Qual serviço de IA escreve as mensagens. Toque para escolher na lista. Precisa do {provider} aberto no seu PC (sem chave de API). Depois de trocar, defina o Modelo com um modelo do {name}.",
    "Which AI service writes the messages. Tap to choose from the list. Needs a {provider} API key in llamafone.cfg. After switching, set Model to a {name} model.":
        "Qual serviço de IA escreve as mensagens. Toque para escolher na lista. Precisa de uma chave de API do {provider} no llamafone.cfg. Depois de trocar, defina o Modelo com um modelo do {name}.",
    "Which AI service writes the messages. Tap to choose from the list. Needs an {provider} API key in llamafone.cfg. After switching, set Model to a {name} model.":
        "Qual serviço de IA escreve as mensagens. Toque para escolher na lista. Precisa de uma chave de API do {provider} no llamafone.cfg. Depois de trocar, defina o Modelo com um modelo do {name}.",
    "Server address": "Endereço do servidor",
    "Server address: {address}": "Endereço do servidor: {address}",
    "Where {provider} is running on your PC. Only change this if you set up a different address. Tap to change.":
        "Onde o {provider} está rodando no seu PC. Só mude se você configurou outro endereço. Toque para mudar.",
    "Where {provider} is running, like http://localhost:11434 (Ollama) or http://localhost:1234 (LM Studio).":
        "Onde o {provider} está rodando, como http://localhost:11434 (Ollama) ou http://localhost:1234 (LM Studio).",
    "Model": "Modelo",
    "Model: {model}": "Modelo: {model}",
    "The AI model that writes your sims' messages. Tap to type a different one.": "O modelo de IA que escreve as mensagens dos seus Sims. Toque para digitar outro.",
    "Type the model name exactly as your provider lists it, then use Test connection to check it works.":
        "Digite o nome do modelo exatamente como aparece no provedor e use Testar conexão para ver se funciona.",
    "Thinking: {level}": "Raciocínio: {level}",
    "How hard Claude thinks before replying. {hint!} (Now using: {used!}.) Tap to change.":
        "Quanto o Claude pensa antes de responder. {hint} (Em uso agora: {used}.) Toque para mudar.",
    "model default": "padrão do modelo",
    "Recommended. Haiku 5.5 uses xhigh; other models use their default.": "Recomendado. O Haiku 5.5 usa xhigh; os outros modelos usam o próprio padrão.",
    "Fastest and cheapest, but more mix-ups (like who's new in town).": "O mais rápido e barato, mas com mais confusões (como quem é novo na cidade).",
    "Quick, with occasional mix-ups.": "Rápido, com confusões de vez em quando.",
    "A little slower, a little better.": "Um pouco mais lento, um pouco melhor.",
    "Most careful. On Haiku 5.5: texts ~8 sec, calls ~18 sec, about 1.5x the cost.":
        "O mais cuidadoso. No Haiku 5.5: mensagens em ~8 s, ligações em ~18 s, cerca de 1,5x o custo.",
    "Max tokens": "Máximo de tokens",
    "Max tokens: {n}": "Máximo de tokens: {n}",
    "The longest a reply can be (default 1024; a token is about 3/4 of a word). It doesn't make sims write more. "
    "Raise it if messages get cut off or come back empty, which happens most with local models and OpenRouter. Tap to change.":
        "O tamanho máximo de uma resposta (padrão 1024; um token é cerca de 3/4 de uma palavra). Isso não faz os Sims escreverem mais. "
        "Aumente se as mensagens vierem cortadas ou vazias, o que acontece mais com modelos locais e com o OpenRouter. Toque para mudar.",
    "A number. 1024 is plenty for most models; try 2048 or more if messages get cut off or come back empty.":
        "Um número. 1024 basta para a maioria dos modelos; tente 2048 ou mais se as mensagens vierem cortadas ou vazias.",
    "Language": "Idioma",
    "Language: {language}": "Idioma: {language}",
    "The language sims write in. Llamafone's menus follow it where there's a translation.":
        "O idioma em que os Sims escrevem. Os menus do Llamafone acompanham quando existe tradução.",
    "The language sims write in, like English, Spanish, or French. Llamafone's own menus are in English and Brazilian Portuguese.":
        "O idioma em que os Sims escrevem, como English, Spanish ou Portuguese. Os menus do Llamafone estão em inglês e português do Brasil.",
    "Test connection": "Testar conexão",
    "Sends a tiny test message with your current settings and tells you if it worked.":
        "Envia uma mensagem de teste bem curta com as configurações atuais e diz se funcionou.",
    "Testing {provider} / {model}...": "Testando {provider} / {model}...",
    "Connection test failed ({provider} / {model}): {error!*}": "O teste de conexão falhou ({provider} / {model}): {error}",
    "Connection OK. {model} replied: {text*}": "Conexão OK. {model} respondeu: {text}",
    "Choose a provider": "Escolha um provedor",
    "The AI service that writes the messages. After switching, set Model to one of its models. The API key in llamafone.cfg has to match (Ollama and LM Studio need none).":
        "O serviço de IA que escreve as mensagens. Depois de trocar, defina o Modelo com um dos modelos dele. A chave de API no llamafone.cfg tem que ser desse serviço (Ollama e LM Studio não precisam).",
    "Anthropic's Claude. Needs a Claude API key.": "O Claude, da Anthropic. Precisa de uma chave de API do Claude.",
    "OpenAI (GPT). Needs an OpenAI API key.": "OpenAI (GPT). Precisa de uma chave de API da OpenAI.",
    "Google Gemini. Needs a Gemini API key; has a free tier.": "Google Gemini. Precisa de uma chave de API do Gemini; tem um plano gratuito.",
    "Many AI services through one OpenRouter key.": "Vários serviços de IA com uma única chave do OpenRouter.",
    "Free, runs on your PC. Needs Ollama running.": "Gratuito, roda no seu PC. Precisa do Ollama aberto.",
    "Free, runs on your PC. Needs LM Studio's server on.": "Gratuito, roda no seu PC. Precisa do servidor do LM Studio ligado.",
    "Provider set to {name}. Now set Model to a {name} model, then use Test connection.":
        "Provedor definido: {name}. Agora defina o Modelo com um modelo do {name} e use Testar conexão.",
    "Provider set to {name}. Now set Model to an {name} model, then use Test connection.":
        "Provedor definido: {name}. Agora defina o Modelo com um modelo do {name} e use Testar conexão.",
    "Model set to {model}. Use Test connection to check it works.": "Modelo definido: {model}. Use Testar conexão para ver se funciona.",

    # --- Save notes and bios ---
    "Save notes": "Notas do save",
    "Free-form world context. Injected into every AI-generated call, text, story, and event in this save. Great for challenge rulesets, long-running narrative context, "
    "or house rules the AI should treat as universally binding.\n\n"
    "A quick tip: shorter and more specific tends to work better than longer and vaguer. Something like \"this save is a Victorian-era challenge; letters only\" gives the AI a clear anchor. "
    "Long or open-ended notes can produce unexpected results since this is the highest-priority instruction in every prompt.\n\nLeave blank to clear.":
        "Texto livre sobre o seu mundo. A IA vê isto em todas as ligações, mensagens, histórias e eventos deste save. Ótimo para regras de desafios, histórias longas "
        "ou regras da casa que a IA deve sempre seguir.\n\n"
        "Uma dica: textos curtos e específicos funcionam melhor do que longos e vagos. Algo como \"este save é um desafio na era vitoriana; só cartas\" dá à IA uma base clara. "
        "Notas longas ou muito abertas podem ter resultados inesperados, porque esta é a instrução mais importante em cada pedido.\n\nDeixe em branco para apagar.",
    "Sim bios": "Bios dos Sims",
    "Pick a sim to edit their bio. Sims with a bio set are marked [bio] and surface first. Bios apply anywhere the sim appears in a prompt.":
        "Escolha um Sim para editar a bio. Quem já tem bio aparece primeiro, com a marca [bio]. A bio vale sempre que o Sim aparece para a IA.",
    "No sims to write bios for. Meet some sims first, then come back.": "Nenhum Sim para escrever uma bio. Conheça alguns Sims primeiro e volte aqui.",
    "{name} bio": "Bio de {name}",
    "Character notes for {name}. Backstory, motivations, secrets, quirks — anything you want the AI to know about who {name} really is. "
    "Shapes their voice wherever they show up in a prompt. Distinct from any Llamadate profile bio.\n\n"
    "A quick tip: a few sentences tend to work better than a full page. This bio is emphasized in every prompt involving {name}, so a long one can crowd out other context. "
    "Focus on the most distinctive traits or the hidden truths that shape how they act.\n\nLeave blank to clear.":
        "Notas sobre {name}. História, motivações, segredos, manias: tudo o que você quer que a IA saiba sobre quem {name} realmente é. "
        "Influencia o jeito de falar sempre que {name} aparece. É diferente da bio do perfil no Llamadate.\n\n"
        "Uma dica: algumas frases funcionam melhor do que uma página inteira. Esta bio tem destaque em todos os pedidos com {name}, então um texto longo pode tirar espaço de outras informações. "
        "Foque nos traços mais marcantes ou nas verdades escondidas que explicam suas atitudes.\n\nDeixe em branco para apagar.",

    # --- Llamadate ---
    "Llamadate — {name}": "Llamadate — {name}",
    "Turn Llamadate on to start getting messages from local singles {name} hasn't met -- each text explains how they got the number. Filters below narrow the pool.":
        "Ligue o Llamadate para receber mensagens de solteiros da região que {name} ainda não conhece. Cada mensagem explica como conseguiram o número. Os filtros abaixo reduzem as opções.",
    "Llamadate: {value!}": "Llamadate: {value}",
    "When on, {name} occasionally receives a first-time text from an unmet sim. Off by default.":
        "Ligado: de vez em quando {name} recebe a primeira mensagem de um Sim que ainda não conhece. Vem desligado.",
    "Interested in: {value!}": "Interesse em: {value}",
    "Filter your dating pool by gender.": "Filtre as opções por gênero.",
    "Anyone": "Qualquer pessoa",
    "Men": "Homens",
    "Women": "Mulheres",
    "Age range: {value!}": "Faixa de idade: {value}",
    "Filter your dating pool by age. Auto uses the default rule (teens match teens; adults match within one age tier of their own).":
        "Filtre as opções por idade. Automático usa a regra padrão (adolescentes com adolescentes; adultos com faixas próximas da sua).",
    "Auto (same age tier)": "Automático (mesma faixa de idade)",
    "Teen only": "Só adolescentes",
    "Young Adult only": "Só jovens adultos",
    "Adult only": "Só adultos",
    "Elder only": "Só idosos",
    "Any adult age": "Qualquer idade adulta",
    "Your bio: {bio}": "Sua bio: {bio}",
    "Your bio: (not set)": "Sua bio: (não definida)",
    "Write {name}'s Llamadate bio. This gets sent along with every intro you send, so your matches see who they're talking to. Tap to edit.":
        "Escreva a bio de {name} no Llamadate. Ela vai junto com cada apresentação que você envia, para a outra pessoa saber com quem está falando. Toque para editar.",
    "{name}'s Llamadate bio": "Bio de {name} no Llamadate",
    "Write a bio for {name}'s Llamadate profile. Matches you message will see this alongside your first text, so make it a good pitch. Leave blank to clear.":
        "Escreva uma bio para o perfil de {name} no Llamadate. Quem receber sua primeira mensagem também vê a bio, então capriche. Deixe em branco para apagar.",
    "Frequency: {value!}": "Frequência: {value}",
    "How often Llamadate texts arrive. Global setting -- Off silences the feature even for opted-in sims.":
        "Com que frequência chegam mensagens do Llamadate. Vale para todos: Desligado silencia até os Sims que ativaram.",
    "No eligible sims available to introduce yourself to. This usually means either the world has no unmet sims matching your CAS romantic preferences, "
    "or your active sim doesn't have romantic preferences set. Set them in Change Sim and try again.":
        "Nenhum Sim disponível para você se apresentar. Em geral, isso quer dizer que não há Sims desconhecidos que combinem com as preferências românticas do CAS, "
        "ou que o seu Sim ativo não tem preferências românticas definidas. Defina em Mudar Sim e tente de novo.",
    "Swipe through your feed. Someone catching your eye? Tap to peek at their profile before you slide into their DMs.":
        "Dê uma olhada no seu feed. Alguém chamou sua atenção? Toque para espiar o perfil antes de puxar papo.",
    "(no bio yet -- their profile is pretty sparse.)": "(ainda sem bio: o perfil está bem vazio.)",

    # --- Manage contacts ---
    "Manage contacts": "Gerenciar contatos",
    "Preferences here apply only to {name!}. Contacts with an existing state or note are marked in brackets.":
        "Estas preferências valem só para {name}. Contatos que já têm um estado ou uma nota aparecem marcados entre colchetes.",
    "no state": "nenhum",
    "muted": "silenciado",
    "paused": "dando um tempo",
    "priority": "favorito",
    "Preferences: {from} -> {to}": "Preferências: {from} -> {to}",
    "Contact: {name}": "Contato: {name}",
    "Current state: {value!}": "Estado atual: {value}",
    "State set: {when!}": "Estado definido: {when}",
    "Note: {text}": "Nota: {text}",
    "Mute": "Silenciar",
    "No auto-calls or auto-texts from them.": "Esse Sim não liga nem manda mensagem por conta própria.",
    "Ask for space": "Dar um tempo",
    "5x fewer auto-events. AI knows you asked for space.": "5x menos contatos automáticos. A IA sabe que você pediu um tempo.",
    "Favorite": "Favoritar",
    "2x more auto-events. AI treats them warmly.": "2x mais contatos automáticos. A IA trata com mais carinho.",
    "Clear state": "Limpar estado",
    "Back to normal (keeps any freeform note).": "Volta ao normal (mantém a nota, se houver).",
    "Edit note...": "Editar nota...",
    "Freeform text about this contact, surfaced in AI prompts.": "Texto livre sobre este contato, que a IA leva em conta.",
    "Core memories...": "Memórias marcantes...",
    "The big moments they share. View, edit, pin, remove, or write one.": "Os grandes momentos que viveram juntos. Veja, edite, fixe, remova ou escreva uma.",
    "Wipe all preferences": "Apagar todas as preferências",
    "Remove state AND note. Full reset for this contact.": "Remove o estado E a nota. Zera tudo deste contato.",
    "{who}: muted.": "{who}: silenciado.",
    "{who}: paused.": "{who}: dando um tempo.",
    "{who}: priority.": "{who}: favorito.",
    "Cleared state for {who} (note preserved).": "Estado de {who} limpo (a nota foi mantida).",
    "Wiped all preferences for {who}.": "Todas as preferências de {who} foram apagadas.",
    "Note about {name}": "Nota sobre {name}",
    "For {name}'s view only.": "Só vale para {name}.",
    "Freeform text about this contact -- surfaced in AI prompts as context. E.g. 'kid's teacher', 'asked for space after breakup', 'coworker on the marketing team'. Clear the text to remove.":
        "Texto livre sobre este contato, que a IA leva em conta. Por exemplo: 'dá aula para o filho', 'pediu um tempo depois do término', 'colega do marketing'. Apague o texto para remover.",
    "Note saved: {who}.": "Nota salva: {who}.",
    "Note cleared: {who}.": "Nota apagada: {who}.",

    # --- Core memories ---
    "Core memories": "Memórias marcantes",
    "Core memory": "Memória marcante",
    "New core memory": "Nova memória marcante",
    "Edit core memory": "Editar memória marcante",
    "Write a new one...": "Escrever uma nova...",
    "Something {a} and {b} will always remember.": "Algo que {a} e {b} vão lembrar para sempre.",
    "Pinned": "Fixada",
    "Pin": "Fixar",
    "Unpin": "Desafixar",
    "Edit...": "Editar...",
    "Change the wording.": "Mude o texto.",
    "Pinned memories come first when there are too many to include.": "As memórias fixadas vêm primeiro quando há muitas.",
    "Remove": "Remover",
    "They forget it, and it won't be added again.": "Eles esquecem, e ela não será adicionada de novo.",
    "{a} and {b} never forget these. They shape how the two talk, but sims only bring one up now and then. "
    "The AI sees weddings, births, deaths, and trips, plus up to {n} others, pinned ones first.":
        "{a} e {b} nunca esquecem estas memórias. Elas influenciam as conversas dos dois, mas os Sims só tocam no assunto de vez em quando. "
        "A IA vê casamentos, nascimentos, mortes e viagens, e até {n} outras, começando pelas fixadas.",
    "Core memories are turned off in Settings > Texts & replies, so the AI doesn't see these.":
        "As memórias marcantes estão desligadas em Configurações > Mensagens e respostas, então a IA não vê estas.",
    "Everyone on the trip remembers it, so changes apply to all of them.": "Todos que foram na viagem se lembram dela, então as mudanças valem para todos.",
    "{who} remembers this too, so changes apply to them as well.": "{who} também se lembra disto, então as mudanças valem para os outros também.",
    "{who} remember this too, so changes apply to them as well.": "{who} também se lembram disto, então as mudanças valem para os outros também.",
    "One sentence, with names. For example: \"Apollo walked Francesca down the aisle.\"":
        "Uma frase, com nomes. Por exemplo: \"Apollo levou Francesca até o altar.\"",
    "Llamafone remembered 1 big moment from this save. See them in Llamafone > Settings > Manage contacts.":
        "O Llamafone se lembrou de 1 grande momento deste save. Veja em Llamafone > Configurações > Gerenciar contatos.",
    "Llamafone remembered {n} big moments from this save. See them in Llamafone > Settings > Manage contacts.":
        "O Llamafone se lembrou de {n} grandes momentos deste save. Veja em Llamafone > Configurações > Gerenciar contatos.",
    "Couldn't read this save's core memories (CoreMemories.json). Nothing was changed.":
        "Não foi possível ler as memórias marcantes deste save (CoreMemories.json). Nada foi alterado.",
    "Couldn't open core memories. Please try again.": "Não foi possível abrir as memórias marcantes. Tente de novo.",
    "Couldn't save that change. Please try again.": "Não foi possível salvar essa mudança. Tente de novo.",
    "Couldn't open the text box. Please try again.": "Não foi possível abrir a caixa de texto. Tente de novo.",
    # The memories Llamafone writes itself
    "{a} and {b} got married.": "{a} e {b} se casaram.",
    "{a} and {b}'s marriage ended.": "O casamento de {a} e {b} acabou.",
    "{name} had a baby.": "{name} teve um bebê.",
    "{name} had a baby, {baby}.": "{name} teve um bebê, {baby}.",
    "{a} and {b} had a baby.": "{a} e {b} tiveram um bebê.",
    "{a} and {b} had a baby, {baby}.": "{a} e {b} tiveram um bebê, {baby}.",
    "{names!} was there.": "Também estava lá: {names}.",
    "{names!} were there.": "Também estavam lá: {names}.",
    "{name} passed away.": "{name} faleceu.",
    "{names!} went on a vacation together to {place!}.": "{names} viajaram de férias para {place}.",
    "{names!} went on a getaway together to {place!}.": "{names} fizeram uma viagem para {place}.",
    "{world} (staying at {lot})": "{world} (hospedagem: {lot})",
    "somewhere away from home": "um lugar longe de casa",
    "{b} saved {a}'s life.": "{b} salvou a vida de {a}.",
    "{a} and {b} comforted each other after a death.": "{a} e {b} se consolaram depois de uma morte.",
    "{a} learned to trust {b} again.": "{a} voltou a confiar em {b}.",
    "{a} and {b} came away feeling close to each other.": "{a} e {b} se sentiram mais próximos.",
    "{a} came away feeling close to {b}.": "{a} sentiu mais proximidade com {b}.",
    "{a} came away adoring {b}.": "{a} passou a adorar {b}.",
    "Both of them were {mood!}.": "O clima entre os dois era de {mood}.",
    "All of them were {mood!}.": "O clima entre todos era de {mood}.",
    "happy": "felicidade",
    "playful": "brincadeira",
    "flirty": "flerte",
    "inspired": "inspiração",
    "energized": "energia",
    "confident": "confiança",
    "at home": "em casa",
    "at {name}'s place": "na casa de {name}",
    "at {lot} in {world}": "em {lot}, {world}",
    "at {lot}": "em {lot}",
    "in {world}": "em {world}",
    "morning": "manhã",
    "afternoon": "tarde",
    "evening": "noite",
    "night": "noite",

    # --- Photos ---
    "{name}'s photos": "Fotos de {name}",
    "Picture for {name}": "Foto para {name}",
    "Selfie": "Selfie",
    "Selfie with {who!}": "Selfie com {who}",
    "Photo of {who!}": "Foto de {who}",
    "New photos": "Fotos novas",
    "They all stay in the inventory.": "Todas continuam no inventário.",
    "Pick one to text or post on Llamagram. They all stay in the inventory.": "Escolha uma para mandar por mensagem ou postar no Llamagram. Todas continuam no inventário.",
    "Showing the newest {n} of {total}.": "Mostrando as {n} mais novas de {total}.",
    "Take a selfie": "Tirar uma selfie",
    "Take a photo": "Tirar uma foto",
    "Then add a message for {name}.": "Depois, escreva uma mensagem para {name}.",
    "Then text it or post it.": "Depois, mande por mensagem ou poste.",
    "To {name}: {photo}": "Para {name}: {photo}",
    "Text it": "Mandar por mensagem",
    "Post to friends": "Postar para amigos",
    "Post publicly": "Postar em público",
    "{name} can't open the camera from here right now. Use the phone's own camera. You can text or post the photo as soon as you've taken it.":
        "{name} não consegue abrir a câmera daqui agora. Use a câmera do próprio telefone. Você pode mandar ou postar a foto assim que tirar.",
    "{name} can't get texts right now. The photo stays in the inventory.": "{name} não pode receber mensagens agora. A foto continua no inventário.",
    "{name}'s photo is ready to go. It sends by itself the next time you save the game.": "A foto de {name} está pronta. Ela será enviada sozinha na próxima vez que você salvar o jogo.",
    "Something went wrong with that photo. The details are in Llamafone_Log.txt.": "Algo deu errado com essa foto. Os detalhes estão no Llamafone_Log.txt.",
    "A photo that was waiting for a save couldn't be texted.": "Uma foto que esperava você salvar não pôde ser enviada.",
    "A photo that was waiting for a save couldn't be posted.": "Uma foto que esperava você salvar não pôde ser postada.",
    "A photo that was waiting for a save couldn't be texted. You had written: \"{text*}\"": "Uma foto que esperava você salvar não pôde ser enviada. Você tinha escrito: \"{text}\"",
    "A photo that was waiting for a save couldn't be posted. You had written: \"{text*}\"": "Uma foto que esperava você salvar não pôde ser postada. Você tinha escrito: \"{text}\"",
    "{model} can't look at pictures, so the photo wasn't sent. Pick a model that can see images (Llamafone > Settings > AI settings), then try again from Llamafone > Photos.":
        "{model} não consegue ver imagens, então a foto não foi enviada. Escolha um modelo que veja imagens (Llamafone > Configurações > Configurações de IA) e tente de novo em Llamafone > Fotos.",

    # --- Llamagram ---
    "Llamagram Notifications": "Notificações do Llamagram",
    "Llamagram is turned off (social_enabled in llamafone.cfg).": "O Llamagram está desligado (social_enabled no llamafone.cfg).",
    "The post wasn't saved. {why!*}": "O post não foi salvo. {why}",
    "Posted to your {n} followers. Comments, if anyone has something to say, will show up over the next little while and in Llamafone > Llamagram Notifications.":
        "Postado para os seus {n} seguidores. Os comentários, se alguém tiver algo a dizer, vão aparecer daqui a pouco e em Llamafone > Notificações do Llamagram.",
    "Posted for your friends. Comments, if anyone has something to say, will show up over the next little while and in Llamafone > Llamagram Notifications.":
        "Postado para os seus amigos. Os comentários, se alguém tiver algo a dizer, vão aparecer daqui a pouco e em Llamafone > Notificações do Llamagram.",
    "New Llamagram post as {name}": "Novo post no Llamagram como {name}",
    "Who can see {name}'s post?": "Quem pode ver o post de {name}?",
    "Friends": "Amigos",
    "People your sim knows.": "Pessoas que o seu Sim conhece.",
    "Public": "Público",
    "Anyone in the world, including sims you've never met.": "Qualquer pessoa do mundo, até Sims que você nunca conheceu.",
    "Couldn't open the post box. Use llama.post <text> in the cheat console.": "Não foi possível abrir a caixa de post. Use llama.post <texto> no console de trapaças.",
    "{author} posted · on {name}'s feed": "Post de {author} · no feed de {name}",
    "Comment as {name}": "Comentar como {name}",
    "Reply as {name}": "Responder como {name}",
    "Scroll past": "Passar direto",
    "{name}: comment on {author}'s post": "{name}: comentar no post de {author}",
    "{name}: reply to {author}": "{name}: responder para {author}",
    "New: {what!}": "Novo: {what}",
    "{author} posted (on {whose!} feed)": "Post de {author} (no feed {whose})",
    "{who!} replied to {whose!} comment": "{who} respondeu ao comentário {whose}",
    "{who!} commented on {whose!} post": "{who} comentou no post {whose}",
    "your": "seu",
    "{name}'s": "de {name}",
    "{name}'s post": "Post de {name}",
    "{name}'s latest post: {stats}": "Último post de {name}: {stats}",
    "{name}: {n} followers. {new!}": "{name}: {n} seguidores. {new}",
    "{name}: {n} followers, {stars}-star celebrity. {new!}": "{name}: {n} seguidores, celebridade {stars} estrelas. {new}",
    "{n} new.": "Novas: {n}.",
    "No new notifications.": "Nenhuma notificação nova.",
    "Nothing yet. Post something from Llamafone > Llamagram Post, or wait for your friends to post.":
        "Nada ainda. Poste algo em Llamafone > Postar no Llamagram ou espere seus amigos postarem.",
    "Top comments:": "Principais comentários:",
    "public": "público",
    "friends only": "só amigos",
    "so far": "até agora",
    "{n} view": "{n} visualização",
    "{n} views": "{n} visualizações",
    "{n} like": "{n} curtida",
    "{n} likes": "{n} curtidas",
    "{n} comment": "{n} comentário",
    "{n} comments": "{n} comentários",
    "{n} followers": "{n} seguidores",
    "{likes} likes, {comments} comments so far": "{likes} curtidas, {comments} comentários até agora",
    "Llamagram: new comment on your post": "Llamagram: novo comentário no seu post",
    "Llamagram: {n} new comments on your post": "Llamagram: {n} novos comentários no seu post",
    "Llamagram: {name} replied to your comment": "Llamagram: {name} respondeu ao seu comentário",
    "While you were away, 1 new comment landed on 1 of your post. They're in Llamagram Notifications.":
        "Enquanto você estava fora, chegou 1 comentário novo em 1 post seu. Veja nas Notificações do Llamagram.",
    "While you were away, {n} new comments landed on 1 of your post. They're in Llamagram Notifications.":
        "Enquanto você estava fora, chegaram {n} comentários novos em 1 post seu. Veja nas Notificações do Llamagram.",
    "While you were away, {n} new comments landed on {posts} of your posts. They're in Llamagram Notifications.":
        "Enquanto você estava fora, chegaram {n} comentários novos em {posts} posts seus. Veja nas Notificações do Llamagram.",
    "Your post went viral!": "Seu post viralizou!",
    "People liked your post.": "As pessoas gostaram do seu post.",
    "Your post got a little attention.": "Seu post recebeu um pouco de atenção.",
    "Your post got backlash.": "Seu post foi mal recebido.",
    "Your post is a SCANDAL. It's everywhere, and people are furious.": "Seu post é um ESCÂNDALO. Está em todo lugar, e as pessoas estão furiosas.",
    "Your post is BLOWING UP. It's spreading way beyond your followers!": "Seu post está BOMBANDO. Está indo muito além dos seus seguidores!",
    "{change} followers ({total} total).": "{change} seguidores ({total} no total).",
    "{n} followers.": "{n} seguidores.",
    "{n} followers and climbing fast.": "{n} seguidores, e subindo rápido.",
    "You passed {n} followers!": "Você passou de {n} seguidores!",
    "Your fame went up.": "Sua fama aumentou.",
    "Your fame took a small hit.": "Sua fama caiu um pouco.",
    "Comments on {name}'s post are delayed. {why!}. Trying again in a couple of minutes.":
        "Os comentários no post de {name} vão demorar. {why}. Vou tentar de novo em alguns minutos.",
    "Couldn't load comments on {name}'s post ({why!}). They'll come in next time you load this save. If this keeps happening, try a different model in llamafone.cfg.":
        "Não foi possível carregar os comentários no post de {name} ({why}). Eles chegam na próxima vez que você carregar este save. Se continuar acontecendo, tente outro modelo no llamafone.cfg.",
    "The AI model you picked can't look at pictures": "O modelo de IA que você escolheu não consegue ver imagens",
    "The AI says it's too busy right now": "A IA diz que está ocupada demais agora",
    "The AI took too long to answer": "A IA demorou demais para responder",
    "The AI sent back an empty reply": "A IA devolveu uma resposta vazia",
    "The AI returned an error: {error}": "A IA devolveu um erro: {error}",
    "{provider} says it's too busy right now": "{provider} diz que está com muita demanda agora",
    "{provider} took too long to answer": "{provider} demorou demais para responder",
    "{provider} sent back an empty reply": "{provider} devolveu uma resposta vazia",
    "{provider} returned an error: {error}": "{provider} devolveu um erro: {error}",

    # --- Errors from the AI service ---
    "No API key configured. Edit llamafone.cfg in your Mods folder.": "Nenhuma chave de API configurada. Edite o llamafone.cfg na sua pasta Mods.",
    "Request timed out after {n}s.": "O pedido passou do tempo limite de {n}s.",
    "Network error: {error*}": "Erro de rede: {error}",
    "Unexpected error: {error*}": "Erro inesperado: {error}",
    "API error: {error*}": "Erro da API: {error}",
    "Invalid response from API: {text*}": "Resposta inválida da API: {text}",
    "Invalid response from Ollama: {text*}": "Resposta inválida do Ollama: {text}",
    "Invalid response from LM Studio: {text*}": "Resposta inválida do LM Studio: {text}",
    "Ollama error: {error*}": "Erro do Ollama: {error}",
    "LM Studio: {error!*}": "LM Studio: {error}",
    "Unknown provider '{name}'. Set provider to claude/openai/gemini/openrouter/ollama/lmstudio in llamafone.cfg.":
        "Provedor desconhecido: '{name}'. Defina provider como claude/openai/gemini/openrouter/ollama/lmstudio no llamafone.cfg.",
    "The AI sent back an empty reply. Try again, raise Max tokens (Llamafone > Settings > AI settings), or try a different model.":
        "A IA devolveu uma resposta vazia. Tente de novo, aumente o Máximo de tokens (Llamafone > Configurações > Configurações de IA) ou tente outro modelo.",
    "Claude declined to write this reply.": "O Claude não quis escrever esta resposta.",
    "OpenAI declined to write this reply.": "A OpenAI não quis escrever esta resposta.",
    "Gemini blocked the response for safety.": "O Gemini bloqueou a resposta por segurança.",
    "Claude ran out of room before writing the message. Raise Max tokens in Llamafone Settings > AI settings (e.g. 2048).":
        "O Claude ficou sem espaço antes de escrever a mensagem. Aumente o Máximo de tokens em Configurações do Llamafone > Configurações de IA (por exemplo, 2048).",
    "OpenAI ran out of room before writing the message (likely spent it thinking). Raise Max tokens in Llamafone Settings > AI settings (e.g. 2048), "
    "or use a model that doesn't reason, like gpt-4o-mini.":
        "A OpenAI ficou sem espaço antes de escrever a mensagem (deve ter gastado tudo pensando). Aumente o Máximo de tokens em Configurações do Llamafone > Configurações de IA (por exemplo, 2048) "
        "ou use um modelo que não raciocina, como o gpt-4o-mini.",
    "Gemini hit maxOutputTokens before producing any visible text (likely spent the whole budget on internal reasoning). "
    "Raise Max tokens in Llamafone Settings > AI settings (e.g. 2048), or use a different Gemini model.":
        "O Gemini chegou ao limite antes de escrever qualquer texto (deve ter gastado tudo pensando). "
        "Aumente o Máximo de tokens em Configurações do Llamafone > Configurações de IA (por exemplo, 2048) ou use outro modelo do Gemini.",
    "Empty response from Claude (stop reason: {reason}).": "Resposta vazia do Claude (motivo: {reason}).",
    "Empty response from OpenAI.": "Resposta vazia da OpenAI.",
    "Empty response from OpenRouter.": "Resposta vazia do OpenRouter.",
    "Empty response from Gemini.": "Resposta vazia do Gemini.",
    "Empty response from Ollama.": "Resposta vazia do Ollama.",
    "Empty response from LM Studio.": "Resposta vazia do LM Studio.",
    "The model spent its whole reply 'thinking' and wrote no message. Use a non-reasoning model, or turn thinking off for this model.":
        "O modelo gastou a resposta inteira 'pensando' e não escreveu a mensagem. Use um modelo que não raciocina ou desligue o raciocínio deste modelo.",
    "The model spent its whole reply 'thinking' and wrote no message. Use a non-reasoning model, or turn thinking off for this model. "
    "(LM Studio: pick a model without reasoning, or lower its reasoning setting.)":
        "O modelo gastou a resposta inteira 'pensando' e não escreveu a mensagem. Use um modelo que não raciocina ou desligue o raciocínio deste modelo. "
        "(LM Studio: escolha um modelo sem raciocínio ou diminua a configuração de raciocínio.)",
    "The conversation is longer than the model's context length. In LM Studio, reload the model with Context Length set to 16384 (12288 at the very least).":
        "A conversa é maior do que o contexto do modelo. No LM Studio, recarregue o modelo com Context Length em 16384 (no mínimo 12288).",
    "No model is loaded. Load one in LM Studio, or set Model (Llamafone Settings > AI settings) to a loaded model's name (llama.testconnection lists them).":
        "Nenhum modelo está carregado. Carregue um no LM Studio ou defina o Modelo (Configurações do Llamafone > Configurações de IA) com o nome de um modelo carregado (llama.testconnection mostra a lista).",
    "the server returned an error with no message.": "o servidor devolveu um erro sem mensagem.",
    "{provider} no longer offers the model \"{model}\" (it was retired, or the name is misspelled). Change Model to a current one, like {suggested}: "
    "Llamafone Settings > AI settings, or model in llamafone.cfg and then llama.reload in the cheat console.":
        "{provider} não oferece mais o modelo \"{model}\" (foi aposentado ou o nome está errado). Troque o Modelo por um atual, como {suggested}: "
        "Configurações do Llamafone > Configurações de IA, ou model no llamafone.cfg e depois llama.reload no console de trapaças.",
    "{provider} is too busy right now (a problem on {company}'s side, not Llamafone). Try again in a minute. If it keeps happening, switch to a different model in llamafone.cfg.":
        "{provider} está com muita demanda agora (um problema do lado de {company}, não do Llamafone). Tente de novo em um minuto. Se continuar, troque de modelo no llamafone.cfg.",
    "{provider} took too long to answer and Llamafone gave up after 60 seconds. Try again in a minute. If it keeps happening, switch to a different model in llamafone.cfg.":
        "{provider} demorou demais para responder, e o Llamafone desistiu depois de 60 segundos. Tente de novo em um minuto. Se continuar, troque de modelo no llamafone.cfg.",
    "Can't reach Ollama at {address}. {why!*}": "Não foi possível falar com o Ollama em {address}. {why}",
    "Can't reach LM Studio at {address}. {why!*}": "Não foi possível falar com o LM Studio em {address}. {why}",
    "Is Ollama running? On Windows, look for the llama icon in your system tray (bottom-right, click the ^). If it's not there, open Ollama from the Start menu and "
    "wait ~10 seconds for it to start, then try again. You can also verify by running `ollama list` in Command Prompt -- if that command fails, Ollama isn't installed or isn't on your PATH.":
        "O Ollama está aberto? No Windows, procure o ícone da lhama na bandeja do sistema (canto inferior direito, clique no ^). Se não estiver lá, abra o Ollama pelo menu Iniciar, "
        "espere uns 10 segundos e tente de novo. Você também pode rodar `ollama list` no Prompt de Comando: se falhar, o Ollama não está instalado ou não está no PATH.",
    "The hostname in ollama_endpoint (in llamafone.cfg) couldn't be resolved. Default should be http://localhost:11434 -- check your config.":
        "O endereço em ollama_endpoint (no llamafone.cfg) não foi encontrado. O padrão é http://localhost:11434; confira sua configuração.",
    "The request timed out. Ollama may be busy loading a large model, or running without a graphics card, which is slow for long prompts. "
    "Try again in a moment; if it keeps timing out, try a smaller model (e.g. llama3.2:3b).":
        "O pedido demorou demais. O Ollama pode estar carregando um modelo grande ou rodando sem placa de vídeo, o que é lento com textos longos. "
        "Tente de novo daqui a pouco; se continuar, tente um modelo menor (por exemplo, llama3.2:3b).",
    "Is LM Studio's server running? Open LM Studio, go to the Developer tab, and switch the server on (Status: Running). "
    "The address it shows should match lmstudio_endpoint in llamafone.cfg (default http://localhost:1234).":
        "O servidor do LM Studio está ligado? Abra o LM Studio, vá na aba Developer e ligue o servidor (Status: Running). "
        "O endereço mostrado deve ser igual ao lmstudio_endpoint no llamafone.cfg (padrão: http://localhost:1234).",
    "The address in lmstudio_endpoint (in llamafone.cfg) couldn't be resolved. Default should be http://localhost:1234.":
        "O endereço em lmstudio_endpoint (no llamafone.cfg) não foi encontrado. O padrão é http://localhost:1234.",
    "The request timed out. Without a graphics card, long prompts can be very slow; try a smaller model.":
        "O pedido demorou demais. Sem placa de vídeo, textos longos podem ser muito lentos; tente um modelo menor.",
    "{why!} (curl exit code {code})": "{why} (código {code} do curl)",
    "couldn't resolve host (DNS lookup failed).": "o endereço não foi encontrado (falha de DNS).",
    "connection refused -- the server isn't listening on that port.": "conexão recusada: o servidor não está atendendo nessa porta.",
    "timed out.": "o tempo limite acabou.",
    "SSL/TLS handshake failed.": "falha na conexão segura (SSL/TLS).",
    "server sent an empty response.": "o servidor devolveu uma resposta vazia.",
    "connection reset.": "a conexão foi interrompida.",
    "SSL certificate could not be verified.": "o certificado SSL não pôde ser verificado.",
    "SSL certificate file missing.": "o arquivo de certificado SSL não foi encontrado.",
}

# The activities in core memories (moments.py): (they did it together,
# a grown-up took {k}). {where} is " at home" and so on, or nothing.
_ACTIVITIES = (
    ("went fishing together", "foram pescar", "took {k!} fishing", "levou {k} para pescar"),
    ("sat around a fire together", "se reuniram em volta da fogueira", "sat around a fire with {k!}", "ficou em volta da fogueira com {k}"),
    ("watched the stars together", "observaram as estrelas", "took {k!} stargazing", "levou {k} para ver as estrelas"),
    ("watched the clouds together", "observaram as nuvens", "watched the clouds with {k!}", "observou as nuvens com {k}"),
    ("went sledding together", "foram andar de trenó", "took {k!} sledding", "levou {k} para andar de trenó"),
    ("hit the slopes together", "desceram as pistas de neve", "took {k!} to the slopes", "levou {k} para as pistas de neve"),
    ("went skating together", "foram patinar", "took {k!} skating", "levou {k} para patinar"),
    ("built a snowpal together", "fizeram um boneco de neve", "built a snowpal with {k!}", "fez um boneco de neve com {k}"),
    ("had a snowball fight", "fizeram uma guerra de bolas de neve", "had a snowball fight with {k!}", "fez uma guerra de bolas de neve com {k}"),
    ("had a water balloon fight", "fizeram uma guerra de balões de água", "had a water balloon fight with {k!}", "fez uma guerra de balões de água com {k}"),
    ("went swimming together", "foram nadar", "took {k!} swimming", "levou {k} para nadar"),
    ("played in the treehouse together", "brincaram na casa na árvore", "played in the treehouse with {k!}", "brincou na casa na árvore com {k}"),
    ("built a treehouse together", "construíram uma casa na árvore", "built a treehouse with {k!}", "construiu uma casa na árvore com {k}"),
    ("carved pumpkins together", "esculpiram abóboras", "carved pumpkins with {k!}", "esculpiu abóboras com {k}"),
    ("decorated the holiday tree together", "decoraram a árvore de fim de ano", "decorated the holiday tree with {k!}", "decorou a árvore de fim de ano com {k}"),
    ("built a sand sculpture together", "fizeram uma escultura de areia", "built a sand sculpture with {k!}", "fez uma escultura de areia com {k}"),
    ("watched fireworks together", "viram os fogos de artifício", "watched fireworks with {k!}", "viu os fogos de artifício com {k}"),
    ("rode the Ferris wheel together", "andaram na roda-gigante", "took {k!} on the Ferris wheel", "levou {k} na roda-gigante"),
    ("went hiking together", "foram fazer trilha", "took {k!} hiking", "levou {k} para fazer trilha"),
    ("played chess together", "jogaram xadrez", "played chess with {k!}", "jogou xadrez com {k}"),
    ("went bowling together", "foram jogar boliche", "took {k!} bowling", "levou {k} para jogar boliche"),
    ("played basketball together", "jogaram basquete", "played basketball with {k!}", "jogou basquete com {k}"),
    ("sang karaoke together", "cantaram no karaokê", "sang karaoke with {k!}", "cantou no karaokê com {k}"),
    ("danced together", "dançaram", "danced with {k!}", "dançou com {k}"),
    ("cooked together", "cozinharam", "cooked with {k!}", "cozinhou com {k}"),
    ("went horseback riding together", "foram andar a cavalo", "took {k!} horseback riding", "levou {k} para andar a cavalo"),
    ("went climbing together", "foram escalar", "took {k!} climbing", "levou {k} para escalar"),
    (None, None, "read {k!} a story", "leu uma história para {k}"),
    (None, None, "helped {k!} with homework", "ajudou {k} com a lição de casa"),
    (None, None, "taught {k!} to ride a bike", "ensinou {k} a andar de bicicleta"),
)
for _together, _juntos, _took, _levou in _ACTIVITIES:
    if _together:
        TEXT["{who!} " + _together + "{where!} one {part!}."] = "{who} " + _juntos + "{where} numa {part}."
    TEXT["{who!} " + _took + "{where!} one {part!}."] = "{who} " + _levou + "{where} numa {part}."
