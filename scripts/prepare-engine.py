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
completed = completed.replace('case "Schuss und Schlag":\n                            pass', '''case "Schuss und Schlag" | "Schuss und Schlag (WIP)":
                            await completed_split_strike(lobby, atk)''')
# Schild und Schwert needs a character target; absence of a pending stack target does not prevent the damage.
assert "t_2: bool = False):\n    old_prio = lobby.priority" in completed
completed = completed.replace("t_2: bool = False):\n    old_prio = lobby.priority", "t_2: bool = False, optional_stack: bool = False):\n    old_prio = lobby.priority", 1)
assert "    if t_stk:\n        c = await client.getstacktarget()" in completed
completed = completed.replace("    if t_stk:\n        c = await client.getstacktarget()", "    if t_stk and (not optional_stack or any(atk.ausgeführt == 0 for atk in lobby.stack.attacken)):\n        c = await client.getstacktarget()", 1)
assert "l[3])\n        await attacke_einsetzen(lobby, owner, attacke, t_1, t_atk, t_stk, t_2)" in completed
completed = completed.replace("l[3])\n        await attacke_einsetzen(lobby, owner, attacke, t_1, t_atk, t_stk, t_2)", "l[3], optional_stack=attacke.attacke.name == \"Schild und Schwert\")\n        await attacke_einsetzen(lobby, owner, attacke, t_1, t_atk, t_stk, t_2)", 1)
assert "l_ask[0], l_ask[1], l_ask[2], l_ask[3])" in completed
completed = completed.replace("l_ask[0], l_ask[1], l_ask[2], l_ask[3])", "l_ask[0], l_ask[1], l_ask[2], l_ask[3],\n                                                                           optional_stack=dupe.attacke.name == \"Schild und Schwert\")", 1)
assert "t_stk=t_atk.attacke.targets[2],t_2=t_atk.attacke.targets[3])" in completed
completed = completed.replace("t_stk=t_atk.attacke.targets[2],t_2=t_atk.attacke.targets[3])", "t_stk=t_atk.attacke.targets[2],t_2=t_atk.attacke.targets[3],\n                                                          optional_stack=t_atk.attacke.name == \"Schild und Schwert\")", 1)
assert "case \"Schild und Schwert\":\n                            await damage(lobby, 50, atk)\n                            block(lobby, atk.t_stk, 50)" in completed
completed = completed.replace("case \"Schild und Schwert\":\n                            await damage(lobby, 50, atk)\n                            block(lobby, atk.t_stk, 50)", "case \"Schild und Schwert\":\n                            await damage(lobby, 50, atk)\n                            if (atk.t_stk is not None and 0 <= atk.t_stk < len(lobby.stack.attacken)\n                                    and lobby.stack.attacken[atk.t_stk].ausgeführt == 0):\n                                block(lobby, atk.t_stk, 50)", 1)
assert "    nodmg: bool = False\n\n\n@dataclass\nclass Stack:" in completed
completed = completed.replace("    nodmg: bool = False\n\n\n@dataclass\nclass Stack:", "    nodmg: bool = False\n    played_keywords: list[str] | None = None  # Display-only snapshot at cast time.\n\n\n@dataclass\nclass Stack:", 1)
assert "                if (not owner.is_monster) and (attacke not in lobby.clients[id - 1].spieler.atk_known):" in completed
completed = completed.replace("                if (not owner.is_monster) and (attacke not in lobby.clients[id - 1].spieler.atk_known):", "                e_atk.played_keywords = sorted(k.name for k in keys)\n                if (not owner.is_monster) and (attacke not in lobby.clients[id - 1].spieler.atk_known):", 1)
assert "                                        lobby.stack.attacken.append(e_atk)\n                                        await attacken_ausführen(lobby)" in completed
completed = completed.replace("                                        lobby.stack.attacken.append(e_atk)\n                                        await attacken_ausführen(lobby)", "                                        e_atk.played_keywords = sorted(k.name for k in keys)\n                                        lobby.stack.attacken.append(e_atk)\n                                        await attacken_ausführen(lobby)", 1)
# Reveal ability targets by identity and schedule Schnell only at a future End I.
assert "        if a == lobby.clients[lobby.priority].spieler:\n            if b not in lobby.clients[lobby.priority - 1].spieler.atk_known:\n                lobby.clients[lobby.priority - 1].spieler.atk_known.append(b)" in completed
completed = completed.replace("        if a == lobby.clients[lobby.priority].spieler:\n            if b not in lobby.clients[lobby.priority - 1].spieler.atk_known:\n                lobby.clients[lobby.priority - 1].spieler.atk_known.append(b)", "        known = lobby.clients[1 - a.spieler_id].spieler.atk_known\n        if not any(item is b for item in known):\n            known.append(b)", 1)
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
        lobby.clients[atk.owner.spieler_id].spieler.monster.append(twin)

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
(root / 'public/py/engine_completed.py').write_text(completed)
spec = importlib.util.spec_from_file_location('engine',root / 'public/py/engine.py')
eng = importlib.util.module_from_spec(spec); sys.modules['engine'] = eng; spec.loader.exec_module(eng)
catalog = []
for key, value in vars(eng).items():
    if isinstance(value, eng.Attacke) and value.type in (0,1):
        catalog.append(dict(key=key,name=value.name,text="Verleihe einer deiner Attacken zu Beginn der nächsten Endphase bis zum Ende dieses Zuges Schnell." if key == 'Schnell_Atk' else value.text,type=value.type,targets=value.targets,keywords=[k.name for k in value.keywords]))
(root / 'public/catalog.json').write_text(json.dumps(catalog,ensure_ascii=False))
print(f'Prepared {len(catalog)} abilities; original engine untouched.')
