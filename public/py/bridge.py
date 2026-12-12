"""Presentation/network adapter. All original game decisions remain in engine.py."""
import copy
import dataclasses
import json
import random
import engine as eng
import practice_bot

try:
    from js import osjaBridge as js
except ImportError:
    js = None

game = None
picks = {}
payments = {}
messages = [[], []]
mode = 'original'
practice = False
rematches = set()

SECRET_SUMMARIES = (
    'Deal 100 damage to a chosen character before taking ability damage.',
    'Deal 100 damage to a chosen character if you took no ability damage during the opposing turn.',
    'Heal a chosen character for 100 HP after taking ability damage.',
    'Heal a chosen character for 100 HP if you took no ability damage during the opposing turn.',
    'Summon a 50/50 monster after taking ability damage.',
    'Summon a 50/50 monster if you took no ability damage during the opposing turn.',
    'Prevent up to 150 modifiable damage from an opposing ability.',
    'Gain a random secret at the start of your turn.',
    'Prevent lethal damage from an opposing ability.',
    'Redirect opposing ability damage to a chosen character.',
)

EVENT_COPY = {
    'Attacke für zwei Züge nicht einsetzbar': ('Wachsames Auge · Ability locked', 'The targeted ability is temporarily locked.'),
    'Event - erhalte Schnell': ('Fast granted', 'Schnell grants the targeted ability Fast.'),
    'Event - entferne Schnell': ('Fast expired', 'Fast from Schnell has expired.'),
    'Event - Effekt von "Schneller" abgelaufen': ('Schneller expired', 'Fast and No damage from Schneller have expired.'),
    'Event - entferne Wut': ('Rage expired', 'Remove 10 temporary Rage.'),
    'Event - Zyklus des Lebens': ('Zyklus des Lebens · Revival', 'Revive a random monster from your graveyard. It loses Taunt.'),
    'Event - Zellteilung': ('Zellteilung · Copies summoned', 'Summon two copies of the sacrificed monster.'),
}

ZDL_TEXT = "Wenn eines deiner Monster ohne Spott stirbt und dein Friedhof nicht leer ist, belebe stattdessen ein zufälliges Monster aus deinem Friedhof wieder. Das wiederbelebte Monster verliert Spott; das sterbende Monster kommt nicht in den Friedhof."

ABILITY_TEXT_OVERRIDES = {
    'Zyklus des Lebens': ZDL_TEXT,
    'Schnell': "Verleihe einer Attacke eines befreundeten Charakters zu Beginn der nächsten Endphase bis zum Ende dieses Zuges Schnell.",
    'Schneller': "Verleihe einer Attacke eines befreundeten Charakters bis zum Ende dieses Zuges Schnell und Kein Schaden.",
}

def effect_copy(attack):
    if attack.name in ABILITY_TEXT_OVERRIDES:
        return attack.name, ABILITY_TEXT_OVERRIDES[attack.name]
    for number, secret in enumerate(eng.all_geheimnisse, 1):
        if attack.name == secret.attacke.name:
            return f'Secret {number}', SECRET_SUMMARIES[number - 1]
    if attack.name in (eng.Zauberkunstück_Teil1.name, eng.Zauberkunstück_Teil2.name, eng.Zauberkunstück_Teil3.name):
        return attack.name.replace('Zauberkunstück - Teil ', 'Zauberkunststück - Part '), 'Gain one of Secrets 1–7. Its current effect is known to the owner.'
    return EVENT_COPY.get(attack.name, (attack.name, attack.text))

SECRET_TARGET_NOTICE = 'Frage nach Zielen für '

def secret_target_attack(text):
    if not text.startswith(SECRET_TARGET_NOTICE):
        return None
    return next((secret.attacke for secret in eng.all_geheimnisse
                 if text.startswith(f'{SECRET_TARGET_NOTICE}{secret.attacke.name} (')), None)

