"""Keep the submitted engine byte-identical; generate an explicitly separate ruleset."""
import importlib.util
import json
import pathlib
import sys

root = pathlib.Path(__file__).resolve().parents[1]
source = (root / 'public/py/engine.py').read_text()
completed = source.replace('case "Zellteilung":\n                            pass', '''case "Zellteilung" | "Zellteilung (WIP)":
                            await completed_cell_division(lobby, atk)
                        case "Event - Zellteilung":
                            completed_summon_twins(lobby, atk)''')
# Use the existing Super timing and copy restrictions for the Completed balance change.
shield_definition = '''Lebender_Schild = Attacke(name="Lebender Schild", text="Wähle einen Charakter. Verleihe ihm Spott",
                          keywords=[], type=0, targets=[True, 0, 0, 0])'''
assert shield_definition in completed
completed = completed.replace(shield_definition, '''Super2 = Keyword(name="Super2", text="kann nur alle zwei Züge eingesetzt werden", category=1, value=2)
Lebender_Schild = Attacke(name="Lebender Schild", text="Wähle einen Charakter. Verleihe ihm Spott",
                          keywords=[Super2], type=0, targets=[True, 0, 0, 0])''', 1)
training_definition = 'Hartes_Training = Attacke(name="Hartes Training", text="Erhalte 15 Wut", keywords=[], type=0)'
assert completed.count(training_definition) == 1
completed = completed.replace(training_definition, '''HARTES_TRAINING_RAGE = 20
Hartes_Training = Attacke(name="Hartes Training", text=f"Erhalte {HARTES_TRAINING_RAGE} Wut", keywords=[], type=0)''')
training_effect = 'case "Hartes Training":\n                            add_wut(atk.owner, 15)'
assert completed.count(training_effect) == 1
completed = completed.replace(training_effect, training_effect.replace('15', 'HARTES_TRAINING_RAGE'))
completed = completed.replace('case "Schuss und Schlag":\n                            pass', '''case "Schuss und Schlag" | "Schuss und Schlag (WIP)":
                            await completed_split_strike(lobby, atk)''')
