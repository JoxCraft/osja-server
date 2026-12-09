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
assert completed != source and 'await completed_cell_division' in completed
completed += '''

# Completed mode only. Existing resolved ability handlers above are preserved.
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
        catalog.append(dict(key=key,name=value.name,text=value.text,type=value.type,targets=value.targets,keywords=[k.name for k in value.keywords]))
(root / 'public/catalog.json').write_text(json.dumps(catalog,ensure_ascii=False))
print(f'Prepared {len(catalog)} abilities; original engine untouched.')
