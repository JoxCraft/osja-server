"""Bounded, imperfect-information search for the local practice opponent."""

import copy
import random
import time
from dataclasses import dataclass, replace
from itertools import groupby, islice, zip_longest

import engine as eng
import practice_learning as learning


SPAM_CORE = ('Langsam_aber_sicher', 'Messerstich', 'Zwei_Wünsche', 'Zweite_Chance',
             'Immer_vorbereitet', 'Verführerisches_Angebot')
WALL_SPAM_CORE = tuple('Wand' if card == 'Zwei_Wünsche' else card for card in SPAM_CORE)

BUILDS = (
    # Off-turn storm damage and repeated Ruhe serve different fixed-damage plans.
    (('Sicherer_Schlag', 'Schneller', 'Schneesturm', 'Metallschild'), ()),
    (('Sicherer_Schlag', 'Schneller', 'Zweite_Chance', 'Immer_vorbereitet'),
     ('Einen_Schritt_voraus', 'Ruhe', 'Wieder_normal')),
    # Reset Yellow Card, or set up a limited finisher backed by a Fast attack.
    (('Gelbe_Karte', 'Zweite_Chance', 'Immer_vorbereitet', 'Sichere_und_geheime_Mission'),
     ('Einen_Schritt_voraus', 'Sandsturm', 'Grüne_Karte')),
    (('Verrat', 'Finale', 'Zweite_Chance', 'Schneesturm'), ()),
    # Both Spam variants share a slot. The summon deck can accelerate walls or revivals.
    (SPAM_CORE, ('Einen_Schritt_voraus', 'Wachsames_Auge2', 'Grüne_Karte')),
    (('Freund_der_Tiere', 'Alles_wird_gut', 'Immer_vorbereitet', 'Schneller', 'Wand', 'Verführerisches_Angebot'),
     ('Heilung2', 'Einen_Schritt_voraus', 'Sandsturm')),
    (('Gleichheit', 'Immer_vorbereitet', 'Spiegelschild', 'Zweite_Chance', 'Verführerisches_Angebot', 'Verrat'),
     ('Geschwindigkeitstraining', 'Einen_Schritt_voraus', 'Gutes_Auge')),
    (('Lebender_Baum', 'Opfer', 'Immer_vorbereitet', 'Langsam_aber_sicher'),
     ('Ruhe', 'Geschwindigkeitstraining', 'Einen_Schritt_voraus')),
    # Convert secrets into repeatable damage, or equalize before adding life.
    (('Zaubertrick', 'Prestige', 'Meister_der_Magie', 'Zweite_Chance'), ()),
    (('Gleichheit', 'Verrat', 'Über_dem_Horizont', 'Metallschild'), ()),
    # Train repeated hits and area damage, or burst with Wut and keep Verrat for Ruhe.
    (('Hartes_Training', 'Messerwürfe', 'Metallschild', 'Immer_vorbereitet'),
     ('Sandsturm', 'Heilung2', 'Einen_Schritt_voraus')),
    (('Zweite_Chance', 'Verführerisches_Angebot', 'Letzter_Wille', 'Wut', 'Verrat', 'Feurige_Waffen'), ()),
    # Lock key abilities, or trade damage while blocking from a reaction slot.
    (('Zweite_Chance', 'Wachsames_Auge', 'Schwertschlag', 'Metallschild'), ()),
    (('Schneesturm', 'Zwei_Wünsche', 'Konter', 'Schild_und_Schwert'), ()),
    # Snow can support a stored finisher or strings of off-turn Extras.
    (('Schneesturm', 'Finales_Ritual', 'Verrat', 'Metallschild'), ()),
    (('Schneesturm', 'Schnell_Atk', 'Verrat', 'Messerstich', 'Über_dem_Horizont', 'Verführerisches_Angebot'), ()),
)


COUNTERS = ('Konter', 'Zwei Wünsche', 'Bitte extra!', 'Einen Schritt voraus')
HEALING = (eng.Heilung.name, eng.geheimnis3.name, eng.geheimnis4.name)
FIXED_DAMAGE = ('Sichere und geheime Mission', 'Sicherer Schlag')
SETUP_PASSIVES = ('Verführerisches Angebot', 'Immer vorbereitet')
MULTIHIT = {'Messerwürfe': 4, 'Letzter Wille': 5}
PARTS = (eng.Zauberkunstück_Teil1, eng.Zauberkunstück_Teil2, eng.Zauberkunstück_Teil3)
UNKNOWN_CARD = eng.Attacke(name='Unrevealed', text='', type=0, keywords=[eng.Passiv])
DAMAGE = {
    'Finale': 150, 'Verrat': 80, 'Schwertschlag': 100, 'Seelenschlag': 120,
    'Geheime Mission': 90, 'Sichere und geheime Mission': 60, 'Sicherer Schlag': 90,
    'Gelbe Karte': 100, 'Letzter Wille': 100, 'Messerstich': 20, 'Messerwürfe': 80,
    'Feuerkobold': 50, 'Schild und Schwert': 50, 'Sandsturm': 50,
    'Schuss und Schlag': 100, eng.geheimnis1.name: 100, eng.geheimnis2.name: 100,
    'Gedankenkontrolle': 60,
}
SECRETS = (50, 37, 45, 37, 36, 36, 85, 32, 60, 110)
CONSTANTS = {id(value): value for value in vars(eng).values()
             if isinstance(value, (eng.Attacke, eng.Keyword))}
CONSTANTS[id(UNKNOWN_CARD)] = UNKNOWN_CARD
CATALOG = {key: card for key, card in vars(eng).items() if isinstance(card, eng.Attacke) and card.type in (0, 1)}
CARD_KEYS = {(card.name, card.type): key for key, card in CATALOG.items()}


def keys(ability):
    return set(ability.attacke.keywords) | set(ability.x_keywords)


def remaining(owner, ability, *, second_chance=None):
    limits = [key.value for key in keys(ability) if key.category == 0]
    if not limits:
        return None
    if second_chance is None:
        second_chance = any(card.attacke is eng.Zweite_Chance for card in owner.stats.attacken)
    return max(0, min(limits) + second_chance - ability.n_used)


def can_play(lobby, owner, ability, engine=eng):
    if lobby.phase != 2 or lobby.priority != owner.spieler_id:
        return False
    targets = ability.attacke.targets
    if targets[2] and not any((targets[0], targets[1], targets[3])) and not any(
            entry.ausgeführt == 0 for entry in lobby.stack.attacken):
        return False
    if (ability.attacke.name in COUNTERS and hasattr(engine, 'counter_target_indices')
            and not engine.counter_target_indices(lobby, ability.attacke, owner.spieler_id)):
        return False
    own_turn = engine.is_my_turn(lobby, owner)
    used = owner.stats.atk_eingesetzt
    return engine.is_possible(keys(ability), lobby.turntime // 5 - ability.last_used // 5,
                           ability.n_used, any(card.attacke is engine.Zweite_Chance for card in owner.stats.attacken),
                           not lobby.reaktion and own_turn and lobby.turntime % 5 == 2, own_turn,
                           not used[0], used != (True, True))


def rotation_key(cards):
    if cards[:len(WALL_SPAM_CORE)] == WALL_SPAM_CORE:
        return SPAM_CORE + cards[len(WALL_SPAM_CORE):]
    return cards


def new_loadout(previous=None, profile=None):
    completed = hasattr(eng, 'ability_target_owner')
    # Original can leave a Fast Extra playable indefinitely in the off-turn
    # overlap. Keep the Schnell/Messerstich package in Completed practice.
    roster = BUILDS if completed else tuple(build for build in BUILDS if 'Schnell_Atk' not in build[0])
    history = (profile or {}).get('matches', ())
    roster += learning.learned_variants(roster, history)
    unseen = roster
    rotation = []
    last = rotation_key(tuple(history[-1]['own'])) if history else ()
    if previous:
        last = rotation_key(tuple(previous.get('base', ())) + tuple(previous.get('skirmishes', ())))
        rotation = [rotation_key(tuple(loadout)) for loadout in previous.get('practice_rotation', ())]
        if last not in rotation:
            rotation.append(last)
        unseen = [build for build in roster if build[0] + build[1] not in rotation]
        if not unseen:
            unseen = [build for build in roster if build[0] + build[1] != last]
            rotation = []
    elif last:
        unseen = [build for build in roster if build[0] + build[1] != last]
    rng = random.SystemRandom()
    base, skirmishes = learning.choose_loadout(unseen, last, history, rng)
    rotation.append(base + skirmishes)
    if base == SPAM_CORE:
        base = rng.choice((SPAM_CORE, WALL_SPAM_CORE))
    return dict(base=list(base), skirmishes=list(skirmishes), flags=dict(start=True, end=True, react=True),
                practice_rotation=[list(loadout) for loadout in rotation])


def public_card_key(card):
    if card.name.startswith('Zauberkunst'):
        return 'Zauberkunststück'
    return CARD_KEYS.get((card.name, card.type))


def revealed_cards(lobby, viewer):
    learner = lobby.clients[viewer].spieler
    shown = {public_card_key(known.attacke) for known in learner.atk_known}
    shown.update(public_card_key(play.attacke) for play in lobby.stack.attacken
                 if play.owner.spieler_id != viewer and play.attacke.type in (0, 1))
    shown.discard(None)
    return shown