# Schild und Schwert needs a character target; absence of a pending stack target does not prevent the damage.
assert "l[3])\n        await attacke_einsetzen(lobby, owner, attacke, t_1, t_atk, t_stk, t_2)" in completed
completed = completed.replace("l[3])\n        await attacke_einsetzen(lobby, owner, attacke, t_1, t_atk, t_stk, t_2)", "l[3], optional_stack=attacke.attacke.name == \"Schild und Schwert\",\n                                                   friendly_ability_pid=ability_target_owner(attacke.attacke, owner),\n                                                   copy_owner=owner if attacke.attacke.name in (Alles_oder_nichts.name, Lebenslehre.name) else None,\n                                                   stack_counter=(attacke.attacke, owner.spieler_id))\n        await attacke_einsetzen(lobby, owner, attacke, t_1, t_atk, t_stk, t_2)", 1)
assert "l_ask[0], l_ask[1], l_ask[2], l_ask[3])" in completed
completed = completed.replace("l_ask[0], l_ask[1], l_ask[2], l_ask[3])", "l_ask[0], l_ask[1], l_ask[2], l_ask[3],\n                                                                           optional_stack=dupe.attacke.name == \"Schild und Schwert\",\n                                                                           friendly_ability_pid=ability_target_owner(dupe.attacke, atk.owner),\n                                                                           copy_owner=atk.owner if dupe.attacke.name == Lebenslehre.name else None)", 1)
assert "t_stk=t_atk.attacke.targets[2],t_2=t_atk.attacke.targets[3])" in completed
completed = completed.replace("t_stk=t_atk.attacke.targets[2],t_2=t_atk.attacke.targets[3])", "t_stk=t_atk.attacke.targets[2],t_2=t_atk.attacke.targets[3],\n                                                          optional_stack=t_atk.attacke.name == \"Schild und Schwert\",\n                                                          friendly_ability_pid=ability_target_owner(t_atk.attacke, t_1),\n                                                          copy_owner=t_1 if t_atk.attacke.name in (Alles_oder_nichts.name, Lebenslehre.name) else None,\n                                                          stack_counter=(t_atk.attacke, t_1.spieler_id))", 1)
assert "case \"Schild und Schwert\":\n                            await damage(lobby, 50, atk)\n                            block(lobby, atk.t_stk, 50)" in completed
completed = completed.replace("case \"Schild und Schwert\":\n                            await damage(lobby, 50, atk)\n                            block(lobby, atk.t_stk, 50)", "case \"Schild und Schwert\":\n                            await damage(lobby, 50, atk)\n                            if (atk.t_stk is not None and 0 <= atk.t_stk < len(lobby.stack.attacken)\n                                    and lobby.stack.attacken[atk.t_stk].ausgeführt == 0):\n                                block(lobby, atk.t_stk, 50)", 1)
assert "    nodmg: bool = False\n\n\n@dataclass\nclass Stack:" in completed
completed = completed.replace("    nodmg: bool = False\n\n\n@dataclass\nclass Stack:", "    nodmg: bool = False\n    played_keywords: list[str] | None = None  # Display-only snapshot at cast time.\n\n\n@dataclass\nclass Stack:", 1)
assert "                if (not owner.is_monster) and (attacke not in lobby.clients[id - 1].spieler.atk_known):" in completed
completed = completed.replace("                if (not owner.is_monster) and (attacke not in lobby.clients[id - 1].spieler.atk_known):", "                e_atk.played_keywords = sorted(k.name for k in keys)\n                if (not owner.is_monster) and (attacke not in lobby.clients[id - 1].spieler.atk_known):", 1)
assert "                                        lobby.stack.attacken.append(e_atk)\n                                        await attacken_ausführen(lobby)" in completed
completed = completed.replace("                                        lobby.stack.attacken.append(e_atk)\n                                        await attacken_ausführen(lobby)", "                                        e_atk.played_keywords = sorted(k.name for k in keys)\n                                        lobby.stack.attacken.append(e_atk)\n                                        await attacken_ausführen(lobby)", 1)
# Gedankenkontrolle spends a use from the target's effective limit, including Zweite Chance.
mind_control_text = 'ein, so als würde sie der Gegner einsetzen",'
assert completed.count(mind_control_text) == 1
completed = completed.replace(mind_control_text, 'ein, so als würde sie der Gegner einsetzen. Gedankenkontrolle ist kein gültiges Ziel.",')
mind_control_limit = """                                    allowed = True
                                    for key in keys:
                                        if key.category == 0:
                                            if t_atk.n_used >= key.value:"""
assert mind_control_limit in completed
completed = completed.replace(mind_control_limit, """                                    zweite_chance = any(ab.attacke is Zweite_Chance for ab in t_1.stats.attacken)
                                    allowed = True
                                    for key in keys:
                                        if key.category == 0:
                                            if t_atk.n_used >= key.value + zweite_chance:""", 1)
# Keep the effect's owner separate from the player choosing targets for a forced cast.
chooser_field = "    played_keywords: list[str] | None = None  # Display-only snapshot at cast time.\n"
assert chooser_field in completed
completed = completed.replace(chooser_field, chooser_field + "    target_chooser_pid: int | None = None\n", 1)
resolve_start = "                    match atk.attacke.name:\n"
assert completed.count(resolve_start) == 1
completed = completed.replace(resolve_start, """                    chooser_pid = atk.owner.spieler_id if atk.target_chooser_pid is None else atk.target_chooser_pid
                    match atk.attacke.name:
""", 1)
choose_delayed_target = """t_1, t_atk, t_stk, t_2 = await ask_targets(lobby,
                                                                           lobby.clients[atk.owner.spieler_id].client,"""