def engine_message(text, secret_target=None):
    if text == 'Lobby ist bereits voll':
        return 'This room is full.'
    if text == 'Attacke nicht einsetzbar – kein Priority':
        return 'Wait for your priority.'
    if text.startswith('Attacke nicht einsetzbar'):
        return 'That ability is unavailable in this timing window.'
    if secret_target is not None:
        name, _ = effect_copy(secret_target)
        owner = text.removeprefix(f'{SECRET_TARGET_NOTICE}{secret_target.name} (')
        return f'Choosing targets for {name.lower()} ({owner}'
    if text.startswith(('Neu: ', 'Teil ')):
        for secret in eng.all_geheimnisse:
            name, description = effect_copy(secret.attacke)
            if text == 'Neu: ' + secret.attacke.name:
                return f'New {name.lower()} · {description}'
            part, sep, body = text.partition(': ')
            if part.startswith('Teil ') and sep and body == secret.attacke.text:
                return f'Part {part[5:]} · {name}. {description}'
    return text

def note(pid, text):
    messages[pid].append(str(text))
    messages[pid] = messages[pid][-100:]

def announce(text):
    for pid in (0,1): note(pid,text)

class Client:
    def __init__(self, pid):
        self.pid = pid
        self.targeting_split = False
        self.character_asks = 0
        self.original_friendly_ability_pid = None
        self.pending_secret_target = None
    async def message(self, text):
        attack = secret_target_attack(text)
        if attack is not None and any(attack.targets) and game is not None and game.priority == self.pid:
            name, description = effect_copy(attack)
            self.pending_secret_target = dict(name=name, description=description)
        note(self.pid, engine_message(text, attack))
    async def win(self): return True
    async def choose(self, kind, copy_targets=None, *, mind_control_targets=None, stack_targets=None):
        if js is None: raise RuntimeError('No selection client')
        state = snapshot(self.pid)
        if self.pending_secret_target is not None:
            state['target_secret'] = self.pending_secret_target
            self.pending_secret_target = None
        if copy_targets is not None:
            state['copy_targets'] = copy_targets
        if mind_control_targets is not None:
            state['mind_control_targets'] = mind_control_targets
        if stack_targets is not None:
            state['stack_targets'] = stack_targets
        result = await js.choose(self.pid,kind,json.dumps(state,ensure_ascii=False))
        if result is None: raise ValueError('Selection cancelled')
        value = json.loads(str(result))
        if isinstance(value, dict) and value.get('clock_timeout'):
            self.pending_secret_target = state.get('target_secret')
        return value
    async def getcharactertarget(self):
        if practice and self.pid == 1:
            return await self.bot_targets().getcharactertarget()
        optional = self.targeting_split and self.character_asks == 1 and mode == 'completed'
        self.character_asks += 1
        result = await self.choose('character-optional' if optional else 'character')
        if result is None: return None
        if isinstance(result, dict) and result.get('clock_timeout'):
            return None if optional else await self.bot_targets().getcharactertarget()
        return resolve_char(result)
    async def getatktarget(self, friendly_ability_pid=None, *, copy_owner=None, mind_control_targets=None):
        if friendly_ability_pid is None:
            friendly_ability_pid = self.original_friendly_ability_pid
            self.original_friendly_ability_pid = None
        if practice and self.pid == 1:
            return await self.bot_targets().getatktarget(friendly_ability_pid, copy_owner=copy_owner,
                                                         mind_control_targets=mind_control_targets)
        if mind_control_targets is not None:
            result = await self.choose('mind-control', mind_control_targets=[id(ab) for ab in mind_control_targets])
        elif copy_owner is None:
            kind = 'ability' if friendly_ability_pid is None else f'ability:{friendly_ability_pid}'
            result = await self.choose(kind)
        else:
            choices = [id(ability) for ability in copy_owner.stats.attacken
                       if eng.can_copy_alles(copy_owner, ability)]
            if not choices:
                raise ValueError('Choose an ability of the casting character without a limited-use or Super keyword.')
            result = await self.choose('copy-ability', choices)
        if isinstance(result, dict) and result.get('clock_timeout'):
            return await self.bot_targets().getatktarget(friendly_ability_pid, copy_owner=copy_owner, mind_control_targets=mind_control_targets)
        char = resolve_char(result['char'])
        if friendly_ability_pid is not None and char.spieler_id != friendly_ability_pid:
            raise ValueError('Choose one of the casting side’s abilities.')
        ab = next((a for a in char.stats.attacken if id(a)==int(result['ab_id'])),None)
        if ab is None: raise ValueError('That ability is no longer available.')
        if mind_control_targets is not None and not any(ability is ab for ability in mind_control_targets):
            raise ValueError('Choose an opposing ability other than Gedankenkontrolle.')
        if copy_owner is not None and (char is not copy_owner or not eng.can_copy_alles(copy_owner, ab)):
            raise ValueError('Choose one of the casting character’s abilities without a limited-use or Super keyword.')
        if char.spieler_id != self.pid and not char.is_monster and not any(item is ab for item in game.clients[self.pid].spieler.atk_known):
            raise ValueError('That ability is not revealed.')
        known = game.clients[1 - char.spieler_id].spieler.atk_known
        if not any(item is ab for item in known):
            known.append(ab)
        announce(game.clients[self.pid].spieler.name+' targets '+label(char)+' · '+ab.attacke.name+'.')
        return char,ab
    async def getstacktarget(self, allowed=None):
        if practice and self.pid == 1:
            return await self.bot_targets().getstacktarget(allowed)
        result = await self.choose('stack') if allowed is None else await self.choose('stack', stack_targets=allowed)
        if isinstance(result, dict) and result.get('clock_timeout'):
            return await self.bot_targets().getstacktarget(allowed)
        idx = int(result)
        if idx<0 or idx>=len(game.stack.attacken) or game.stack.attacken[idx].ausgeführt != 0:
            raise ValueError('Select an unresolved ability on the stack.')
        if allowed is not None and idx not in allowed:
            raise ValueError('Choose an eligible ability on the stack.')
        return idx

    def bot_targets(self):
        policy = practice_bot.TargetPolicy(game, self.pid)
        if self.pending_secret_target is not None:
            number = int(self.pending_secret_target['name'].removeprefix('Secret '))
            policy.secret = eng.all_geheimnisse[number - 1].attacke
            self.pending_secret_target = None
        return policy