def opening_initiative(player):
    """Approximate the first main phase in HP units, with a discount for resets."""
    attacks = [card for card in player.stats.attacken if eng.Passiv not in keys(card)]
    names = {card.attacke.name for card in attacks}
    early = max((spell_damage(card.attacke, player) for card in attacks
                 if eng.Extra not in keys(card) and card.attacke is not eng.Finale), default=0)
    value = 20 + .49 * early
    if names & {'Gelbe Karte', 'Freund der Tiere', 'Feuerkobold', 'Hartes Training'}:
        value += 14
    if {'Gleichheit', 'Spiegelschild'} <= names:
        value += 24
    if names & {'Konter', 'Zwei Wünsche'}:
        value -= 9
    return max(25, min(95, value))


async def bid(lobby):
    opponent, player = (client.spieler for client in lobby.clients)
    profile = getattr(lobby, 'practice_profile', {})
    initiative = opening_initiative(player)
    edge = await opening_edge(lobby)
    if edge is not None:
        initiative = .60 * initiative + .40 * max(0, min(130, edge))
    return learning.choose_bid(initiative, max(0, player.stats.leben - 200),
                               max(0, opponent.stats.leben - 200), profile.get('bids', ()),
                               random.SystemRandom())


def side(lobby, pid):
    player = lobby.clients[pid].spieler
    return [player, *player.monster]


def character(lobby, pid, index):
    return side(lobby, pid)[index]


def spell_damage(ability, owner):
    if ability.name == 'Schaden':
        return int(ability.text.split()[0])
    if ability.name == 'Langsam, aber sicher':
        return 10 * (1 + owner.stats.n_attacken)
    if ability.name == 'Meister der Magie':
        return 30 * len(owner.stats.ausgelöst)
    if ability.name == 'Finales Ritual':
        return owner.stats.n_selbstschaden
    if ability.name == 'Gedankenkontrolle' and ability.type == 0:
        return 0
    return DAMAGE.get(ability.name.removesuffix(' (WIP)'), 0)


def ability_value(owner, ability):
    card = ability.attacke
    name = card.name
    hit = spell_damage(card, owner)
    if name in COUNTERS:
        return 86 if name in ('Konter', 'Zwei Wünsche') else 47
    if name in ('Metallschild', 'Grüne Wiese', 'Schneesturm', 'Zyklus des Lebens'):
        return 75
    if name == 'Lebenslehre':
        return 65
    if name == 'Prestige':
        return min(180, 34 * len(owner.stats.ausgelöst))
    if name.startswith('Zauberkunst'):
        return 64
    if name in HEALING or name in ('Spiegelschild', 'Lebender Schild', 'Waffen weg!'):
        return 65
    return max(hit, 35 if name in ('Gleichheit', 'Ruhe', 'Wieder normal', 'Lebender Baum', 'Wand') else 0)


def sacrifice_value(lobby, pid):
    monsters = character(lobby, pid, 0).monster
    if not monsters:
        return 0
    return max(monster.stats.leben for monster in monsters) * (1 + .25 * min(4, len(monsters) - 1))


def sacrifice_reserve(mage, card):
    """Estimate two accessible sacrifices, including life shared on revival."""
    health = sorted((unit.stats.leben for unit in mage.monster), reverse=True)
    if not health:
        return 0
    fast = eng.Schnell in keys(card) and eng.nicht_Schnell not in keys(card)
    ready = .94 if fast else .90
    # A sacrifice also buffs the next victim. Zyklus can bring one back
    # before the bonus is distributed, even with just one living monster.
    second = health[1] if len(health) > 1 else 0
    if (mage.gy and any(c.attacke is eng.Zyklus_des_Lebens for c in mage.stats.attacken)
            and any(not unit.stats.spott and unit.stats.leben == health[0] for unit in mage.monster)):
        second = max(second, sum(unit.stats.maxLeben for unit in mage.gy) / len(mage.gy))
    return ready * health[0] + (.48 * (health[0] + second) if second else 0)


def ability_impact(lobby, owner, card, target):
    hit = expected_damage(lobby, owner, card, target)
    ability = card.attacke
    if ability is eng.Opfer:
        return sacrifice_value(lobby, owner.spieler_id)
    if ability is eng.Freund_der_Tiere:
        # A new animal creates a 50-damage action in each future round.
        return 105 + min(35, 10 * len(character(lobby, owner.spieler_id, 0).monster))
    if ability is eng.Lebender_Baum:
        return 55
    if ability is eng.Wand:
        return 42
    if ability is eng.Alles_wird_gut:
        return 55 * min(2, len(character(lobby, owner.spieler_id, 0).gy))
    if ability is eng.Feuerkobold:
        return hit + 23
    if ability is eng.Lebenslehre and character(lobby, owner.spieler_id, 0).monster:
        return 86
    if ability is eng.Über_dem_Horizont:
        return 94
    if ability in (eng.Hartes_Training, eng.Feurige_Waffen):
        seen = character(lobby, 1 - owner.spieler_id, 0).atk_known
        hits = max((MULTIHIT.get(known.attacke.name, 1) for known in seen), default=1)
        return 30 + hits * (getattr(eng, 'HARTES_TRAINING_RAGE', 15) if ability is eng.Hartes_Training else 10)
    if ability is eng.Sandsturm:
        for unit in character(lobby, 1 - owner.spieler_id, 0).monster:
            damage = expected_damage(lobby, owner, card, unit)
            hit += min(unit.stats.leben, damage) + (36 if damage >= unit.stats.leben else 0)
        return hit
    if ability is eng.Zellteilung and character(lobby, owner.spieler_id, 0).monster:
        return 65
    return hit


def live_passive(owner, card):
    """Whether removing this card can still change any rule in the duel."""
    if card.attacke is UNKNOWN_CARD or eng.Passiv not in keys(card) or card.attacke.name in SETUP_PASSIVES:
        return False
    if card.attacke is eng.Zweite_Chance:
        return not any(other is not card and other.attacke is eng.Zweite_Chance
                       for other in owner.stats.attacken) and any(
            remaining(owner, other, second_chance=True) for other in owner.stats.attacken)
    return True


def stack_targets(lobby, pid, ability):
    result = []
    eligible = None
    if ability.name in COUNTERS and hasattr(eng, 'counter_target_indices'):
        eligible = set(eng.counter_target_indices(lobby, ability, pid))
    for index, entry in enumerate(lobby.stack.attacken):
        if entry.ausgeführt or entry.owner.spieler_id == pid:
            continue
        if eligible is not None:
            if index not in eligible:
                continue
        else:
            if ability.name in COUNTERS and not eng.ist_konterbar(entry.attacke):
                continue
            if ability.name == 'Bitte extra!' and eng.Extra not in entry.attacke.keywords:
                continue
            if ability.name == 'Einen Schritt voraus' and not eng.is_konter_attacke(entry.attacke):
                continue
        if ability is eng.Schild_und_Schwert and (
                entry.nodmg or entry.attacke.name in FIXED_DAMAGE or not spell_damage(entry.attacke, entry.owner)):
            continue
        threat = ability_impact(lobby, entry.owner, eng.AttackeBesitz(entry.attacke), character(lobby, pid, 0))
        if entry.t_1 is not None and entry.t_1.spieler_id == pid:
            threat += 20
            if threat >= entry.t_1.stats.leben:
                threat += 100
        if entry.attacke.name in COUNTERS and entry.t_stk is not None:
            prior = lobby.stack.attacken[entry.t_stk]
            if not prior.ausgeführt and prior.owner.spieler_id == pid:
                threat = max(threat, 25 + spell_damage(prior.attacke, prior.owner))
        result.append((threat, index))
    return [index for _, index in sorted(result)]


def lock_impact(lobby, owner, card, caster):
    """Value the plays a lock can deny in this matchup, after the reveal."""
    ability = card.attacke
    if eng.is_konter_attacke(ability):
        threats = []
        for unit in side(lobby, caster.spieler_id):
            for other in unit.stats.attacken:
                flags = keys(other)
                if eng.Passiv in flags or remaining(unit, other) == 0 or not eng.ist_konterbar(other.attacke):
                    continue
                if ability is eng.Einen_Schritt_voraus and not eng.is_konter_attacke(other.attacke):
                    continue
                if ability is eng.Bitte_extra and eng.Extra not in flags:
                    continue
                threats.append(ability_value(unit, other))
        return min(100, 30 + .55 * max(threats)) if threats else 0
    impact = ability_impact(lobby, owner, card, caster)
    if ability is eng.Lehren and character(lobby, owner.spieler_id, 0).monster:
        impact = expected_damage(lobby, owner, eng.AttackeBesitz(eng.Schwertschlag), caster)
    if ability is eng.Geschwindigkeitstraining and any(
            c.attacke in (eng.Opfer, eng.Spiegelschild) and eng.Schnell not in keys(c)
            and remaining(owner, c) != 0 for c in owner.stats.attacken):
        impact = 50
    if spell_damage(ability, owner) and impact >= caster.stats.leben:
        impact += 150
    return max(1, impact, .5 * ability_value(owner, card))