assert choose_delayed_target in completed
completed = completed.replace(choose_delayed_target, choose_delayed_target.replace("atk.owner.spieler_id", "chooser_pid"), 1)
choose_forced_ability = """                                lobby.priority = atk.owner.spieler_id
                                t_1, t_atk, _, _ = await ask_targets(lobby,
                                                                     client=lobby.clients[
                                                                         atk.owner.spieler_id].client,
                                                                     t_atk=True, t_1=True)"""
assert choose_forced_ability in completed
completed = completed.replace(choose_forced_ability, """                                opponent = lobby.clients[1 - atk.owner.spieler_id].spieler
                                targets = [ability for character in [opponent, *opponent.monster]
                                           for ability in character.stats.attacken
                                           if ability.attacke.name != Gedankenkontrolle.name
                                           and (not is_konter_attacke(ability.attacke) or
                                                counter_target_indices(lobby, ability.attacke, character.spieler_id))]
                                t_1, t_atk = None, None
                                if targets:
                                    t_1, t_atk, _, _ = await ask_targets(lobby, lobby.clients[chooser_pid].client,
                                                                         t_atk=True, mind_control_targets=targets)
                                lobby.priority = chooser_pid
                                atk.t_1, atk.t_atk = t_1, t_atk""", 1)
assert '                                if t_1.spieler_id != atk.owner.spieler_id:' in completed
completed = completed.replace('                                if t_1.spieler_id != atk.owner.spieler_id:', '                                if t_atk is not None:', 1)
choose_forced_targets = "a,b,c,d = await ask_targets(lobby,client=lobby.clients[atk.owner.spieler_id].client,"
assert choose_forced_targets in completed
completed = completed.replace(choose_forced_targets, "a,b,c,d = await ask_targets(lobby,client=lobby.clients[chooser_pid].client,", 1)
forced_cast = "                                        e_atk.played_keywords = sorted(k.name for k in keys)\n"
assert forced_cast in completed
completed = completed.replace(forced_cast, forced_cast + "                                        e_atk.target_chooser_pid = chooser_pid\n", 1)
choose_watch_target = """t_1, t_atk, _, _ = await ask_targets(lobby=lobby,
                                                                     client=lobby.clients[atk.owner.spieler_id].client,"""