def resolve_char(desc):
    pid = int(desc['pid'])
    if pid not in (0,1): raise ValueError('Invalid player')
    player=game.clients[pid].spieler
    if desc.get('kind')=='monster':
        idx=int(desc['index'])
        if idx<0 or idx>=len(player.monster): raise ValueError('That monster has left the arena.')
        return player.monster[idx]
    return player

def available(owner,ab):
    return practice_bot.can_play(game, owner, ab, eng)

def cooldown_cycles(owner,ab):
    """Remaining reuse cycles at the current slot, excluding priority and other play restrictions.

    One cycle equals two alternating player turns. The result changes with the
    character's slot state, exactly as the engine's last_used checks do.
    Wachsames Auge and Waffen weg! alter last_used, so their locks use this
    same calculation without maintaining an independent timer.
    """
    if game.phase != 2 or game.starting is None:
        return 0
    keys = set(ab.attacke.keywords) | set(ab.x_keywords)
    if any(k.category == 2 for k in keys):
        return 0
    last = game.turntime // 5 - ab.last_used // 5
    myturn = eng.is_my_turn(game,owner)
    first_slot = not owner.stats.atk_eingesetzt[0]
    required = 2 if first_slot or myturn else 0
    for key in keys:
        if key.category == 1:
            required = max(required, 2 * key.value + (not myturn) * (2 * first_slot - 1))
    return max(0, (required - last + 1) // 2)

def watch_lock_turns(owner, ab, keywords):
    if game.phase != 2 or game.starting is None:
        return 0
    own_turn = eng.is_my_turn(game, owner)
    first_slot = not owner.stats.atk_eingesetzt[0]
    elapsed = game.turntime // 5 - ab.last_used // 5
    watch_lock = 0
    if getattr(ab, 'watch_lock_stamp', None) == ab.last_used:
        can_play_off_turn = eng.Schnell in keywords and eng.nicht_Schnell not in keywords
        next_own_turn = int(not own_turn)
        earliest = (2 if own_turn or first_slot else 0) if can_play_off_turn else 2 - next_own_turn
        if elapsed < earliest:
            watch_lock = max(1, (3 - elapsed - next_own_turn) // 2)
    return watch_lock

def ability(owner,ab,own=False):
    keywords=set(ab.attacke.keywords)|set(ab.x_keywords)
    keys=list(dict.fromkeys(k.name for k in [*ab.attacke.keywords,*ab.x_keywords]))
    limits=[k.value for k in keywords if k.category==0]
    bonus=1 if any(a.attacke is eng.Zweite_Chance for a in owner.stats.attacken) else 0
    result = dict(ab_id=id(ab),name=ab.attacke.name,text=ABILITY_TEXT_OVERRIDES.get(ab.attacke.name, ab.attacke.text),keywords=keys,type=ab.attacke.type,
                targets=ab.attacke.targets,used=ab.n_used,limit=min(limits)+bonus if limits else None,
                cooldown=cooldown_cycles(owner,ab),watch_lock=watch_lock_turns(owner,ab,keywords),
                available=available(owner,ab))
    if ab.attacke.name in (eng.Zauberkunstück_Teil1.name, eng.Zauberkunstück_Teil2.name, eng.Zauberkunstück_Teil3.name):
        if own and game.phase == 2 and 0 <= ab.attacke.extra_info < 7:
            index = ab.attacke.extra_info
            result['secret_preview'] = dict(number=index+1, description=SECRET_SUMMARIES[index])
    else:
        result['extra_info'] = ab.attacke.extra_info
    return result

def creature_kind(attack, hp, spott):
    # Keep the same artwork mapping as scene.js, but use summon-time stats.
    if attack >= 50:
        return 'wolf'
    if hp % 50 == 10:
        return 'rabbit'
    if spott and hp == 50:
        return 'wall'
    if hp >= 150:
        return 'tree'
    return 'imp'

def monster_visual_kind(monster):
    if not getattr(monster, 'visual_kind', None):
        # Legacy checkpoints may not have artwork metadata yet.
        basic = next((ab for ab in monster.stats.attacken if ab.attacke.name == 'Schaden'), None)
        try:
            damage = int(basic.attacke.text.split()[0]) if basic else 0
        except (ValueError, IndexError):
            damage = 0
        monster.visual_kind = creature_kind(damage, monster.stats.maxLeben, monster.stats.spott)
    return monster.visual_kind

def install_monster_artwork(module):
    # Presentation-only wrapper: do not modify the submitted engine or its rules.
    original = module.monster
    if getattr(original, '_preserves_artwork', False):
        return
    def summon(lobby, owner, angriff, leben, spott=0):
        result = original(lobby, owner, angriff, leben, spott)
        monster = lobby.clients[owner.spieler_id].spieler.monster[-1]
        monster.visual_kind = creature_kind(angriff, leben, spott)
        return result
    summon._preserves_artwork = True
    module.monster = summon

def monster_name(monster):
    # Keep display names through deaths, revival, and host reconnects.
    if not hasattr(game, 'named_monsters'):
        game.named_monsters = [[], []]
    monsters = game.named_monsters[monster.spieler_id]
    for number, named in enumerate(monsters, 1):
        if named is monster:
            return f'Monster {number}'
    monsters.append(monster)
    return f'Monster {len(monsters)}'

def member(char,pid,index=None,viewer=0):
    st=char.stats
    own=pid==viewer
    known=game.clients[viewer].spieler.atk_known
    shown=st.attacken if own or char.is_monster else [a for a in st.attacken if any(item is a for item in known)]
    secrets = [dict(name=name, description=description)
               for s in st.geheimnisse for name, description in [effect_copy(s.attacke)]] if own else []
    return dict(pid=pid,kind='monster' if char.is_monster else 'player',index=index,
        visual_id=id(char) if char.is_monster else None,
        visual_kind=monster_visual_kind(char) if char.is_monster else None,
        name=monster_name(char) if char.is_monster else char.name,hp=st.leben,max=st.maxLeben,
        spott=bool(st.spott),rage=st.wut,boost=st.dmgmod,reduction=st.reduction,
        shields=st.spiegelschilder,last_chances=st.letzte_chancen,
        snow_health_lost=getattr(st,'visual_snow_health_lost',0),
        equalized=getattr(st,'visual_equalized',0),equalized_delta=getattr(st,'visual_equalized_delta',0),
        secret_count=len(st.geheimnisse),secrets=secrets,
        attacks=[ability(char,a,own) for a in shown],attack_count=len(st.attacken),
        used=list(st.atk_eingesetzt),attacks_used=st.n_attacken,secrets_triggered=len(st.ausgelöst),
        graveyard=len(char.gy) if not char.is_monster else 0)

def label(char):
    if char is None: return ''
    if not char.is_monster: return char.name
    owner=game.clients[char.spieler_id].spieler
    return owner.name+' · '+monster_name(char)

def snapshot(viewer=0):
    if game is None: return None
    players=[]
    for pid,cl in enumerate(game.clients):
        p=member(cl.spieler,pid,viewer=viewer)
        for monster in cl.spieler.gy:
            monster_name(monster)
        p['monsters']=[member(m,pid,i,viewer) for i,m in enumerate(cl.spieler.monster)]
        p['flags']=dict(start=bool(cl.spieler.stop_start),end=bool(cl.spieler.stop_end),react=bool(cl.spieler.stop_react))
        players.append(p)
    return dict(phase=game.phase,turn=game.turntime//5,turntime=game.turntime,reaction=bool(game.reaktion),
        starting=game.starting,priority=game.priority,winner=game.winner,mode=mode,practice=practice,
        active=(game.starting+(game.turntime//5)%2)%2 if game.starting is not None else None,
        ruhe_count=max(0,-game.atkmod//30),players=players,viewer=viewer,log=messages[viewer],draw_offer=getattr(game,'draw_offer',None),
        picks_ready=[picks.get(p,{}).get('complete',False) for p in (0,1)],
        own_picks=picks.get(viewer,{}),bid_ready=[p in payments for p in (0,1)],
        rematches=list(rematches),events=len(game.events),
        stack=[dict(index=i,name=name,text=text,owner=a.owner.spieler_id,
                    owner_label=label(a.owner),target=label(a.t_1),second_target=label(a.t_2),
                     target_ability=a.t_atk.attacke.name if a.t_atk is not None else None,
                     **({'target_stack_index': a.t_stk} if a.t_stk is not None else {}),
                     status=a.ausgeführt,type=a.attacke.type,
                    source_id=id(a.owner) if a.owner.is_monster else None,
                    keywords=list(dict.fromkeys((getattr(a,'played_keywords',None) or [k.name for k in a.attacke.keywords])+(['kein Schaden'] if getattr(a,'nodmg',False) else []))))
               for i,a in enumerate(game.stack.attacken) for name,text in [effect_copy(a.attacke)]])

async def start(names, selected_mode='completed', is_practice=False, practice_profile=None, previous_bot_loadout=None):
    global game,picks,payments,messages,mode,practice,rematches
    install_monster_artwork(eng)
    if previous_bot_loadout is None and practice and selected_mode == mode:
        previous_bot_loadout = picks.get(1)
    if previous_bot_loadout is not None and practice_profile is None:
        practice_profile = getattr(game, 'practice_profile', None)
    picks={};payments={};messages=[[],[]];mode=selected_mode;practice=is_practice;rematches=set()
    game=eng.Lobby('osja',clients=[eng.Client(Client(i),eng.Spieler(i,str(name))) for i,name in enumerate(names)])
    for cl in game.clients:
        cl.spieler.stop_react=True
    random.seed()
    if practice:
        game.practice_profile = practice_bot.learning.profile_from(practice_profile, practice_bot.CATALOG)
        bot_loadout = practice_bot.new_loadout(previous_bot_loadout, game.practice_profile)
        await dispatch(1, 'pick', bot_loadout)
        picks[1]['practice_rotation'] = bot_loadout['practice_rotation']
    announce('Both duelists are here. Choose your abilities in secret.')
    return True

async def dispatch(pid,action,data=None):
    global rematches
    data=data or {}
    if game is None or pid not in (0,1): raise ValueError('The arena is not ready.')
    player=game.clients[pid].spieler
    if action=='pick':
        if game.phase!=0 or picks.get(pid,{}).get('complete'): raise ValueError('Your loadout is already locked.')
        chosen=[]
        for key in data.get('base',[])+data.get('skirmishes',[]):
            a=getattr(eng,key,None)
            if not isinstance(a,eng.Attacke): raise ValueError('Unknown ability')
            chosen.append(a)
        base=[a for a in chosen if a.type==0];rgl=[a for a in chosen if a.type==1]
        limit=6 if eng.Verführerisches_Angebot in base else 4
        if len(base)!=limit or len(set(data.get('base',[])))!=limit: raise ValueError('Choose exactly '+str(limit)+' unique abilities.')
        if len(rgl)!=(3 if eng.Immer_vorbereitet in base else 0) or len(set(data.get('skirmishes',[])))!=len(rgl):
            raise ValueError('Immer vorbereitet requires exactly 3 unique skirmishes.')
        flags=data.get('flags')
        if isinstance(flags,dict):
            player.stop_start=bool(flags.get('start'))
            player.stop_end=bool(flags.get('end'))
            player.stop_react=bool(flags.get('react'))
        picks[pid]=dict(base=data.get('base',[]),skirmishes=data.get('skirmishes',[]),complete=True)
        if all(picks.get(p,{}).get('complete') for p in (0,1)):
            lists=[[getattr(eng,k) for k in picks[p]['base']+picks[p]['skirmishes']] for p in (0,1)]
            eng.atk_entschieden(game,game.clients[0],lists[0],game.clients[1],lists[1])
            announce('Loadouts locked. Bid health to decide who goes first.')
            if practice:
                await dispatch(1, 'bid', {'amount': await practice_bot.bid(game)})
    elif action=='bid':
        if game.phase!=1 or pid in payments: raise ValueError('Your bid is already locked.')
        amount=max(0,int(data.get('amount',0)));amount=amount//5*5
        payments[pid]=amount
        if len(payments)==2:
            observed_bid = min(payments[0], game.clients[0].spieler.stats.leben - 200)
            announce('Health bids revealed: '+', '.join(game.clients[p].spieler.name+' '+str(min(payments[p],game.clients[p].spieler.stats.leben-200)) for p in (0,1))+'.')
            await eng.leben_zahlen(game,game.clients[0],payments[0],game.clients[1],payments[1])
            if practice and hasattr(game, 'practice_profile'):
                practice_bot.learning.record_bid(game.practice_profile, observed_bid)
    elif action=='flags':
        player.stop_start=bool(data.get('start'));player.stop_end=bool(data.get('end'));player.stop_react=bool(data.get('react'))
    elif action=='pass':
        if game.phase!=2 or game.priority!=pid: raise ValueError('Wait for your priority.')
        announce(player.name+' passes priority.')
        await eng.passen(game)
    elif action=='play':
        if game.phase!=2 or game.priority!=pid: raise ValueError('Wait for your priority.')
        owner=resolve_char(data.get('char',dict(pid=pid,kind='player')))
        if owner.spieler_id!=pid: raise ValueError('You can only play your own abilities.')
        ab=next((a for a in owner.stats.attacken if id(a)==int(data.get('ab_id',0))),None)
        if ab is None or not available(owner,ab): raise ValueError('That ability is unavailable in this timing window.')
        announce(player.name+' plays '+ab.attacke.name.replace(' (WIP)','')+'.')
        client=game.clients[pid].client
        client.targeting_split=ab.attacke.name.startswith('Schuss und Schlag')
        client.character_asks=0
        if mode == 'original' and ab.attacke.name in ('Schnell', 'Schneller'):
            client.original_friendly_ability_pid = owner.spieler_id
        try:
            await eng.attacke_gewählt(game,owner,ab)
        finally:
            client.targeting_split=False
            client.original_friendly_ability_pid = None
    elif action=='bot':
        if not practice or pid != 1 or game.phase != 2 or game.priority != pid:
            raise ValueError('The practice opponent has no priority.')
        move = await practice_bot.choose_move(game)
        if move is None:
            announce(player.name+' passes priority.')
        else:
            owner = practice_bot.character(game, pid, move.owner)
            ability = owner.stats.attacken[move.slot]
            announce(player.name+' plays '+ability.attacke.name.removesuffix(' (WIP)')+'.')
        await practice_bot.apply(game, move)
    elif action=='resign':
        if game.phase==3: return False
        game.winner=game.clients[1-pid].spieler.name;game.phase=3
        announce(player.name+' concedes.')
    elif action=='draw':
        if game.phase!=2: raise ValueError('Draw offers are available during a duel.')
        offered=getattr(game,'draw_offer',None)
        if offered is None: game.draw_offer=pid;announce(player.name+' offers a draw.')
        elif offered==pid: game.draw_offer=None;announce('Draw offer withdrawn.')
        else: game.phase=3;game.winner='Tie';announce('Both duelists accept a draw.')
    elif action=='rematch':
        if game.phase!=3: raise ValueError('Finish this duel first.')
        rematches.add(pid)
        if practice: rematches.add(1-pid)
        if len(rematches)==2: await start([c.spieler.name for c in game.clients],mode,practice)
    else: raise ValueError('Unknown action')
    if practice and game.phase == 3 and len(payments) == 2 and not getattr(game, 'practice_scored', False):
        if hasattr(game, 'practice_profile'):
            own = picks[1]['base'] + picks[1]['skirmishes']
            result = .5 if game.winner == 'Tie' else float(game.winner == game.clients[1].spieler.name)
            practice_bot.learning.record_match(game.practice_profile, own, practice_bot.revealed_cards(game, 1), result)
        game.practice_scored = True
    return True

# Whitelisted JSON object graph. Preserves references and identity-sensitive
# passive definitions; contains no executable pickle or JavaScript proxies.
def checkpoint():
    nodes=[]; seen={}
    constants={id(v):k for k,v in vars(eng).items() if isinstance(v,(eng.Attacke,eng.Keyword))}
    def encode(v):
        if v is None or isinstance(v,(str,int,float,bool)): return v
        if id(v) in constants: return {'constant':constants[id(v)]}
        if id(v) in seen: return {'ref':seen[id(v)]}
        idx=len(nodes);seen[id(v)]=idx;nodes.append(None)
        if isinstance(v,(list,tuple,set)):
            item={'type':type(v).__name__,'items':[encode(x) for x in v]}
        elif isinstance(v,dict): item={'type':'dict','items':[[encode(k),encode(x)] for k,x in v.items()]}
        elif isinstance(v,Client): item={'type':'BridgeClient','pid':v.pid}
        elif dataclasses.is_dataclass(v):
            item={'type':type(v).__name__,'fields':{k:encode(x) for k,x in vars(v).items()}}
        else: raise ValueError('Unsupported checkpoint object '+type(v).__name__)
        nodes[idx]=item
        return {'ref':idx}
    root=encode(dict(game=game,picks=picks,payments=payments,messages=messages,mode=mode,practice=practice,rematches=rematches,random=random.getstate()))
    return dict(root=root,nodes=nodes)

def restore(saved):
    global game,picks,payments,messages,mode,practice,rematches
    classes={k:v for k,v in vars(eng).items() if isinstance(v,type) and dataclasses.is_dataclass(v)}
    nodes=saved['nodes'];cache={}
    def decode(v):
        if not isinstance(v,dict): return v
        if 'constant' in v:
            item=getattr(eng,v['constant'],None)
            if not isinstance(item,(eng.Attacke,eng.Keyword)): raise ValueError('Invalid constant')
            return item
        i=v['ref']
        if i in cache: return cache[i]
        n=nodes[i];t=n['type']
        if t=='BridgeClient': out=Client(n['pid'])
        elif t in ('list','tuple','set'):
            out=[];cache[i]=out;out.extend(decode(x) for x in n['items'])
            if t=='tuple':out=tuple(out)
            if t=='set':out=set(out)
        elif t=='dict':
            out={};cache[i]=out
            for k,x in n['items']:out[decode(k)]=decode(x)
        elif t in classes:
            out=classes[t].__new__(classes[t]);cache[i]=out
            for k,x in n['fields'].items():object.__setattr__(out,k,decode(x))
        else: raise ValueError('Invalid checkpoint type')
        cache[i]=out;return out
    state=decode(saved['root'])
    game=state['game'];picks=state['picks'];payments=state['payments'];messages=state['messages'];mode=state['mode'];practice=state['practice'];rematches=state['rematches']
    random.setstate(state['random'])
    install_monster_artwork(eng)
    if game is not None:
        for cl in game.clients:
            for monster in [*cl.spieler.monster, *cl.spieler.gy]:
                monster_visual_kind(monster)
    return True

async def call(method,args):
    if method=='start': result=await start(**args)
    elif method=='dispatch': result=await dispatch(**args)
    elif method=='snapshot': result=snapshot(**args)
    elif method=='checkpoint': result=checkpoint()
    elif method=='restore': result=restore(args)
    elif method=='practice_memory': result=getattr(game, 'practice_profile', None) if practice else None
    elif method=='practice_rematch_seed':
        if not practice or game.phase != 3:
            raise ValueError('Finish this practice duel first.')
        result=dict(names=[c.spieler.name for c in game.clients], selected_mode=mode, is_practice=True,
                    practice_profile=game.practice_profile, previous_bot_loadout=picks[1])
    else: raise ValueError('Unknown bridge method')
    return json.dumps(result,ensure_ascii=False)