def ability_targets(lobby, pid, name, friendly_pid=None, copy_owner=None, forced=None):
    seen = lobby.clients[pid].spieler.atk_known
    enemy = character(lobby, 1 - pid, 0)
    caster = character(lobby, pid, 0)
    defensive_training = None
    if name == 'Geschwindigkeitstraining':
        names = {card.attacke.name for card in caster.stats.attacken}
        if {'Opfer', 'Lebender Baum'} <= names:
            defensive_training = eng.Opfer
        elif {'Gleichheit', 'Spiegelschild'} <= names:
            defensive_training = eng.Spiegelschild
    candidates = []
    for target_pid in (pid, 1 - pid):
        if friendly_pid is not None and target_pid != friendly_pid:
            continue
        for index, owner in enumerate(side(lobby, target_pid)):
            if copy_owner is not None and owner is not copy_owner:
                continue
            for slot, card in enumerate(owner.stats.attacken):
                if target_pid != pid and index == 0 and not any(card is known for known in seen):
                    continue
                if forced is not None and not any(card is match for match in forced):
                    continue
                card_keys = keys(card)
                if copy_owner is not None and (card.attacke.name == name or any(k.category in (0, 1) for k in card_keys)):
                    continue
                if name in ('Schnell', 'Schneller', 'Geschwindigkeitstraining') and (
                        target_pid != pid or eng.Passiv in card_keys or eng.nicht_Schnell in card_keys
                        or eng.Schnell in card_keys):
                    continue
                if defensive_training is not None and (
                        owner is not caster or card.attacke is not defensive_training or remaining(owner, card) == 0):
                    continue
                if name == 'Schneller':
                    if spell_damage(card.attacke, owner) and card.attacke.name not in FIXED_DAMAGE:
                        continue
                    # The grant expires at the turn boundary. Check whether
                    # the recipient can use the card during this turn.
                    accelerated = replace(card, x_keywords=[*card.x_keywords, eng.Schnell, eng.kein_Schaden])
                    if not can_play(lobby, owner, accelerated):
                        continue
                if name == 'Wieder normal' and not live_passive(owner, card):
                    continue
                if name == 'Wieder normal' and target_pid == pid and card.attacke not in (eng.Schneesturm, eng.Grüne_Wiese):
                    continue
                if name == 'Wachsames Auge' and (target_pid == pid or eng.Passiv in card_keys or remaining(owner, card) == 0):
                    continue
                if forced is not None and (eng.Passiv in card_keys or remaining(owner, card) == 0):
                    continue
                value = ability_value(owner, card)
                if name == 'Wachsames Auge':
                    value = lock_impact(lobby, owner, card, caster)
                    if getattr(card, 'watch_lock_stamp', None) == card.last_used and card.last_used > lobby.turntime:
                        value *= .25
                    elif any(key.category == 1 and 2 * key.value + card.last_used // 5 > lobby.turntime // 5 + 2
                             for key in card_keys):
                        value *= .25
                if name in ('Schnell', 'Schneller', 'Geschwindigkeitstraining', 'Lebenslehre'):
                    value = max(value, ability_impact(lobby, owner, card, enemy))
                if name == 'Wieder normal':
                    if card.attacke is eng.Zweite_Chance:
                        value += 25 * sum(bool(remaining(owner, other)) for other in owner.stats.attacken)
                    if target_pid != pid:
                        value += 30
                if name == 'Schnell' and card.attacke is eng.Messerstich:
                    value += 65
                candidates.append((value, (target_pid, index), slot))
    return sorted(candidates, reverse=True)


def urgent_sacrifice_targets(lobby, mage, allies):
    enemy = character(lobby, 1 - mage.spieler_id, 0)
    seen = {id(card) for card in mage.atk_known}
    known_hits = [expected_damage(lobby, enemy, card, mage) for card in enemy.stats.attacken
                  if id(card) in seen and remaining(enemy, card) != 0 and eng.Passiv not in keys(card)]
    if any(id(card) not in seen for card in enemy.stats.attacken):
        known_hits.append(max(0, 80 + lobby.atkmod))
    incoming = max(known_hits, default=0)
    for monster in enemy.monster:
        regular, _, extra, _ = attack_pressure(lobby, monster, mage, 0)
        incoming += regular + extra
    targets = list(range(1, len(allies)))
    if mage.stats.leben <= incoming + 105:
        return targets
    # Keep growing the grove while healthy. Save a tree that is already
    # targeted, including by a pending spell that hits the entire side.
    threatened = [entry for entry in lobby.stack.attacken if entry.ausgeführt == 0
                  and entry.owner.spieler_id == enemy.spieler_id and not entry.nodmg
                  and spell_damage(entry.attacke, entry.owner)]
    return [i for i in targets if any(entry.t_1 is allies[i] or entry.attacke is eng.Sandsturm
                                       for entry in threatened)]


def character_targets(lobby, pid, ability, second=False, *, opponent=False):
    name = ability.name.removesuffix(' (WIP)')
    if name in HEALING:
        allies = side(lobby, pid)
        return [(pid, i) for i in sorted(range(len(allies)), key=lambda i:
                (allies[i].stats.maxLeben - allies[i].stats.leben) * (1 if i == 0 else .7), reverse=True)[:3]
                if allies[i].stats.leben < allies[i].stats.maxLeben]
    if name in ('Über dem Horizont', 'Lebender Schild', 'Opfer', 'Zellteilung', 'Lebenslehre', 'Lehren'):
        allies = side(lobby, pid)
        if name == 'Über dem Horizont':
            return [(pid, 0)]
        if name == 'Lebender Schild':
            if any(unit.stats.spott for unit in allies[1:]):
                return []
            return [(pid, i) for i in sorted(range(1, len(allies)), key=lambda i: allies[i].stats.leben, reverse=True)[:3]]
        targets = range(1, len(allies))
        # A player can cash in a tree even at full health. The bot's own
        # preference to grow its grove must not hide that reply in search.
        if ability is eng.Opfer and not opponent and len(allies) > 1 and any(
                card.attacke is eng.Lebender_Baum for card in allies[0].stats.attacken):
            targets = urgent_sacrifice_targets(lobby, allies[0], allies)
        return [(pid, i) for i in sorted(targets, key=lambda i: allies[i].stats.leben, reverse=True)[:4]]
    enemies = side(lobby, 1 - pid)
    if name == 'Gutes Auge':
        return [(1 - pid, i) for i, unit in enumerate(enemies) if unit.stats.geheimnisse]
    if name == 'Doppelter Spott':
        if not enemies[0].stats.spott and any(unit.stats.spott for unit in enemies[1:]):
            return [(1 - pid, 0)]
        return []
    if name == 'Schuss und Schlag' and second:
        return [None, (1 - pid, 0), *[(1 - pid, i) for i in range(1, min(len(enemies), 4))]]
    taunts = [i for i, unit in enumerate(enemies) if unit.stats.spott]
    if taunts and name not in ('Schuss und Schlag',):
        return [(1 - pid, i) for i in taunts[:5]]
    known = lobby.clients[pid].spieler.atk_known
    can_sacrifice = any(card.attacke is eng.Opfer and remaining(enemies[0], card) != 0
                        and any(card is seen for seen in known) for card in enemies[0].stats.attacken)
    monsters = sorted(range(1, len(enemies)), key=lambda i:
                      sum(ability_value(enemies[i], card) for card in enemies[i].stats.attacken)
                      + (.65 if can_sacrifice else -.25) * enemies[i].stats.leben, reverse=True)
    return [(1 - pid, i) for i in [0, *monsters[:4]]]


@dataclass(frozen=True)
class Move:
    owner: int
    slot: int
    first: tuple | None
    ability_slot: int | None
    stack: int | None
    second: tuple | None


def monster_main_damage(lobby, monster, target):
    if monster.stats.atk_eingesetzt[0]:
        return 0
    second_chance = any(card.attacke is eng.Zweite_Chance for card in monster.stats.attacken)
    return max((expected_damage(lobby, monster, card, target) for card in monster.stats.attacken
                if eng.is_possible(keys(card), lobby.turntime // 5 - card.last_used // 5, card.n_used,
                                   second_chance, True, True, True, True)), default=0)


def removable_monster_threat(lobby, owner, card, monster, meadow):
    if monster.stats.spiegelschilder or monster.stats.letzte_chancen:
        return 0
    hit = expected_damage(lobby, owner, card, monster, off_turn=True, meadow=meadow)
    return (monster_main_damage(lobby, monster, character(lobby, owner.spieler_id, 0))
            if hit >= monster.stats.leben else 0)