assert choose_watch_target in completed
completed = completed.replace(choose_watch_target, choose_watch_target.replace("atk.owner.spieler_id", "chooser_pid"), 1)
# Restrict ability buffs before revealing the selected target to the other player.
ask_start = completed.index('async def ask_targets(')
ask_end = completed.index('\n\nasync def attacke_gewählt(', ask_start)
completed = completed[:ask_start] + '''def ability_target_owner(ability: Attacke, owner: Spieler | Monster) -> int | None:
    if ability.name in ("Schnell", "Schneller"):
        return owner.spieler_id
    return None


def can_copy_alles(owner: Spieler | Monster, ability: AttackeBesitz) -> bool:
    return any(item is ability for item in owner.stats.attacken) and all(
        key.category not in (0, 1) for key in (*ability.attacke.keywords, *ability.x_keywords)
    )


async def ask_targets(lobby: Lobby, client, t_1: bool = False, t_atk: bool = False, t_stk: bool = False,
                      t_2: bool = False, optional_stack: bool = False, friendly_ability_pid: int | None = None,
                      copy_owner: Spieler | Monster | None = None,
                      mind_control_targets: list[AttackeBesitz] | None = None,
                      stack_counter: tuple[Attacke, int] | None = None):
    old_prio = lobby.priority
    lobby.priority = next(i for i, element in enumerate(lobby.clients) if element.client == client)
    a, b, c, d = None, None, None, None
    try:
        if t_atk:
            if mind_control_targets is not None:
                a, b = await client.getatktarget(mind_control_targets=mind_control_targets)
                if not any(ability is b for ability in mind_control_targets) or not any(ability is b for ability in a.stats.attacken):
                    raise ValueError("Choose an opposing ability other than Gedankenkontrolle.")
            elif copy_owner is not None:
                a, b = await client.getatktarget(copy_owner=copy_owner)
                if a is not copy_owner or not can_copy_alles(copy_owner, b):
                    raise ValueError("Choose one of the casting character’s abilities without a limited-use or Super keyword.")
            elif friendly_ability_pid is not None:
                a, b = await client.getatktarget(friendly_ability_pid)
                if a.spieler_id != friendly_ability_pid:
                    raise ValueError("Choose one of the casting side’s abilities.")
            else:
                a, b = await client.getatktarget()
            known = lobby.clients[1 - a.spieler_id].spieler.atk_known
            if not any(item is b for item in known):
                known.append(b)
        elif t_1:
            a = await client.getcharactertarget()
        if t_stk and (not optional_stack or any(atk.ausgeführt == 0 for atk in lobby.stack.attacken)):
            if stack_counter is not None and is_konter_attacke(stack_counter[0]):
                choices = counter_target_indices(lobby, *stack_counter)
                if not choices:
                    raise ValueError(f"No valid stack target for {stack_counter[0].name}.")
                c = await client.getstacktarget(choices)
                if c not in choices:
                    raise ValueError(f"Choose a valid stack target for {stack_counter[0].name}.")
            else:
                c = await client.getstacktarget()
        if t_2:
            d = await client.getcharactertarget()
        return a, b, c, d
    finally:
        lobby.priority = old_prio
''' + completed[ask_end:]
# Validate counters before they spend an attack slot or a limited use.
spend_use = "                attacke.n_used += 1\n"
assert completed.count(spend_use) == 1
completed = completed.replace(spend_use, '''                if (is_konter_attacke(attacke.attacke) and
                        t_stk not in counter_target_indices(lobby, attacke.attacke, owner.spieler_id)):
                    raise ValueError(f"Choose a valid stack target for {attacke.attacke.name}.")
''' + spend_use, 1)
counter_helper = 'def is_konter_attacke(attacke: Attacke):'
assert completed.count(counter_helper) == 1
completed = completed.replace(counter_helper, '''def stack_entry_is_extra(entry: AttackeEingesetzt):
    return Extra in entry.attacke.keywords or Extra.name in (entry.played_keywords or ())


def counter_target_indices(lobby: Lobby, ability: Attacke, owner_pid: int) -> list[int]:
    stack = lobby.stack.attacken
    valid = []
    for index, entry in enumerate(stack):
        if entry.ausgeführt or not ist_konterbar(entry.attacke):
            continue
        if ability.name == Bitte_extra.name and not stack_entry_is_extra(entry):
            continue
        if ability.name == Einen_Schritt_voraus.name:
            if entry.owner.spieler_id == owner_pid or not is_konter_attacke(entry.attacke):
                continue
            defended = entry.t_stk
            if defended is None or not 0 <= defended < index:
                continue
            original = stack[defended]
            if original.ausgeführt or original.owner.spieler_id != owner_pid or not ist_konterbar(original.attacke):
                continue
        valid.append(index)
    return valid


''' + counter_helper, 1)
extra_resolution = 'if Extra in lobby.stack.attacken[atk.t_stk].attacke.keywords:'
assert completed.count(extra_resolution) == 1
completed = completed.replace(extra_resolution, 'if stack_entry_is_extra(lobby.stack.attacken[atk.t_stk]):', 1)
# Spend each Extra ability once per cycle, including the two-cycle overlap.
extra_stamp = "                if Extra in keys:\n                    if eingesetzt == (True, True):\n                        attacke.last_used = (time // 5 + 1) * 5\n                    else:\n                        attacke.last_used = (time // 5 - (not imt)) * 5"
assert completed.count(extra_stamp) == 1
completed = completed.replace(extra_stamp, "                if Extra in keys:\n                    # In the opposing-turn overlap, spend the older cycle first.\n                    # If it is already spent, stamp the upcoming cycle instead.\n                    # Extra never consumes a normal slot.\n                    if eingesetzt == (True, True) or (\n                            not imt and eingesetzt == (True, False)\n                            and time // 5 - attacke.last_used // 5 == 1):\n                        attacke.last_used = (time // 5 + 1) * 5\n                    else:\n                        attacke.last_used = (time // 5 - (not imt)) * 5", 1)
# Schedule Schnell only at a future End I.
assert "end_time = ((lobby.turntime + 1) // 5) * 5 + 3" in completed
completed = completed.replace("end_time = ((lobby.turntime + 1) // 5) * 5 + 3", "end_time = (lobby.turntime // 5 + (lobby.turntime % 5 >= 3)) * 5 + 3", 1)
assert "Bevor dem Zugende: verleihe einer deiner Attacken bis zum Zugende Schnell" in completed
completed = completed.replace("Bevor dem Zugende: verleihe einer deiner Attacken bis zum Zugende Schnell", "Verleihe einer deiner Attacken zu Beginn der nächsten Endphase bis zum Ende dieses Zuges Schnell.", 1)
# Keep the stamp set by Wachsames Auge so the client can distinguish its lock from ordinary timing.
ability_field = "\n\n\n@dataclass\nclass Stats:"
assert ability_field in completed
completed = completed.replace(ability_field, "\n    watch_lock_stamp: int | None = None" + ability_field, 1)
watch_end = "                                                atk.t_atk.last_used = (time // 5 + 5) * 5\n                if counter > 0:"
assert watch_end in completed
completed = completed.replace(watch_end, watch_end.replace(
    "\n                if counter", "\n                                    atk.t_atk.watch_lock_stamp = atk.t_atk.last_used\n                if counter"), 1)
resolve_copy = 'case "Alles oder nichts":\n                            if atk.t_1 == atk.owner:'
assert resolve_copy in completed
completed = completed.replace(resolve_copy, '''case "Alles oder nichts":
                            if atk.t_1 is atk.owner and atk.t_atk is not None and can_copy_alles(atk.owner, atk.t_atk):''', 1)
# Lebenslehre can teach only an eligible ability belonging to its caster.
old_teach = '''case "Lebenslehre":
                            if atk.t_1 == atk.owner:
                                keys = set(atk.t_atk.x_keywords) | set(atk.t_atk.attacke.keywords)
                                okay = True
                                for key in keys:
                                    if key.category <= 1:
                                        okay = False
                                if okay:
                                    lehre(atk.t_2, atk.t_atk.attacke)
                                    if atk.t_atk not in lobby.clients[atk.owner.spieler_id - 1].spieler.atk_known:
                                        lobby.clients[atk.owner.spieler_id - 1].spieler.atk_known.append(atk.t_atk)'''
assert old_teach in completed
completed = completed.replace(old_teach, '''case "Lebenslehre":
                            recipient = atk.t_2
                            present = recipient is not None and (not recipient.is_monster or any(
                                monster is recipient for monster in lobby.clients[recipient.spieler_id].spieler.monster
                            ))
                            if present and atk.t_1 is atk.owner and atk.t_atk is not None and can_copy_alles(atk.owner, atk.t_atk):
                                lehre(recipient, atk.t_atk.attacke)
                                known = lobby.clients[1 - atk.owner.spieler_id].spieler.atk_known
                                if not any(item is atk.t_atk for item in known):
                                    known.append(atk.t_atk)''', 1)
# Register each summon before it can leave the board during the same resolution.
summon = '''def monster(lobby: Lobby, owner: Spieler | Monster, angriff: int, leben: int, spott: bool = 0):
    lobby.clients[owner.spieler_id].spieler.monster.append('''
assert summon in completed
completed = completed.replace(summon, '''def summon_monster(lobby: Lobby, monster: Monster):
    if not hasattr(lobby, 'named_monsters'):
        lobby.named_monsters = [[*client.spieler.gy, *client.spieler.monster] for client in lobby.clients]
    lobby.named_monsters[monster.spieler_id].append(monster)
    lobby.clients[monster.spieler_id].spieler.monster.append(monster)


def monster(lobby: Lobby, owner: Spieler | Monster, angriff: int, leben: int, spott: bool = 0):
    summon_monster(lobby,''', 1)