def waits_for_later_window(lobby, owner, card):
    ability = card.attacke
    name = ability.name
    mage = character(lobby, owner.spieler_id, 0)
    enemy = character(lobby, 1 - owner.spieler_id, 0)
    own_turn = eng.is_my_turn(lobby, owner)
    snow_control = ability is eng.Schild_und_Schwert and any(
        card.attacke in (eng.Konter, eng.Zwei_Wünsche) and remaining(mage, card) != 0
        for card in mage.stats.attacken)
    if ((ability is eng.Verrat or snow_control) and not owner.is_monster
            and not lobby.reaktion and mage.stop_start):
        # An unused normal slot can still be spent in the next opposing turn.
        # Moving the same attack there makes the opponent pay the snow tax.
        snow = count_passive(lobby, eng.Schneesturm)
        if snow:
            if ability is eng.Verrat and not own_turn and not owner.stats.atk_eingesetzt[0]:
                return False
            if own_turn and (lobby.turntime < 245 or not hasattr(eng, 'ability_target_owner')):
                hit = expected_damage(lobby, owner, card, enemy)
                meadow = count_passive(lobby, eng.Grüne_Wiese)
                later = expected_damage(lobby, owner, card, enemy, off_turn=True, meadow=meadow)
                taunted = not enemy.stats.spott and any(monster.stats.spott for monster in enemy.monster)
                can_finish = hit >= enemy.stats.leben and not taunted and not enemy.stats.spiegelschilder
                targets = (character(lobby, *target) for target in character_targets(lobby, owner.spieler_id, ability)
                           if target[1] != 0)
                can_clear = any(not monster.stats.spiegelschilder and not monster.stats.letzte_chancen
                                and expected_damage(lobby, owner, card, monster) >= monster.stats.leben
                                and (monster.stats.spott or any(spell_damage(spell.attacke, monster) > 0
                                                               for spell in monster.stats.attacken))
                                for monster in targets)
                if not can_finish and not can_clear and later + 20 * snow >= hit:
                    return True
    if not lobby.reaktion and lobby.turntime % 5 < 2 and mage.stop_end:
        # Both sides still have main/end windows ahead. Keep the same slot and
        # learn what the other player does first. Schnell's grant is the exception:
        # it must already be on the schedule before the desired end phase begins.
        if ability in (eng.Schnell_Atk, eng.Schneller):
            return False
        if not own_turn:
            meadow = count_passive(lobby, eng.Grüne_Wiese)
            # Waiting gives a ready monster its attack. Let search compare
            # stopping it now with the cost of borrowing the next slot.
            if any(removable_monster_threat(lobby, owner, card, other, meadow) for other in enemy.monster):
                return False
            if (not owner.stats.atk_eingesetzt[0] and eng.Schnell in card.x_keywords
                    and ability not in (eng.Über_dem_Horizont, eng.Heilung2)):
                return False
        if ability is eng.Ruhe and not own_turn and not owner.stats.atk_eingesetzt[0]:
            return False
        meadow = count_passive(lobby, eng.Grüne_Wiese) if not own_turn else 0
        damage = expected_damage(lobby, owner, card, enemy, off_turn=not own_turn, meadow=meadow)
        if not own_turn and not owner.is_monster:
            damage += 10 * count_passive(lobby, eng.Schneesturm)
        return damage < enemy.stats.leben
    if ability is eng.Über_dem_Horizont and not own_turn and owner.stats.atk_eingesetzt[0]:
        if not lobby.reaktion:
            return mage.stats.leben > 100
        # Don't spend the upcoming main slot on health that can safely wait.
        # Check the whole pending stack, including a possible second Gelbe Karte.
        threat = sum(expected_damage(lobby, pending.owner, eng.AttackeBesitz(pending.attacke), mage)
                     + max(0, pending.mod) for pending in lobby.stack.attacken
                     if pending.ausgeführt == 0 and pending.owner.spieler_id != mage.spieler_id
                     and not pending.nodmg and (pending.t_1 is mage or pending.attacke is eng.Sandsturm))
        return mage.stats.leben > max(45, threat + 25)
    return False


def meaningful_equalization(lobby, owner):
    allies = side(lobby, owner.spieler_id)
    mage = allies[0]
    enemy, *monsters = side(lobby, 1 - owner.spieler_id)
    swing = enemy.stats.leben - mage.stats.leben
    if swing <= 0:
        return False
    if swing >= 60 or enemy.stats.maxLeben - mage.stats.maxLeben >= 100:
        return True
    blocked = not enemy.stats.spott and any(monster.stats.spott for monster in monsters)
    # A small reduction is worth its slot only if it opens a finishing line.
    # A target that was already in range of the same attack gains nothing here.
    for ally in allies:
        for card in ally.stats.attacken:
            if remaining(ally, card) == 0 or (blocked and card.attacke is not eng.Sandsturm):
                continue
            hit = expected_damage(lobby, ally, card, enemy)
            if mage.stats.leben <= hit < enemy.stats.leben:
                return True
    return False


def moves(lobby, *, opponent=False):
    yield None  # Passing is always a legal choice.
    pid = lobby.priority
    for index, owner in enumerate(side(lobby, pid)):
        for slot, card in enumerate(owner.stats.attacken):
            if not can_play(lobby, owner, card) or waits_for_later_window(lobby, owner, card):
                continue
            ability = card.attacke
            name = ability.name
            if name == 'Schaden' and not (spell_damage(ability, owner) or owner.stats.wut or owner.stats.dmgmod):
                continue
            if name == 'Prestige' and not owner.stats.ausgelöst:
                continue
            if ability is eng.Alles_wird_gut and not character(lobby, pid, 0).gy:
                continue
            if name == 'Gleichheit' and not meaningful_equalization(lobby, owner):
                continue
            if name == 'Grüne Karte':
                own_yellow = any(ab.attacke is eng.Gelbe_Karte and remaining(owner, ab)
                                 for ab in owner.stats.attacken)
                enemy = character(lobby, 1 - pid, 0)
                seen = character(lobby, pid, 0).atk_known
                enemy_yellow = any(any(ab is known for known in seen) and ab.attacke is eng.Gelbe_Karte
                                   and remaining(enemy, ab)
                                   for ab in enemy.stats.attacken)
                scaling = any(ab.attacke is eng.Langsam_aber_sicher for ab in owner.stats.attacken)
                if not ((lobby.n_gelbe_Karte == 2 and own_yellow)
                        or (lobby.n_gelbe_Karte == 1 and enemy_yellow and not own_yellow)
                        or (scaling and (lobby.n_gelbe_Karte != 2 or not enemy_yellow)
                            and (lobby.n_gelbe_Karte != 1 or not own_yellow))):
                    continue
            t1, ta, ts, t2 = ability.targets
            if ta:
                copy_owner = owner if name in ('Lebenslehre', 'Alles oder nichts') else None
                friendly = pid if name in ('Schnell', 'Schneller') else None
                first = [(target, ability_slot) for _, target, ability_slot in
                         ability_targets(lobby, pid, name, friendly, copy_owner)[:4]]
            elif t1:
                first = [(target, None) for target in character_targets(lobby, pid, ability, opponent=opponent)]
            else:
                first = [(None, None)]
            stack = stack_targets(lobby, pid, ability) if ts else [None]
            if name == 'Schild und Schwert' and not stack:
                if hasattr(eng, 'ability_target_owner'):
                    stack = [None]
                else:
                    stack = [i for i, entry in enumerate(lobby.stack.attacken) if not entry.ausgeführt]
            second = character_targets(lobby, pid, ability, second=True) if t2 else [None]
            if name.startswith('Schuss und Schlag') and not hasattr(eng, 'ability_target_owner'):
                continue
            for target, target_slot in first:
                for pending in stack[-4:]:
                    for extra in second:
                        if name.startswith('Schuss und Schlag') and extra is not None and target == extra:
                            continue
                        yield Move(index, slot, target, target_slot, pending, extra)


async def apply(lobby, move):
    if move is None:
        await eng.passen(lobby)
        return
    pid = lobby.priority
    owner = character(lobby, pid, move.owner)
    card = owner.stats.attacken[move.slot]
    first = character(lobby, *move.first) if move.first is not None else None
    second = character(lobby, *move.second) if move.second is not None else None
    target_card = first.stats.attacken[move.ability_slot] if move.ability_slot is not None else None
    if target_card is not None:
        known = lobby.clients[1 - first.spieler_id].spieler.atk_known
        if not any(target_card is shown for shown in known):
            known.append(target_card)
    await eng.attacke_einsetzen(lobby, owner, card, first, target_card, move.stack, second)


class TargetPolicy:
    """Resolve targets that the engine asks for while an effect is resolving."""

    def __init__(self, lobby, pid):
        self.lobby = lobby
        self.pid = pid
        self.secret = None

    def effect(self):
        if self.secret is not None:
            ability, self.secret = self.secret, None
            return ability
        for entry in reversed(self.lobby.stack.attacken):
            if entry.ausgeführt == 1:
                if entry.t_atk is not None and entry.attacke.name in ('Gedankenkontrolle', 'Alles oder nichts'):
                    return entry.t_atk.attacke
                return entry.attacke
        return eng.Schwertschlag

    async def message(self, message):
        if message.startswith('Frage nach Zielen für ') and self.lobby.priority == self.pid:
            self.secret = next((secret.attacke for secret in eng.all_geheimnisse
                                if any(secret.attacke.targets) and
                                message.startswith(f'Frage nach Zielen für {secret.attacke.name} (')), None)

    async def win(self):
        return True

    async def getcharactertarget(self):
        targets = character_targets(self.lobby, self.pid, self.effect())
        return character(self.lobby, *(targets[0] if targets else (self.pid, 0)))

    async def getatktarget(self, friendly_ability_pid=None, *, copy_owner=None, mind_control_targets=None):
        name = self.effect().name
        candidates = ability_targets(self.lobby, self.pid, name, friendly_ability_pid, copy_owner, mind_control_targets)
        if candidates:
            _, target, slot = candidates[0]
            owner = character(self.lobby, *target)
            return owner, owner.stats.attacken[slot]
        if mind_control_targets:
            for owner in side(self.lobby, 1 - self.pid):
                for card in owner.stats.attacken:
                    if any(card is allowed for allowed in mind_control_targets):
                        return owner, card
        owner = copy_owner or character(self.lobby, self.pid if friendly_ability_pid is None else friendly_ability_pid, 0)
        return owner, owner.stats.attacken[0]

    async def getstacktarget(self, allowed=None):
        candidates = stack_targets(self.lobby, self.pid, self.effect())
        if allowed is not None:
            return next((index for index in reversed(candidates) if index in allowed), allowed[-1])
        return candidates[-1] if candidates else next((i for i in range(len(self.lobby.stack.attacken) - 1, -1, -1)
                    if not self.lobby.stack.attacken[i].ausgeführt), 0)