# End-of-opponent-turn secrets must already be held when the turn changes.
secret_fields = '    mod: int = 0\n\n\n@dataclass(frozen=True)\nclass Keyword:'
assert secret_fields in completed
completed = completed.replace(secret_fields, secret_fields.replace(
    '    mod: int = 0\n', '    mod: int = 0\n    acquired_at: int = -1\n'), 1)
grant_secret = '    target.stats.geheimnisse.append(copy.deepcopy(secret))'
assert grant_secret in completed
completed = completed.replace(grant_secret, '''    gained = copy.deepcopy(secret)
    gained.acquired_at = lobby.turntime
    target.stats.geheimnisse.append(gained)''', 1)
no_damage_check = 'if geheimnis.trigger == 2:'
assert completed.count(no_damage_check) == 4
completed = completed.replace(no_damage_check,
                              'if geheimnis.trigger == 2 and 0 < lobby.turntime and geheimnis.acquired_at < lobby.turntime:')
# Trigger all held turn-boundary secrets without skipping entries removed during resolution.
# Snapshot the list so newly granted secrets cannot enter the current trigger batch.
for secret_owner in ('pl', 'mon'):
    secret_loop = f'for geheimnis in {secret_owner}.stats.geheimnisse:'
    assert completed.count(secret_loop) == 4
    completed = completed.replace(secret_loop, f'for geheimnis in list({secret_owner}.stats.geheimnisse):')
# Completed games end after the last window of displayed turn 50.
turn_limit_anchor = "                lobby.turntime += 1\n                triggered = []"
assert completed.count(turn_limit_anchor) == 1
completed = completed.replace(turn_limit_anchor, "                # Turn indices are zero-based; 249 is End II of displayed turn 50.\n                if lobby.turntime >= 249:\n                    await check_winner(lobby)\n                    if lobby.winner is None:\n                        lobby.phase = 3\n                        lobby.winner = \"Tie\"\n                        for client in lobby.clients:\n                            await client.client.message(\"Turn limit reached: draw after 50 turns.\")\n                            await client.client.win()\n                    return\n                lobby.turntime += 1\n                triggered = []", 1)
assert completed != source and 'await completed_cell_division' in completed
completed += '''

# Completed mode only. Includes the optional stack target for Schild und Schwert.
async def completed_cell_division(lobby, atk):
    target = atk.t_1
    if target is None or not target.is_monster or target.spieler_id != atk.owner.spieler_id:
        return
    template = copy.deepcopy(target, {id(v): v for v in globals().values() if isinstance(v, (Attacke, Keyword))})
    await zerstöre_monster(lobby, target)
    time = (lobby.turntime // 5 + (5 if is_my_turn(lobby, atk.owner) else 4)) * 5
    event_atk = Attacke(name="Event - Zellteilung", text="Beschwöre zwei Kopien", type=2)
    lobby.events.append(Event(time, AttackeEingesetzt(attacke=event_atk, owner=atk.owner, t_1=template)))

def completed_summon_twins(lobby, atk):
    for _ in range(2):
        twin = copy.deepcopy(atk.t_1, {id(v): v for v in globals().values() if isinstance(v, (Attacke, Keyword))})
        twin.stats.leben = twin.stats.maxLeben
        twin.stats.atk_eingesetzt = (True, False)
        twin.stats.took_dmg_this_turn = False
        twin.stats.n_attacken = twin.stats.n_selbstschaden = 0
        for ab in twin.stats.attacken:
            ab.n_used, ab.last_used = 0, -100
            ab.watch_lock_stamp = None
        summon_monster(lobby, twin)

async def completed_split_strike(lobby, atk):
    target = other_spott(lobby, atk.t_1)
    hp = target.stats.leben
    first = real_damage_calc(lobby, 70, atk, target)
    await dmg(lobby, target, first, atk.owner)
    # Actual health lost, after prevention/reflection and immediate healing,
    # defines overkill. The second hit uses the original damage pipeline.
    excess = max(0, hp - target.stats.leben - max(0, hp))
    if atk.t_2 is not None:
        await damage(lobby, 30 + excess, replace(atk, t_1=atk.t_2))
'''
# AoE damage must use the original base damage independently for each monster.
aoe_damage = "        damage = real_damage_calc(lobby, damage, attacke, mon)\n        await dmg(lobby, mon, damage, attacke.owner)"
assert completed.count(aoe_damage) == 1
completed = completed.replace(aoe_damage, "        monster_damage = real_damage_calc(lobby, damage, attacke, mon)\n        await dmg(lobby, mon, monster_damage, attacke.owner)", 1)
# Opfer and lethal damage can remove a monster while another effect targets it.
redirect = 'def other_spott(lobby: Lobby, target: Spieler | Monster):\n    if target.stats.spott:'
assert redirect in completed
completed = completed.replace(redirect, '''def target_present(lobby: Lobby, target: Spieler | Monster):
    return not target.is_monster or any(
        monster is target for monster in lobby.clients[target.spieler_id].spieler.monster
    )


def other_spott(lobby: Lobby, target: Spieler | Monster):
    if not target_present(lobby, target) or target.stats.spott:''', 1)
damage_body = '    before_dmg = []\n    after_dmg = []'
assert damage_body in completed
completed = completed.replace(damage_body, '    if not target_present(lobby, target):\n        return\n' + damage_body, 1)
direct_damage = '    target = attacke.t_1\n    target = other_spott(lobby, target)'
assert direct_damage in completed
completed = completed.replace(direct_damage, '    target = attacke.t_1\n    if not target_present(lobby, target):\n        return\n    target = other_spott(lobby, target)', 1)
death = '        owner.monster.remove(monster)'
assert death in completed
completed = completed.replace(death, '''        for index, current in enumerate(owner.monster):
            if current is monster:
                owner.monster.pop(index)
                break
        else:
            return''', 1)
sacrifice = 'if atk.t_1.is_monster and atk.t_1.spieler_id == atk.owner.spieler_id:'
assert sacrifice in completed
completed = completed.replace(sacrifice, 'if (atk.t_1.is_monster and atk.t_1.spieler_id == atk.owner.spieler_id\n                                    and target_present(lobby, atk.t_1)):', 1)
(root / 'public/py/engine_completed.py').write_text(completed)
spec = importlib.util.spec_from_file_location('engine_completed',root / 'public/py/engine_completed.py')
eng = importlib.util.module_from_spec(spec); sys.modules[spec.name] = eng; spec.loader.exec_module(eng)
catalog = []
for key, value in vars(eng).items():
    if isinstance(value, eng.Attacke) and value.type in (0,1):
        catalog.append(dict(key=key,name=value.name,text="Verleihe einer Attacke eines befreundeten Charakters zu Beginn der nächsten Endphase bis zum Ende dieses Zuges Schnell." if key == 'Schnell_Atk' else "Verleihe einer Attacke eines befreundeten Charakters bis zum Ende dieses Zuges Schnell und Kein Schaden." if key == 'Schneller' else "Wenn eines deiner Monster ohne Spott stirbt und dein Friedhof nicht leer ist, belebe stattdessen ein zufälliges Monster aus deinem Friedhof wieder. Das wiederbelebte Monster verliert Spott; das sterbende Monster kommt nicht in den Friedhof." if key == 'Zyklus_des_Lebens' else value.text,type=value.type,targets=value.targets,keywords=[k.name for k in value.keywords]))
(root / 'public/catalog.json').write_text(json.dumps(catalog,ensure_ascii=False))
print(f'Prepared {len(catalog)} abilities; original engine untouched.')