def clone(lobby):
    # All ability and keyword definitions are immutable. Keeping their identities
    # also preserves the engine's passive and cooldown rules across simulations.
    memo = CONSTANTS.copy()
    # Resolved history is read-only. Keep indices stable for live counters
    # without recursively copying every past target on each search branch.
    for entry in lobby.stack.attacken:
        if entry.ausgeführt:
            memo[id(entry)] = entry
    profile = getattr(lobby, 'practice_profile', None)
    if profile is not None:
        # Hypothetical moves never write to the session's learned history.
        memo[id(profile)] = profile
    for client in lobby.clients:
        memo[id(client.client)] = None
    copied = copy.deepcopy(lobby, memo)
    for pid, client in enumerate(copied.clients):
        client.client = TargetPolicy(copied, pid)
    return copied


def belief(lobby, pid, rng, sample):
    copied = clone(lobby)
    own = copied.clients[pid].spieler
    enemy = copied.clients[1 - pid].spieler
    known = {id(card) for card in own.atk_known}
    visible = [card for card in enemy.stats.attacken if id(card) in known]
    fingerprints = {(card.attacke.name, card.attacke.type) for card in visible}
    knows_parts = any(name.startswith('Zauberkunst') for name, _ in fingerprints)
    if knows_parts:
        fingerprints.add((eng.Zauberkunststück.name, eng.Zauberkunststück.type))
    pools = [[getattr(eng, key) for key in (*base, *skirmishes)] for base, skirmishes in BUILDS]
    passives = {(card.attacke.name, card.attacke.type) for card in visible if eng.Passiv in card.attacke.keywords}

    def match_score(cards):
        return sum((3 if eng.Passiv in card.keywords else 6) if (card.name, card.type) in fingerprints
                   else -5 if eng.Passiv in card.keywords else 0 for card in cards)

    history = getattr(lobby, 'practice_profile', {}).get('matches', ())
    learned = [[CATALOG[key] for key in match['seen'] if key in CATALOG] for match in reversed(history)]
    # Repeated compatible matches can inform the opening before an active is
    # revealed. Keep an independent second world until further evidence arrives.
    repeated = {}
    for row in learned:
        signature = tuple((card.name, card.type) for card in row)
        if passives and passives.issubset(signature):
            repeated[signature] = repeated.get(signature, 0) + 1
    candidates = [(match_score(row) + min(4, repeated.get(tuple((card.name, card.type) for card in row), 0)), row)
                  for row in learned]
    candidates += [(match_score(row), row) for row in pools]
    candidates.sort(key=lambda pair: pair[0], reverse=True)
    pressure = (eng.Schwertschlag, eng.Verrat, eng.Messerstich, eng.Heilung, eng.Konter)
    control = (eng.Verrat, eng.Konter, eng.Sicherer_Schlag, eng.Über_dem_Horizont, eng.Sandsturm)
    guesses = [replace(part, type=0) for part in PARTS if (part.name, 0) not in fingerprints] if knows_parts else []
    confidence, best = candidates[0]
    threshold = 8 if sample else 6
    pool = best if confidence >= threshold else ()
    if sample and pool:
        alternate = next((row for score, row in candidates if row != best
                          and score >= max(threshold, confidence - 3)), None)
        if alternate is not None:
            pool = alternate
    if pool and pool not in learned and len(fingerprints - passives) < 2:
        # A partial match with the bot's own roster is weak evidence about
        # reaction timing. Use the regular repeatable attack until there is
        # more evidence for this particular template's timing.
        for quick, normal in ((eng.Sichere_und_geheime_Mission, eng.Sicherer_Schlag),
                              (eng.Verrat, eng.Schwertschlag)):
            if (quick in pool and normal not in pool and (quick.name, quick.type) not in fingerprints
                    and (normal.name, normal.type) not in fingerprints):
                pool = [normal if card is quick else card for card in pool]
                break
    skirmishes = any(card.attacke is eng.Immer_vorbereitet for card in own.atk_known)
    for card in (*pool, *(control if sample else pressure)):
        if (eng.Passiv in card.keywords or (card.name, card.type) in fingerprints
                or (card.type == 1 and not skirmishes)):
            continue
        if card is eng.Zauberkunststück:
            guesses.extend(replace(part, type=0) for part in PARTS)
        else:
            guesses.append(card)
        fingerprints.add((card.name, card.type))

    # Infer slot counts from public passives and reveals. Never inspect a
    # hidden card's type. A full core leaves only skirmishes to predict.
    missing = len(enemy.stats.attacken) - len(visible)
    skirmish_slots = min(missing, max(0, 3 * skirmishes - sum(card.attacke.type == 1 for card in visible)))
    core_slots = max(0, missing - skirmish_slots)
    filler = (eng.Sandsturm, eng.Heilung2, eng.Einen_Schritt_voraus) if sample else (
        eng.Einen_Schritt_voraus, eng.Wachsames_Auge2, eng.Grüne_Karte)
    guesses.extend(card for card in filler if (card.name, card.type) not in fingerprints)
    claims = iter([card for card in guesses if card.type == 0][:core_slots]
                  + [card for card in guesses if card.type == 1][:skirmish_slots])
    # Keep every revealed card in its live slot. Move targets computed before
    # projection must still identify the same object when a branch is simulated.
    enemy.stats.attacken = [card if id(card) in known else eng.AttackeBesitz(next(claims, UNKNOWN_CARD))
                            for card in enemy.stats.attacken]
    for unit in side(copied, 1 - pid):
        pool = eng.all_geheimnisse[:7] if knows_parts else eng.all_geheimnisse
        unit.stats.geheimnisse = [replace(rng.choice(pool), acquired_at=secret.acquired_at)
                                  for secret in unit.stats.geheimnisse]
        if unit is enemy:
            for card in enemy.stats.attacken:
                if card.attacke.name.startswith('Zauberkunst'):
                    card.attacke = replace(card.attacke, extra_info=rng.randrange(7))
    return copied


def secret_value(secret):
    return next((value for template, value in zip(eng.all_geheimnisse, SECRETS)
                 if template.attacke.name == secret.attacke.name), 0)


def count_passive(lobby, ability):
    return sum(card.attacke is ability for pid in (0, 1) for unit in side(lobby, pid)
               for card in unit.stats.attacken)


def expected_damage(lobby, owner, card, target, *, off_turn=False, meadow=0, calm=True, prepared=True, rage=True,
                    bonus=0):
    ability = card.attacke
    name = ability.name.removesuffix(' (WIP)')
    keywords = keys(card)
    if name in FIXED_DAMAGE:
        return DAMAGE[name]
    if eng.kein_Schaden in keywords:
        return 0
    base = spell_damage(ability, owner)
    if name == 'Gelbe Karte' and lobby.n_gelbe_Karte == 1:
        base = 250
    if not base and name != 'Schaden':
        return 0
    hits = MULTIHIT.get(name, 1)
    armor = 15 * sum(ab.attacke is eng.Metallschild for ab in target.stats.attacken)
    modifier = ((owner.stats.wut if rage else 0) + (owner.stats.dmgmod if prepared else 0)
                + (lobby.atkmod if calm else 0) - target.stats.reduction - armor
                - (20 * meadow if off_turn else 0) + bonus)
    return max(0, base + hits * modifier)


def attack_pressure(lobby, unit, enemy, meadow):
    repeatable = fast = extras = next_slot = 0
    for card in unit.stats.attacken:
        keywords = keys(card)
        left = remaining(unit, card)
        if eng.Passiv in keywords or left == 0:
            continue
        damage = expected_damage(lobby, unit, card, enemy, prepared=False)
        if eng.Extra in keywords:
            if left is None:
                extras += damage
            continue
        if unit.stats.dmgmod:
            prepared = expected_damage(lobby, unit, card, enemy)
        else:
            prepared = damage
        next_slot = max(next_slot, prepared, .65 * ability_value(unit, card))
        if eng.Schnell in keywords and eng.nicht_Schnell not in keywords:
            fast = max(fast, expected_damage(lobby, unit, card, enemy, off_turn=True, meadow=meadow,
                                             prepared=False))
        if left is None:
            cooldown = max((key.value for key in keywords if key.category == 1), default=1)
            repeatable = max(repeatable, damage / cooldown)
    return repeatable, fast, extras, next_slot


def sustained_damage_lost(lobby, caster, target, repeatable):
    if lobby.atkmod >= 0:
        return 0
    # Measure which repeatable damage Ruhe actually took away. Casting an
    # attack must not create a new penalty, and permanent rage can win back
    # lost damage rather than increasing the hypothetical loss.
    normal = max((expected_damage(lobby, caster, card, target, calm=False, prepared=False, rage=False)
                  / max((key.value for key in keys(card) if key.category == 1), default=1)
                  for card in caster.stats.attacken if remaining(caster, card) is None
                  and not keys(card) & {eng.Passiv, eng.Extra}), default=0)
    # Beyond the next exchange, repeated suppression matters less near lethal
    # or the turn limit. The regular pressure score already covers one exchange.
    if caster.is_monster:
        # A creature has its own slot. Removing it also costs an opposing
        # action, so suppressing several small attackers can be worth a main.
        future_turns = min(2, .65 + caster.stats.leben / 65)
    else:
        future_turns = min(3.4, caster.stats.leben / 82)
    if hasattr(eng, 'ability_target_owner'):
        future_turns = min(future_turns, max(0, (250 - lobby.turntime) / 10 - 1))
    return max(0, normal - repeatable) * future_turns


def counter_reserve(lobby, mage, enemy):
    """Value a normal slot that can carry into the opponent's next action."""
    used = mage.stats.atk_eingesetzt
    own_turn = eng.is_my_turn(lobby, mage)
    if not mage.stop_react or used[0] or (not own_turn and enemy.stats.atk_eingesetzt[0]):
        return 0
    turn = lobby.turntime // 5 + own_turn
    has_counter = any(card.attacke.name in ('Konter', 'Zwei Wünsche') and remaining(mage, card) != 0
                      and eng.is_possible(keys(card), turn - card.last_used // 5, card.n_used,
                                          remaining(mage, card) != remaining(mage, card, second_chance=False),
                                          False, False, True, True)
                      for card in mage.stats.attacken)
    if not has_counter:
        return 0
    threats = [ability_impact(lobby, enemy, card, mage) for card in enemy.stats.attacken
               if eng.ist_konterbar(card.attacke) and eng.Passiv not in keys(card)
               and remaining(enemy, card) != 0 and card.last_used // 5 <= turn - 2]
    threat = max(threats, default=0)
    return min(96, .57 * threat) + (18 if threat >= mage.stats.leben else 0)


def stored_damage_value(lobby, unit, enemy):
    if not unit.stats.dmgmod:
        return 0
    # Look at actual damage now and how much the reserve contributes once
    # remaining Extra buffs can raise per-hit damage above Ruhe's floor.
    followup = sum((remaining(unit, card) or 0) * (20 if card.attacke is eng.Wut else 10)
                   for card in unit.stats.attacken if card.attacke in (eng.Wut, eng.Feurige_Waffen))
    monsters = side(lobby, enemy.spieler_id)[1:]
    targets = [enemy, *monsters] if enemy.stats.spott or not any(m.stats.spott for m in monsters) else monsters
    value = 0
    bonuses = ((0, .48), (followup, .30)) if followup else ((0, .48),)
    for card in unit.stats.attacken:
        if remaining(unit, card) == 0 or keys(card) & {eng.Passiv, eng.kein_Schaden}:
            continue
        for target in targets:
            if target.stats.spiegelschilder:
                continue
            for bonus, discount in bonuses:
                hit = expected_damage(lobby, unit, card, target, bonus=bonus)
                base = expected_damage(lobby, unit, card, target, prepared=False, bonus=bonus)
                value = max(value, discount * (min(target.stats.leben, hit) - min(target.stats.leben, base)))
    return value


def locked_value(lobby, owner, card, target):
    if getattr(card, 'watch_lock_stamp', None) != card.last_used or card.last_used <= lobby.turntime:
        return 0
    own_turn = eng.is_my_turn(lobby, owner)
    turns = min(2, (card.last_used - lobby.turntime) / 10 + (.15 if own_turn else 0))
    value = lock_impact(lobby, owner, card, target)
    return .42 * turns * min(125, value)


def swift_option(lobby, owner, enemy):
    # A temporary grant only matters if it opens a useful cast within this
    # turn. Spending an unused older slot keeps the next main phase available.
    if owner.stats.atk_eingesetzt[0] or (eng.is_my_turn(lobby, owner) and lobby.turntime % 5 == 2):
        return 0
    values = (ability_impact(lobby, owner, card, enemy) for card in owner.stats.attacken
              if eng.Schnell in card.x_keywords and eng.kein_Schaden in card.x_keywords
              and eng.Schnell not in card.attacke.keywords and remaining(owner, card) != 0
              and (lobby.turntime // 5 - card.last_used // 5) > 1)
    return .44 * min(120, max(values, default=0))


def defensive_speed_value(lobby, mage, card, left):
    if left == 0 or eng.Schnell not in card.x_keywords or eng.kein_Schaden in card.x_keywords:
        return 0
    if card.attacke is eng.Spiegelschild:
        return 43 * min(2, left or 0)
    if card.attacke is eng.Opfer:
        fuel = sacrifice_value(lobby, mage.spieler_id)
        return 32 + min(72, .46 * fuel) if fuel else 0
    return 0


def position(lobby, pid, snow, meadow):
    mage, *monsters = side(lobby, pid)
    enemy = character(lobby, 1 - pid, 0)
    stats = mage.stats
    cards = stats.attacken
    score = stats.leben - max(0, 130 - stats.leben) * .32 + .07 * stats.maxLeben
    score += 62 * stats.spiegelschilder + 56 * stats.letzte_chancen + 2.45 * stats.wut
    score += stored_damage_value(lobby, mage, enemy)
    score += min(220, sum(secret_value(secret) for secret in stats.geheimnisse) * .72)
    score += min(15, 2 * len(mage.atk_known))
    score += counter_reserve(lobby, mage, enemy)
    score += swift_option(lobby, mage, enemy)
    for card in cards:
        name = card.attacke.name
        left = remaining(mage, card)
        if left != 0:
            score -= locked_value(lobby, mage, card, enemy)
        score += defensive_speed_value(lobby, mage, card, left)
        if left is not None:
            score += min(3, left) * min(34, 8 + .17 * ability_value(mage, card))
            if card.attacke is eng.Über_dem_Horizont:
                # This HP remains available at full health. Only discount the
                # reserve when we might die before getting another usable slot.
                score += min(2, left) * min(110, .74 * stats.leben)
        if name == 'Langsam, aber sicher':
            score += 7 * min(17, stats.n_attacken)
        elif name == 'Finales Ritual':
            score += .32 * min(210, stats.n_selbstschaden)
        elif name == 'Meister der Magie':
            score += 13 * min(12, len(stats.ausgelöst))
        elif name == 'Gelbe Karte' and left and lobby.n_gelbe_Karte == 1:
            score += 55
        elif name == 'Zyklus des Lebens' and mage.gy:
            score += 15 + 8 * min(4, len(mage.gy))
        elif card.attacke is eng.Opfer and left != 0:
            score += sacrifice_reserve(mage, card)
    repeatable, fast, extras, next_slot = attack_pressure(lobby, mage, enemy, meadow)
    score += .60 * repeatable + .21 * fast + .33 * extras
    round_damage = repeatable + extras
    score -= sustained_damage_lost(lobby, mage, enemy, repeatable)
    if stats.atk_eingesetzt[1] or (stats.atk_eingesetzt[0] and lobby.turntime % 5 < 2
                                   and eng.is_my_turn(lobby, mage)):
        # A normal ability used in reaction can spend the upcoming own-turn slot.
        score -= min(160, .88 * next_slot)
    extra_count = sum(eng.Extra in keys(card) and remaining(mage, card) != 0 for card in cards)
    score -= min(65, snow * (3 + 5 * extra_count))
    if stats.spott and monsters:
        score -= 11
    lessons = []
    if monsters and any(card.attacke is eng.Lebenslehre for card in cards):
        lessons = [eng.AttackeBesitz(card.attacke) for card in cards
                   if spell_damage(card.attacke, mage) and not any(key.category in (0, 1, 2) for key in keys(card))]
    teaching_potential = 0
    monster_value = 0
    taunt_factor = .57
    if monsters and any(card.attacke is eng.Doppelter_Spott and remaining(enemy, card)
                        for card in mage.atk_known):
        taunt_factor *= .45
    for monster in monsters:
        st = monster.stats
        repeatable, fast, extras, next_slot = attack_pressure(lobby, monster, enemy, meadow)
        durable_output = min(.55, max(0, st.leben - 50) / 180)
        monster_value += 6 + .16 * min(180, st.leben) + (1.28 + durable_output) * repeatable + .25 * fast + .55 * extras
        score -= sustained_damage_lost(lobby, monster, enemy, repeatable)
        if lessons:
            best_lesson = max((expected_damage(lobby, monster, lesson, enemy, prepared=False)
                               for lesson in lessons if all(known.attacke is not lesson.attacke for known in st.attacken)),
                              default=0)
            # Credit one viable student. A second untrained body still needs
            # a separate teaching action before it contributes that damage.
            teaching_potential = max(teaching_potential, .70 * (best_lesson - repeatable) * min(1, st.leben / 85))
        round_damage += repeatable + extras
        monster_value += max(0, next_slot - repeatable) * .32
        if st.atk_eingesetzt[1]:
            monster_value -= .55 * next_slot
        monster_value += taunt_factor * min(160, st.leben) if st.spott and not stats.spott else 0
        monster_value += .54 * sum(secret_value(secret) for secret in st.geheimnisse)
        monster_value += 2 * st.wut + stored_damage_value(lobby, monster, enemy)
    score += monster_value if monster_value <= 360 else 360 + .72 * (monster_value - 360)
    score += teaching_potential * min(1, stats.leben / 185)
    # Independent slots can close a duel even when neither mage has lethal alone.
    # Shields and Taunt give the defending mage more time to answer that pressure.
    cover = sum(unit.stats.leben for unit in enemy.monster if unit.stats.spott) if not enemy.stats.spott else 0
    safety = enemy.stats.leben + cover + 55 * (enemy.stats.spiegelschilder + enemy.stats.letzte_chancen)
    score += min(125, .58 * max(0, round_damage - .40 * safety))
    for event in lobby.events:
        entry = event.event
        if entry.owner.spieler_id == pid and entry.attacke.name == 'Event - Zellteilung' and entry.t_1 is not None:
            score += 40
        elif entry.owner.spieler_id == pid and entry.t_1 is not None and entry.t_1.spieler_id != pid:
            score += .52 * spell_damage(entry.attacke, entry.owner)
    return score


def evaluate(lobby, pid):
    if lobby.phase == 3:
        if lobby.winner == 'Tie':
            return 0
        return (10000 - lobby.turntime) * (1 if lobby.winner == lobby.clients[pid].spieler.name else -1)
    snow = count_passive(lobby, eng.Schneesturm)
    meadow = count_passive(lobby, eng.Grüne_Wiese)
    score = position(lobby, pid, snow, meadow) - position(lobby, 1 - pid, snow, meadow)
    # Growing armies can exceed the terminal score in raw HP. Reserve the
    # mate range for positions where the engine actually declared a winner.
    if abs(score) <= 4000:
        return score
    excess = abs(score) - 4000
    return (1 if score > 0 else -1) * (4000 + 4500 * excess / (4500 + excess))


class SearchExpired(Exception):
    pass


def prioritize_early_removal(lobby, best, candidates):
    pid = lobby.priority
    if best is None or lobby.reaktion or lobby.turntime % 5 != 1 or best.first != (1 - pid, 0):
        return best
    owner = character(lobby, pid, best.owner)
    card = owner.stats.attacken[best.slot]
    enemy = character(lobby, 1 - pid, 0)
    meadow = count_passive(lobby, eng.Grüne_Wiese)
    chip = expected_damage(lobby, owner, card, enemy, off_turn=True, meadow=meadow)
    if not chip or chip >= enemy.stats.leben:
        return best
    # Redirect the same cast when preventing a ready monster's swing is
    # worth more than a nonlethal hit to its mage.
    for move in candidates:
        if move is None or (move.owner, move.slot) != (best.owner, best.slot) or move.first == (1 - pid, 0):
            continue
        target = character(lobby, *move.first)
        if target.is_monster and not target.stats.geheimnisse:
            threat = removable_monster_threat(lobby, owner, card, target, meadow)
            removal = threat + .35 * min(threat, target.stats.leben)
            if removal > chip:
                best, chip = move, removal
    return best


def prepare_scaling_hit(lobby, best, ranked):
    if best is None or lobby.reaktion or lobby.turntime % 5 != 2:
        return best
    pid = lobby.priority
    owner = character(lobby, pid, best.owner)
    card = owner.stats.attacken[best.slot]
    if card.attacke is not eng.Langsam_aber_sicher or (not owner.is_monster and count_passive(lobby, eng.Schneesturm)):
        return best
    target = character(lobby, *best.first)
    if (not target.is_monster and not (target.stats.spiegelschilder or target.stats.letzte_chancen)
            and expected_damage(lobby, owner, card, target) >= target.stats.leben):
        return best

    # Keep the search's chosen attack, but take an Extra that improves it first.
    # The next decision will still react to what happens during that Extra.
    mage = character(lobby, pid, 0)
    for outcome in sorted(ranked, key=lambda row: row.score, reverse=True):
        move = outcome.move
        if move is None or move.owner != best.owner:
            continue
        extra = owner.stats.attacken[move.slot]
        if eng.Extra not in keys(extra):
            continue
        if extra.attacke in (eng.Grüne_Karte, eng.Wachsames_Auge2):
            return move
        if extra.attacke is eng.Messerstich:
            if owner.stats.dmgmod:
                continue
            hit_target = character(lobby, *move.first)
            if mage.stats.leben > 100 or not (hit_target.stats.geheimnisse or hit_target.stats.spiegelschilder):
                return move
    return best


def candidate_moves(lobby, limit, *, opponent=False):
    # Give a monster or an alternate ability a chance on a crowded board even
    # when the first few spells each have several legal targets.
    legal = moves(lobby, opponent=opponent)
    first = next(legal)
    groups = [list(group) for _, group in groupby(islice(legal, 240), key=lambda move: (move.owner, move.slot))]
    prioritized = (move for layer in zip_longest(*groups) for move in layer if move is not None)
    return [first, *islice(prioritized, limit - 1)]


def shortlist(ranked, size):
    selected = []
    counts = {}
    for row in ranked:
        move = row.move
        if move is None:
            continue
        ability = move.owner, move.slot
        if counts.get(ability, 0) < 2:
            selected.append(row)
            counts[ability] = counts.get(ability, 0) + 1
        if len(selected) == size:
            break
    return selected + [row for row in ranked if row.move is None]


def reaction_score(immediate, confirmed):
    if abs(confirmed) >= 9000:
        return confirmed
    # A speculative lethal line can look good when the opponent passes. Once a
    # reply stops it, score the resulting board rather than the speculative kill.
    if abs(immediate) >= 9000:
        return confirmed
    return .18 * immediate + .82 * confirmed


def training_payoff(lobby):
    """Credit a whole slot saved by training before a short damage race."""
    mage = character(lobby, lobby.priority, 0)
    enemy = character(lobby, 1 - lobby.priority, 0)
    attacks = [card for card in mage.stats.attacken
               if remaining(mage, card) is None and not keys(card) & {eng.Extra, eng.Passiv}
               and spell_damage(card.attacke, mage)]
    if not attacks or enemy.stats.spiegelschilder or any(unit.stats.spott for unit in enemy.monster):
        return 0
    # Called on a projected hand only. Each remaining Ruhe affects every hit.
    reduction = 30 * sum(remaining(enemy, c) or 0 for c in enemy.stats.attacken if c.attacke is eng.Ruhe)

    def damage(bonus):
        return max(expected_damage(lobby, mage, c, enemy, prepared=False, bonus=bonus - reduction)
                   for c in attacks)

    hit, trained = damage(0), damage(getattr(eng, 'HARTES_TRAINING_RAGE', 15))
    if trained <= hit or hit >= enemy.stats.leben:
        return 0
    health = enemy.stats.leben
    if any(c.attacke is eng.Opfer and eng.Schnell in keys(c) for c in enemy.stats.attacken):
        # Budget for two successive sacrifices, including the first shared buff.
        fuel = sorted((unit.stats.leben for unit in enemy.monster), reverse=True)
        if fuel:
            health += fuel[0] + (sum(fuel[:2]) if len(fuel) > 1 else 0)
    casts = (health + trained - 1) // trained
    if casts > 3 or (casts + 1) * hit >= health:
        return 0
    incoming = sum(attack_pressure(lobby, unit, mage, 0)[0] for unit in side(lobby, enemy.spieler_id))
    if mage.stats.leben <= casts * incoming or (hasattr(eng, 'ability_target_owner') and lobby.turntime + 10 * casts >= 250):
        return 0
    # Finishing a round sooner also denies a round of return damage.
    return trained + min(trained, incoming)


def expiring_attack(lobby, move):
    """A repeatable attack whose slot cannot carry a useful Fast action."""
    if move is None or lobby.reaktion or lobby.turntime % 5 != 2:
        return False
    pid = lobby.priority
    owner = character(lobby, pid, move.owner)
    card = owner.stats.attacken[move.slot]
    if card.attacke is eng.Sandsturm:
        if any(unit.stats.geheimnisse or unit.stats.spiegelschilder for unit in side(lobby, 1 - pid)):
            return False
        target = character(lobby, 1 - pid, 0)
    elif move.first is not None:
        target = character(lobby, *move.first)
    else:
        return False
    if (target.spieler_id == pid or target.stats.geheimnisse or target.stats.spiegelschilder
            or target.stats.letzte_chancen):
        return False
    keywords = keys(card)
    if (eng.Extra in keywords or remaining(owner, card) is not None
            or any(key.category == 1 for key in keywords) or card.attacke is eng.Seelenschlag):
        return False
    if not expected_damage(lobby, owner, card, target) or count_passive(lobby, eng.Schneesturm):
        return False
    enemy = character(lobby, 1 - pid, 0)
    if any(c.attacke is eng.Spiegelschild and eng.Schnell in keys(c) and remaining(enemy, c) != 0
           for c in character(lobby, pid, 0).atk_known):
        return False
    for other in owner.stats.attacken:
        flags = keys(other)
        if (eng.Schnell in flags and not flags & {eng.nicht_Schnell, eng.Passiv}
                and (eng.Extra not in flags or other.attacke in (eng.Schnell_Atk, eng.Schneller))
                and remaining(owner, other) != 0):
            return False
    return True


def preferred_move(scores, expiring):
    best = max(scores, key=scores.get)
    if best is not None or scores[None] >= 9000:
        return best
    # Retain pass in the search for lethal replies and useful reactions.
    # A quiet turn cannot deny the other player a proactive play next turn.
    if any(scores.get(move, -10000) > -9000 for move in expiring):
        return max((move for move in scores if move is not None), key=scores.get)
    return None


@dataclass
class Outcome:
    score: float
    move: Move | None
    open_stack: object
    settled: object
    replies: list | None = None


class Search:
    def __init__(self, pid, seed, seconds):
        self.pid = pid
        self.seed = seed
        self.deadline = time.perf_counter() + seconds

    def check_time(self):
        if time.perf_counter() >= self.deadline:
            raise SearchExpired

    def seed_branch(self, lobby):
        random.seed(self.seed + lobby.turntime * 257 + len(lobby.stack.attacken))

    async def outcomes(self, lobby, candidates):
        maximize = lobby.priority == self.pid
        ranked = []
        for move in candidates:
            self.check_time()
            child = clone(lobby)
            self.seed_branch(lobby)
            try:
                await apply(child, move)
                if child.phase == 2 and child.reaktion:
                    settled = clone(child)
                    await eng.passen(settled)
                else:
                    settled = child
            except (ValueError, AttributeError, IndexError, TypeError, RecursionError, ZeroDivisionError):
                # Implied actions in a projected hand may hit a ruleset's quirks.
                continue
            score = evaluate(settled, self.pid)
            if move is not None and abs(score) < 9000:
                # Keep the option to pass when the positions are otherwise equal.
                score += -1 if maximize else 1
            ranked.append(Outcome(score, move, child, settled))
        return sorted(ranked, key=lambda row: row.score, reverse=maximize)

    async def stack_reply(self, entry, depth):
        lobby = entry.open_stack
        if not depth or lobby.phase != 2 or not lobby.reaktion:
            return entry.score, entry.settled
        if entry.replies is None:
            legal = candidate_moves(lobby, 14, opponent=lobby.priority != self.pid)
            entry.replies = await self.outcomes(lobby, legal) if len(legal) > 1 else []
        responses = entry.replies
        if not responses:
            return entry.score, entry.settled
        if depth == 1:
            best = responses[0]
            return best.score, best.settled
        choices = [await self.stack_reply(reply, depth - 1) for reply in shortlist(responses, 3)]
        choose = max if lobby.priority == self.pid else min
        return choose(choices, key=lambda row: row[0])

    async def forecast(self, lobby, horizon, depth, alpha=-float('inf'), beta=float('inf')):
        # Forced windows don't count as decisions. At each live priority, the
        # other player chooses their strongest line, including passing.
        board = clone(lobby)
        for _ in range(12):
            self.check_time()
            if board.phase != 2 or board.turntime >= horizon:
                return evaluate(board, self.pid)
            legal = candidate_moves(board, 14, opponent=board.priority != self.pid)
            if len(legal) > 1:
                break
            self.seed_branch(board)
            try:
                await eng.passen(board)
            except (ValueError, AttributeError, IndexError, TypeError, RecursionError, ZeroDivisionError):
                return evaluate(board, self.pid)
        else:
            return evaluate(board, self.pid)
        if not depth:
            return evaluate(board, self.pid)
        options = await self.outcomes(board, legal)
        if not options:
            return evaluate(board, self.pid)
        maximize = board.priority == self.pid
        best = -float('inf') if maximize else float('inf')
        for outcome in shortlist(options, 2):
            response, settled = await self.stack_reply(outcome, 1)
            score = (response if depth == 1 else await self.forecast(settled, horizon, depth - 1, alpha, beta))
            if maximize:
                best, alpha = max(best, score), max(alpha, score)
            else:
                best, beta = min(best, score), min(beta, score)
            if alpha >= beta:
                break
        return best


def blend_worlds(first, second):
    return .6 * first + .4 * second - min(70, .12 * abs(first - second))


async def opening_edge(lobby):
    """Compare the same public-information opening with each side starting."""
    if lobby.phase != 1:
        return None
    saved = random.getstate()
    search = Search(1, 179, .17)
    try:
        model = belief(lobby, 1, random.Random(179), 0)
        scores = []
        for first in (1, 0):
            board = clone(model)
            p0, p1 = board.clients
            await eng.leben_zahlen(board, p0, 5 * (first == 0), p1, 5 * (first == 1))
            board.clients[first].spieler.stats.leben += 5
            scores.append(await search.forecast(board, 8, 2))
        return scores[0] - scores[1]
    except (SearchExpired, ValueError, AttributeError, IndexError, TypeError, RecursionError, ZeroDivisionError):
        return None
    finally:
        random.setstate(saved)


async def choose_move(lobby, seconds=.70):
    """Explore visible replies and likely hidden cards without advancing the live RNG."""
    pid = lobby.priority
    candidates = candidate_moves(lobby, 48)
    if len(candidates) == 1:
        return None
    expiring = {move for move in candidates if expiring_attack(lobby, move)}
    actual_random = random.getstate()
    seed = lobby.turntime * 521 + sum(len(unit.stats.attacken) for unit in side(lobby, pid))
    rng = random.Random(seed)
    search = Search(pid, seed, seconds)
    best = None
    ranked = []
    try:
        first = belief(lobby, pid, rng, 0)
        for start in range(0, len(candidates), 5):
            ranked.extend(await search.outcomes(first, candidates[start:start + 5]))
            if ranked:
                best = preferred_move({row.move: row.score for row in ranked}, expiring)
        if not ranked:
            return None
        ranked.sort(key=lambda row: row.score, reverse=True)
        finalists = shortlist(ranked, 6)
        visible = {}
        for outcome in finalists:
            score, settled = await search.stack_reply(outcome, 1)
            visible[outcome.move] = reaction_score(outcome.score, score), settled
        best = preferred_move({move: row[0] for move, row in visible.items()}, expiring)

        projected = belief(lobby, pid, rng, 1)
        mage = character(lobby, pid, 0)
        training = next((move for move in visible if move and move.owner == 0
                         and mage.stats.attacken[move.slot].attacke is eng.Hartes_Training), None)
        payoff = blend_worlds(training_payoff(first), training_payoff(projected)) if training else 0
        alternatives = await search.outcomes(projected, list(visible))
        replies = {}
        for outcome in alternatives:
            score, settled = await search.stack_reply(outcome, 1)
            replies[outcome.move] = reaction_score(outcome.score, score), settled

        def race_scores(scores):
            # Apply once per completed depth. Never reward a countered setup.
            if payoff and training in scores and abs(scores[training]) < 9000 and all(
                    character(lines[training][1], pid, 0).stats.wut > mage.stats.wut
                    for lines in (visible, replies)):
                return {**scores, training: min(8999, scores[training] + payoff)}
            return scores

        combined = race_scores({move: blend_worlds(visible[move][0], replies[move][0]) for move in replies})
        if not combined:
            best = prepare_scaling_hit(lobby, best, ranked)
            return prioritize_early_removal(lobby, best, candidates)
        best = preferred_move(combined, expiring)

        # Search deeper only when every finalist can be compared at that depth.
        # Charge the same two game windows to both acting and reserving a slot.
        contenders = sorted(combined, key=combined.get, reverse=True)[:4]
        if None in combined and None not in contenders:
            contenders.append(None)
        first_outcomes = {outcome.move: outcome for outcome in finalists}
        second_outcomes = {outcome.move: outcome for outcome in alternatives}
        for move in contenders:
            first = first_outcomes[move]
            second = second_outcomes[move]
            settled_first, settled_second = await search.stack_reply(first, 2), await search.stack_reply(second, 2)
            visible[move] = reaction_score(first.score, settled_first[0]), settled_first[1]
            replies[move] = reaction_score(second.score, settled_second[0]), settled_second[1]
        combined = {move: blend_worlds(visible[move][0], replies[move][0]) for move in contenders}
        planned = race_scores(combined)
        best = preferred_move(planned, expiring)
        if combined[best] >= 9000:
            return best

        contenders = sorted(planned, key=planned.get, reverse=True)[:3]
        if None in combined and None not in contenders:
            contenders.append(None)
        horizon = (lobby.turntime // 5 + 2) * 5 + 3
        for depth in (1, 2, 3):
            forward = {}
            for move in contenders:
                if abs(combined[move]) >= 9000:
                    forward[move] = combined[move]
                    continue
                main_line = await search.forecast(visible[move][1], horizon, depth)
                other_line = await search.forecast(replies[move][1], horizon, depth)
                # Bound the change relative to the position being searched.
                # Absolute clipping makes all plays look alike at high HP.
                current = combined[move]
                future = current + max(-750, min(750, blend_worlds(main_line, other_line) - current))
                forward[move] = .40 * combined[move] + .60 * future
            best = preferred_move(race_scores(forward), expiring)
    except SearchExpired:
        pass
    finally:
        random.setstate(actual_random)
    best = prepare_scaling_hit(lobby, best, ranked)
    return prioritize_early_removal(lobby, best, candidates)
