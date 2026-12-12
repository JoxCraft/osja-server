import asyncio
import hashlib
import importlib.util
import json
import pathlib
import sys
import unittest
from unittest.mock import patch

ROOT=pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'public/py'))
def load(name,path):
    spec=importlib.util.spec_from_file_location(name,path)
    module=importlib.util.module_from_spec(spec);sys.modules[name]=module;spec.loader.exec_module(module)
    return module
eng=load('engine',ROOT/'public/py/engine.py')
ext=load('engine_completed',ROOT/'public/py/engine_completed.py')
practice_bot=load('practice_bot',ROOT/'public/py/practice_bot.py')
bridge=load('osja_bridge',ROOT/'public/py/bridge.py')
with patch.dict(sys.modules, {'engine': ext}):
    completed_bot=load('completed_practice_bot',ROOT/'public/py/practice_bot.py')

class Dummy:
    async def message(self,text): pass
    async def win(self): pass

def game(module):
    lobby=module.Lobby('test',[module.Client(Dummy(),module.Spieler(0,'Alpha')),module.Client(Dummy(),module.Spieler(1,'Beta'))])
    lobby.phase=2;lobby.starting=0;lobby.priority=0;lobby.turntime=2
    return lobby,lobby.clients[0].spieler,lobby.clients[1].spieler

class AreaDamageRegression(unittest.IsolatedAsyncioTestCase):
    async def test_sandstorm_applies_calm_once_per_target(self):
        g, a, b = game(ext)
        ext.monster(g, b, 0, 150)
        ext.monster(g, b, 0, 150)
        for calm_count in (0, 1, 2):
            with self.subTest(calm_count=calm_count):
                g.atkmod = -30 * calm_count
                b.stats.leben = 500
                for mon in b.monster:
                    mon.stats.leben = 150
                await ext.all_damage(g, 50, ext.AttackeEingesetzt(ext.Sandsturm, a))
                expected = max(0, 50 - 30 * calm_count)
                self.assertEqual(b.stats.leben, 500 - expected)
                self.assertEqual([mon.stats.leben for mon in b.monster], [150 - expected] * 2)

    async def test_attack_fizzles_when_its_tree_is_sacrificed_in_response(self):
        duel, attacker, defender = game(ext)
        ext.monster(duel, defender, 0, 150)
        ext.monster(duel, defender, 0, 50, True)
        tree, wall = defender.monster
        attacker.stop_react = defender.stop_react = True
        strike = ext.AttackeBesitz(ext.Schwertschlag)
        sacrifice = ext.AttackeBesitz(ext.Opfer, x_keywords=[ext.Schnell])
        attacker.stats.attacken, defender.stats.attacken = [strike], [sacrifice]
        attacker.stats.dmgmod = 30
        await ext.attacke_einsetzen(duel, attacker, strike, t_1=tree)
        await ext.attacke_einsetzen(duel, defender, sacrifice, t_1=tree)
        await ext.passen(duel)
        self.assertEqual(defender.monster, [wall])
        self.assertEqual(defender.gy, [tree])
        self.assertEqual((defender.stats.leben, wall.stats.leben, attacker.stats.dmgmod), (650, 200, 30))


class PracticeOpponent(unittest.IsolatedAsyncioTestCase):
    async def test_watchful_eye_locks_a_playable_threat_after_the_reveal(self):
        duel, human, bot = game(ext)
        duel.turntime, duel.priority = 7, 1
        human.stop_react = bot.stop_react = True
        duel.clients[1].client = completed_bot.TargetPolicy(duel, 1)
        bot.stats.attacken = list(map(ext.AttackeBesitz, (ext.Zweite_Chance, ext.Wachsames_Auge,
                                                         ext.Schwertschlag, ext.Metallschild)))
        bot.stats.atk_eingesetzt = (True, False)
        human.stats.attacken = list(map(ext.AttackeBesitz, (ext.Einen_Schritt_voraus, ext.Ruhe, ext.Lebender_Baum)))
        counter, calm, tree = human.stats.attacken
        calm.n_used = 1
        bot.atk_known = [calm]
        await ext.attacke_einsetzen(duel, bot, bot.stats.attacken[1])
        await ext.passen(duel)
        self.assertIs(duel.stack.attacken[-1].t_atk, tree)
        self.assertGreater(tree.last_used, duel.turntime)
        self.assertIsNone(counter.watch_lock_stamp)

    def test_watchful_eye_distinguishes_counter_types_and_spent_extras(self):
        duel, human, bot = game(ext)
        counter = ext.AttackeBesitz(ext.Einen_Schritt_voraus)
        extra_counter = ext.AttackeBesitz(ext.Bitte_extra)
        sword, extra = map(ext.AttackeBesitz, (ext.Schwertschlag, ext.Wachsames_Auge))
        bot.stats.attacken = [sword, extra]
        self.assertEqual(completed_bot.lock_impact(duel, human, counter, bot), 0)
        self.assertGreater(completed_bot.lock_impact(duel, human, extra_counter, bot), 0)
        extra.n_used = 1
        self.assertEqual(completed_bot.lock_impact(duel, human, extra_counter, bot), 0)
        bot.stats.attacken.append(ext.AttackeBesitz(ext.Konter))
        self.assertGreater(completed_bot.lock_impact(duel, human, counter, bot), 0)

    def trained_duel(self, time):
        duel, human, bot = game(ext)
        duel.turntime, duel.priority, duel.atkmod, duel.healmod = time, 1, -30, -30
        human.stop_react = bot.stop_react = bot.stop_start = bot.stop_end = True
        human.stats.leben, human.stats.maxLeben = 455, 1060
        human.stats.atk_eingesetzt = (time in (87, 97, 107, 127), False)
        human.stats.attacken = list(map(ext.AttackeBesitz, (
            ext.Lebender_Baum, ext.Opfer, ext.Lehren, ext.Immer_vorbereitet, ext.Zyklus_des_Lebens,
            ext.Verführerisches_Angebot, ext.Ruhe, ext.Geschwindigkeitstraining, ext.Einen_Schritt_voraus)))
        tree, sacrifice, _, _, _, _, calm, _, _ = human.stats.attacken
        sacrifice.x_keywords, sacrifice.last_used = [ext.Schnell], 80
        tree.last_used = 120 if time >= 127 else 90 if time >= 97 else 60
        calm.n_used = 1
        bot.atk_known = human.stats.attacken[:-1]
        bot.stats.attacken = [ext.AttackeBesitz(getattr(ext, key)) for group in completed_bot.BUILDS[10] for key in group]
        bot.stats.wut, bot.stats.leben = 80, 295
        if time >= 107:
            heal = bot.stats.attacken[5]
            heal.n_used, heal.last_used = 1, 95
            bot.stats.leben = 290 if time == 107 else 235
        ext.monster(duel, human, 0, 330)
        ext.lehre(human.monster[0], ext.Schwertschlag)
        human.gy.append(human.monster.pop())
        human.gy[0].stats.leben = 0
        ext.monster(duel, human, 0, 660)
        human.monster[0].stats.atk_eingesetzt = (False, False)
        if time >= 97:
            ext.monster(duel, human, 0, 150)
            if time >= 107:
                ext.lehre(human.monster[-1], ext.Schwertschlag)
        if time >= 127:
            ext.monster(duel, human, 0, 150)
        return duel, human, bot

    async def test_training_keeps_attacking_between_heal_cooldowns(self):
        for time in (87, 97, 107, 117, 127):
            with self.subTest(time=time):
                duel, human, bot = self.trained_duel(time)
                self.assertEqual(completed_bot.expected_damage(duel, bot, bot.stats.attacken[1], human), 280)
                move = await completed_bot.choose_move(duel)
                self.assertIsNotNone(move)
                self.assertIn(bot.stats.attacken[move.slot].attacke, (ext.Messerwürfe, ext.Sandsturm))
                if time == 87:
                    self.assertEqual((move.slot, move.first), (1, (0, 0)))

    def test_training_accounts_for_calm_and_the_race_back(self):
        duel, human, bot = game(ext)
        duel.turntime, duel.priority = 27, 1
        human.stats.leben = 355
        human.stats.attacken = [ext.AttackeBesitz(ext.Ruhe), ext.AttackeBesitz(ext.Opfer, [ext.Schnell])]
        bot.stats.attacken = list(map(ext.AttackeBesitz, (ext.Messerwürfe, ext.Hartes_Training, ext.Metallschild)))
        bot.stats.wut = 40
        ext.monster(duel, human, 0, 150)
        ext.lehre(human.monster[0], ext.Schwertschlag)
        # 505 effective life. Five 120s vs training followed by three 200s.
        self.assertGreater(completed_bot.training_payoff(duel), 0)
        bot.stats.leben = 75
        self.assertEqual(completed_bot.training_payoff(duel), 0)
        bot.stats.leben = 375
        human.stats.attacken[0].n_used = 1
        self.assertEqual(completed_bot.training_payoff(duel), 0)

    async def test_heal_to_survive_an_imminent_attack(self):
        duel, human, bot = game(ext)
        duel.turntime, duel.priority = 7, 1
        human.stats.leben = 300
        human.stats.attacken = [ext.AttackeBesitz(ext.Schwertschlag)]
        bot.atk_known = human.stats.attacken[:]
        bot.stats.attacken = list(map(ext.AttackeBesitz, (ext.Messerwürfe, ext.Heilung2)))
        for health, expected in ((50, ext.Heilung2), (250, ext.Messerwürfe)):
            bot.stats.leben = health
            move = await completed_bot.choose_move(duel)
            self.assertIs(bot.stats.attacken[move.slot].attacke, expected)

    async def test_high_health_sacrifice_is_considered_after_passing(self):
        from random import Random
        duel, human, bot = self.trained_duel(87)
        for sample in (0, 1):
            model = completed_bot.belief(duel, 1, Random(0), sample)
            enemy = model.clients[0].spieler
            self.assertEqual(sum(card.attacke.type == 1 for card in enemy.stats.attacken), 3)
            for _ in range(5):
                if model.priority == 0:
                    break
                await ext.passen(model)
            self.assertEqual(model.priority, 0)
            choices = completed_bot.candidate_moves(model, 14, opponent=True)
            self.assertTrue(any(move and move.slot == 1 and move.first == (0, 1) for move in choices))

    def test_prepared_multihit_damage_counts_for_the_next_slot_only(self):
        duel, actor, enemy = game(ext)
        actor.stats.dmgmod = 20
        actor.stats.attacken = list(map(ext.AttackeBesitz, (ext.Messerwürfe, ext.Messerstich)))
        self.assertEqual(completed_bot.expected_damage(duel, actor, actor.stats.attacken[0], enemy), 160)
        self.assertEqual(completed_bot.attack_pressure(duel, actor, enemy, 0), (80, 0, 20, 160))

    def test_bid_values_ties_and_learns_a_repeated_thirty_bid(self):
        from random import Random
        learner = completed_bot.learning
        self.assertEqual(learner.bid_payoffs(35, {30: 1}, 70)[30], 5)
        self.assertEqual(learner.bid_payoffs(35, {30: 1}, 70)[35], 35)
        self.assertEqual(learner.bid_payoffs(35, {30: 1}, 20)[0], 0)
        rng = Random(347)
        choices = [learner.choose_bid(70, 200, 200, [30] * 12, rng) for _ in range(100)]
        self.assertGreater(choices.count(35), 70)
        self.assertGreater(len(set(choices)), 1)

    def test_learned_variants_keep_a_core_and_use_a_revealed_flex_card(self):
        base = ('Gelbe_Karte', 'Sicherer_Schlag', 'Zweite_Chance', 'Immer_vorbereitet')
        skirmishes = ('Grüne_Karte', 'Sandsturm', 'Einen_Schritt_voraus')
        history = [{'own': [], 'seen': ['Heilung2'], 'result': 0}] * 2
        variants = completed_bot.learning.learned_variants(((base, skirmishes),), history)
        self.assertEqual(len(variants), 1)
        self.assertEqual(variants[0][0], base)
        self.assertIn('Grüne_Karte', variants[0][1])
        self.assertIn('Sandsturm', variants[0][1])
        self.assertIn('Heilung2', variants[0][1])
        self.assertEqual(len(set(variants[0][1])), 3)

    async def test_practice_history_records_only_public_cards_and_survives_a_rematch(self):
        with patch.object(bridge, 'eng', ext), patch.object(bridge, 'practice_bot', completed_bot):
            await bridge.start(['Alpha', 'Wanderer'], 'completed', True, {'bids': [20]})
            await bridge.dispatch(0, 'pick', {'base': ['Schwertschlag', 'Messerstich', 'Heilung', 'Konter']})
            self.assertEqual(bridge.game.practice_profile['bids'], [20])
            await bridge.dispatch(0, 'bid', {'amount': 30})
            self.assertEqual(bridge.game.practice_profile['bids'], [20, 30])
            human, bot = (client.spieler for client in bridge.game.clients)
            bot.atk_known.append(human.stats.attacken[0])
            await bridge.dispatch(0, 'resign')
            self.assertEqual(bridge.game.practice_profile['matches'][0]['seen'], ['Schwertschlag'])
            seed = json.loads(await bridge.call('practice_rematch_seed', {}))
            await bridge.dispatch(0, 'rematch')
            self.assertEqual(bridge.game.practice_profile['bids'], [20, 30])
            self.assertEqual(len(bridge.game.practice_profile['matches']), 1)
            with patch.multiple(bridge, game=None, picks={}, practice=False):
                await bridge.start(**seed)
                self.assertEqual(bridge.game.practice_profile['bids'], [20, 30])
                self.assertEqual(len(bridge.game.practice_profile['matches']), 1)
                self.assertEqual(bridge.picks[1]['practice_rotation'][:-1],
                                 seed['previous_bot_loadout']['practice_rotation'])

    async def test_spam_gets_an_extra_cast_without_spending_its_normal_slot(self):
        duel, _, bot = game(ext)
        duel.turntime, duel.priority = 7, 1
        bot.stats.attacken = list(map(ext.AttackeBesitz, (ext.Grüne_Karte, ext.Langsam_aber_sicher)))
        move = next(move for move in completed_bot.moves(duel) if move is not None and move.slot == 0)
        await completed_bot.apply(duel, move)
        self.assertEqual((bot.stats.n_attacken, bot.stats.atk_eingesetzt), (1, (False, False)))
        self.assertEqual(duel.n_gelbe_Karte, 0)

    async def test_spam_casts_messerstich_before_a_nonlethal_scaling_hit(self):
        for health, order in ((375, (ext.Messerstich, ext.Langsam_aber_sicher)),
                              (100, (ext.Langsam_aber_sicher,))):
            with self.subTest(health=health):
                duel, human, bot = game(ext)
                duel.turntime, duel.priority, duel.atkmod = 37, 1, -30
                human.stats.leben = health
                bot.stats.n_attacken = 12
                human.stats.attacken = [ext.AttackeBesitz(ext.Schwertschlag)]
                bot.atk_known = human.stats.attacken[:]
                bot.stats.attacken = list(map(ext.AttackeBesitz, (ext.Langsam_aber_sicher, ext.Messerstich)))
                for ability in order:
                    move = await completed_bot.choose_move(duel)
                    self.assertIs(bot.stats.attacken[move.slot].attacke, ability)
                    await completed_bot.apply(duel, move)
                self.assertEqual(human.stats.leben, max(0, health - (110 if len(order) == 2 else 100)))

    async def test_bot_spends_prepared_wut_or_uses_verrat_when_hits_are_suppressed(self):
        for calm, rage, stored, expected, damage in (
                (0, 0, 20, ext.Letzter_Wille, 200), (-60, 20, 0, ext.Verrat, 40)):
            with self.subTest(calm=calm):
                duel, human, bot = game(ext)
                duel.turntime, duel.priority, duel.atkmod = 17, 1, calm
                bot.stats.wut, bot.stats.dmgmod = rage, stored
                human.stop_react = bot.stop_react = True
                human.stats.attacken = [ext.AttackeBesitz(ext.Sicherer_Schlag, last_used=12, n_used=1),
                                        ext.AttackeBesitz(ext.Ruhe, n_used=2), ext.AttackeBesitz(ext.Zweite_Chance)]
                bot.atk_known = human.stats.attacken[:]
                core, _ = completed_bot.BUILDS[11]
                bot.stats.attacken = [ext.AttackeBesitz(getattr(ext, key)) for key in core]
                for card in bot.stats.attacken:
                    if card.attacke in (ext.Wut, ext.Feurige_Waffen):
                        card.last_used, card.n_used = 17, 2 if calm else int(card.attacke is ext.Wut)
                move = await completed_bot.choose_move(duel)
                self.assertIs(bot.stats.attacken[move.slot].attacke, expected)
                await completed_bot.apply(duel, move)
                await ext.passen(duel)
                self.assertEqual((human.stats.leben, bot.stats.atk_eingesetzt), (500 - damage, (True, False)))

    async def test_bot_keeps_pressure_after_both_bursts_against_trees(self):
        duel, human, bot = game(ext)
        duel.turntime, duel.atkmod, duel.healmod = 22, -30, -30
        human.stats.leben, bot.stats.leben, bot.stats.maxLeben = 100, 400, 400
        bot.stats.wut, bot.stats.n_attacken, bot.stats.atk_eingesetzt = 20, 6, (True, False)
        core, _ = completed_bot.BUILDS[11]
        bot.stats.attacken = [ext.AttackeBesitz(getattr(ext, key)) for key in core]
        for card in bot.stats.attacken:
            if card.attacke in (ext.Letzter_Wille, ext.Wut, ext.Feurige_Waffen):
                card.n_used, card.last_used = 2, 15
        human.stats.attacken = list(map(ext.AttackeBesitz, (ext.Lebender_Baum, ext.Lehren, ext.Opfer,
                                                          ext.Immer_vorbereitet, ext.Ruhe, ext.Geschwindigkeitstraining)))
        tree, _, sacrifice, prepared, calm, speed = human.stats.attacken
        tree.n_used, tree.last_used = 1, 0
        calm.n_used, calm.last_used = 1, 10
        bot.atk_known = [tree, prepared, calm]
        for player in (human, bot):
            player.stop_start = player.stop_end = player.stop_react = True
        ext.monster(duel, human, 0, 150)
        await ext.attacke_einsetzen(duel, human, speed, t_1=human, t_atk=sacrifice)
        for _ in range(72):
            if duel.phase == 3:
                break
            if duel.priority == 1:
                await completed_bot.apply(duel, await completed_bot.choose_move(duel))
            elif (human.stats.leben <= 70 and human.monster and completed_bot.can_play(duel, human, sacrifice)
                  and any(not action.ausgeführt and action.t_1 is human for action in duel.stack.attacken)):
                await ext.attacke_einsetzen(duel, human, sacrifice, t_1=human.monster[0])
            elif duel.turntime % 5 == 2 and not duel.reaktion and completed_bot.can_play(duel, human, tree):
                await ext.attacke_einsetzen(duel, human, tree)
            else:
                await ext.passen(duel)
        self.assertEqual(duel.winner, bot.name)
        self.assertGreaterEqual(sum(action.attacke is ext.Verrat and action.owner is bot and action.ausgeführt == 1
                                    for action in duel.stack.attacken), 2)

    async def test_bot_distinguishes_an_idle_tree_from_revealed_sacrifice_fuel(self):
        for support, expected in ((ext.Heilung, (0, 0)), (ext.Opfer, (0, 1))):
            with self.subTest(support=support.name):
                duel, human, machine = game(ext)
                duel.turntime, duel.priority = 17, 1
                human.stats.leben = 410
                for client in duel.clients:
                    client.spieler.stop_start = client.spieler.stop_end = client.spieler.stop_react = True
                ext.monster(duel, human, 0, 150)
                human.stats.attacken = list(map(ext.AttackeBesitz, (support, ext.Langsam_aber_sicher, ext.Ruhe)))
                machine.atk_known = human.stats.attacken[:]
                machine.stats.attacken = [ext.AttackeBesitz(ext.Sicherer_Schlag)]
                self.assertEqual((await completed_bot.choose_move(duel)).first, expected)

    async def test_bot_passes_its_main_phase_to_keep_a_counter_for_a_live_threat(self):
        duel, human, bot = game(ext)
        duel.turntime, duel.priority, duel.n_gelbe_Karte = 17, 1, 1
        bot.stats.leben, human.stats.leben = 130, 340
        human.stop_react = bot.stop_react = True
        human.stats.attacken = list(map(ext.AttackeBesitz, (ext.Gelbe_Karte, ext.Schwertschlag, ext.Konter)))
        bot.stats.attacken = list(map(ext.AttackeBesitz, (ext.Verrat, ext.Zwei_Wünsche)))
        bot.atk_known = human.stats.attacken[:]
        self.assertIsNone(await completed_bot.choose_move(duel))
        await ext.passen(duel)
        self.assertEqual((duel.turntime, duel.priority), (22, 0))
        await ext.attacke_einsetzen(duel, human, human.stats.attacken[0], t_1=bot)
        move = await completed_bot.choose_move(duel)
        self.assertEqual((move.slot, move.stack), (1, 0))
        await completed_bot.apply(duel, move)
        await ext.passen(duel)
        self.assertEqual((bot.stats.leben, bot.stats.atk_eingesetzt), (130, (True, False)))

    async def test_bot_uses_an_old_slot_to_remove_an_animal_before_it_attacks(self):
        duel, human, machine = game(ext)
        duel.turntime, duel.priority = 11, 1
        machine.stats.leben = 220
        for player in (human, machine):
            player.stop_start = player.stop_end = player.stop_react = True
        human.stats.attacken = list(map(ext.AttackeBesitz, (ext.Freund_der_Tiere, ext.Grüne_Wiese)))
        machine.atk_known = human.stats.attacken[:]
        machine.stats.attacken = list(map(ext.AttackeBesitz, (ext.Verrat, ext.Sicherer_Schlag)))
        for _ in range(2):
            ext.monster(duel, human, 50, 50)
            human.monster[-1].stats.atk_eingesetzt = (False, False)
        move = await completed_bot.choose_move(duel)
        self.assertEqual((move.slot, move.first), (0, (0, 1)))
        await completed_bot.apply(duel, move)
        await ext.passen(duel)
        self.assertEqual(len(human.monster), 1)
        self.assertEqual(machine.stats.atk_eingesetzt, (True, False))

    async def test_bot_removes_a_ready_tree_before_its_attack_even_if_it_must_borrow(self):
        for used in ((False, False), (True, False)):
            with self.subTest(used=used):
                duel, human, machine = game(ext)
                duel.turntime, duel.priority = 11, 1
                for player in (human, machine):
                    player.stop_start = player.stop_end = player.stop_react = True
                human.stats.attacken = list(map(ext.AttackeBesitz, (ext.Lebender_Baum, ext.Lehren, ext.Schwertschlag)))
                machine.atk_known = human.stats.attacken[:]
                machine.stats.attacken = list(map(ext.AttackeBesitz, (ext.Schneller, ext.Sicherer_Schlag, ext.Metallschild)))
                machine.stats.atk_eingesetzt = used
                ext.monster(duel, human, 0, 60)
                tree = human.monster[0]
                tree.stats.atk_eingesetzt = (False, False)
                ext.lehre(tree, ext.Schwertschlag)
                await ext.attacke_einsetzen(duel, machine, machine.stats.attacken[0],
                                           t_1=machine, t_atk=machine.stats.attacken[1])
                await ext.passen(duel)
                move = await completed_bot.choose_move(duel)
                self.assertEqual((move.slot, move.first), (1, (0, 1)))
                await completed_bot.apply(duel, move)
                await ext.passen(duel)
                self.assertEqual((duel.turntime, machine.stats.leben, human.monster), (11, 500, []))
                self.assertEqual(machine.stats.atk_eingesetzt, (True, used[0]))

    async def test_bot_borrows_its_next_slot_for_lethal_verrat_before_the_opponent_main(self):
        for health, storm in ((75, False), (85, True)):
            with self.subTest(storm=storm):
                duel, human, machine = game(ext)
                duel.turntime, duel.priority = 11, 1
                human.stats.leben = health
                human.stop_react = machine.stop_end = True
                machine.stats.atk_eingesetzt = (True, False)
                machine.stats.attacken = [ext.AttackeBesitz(ext.Verrat)]
                if storm:
                    machine.stats.attacken.append(ext.AttackeBesitz(ext.Schneesturm))
                move = await completed_bot.choose_move(duel)
                self.assertEqual((move.slot, move.first), (0, (0, 0)))
                await completed_bot.apply(duel, move)
                await ext.passen(duel)
                self.assertEqual(duel.winner, machine.name)
                self.assertEqual(machine.stats.atk_eingesetzt, (True, True))

    async def test_bot_accelerates_fixed_damage_without_spending_its_upcoming_slot(self):
        duel, human, machine = game(ext)
        duel.turntime, duel.priority = 11, 1
        for player in (human, machine):
            player.stop_start = player.stop_end = player.stop_react = True
        human.stats.attacken = [ext.AttackeBesitz(ext.Grüne_Wiese)]
        machine.atk_known = human.stats.attacken[:]
        machine.stats.attacken = list(map(ext.AttackeBesitz, (ext.Schneller, ext.Sicherer_Schlag)))
        grant = await completed_bot.choose_move(duel)
        self.assertEqual((grant.slot, grant.ability_slot), (0, 1))
        await completed_bot.apply(duel, grant)
        await ext.passen(duel)
        move = await completed_bot.choose_move(duel)
        self.assertEqual((move.slot, move.first), (1, (0, 0)))
        await completed_bot.apply(duel, move)
        await ext.passen(duel)
        self.assertEqual(human.stats.leben, 410)
        self.assertEqual(machine.stats.atk_eingesetzt, (True, False))

    async def test_bot_uses_both_snow_triggers_and_keeps_its_next_main(self):
        duel, human, machine = game(ext)
        duel.turntime, duel.priority = 11, 1
        for player in (human, machine):
            player.stop_start = player.stop_end = player.stop_react = True
        human.stats.attacken = [ext.AttackeBesitz(ext.Grüne_Wiese)]
        machine.atk_known = human.stats.attacken[:]
        machine.stats.attacken = list(map(ext.AttackeBesitz, (ext.Schneller, ext.Sicherer_Schlag, ext.Schneesturm)))
        for expected_slot in (0, 1):
            move = await completed_bot.choose_move(duel)
            self.assertEqual(move.slot, expected_slot)
            await completed_bot.apply(duel, move)
            await ext.passen(duel)
        self.assertEqual((machine.stats.leben, human.stats.leben), (500, 390))
        while duel.turntime < 17:
            await ext.passen(duel)
        self.assertTrue(completed_bot.can_play(duel, machine, machine.stats.attacken[1]))

    def test_schneller_skips_a_spell_that_cannot_be_used_before_the_grant_expires(self):
        duel, _, machine = game(ext)
        duel.turntime, duel.priority = 11, 1
        machine.stats.attacken = list(map(ext.AttackeBesitz, (ext.Schneller, ext.Sicherer_Schlag)))
        machine.stats.attacken[1].last_used = 20
        self.assertTrue(completed_bot.can_play(duel, machine, machine.stats.attacken[0]))
        self.assertEqual(list(completed_bot.moves(duel)), [None])

    def test_curated_loadouts_are_legal_in_both_rulesets_and_rematches_vary(self):
        self.assertEqual(len(completed_bot.BUILDS), 16)
        self.assertEqual(len({frozenset(base) for base, _ in completed_bot.BUILDS}), 16)
        for module, bot in ((eng, practice_bot), (ext, completed_bot)):
            for base, skirmishes in bot.BUILDS:
                with self.subTest(engine=module.__name__, loadout=base):
                    self.assertEqual(len(set(base)), 6 if 'Verführerisches_Angebot' in base else 4)
                    self.assertEqual(len(set(skirmishes)), 3 if 'Immer_vorbereitet' in base else 0)
                    self.assertTrue(all(getattr(module, key).type == 0 for key in base))
                    self.assertTrue(all(getattr(module, key).type == 1 for key in skirmishes))
                    self.assertNotIn('Doppelter_Spott', skirmishes)
                    pick = bot.new_loadout({'base': base, 'skirmishes': skirmishes})
                    self.assertNotEqual((tuple(pick['base']), tuple(pick['skirmishes'])), (base, skirmishes))
                    if module is eng:
                        self.assertNotIn('Schnell_Atk', pick['base'])

    async def test_bot_sets_up_a_tree_and_teaches_it_repeatable_damage(self):
        duel, human, machine = game(ext)
        duel.turntime, duel.priority = 7, 1
        for player in (human, machine):
            player.stop_start = player.stop_end = player.stop_react = True
        human.stats.attacken = [ext.AttackeBesitz(ext.Metallschild)]
        machine.atk_known = human.stats.attacken[:]
        machine.stats.attacken = list(map(ext.AttackeBesitz, (
            ext.Lebender_Baum, ext.Lebenslehre, ext.Geheime_Mission, ext.Metallschild,
        )))
        summon = await completed_bot.choose_move(duel)
        self.assertEqual(summon.slot, 0)
        await completed_bot.apply(duel, summon)
        await ext.passen(duel)
        while duel.turntime < 17:
            await ext.passen(duel)
        lesson = await completed_bot.choose_move(duel)
        self.assertEqual((lesson.slot, lesson.ability_slot, lesson.second), (1, 2, (1, 1)))
        await completed_bot.apply(duel, lesson)
        await ext.passen(duel)
        self.assertIs(machine.monster[0].stats.attacken[-1].attacke, ext.Geheime_Mission)

    def test_partial_roster_match_does_not_assume_an_unrevealed_fast_attack(self):
        duel, human, machine = game(ext)
        human.stats.attacken = list(map(ext.AttackeBesitz, (
            ext.Gelbe_Karte, ext.Zweite_Chance, ext.Immer_vorbereitet, ext.Sichere_und_geheime_Mission,
            ext.Einen_Schritt_voraus, ext.Sandsturm, ext.Grüne_Karte,
        )))
        machine.atk_known = human.stats.attacken[:3]
        for sample in (0, 1):
            board = completed_bot.belief(duel, 1, completed_bot.random.Random(3), sample)
            predicted = [card.attacke for card in board.clients[0].spieler.stats.attacken]
            self.assertIn(ext.Sicherer_Schlag, predicted)
            self.assertNotIn(ext.Sichere_und_geheime_Mission, predicted)
        machine.atk_known.append(human.stats.attacken[3])
        board = completed_bot.belief(duel, 1, completed_bot.random.Random(3), 0)
        self.assertIs(board.clients[0].spieler.stats.attacken[3].attacke, ext.Sichere_und_geheime_Mission)

    def test_opening_loadout_is_drawn_from_the_whole_ruleset_roster(self):
        for bot in (practice_bot, completed_bot):
            roster = tuple(build for build in bot.BUILDS
                           if bot is completed_bot or 'Schnell_Atk' not in build[0])
            with patch.object(bot.random.SystemRandom, 'choice', side_effect=lambda pool: pool[0]) as choice:
                first = bot.new_loadout()
            choice.assert_called_once_with(roster)
            with patch.object(bot.random.SystemRandom, 'choice', side_effect=lambda pool: pool[-1]):
                last = bot.new_loadout()
            self.assertEqual((tuple(first['base']), tuple(first['skirmishes'])), roster[0])
            self.assertEqual((tuple(last['base']), tuple(last['skirmishes'])), roster[-1])

    def test_practice_rotation_exhausts_the_roster_before_repeating(self):
        for bot in (practice_bot, completed_bot):
            size = len(bot.BUILDS) - (bot is practice_bot)
            pick = None
            last = None
            for _ in range(2):
                rotation = set()
                for _ in range(size):
                    pick = bot.new_loadout(pick)
                    loadout = tuple(pick['base'] + pick['skirmishes'])
                    self.assertNotIn(loadout, rotation)
                    self.assertNotEqual(loadout, last)
                    rotation.add(loadout)
                    last = loadout

    def test_both_spam_variants_share_one_rotation_slot(self):
        base, skirmishes = completed_bot.BUILDS[4]
        for variant in (base, completed_bot.WALL_SPAM_CORE):
            with self.subTest(variant=variant):
                with patch.object(completed_bot.random.SystemRandom, 'choice', side_effect=[
                        (base, skirmishes), variant]):
                    pick = completed_bot.new_loadout()
                self.assertEqual(pick['base'], list(variant))
                self.assertEqual(pick['practice_rotation'], [list(base + skirmishes)])
                with patch.object(completed_bot.random.SystemRandom, 'choice', side_effect=lambda pool: pool[4]) as choice:
                    completed_bot.new_loadout(pick)
                self.assertNotIn((base, skirmishes), choice.call_args.args[0])

    async def test_doppelter_spott_lets_the_attacker_pick_the_mage_through_wand(self):
        duel, human, machine = game(ext)
        ext.monster(duel, machine, 0, 50, spott=True)
        double_taunt = ext.AttackeBesitz(ext.Doppelter_Spott)
        human.stats.attacken = [double_taunt]
        machine.atk_known = [double_taunt]
        self.assertEqual(completed_bot.character_targets(duel, 0, ext.Schwertschlag), [(1, 1)])
        self.assertEqual(completed_bot.character_targets(duel, 0, ext.Doppelter_Spott), [(1, 0)])
        await ext.attacke_einsetzen(duel, human, double_taunt, t_1=machine, t_2=machine)
        self.assertEqual(completed_bot.character_targets(duel, 0, ext.Schwertschlag), [(1, 0), (1, 1)])

    async def test_bot_trains_the_reflect_and_sacrifice_payoffs(self):
        duel, human, machine = game(ext)
        duel.turntime, duel.priority = 7, 1
        for player in (human, machine):
            player.stop_start = player.stop_end = player.stop_react = True
        human.stats.leben, machine.stats.leben = 450, 400
        human.stats.attacken = list(map(ext.AttackeBesitz, (ext.Schwertschlag, ext.Verrat)))
        machine.atk_known = human.stats.attacken[:]
        for index, ability in ((6, ext.Spiegelschild), (7, ext.Opfer)):
            machine.stats.attacken = [ext.AttackeBesitz(getattr(ext, key))
                                      for group in completed_bot.BUILDS[index] for key in group]
            targets = completed_bot.ability_targets(duel, 1, 'Geschwindigkeitstraining')
            self.assertEqual([machine.stats.attacken[slot].attacke for _, _, slot in targets], [ability])
        ext.monster(duel, machine, 0, 150)
        ext.monster(duel, machine, 0, 150)
        self.assertEqual(completed_bot.character_targets(duel, 1, ext.Opfer), [])
        duel.stack.attacken.append(ext.AttackeEingesetzt(ext.Schwertschlag, human, t_1=machine.monster[0]))
        self.assertEqual(completed_bot.character_targets(duel, 1, ext.Opfer), [(1, 1)])

    async def test_practice_uses_a_private_bot_loadout_and_normal_setup(self):
        for module, bot, mode in ((eng, practice_bot, 'original'), (ext, completed_bot, 'completed')):
            with self.subTest(mode=mode), patch.object(bridge, 'eng', module), patch.object(bridge, 'practice_bot', bot):
                await bridge.start(['Alpha', 'Wanderer'], mode, True)
                public = bridge.snapshot(0)
                self.assertEqual(public['picks_ready'], [False, True])
                self.assertEqual(public['players'][1]['attacks'], [])
                await bridge.dispatch(0, 'pick', {'base': ['Schwertschlag', 'Messerstich', 'Heilung', 'Konter']})
                self.assertEqual(bridge.snapshot(0)['bid_ready'], [False, True])
                await bridge.dispatch(0, 'bid', {'amount': 0})
                for _ in range(8):
                    if bridge.game.priority == 1:
                        await bridge.dispatch(1, 'bot')
                    else:
                        await bridge.dispatch(0, 'pass')
                self.assertGreater(bridge.game.turntime, 2)

    async def test_bot_counters_lethal_and_takes_visible_lethal(self):
        duel, human, bot = game(ext)
        human.stop_react = bot.stop_react = True
        duel.priority, duel.reaktion = 1, True
        finale = ext.AttackeBesitz(ext.Finale)
        human.stats.attacken = [finale]
        bot.atk_known = [finale]
        bot.stats.attacken = [ext.AttackeBesitz(ext.Konter), ext.AttackeBesitz(ext.Verrat)]
        bot.stats.leben = 120
        duel.stack.attacken.append(ext.AttackeEingesetzt(ext.Finale, human, t_1=bot))
        response = await completed_bot.choose_move(duel)
        self.assertEqual((response.slot, response.stack), (0, 0))
        await completed_bot.apply(duel, response)
        await ext.passen(duel)
        self.assertEqual(bot.stats.leben, 120)
        duel.turntime, duel.priority = 7, 1
        bot.stats.atk_eingesetzt = (False, False)
        human.stats.leben = 75
        lethal = await completed_bot.choose_move(duel)
        self.assertEqual((lethal.slot, lethal.first), (1, (0, 0)))
        await completed_bot.apply(duel, lethal)
        await ext.passen(duel)
        self.assertEqual(duel.winner, bot.name)

    async def test_bot_uses_monsters_and_does_not_read_an_unrevealed_card_or_secret(self):
        duel, human, bot = game(ext)
        duel.turntime, duel.priority = 7, 1
        ext.monster(duel, bot, 50, 50)
        bot.monster[0].stats.atk_eingesetzt = (False, False)
        human.stats.leben = 40
        human.stats.attacken = [ext.AttackeBesitz(ext.Konter)]
        human.stats.geheimnisse = [ext.all_geheimnisse[0]]
        rng = completed_bot.random.getstate()
        before = await completed_bot.choose_move(duel)
        human.stats.attacken = [ext.AttackeBesitz(ext.Finale)]
        human.stats.geheimnisse = [ext.all_geheimnisse[6]]
        after = await completed_bot.choose_move(duel)
        self.assertEqual(before, after)
        self.assertEqual(completed_bot.random.getstate(), rng)
        human.stats.attacken = []
        human.stats.geheimnisse = []
        lethal = await completed_bot.choose_move(duel)
        self.assertEqual((lethal.owner, lethal.first), (1, (0, 0)))

    async def test_wieder_normal_keeps_the_live_target_and_ignores_setup_passives(self):
        duel, human, bot = game(ext)
        duel.turntime, duel.priority = 7, 1
        hidden, offer, prepared, second_chance, finale = map(ext.AttackeBesitz, (
            ext.Heilung, ext.Verführerisches_Angebot, ext.Immer_vorbereitet, ext.Zweite_Chance, ext.Finale))
        human.stats.attacken = [hidden, offer, prepared, second_chance, finale]
        bot.atk_known = [offer, prepared, second_chance, finale]
        bot.stats.attacken = list(map(ext.AttackeBesitz, (ext.Wieder_normal, ext.Sicherer_Schlag, ext.Schneesturm)))
        removal = [move for move in completed_bot.moves(duel) if move is not None and move.slot == 0]
        self.assertCountEqual([(move.first, move.ability_slot) for move in removal], [((0, 0), 3), ((1, 0), 2)])
        target = next(move for move in removal if move.first == (0, 0))
        for sample in (0, 1):
            copied = completed_bot.belief(duel, 1, completed_bot.random.Random(5), sample)
            await completed_bot.apply(copied, target)
            projected_enemy = copied.clients[0].spieler
            names = [card.attacke.name for card in projected_enemy.stats.attacken]
            self.assertIn(offer.attacke.name, names)
            self.assertNotIn(second_chance.attacke.name, names)
        human.stats.attacken.remove(second_chance)
        move = await completed_bot.choose_move(duel)
        self.assertEqual(move.slot, 1)

    async def test_bot_uses_uncounterable_lethal_and_baits_a_mirror_shield(self):
        duel, human, bot = game(ext)
        duel.turntime, duel.priority = 7, 1
        human.stop_react = bot.stop_react = True
        human.stats.leben = 85
        counter = ext.AttackeBesitz(ext.Konter)
        human.stats.attacken = [counter]
        bot.atk_known = [counter]
        bot.stats.attacken = list(map(ext.AttackeBesitz, (ext.Schwertschlag, ext.Geheime_Mission)))
        lethal = await completed_bot.choose_move(duel)
        self.assertEqual(lethal.slot, 1)

        human.stats.attacken = []
        bot.atk_known = []
        human.stats.spiegelschilder = 1
        bot.stats.attacken = list(map(ext.AttackeBesitz, (ext.Schwertschlag, ext.Messerstich)))
        bait = await completed_bot.choose_move(duel)
        self.assertEqual(bait.slot, 1)
        await completed_bot.apply(duel, bait)
        await ext.passen(duel)
        self.assertEqual(human.stats.spiegelschilder, 0)
        self.assertEqual(human.stats.leben, 85)
        lethal = await completed_bot.choose_move(duel)
        self.assertEqual(lethal.slot, 0)

    async def test_bot_counters_the_counter_that_would_stop_its_lethal(self):
        duel, human, bot = game(ext)
        duel.turntime, duel.priority, duel.reaktion = 7, 1, True
        human.stop_react = bot.stop_react = True
        human.stats.leben = 90
        bot.stats.atk_eingesetzt = (True, False)
        bot.stats.attacken = [ext.AttackeBesitz(ext.Einen_Schritt_voraus)]
        duel.stack.attacken.extend([
            ext.AttackeEingesetzt(ext.Schwertschlag, bot, t_1=human),
            ext.AttackeEingesetzt(ext.Konter, human, t_stk=0),
        ])
        response = await completed_bot.choose_move(duel)
        self.assertEqual(response.stack, 1)
        await completed_bot.apply(duel, response)
        await ext.passen(duel)
        self.assertEqual(duel.winner, bot.name)

    async def test_bot_waits_at_opposing_turn_start_and_keeps_its_main_slot(self):
        duel, human, bot = game(ext)
        duel.turntime, duel.priority = 1, 1
        human.stop_react = bot.stop_react = bot.stop_end = True
        bot.stats.atk_eingesetzt = (True, False)
        bot.stats.attacken = list(map(ext.AttackeBesitz, (ext.Über_dem_Horizont, ext.Sicherer_Schlag)))
        self.assertTrue(completed_bot.can_play(duel, bot, bot.stats.attacken[0]))
        self.assertEqual(list(completed_bot.moves(duel)), [None])
        self.assertIsNone(await completed_bot.choose_move(duel))
        await ext.passen(duel)
        self.assertEqual((duel.turntime, duel.priority), (2, 0))
        await ext.passen(duel)
        self.assertEqual((duel.turntime, duel.priority), (3, 1))
        self.assertIsNone(await completed_bot.choose_move(duel))
        self.assertEqual(bot.stats.atk_eingesetzt, (True, False))
        while duel.turntime < 7:
            await ext.passen(duel)
        self.assertTrue(completed_bot.can_play(duel, bot, bot.stats.attacken[1]))

    async def test_bot_uses_horizont_when_the_pending_hit_would_kill(self):
        duel, human, bot = game(ext)
        duel.priority, duel.reaktion = 1, True
        human.stop_react = bot.stop_react = True
        bot.stats.leben = 110
        bot.stats.atk_eingesetzt = (True, False)
        bot.stats.attacken = list(map(ext.AttackeBesitz, (ext.Über_dem_Horizont, ext.Sicherer_Schlag)))
        duel.stack.attacken.append(ext.AttackeEingesetzt(ext.Finale, human, t_1=bot))
        chosen = await completed_bot.choose_move(duel)
        self.assertEqual((chosen.slot, chosen.first), (0, (1, 0)))
        await completed_bot.apply(duel, chosen)
        await ext.passen(duel)
        self.assertEqual(bot.stats.leben, 80)

    async def test_bot_uses_schnell_early_to_prepare_an_extra_without_spending_a_normal_slot(self):
        duel, human, bot = game(ext)
        duel.turntime, duel.priority = 1, 1
        bot.stop_end = True
        bot.stats.atk_eingesetzt = (True, False)
        stab, fast, storm = map(ext.AttackeBesitz, (ext.Messerstich, ext.Schnell_Atk, ext.Schneesturm))
        bot.stats.attacken = [stab, fast, storm]
        move = next(move for move in completed_bot.moves(duel) if move is not None)
        self.assertEqual((move.slot, move.ability_slot), (1, 0))
        await completed_bot.apply(duel, move)
        self.assertEqual(bot.stats.atk_eingesetzt, (True, False))
        await ext.passen(duel)
        await ext.passen(duel)
        self.assertEqual((duel.turntime, duel.priority), (3, 1))
        self.assertTrue(completed_bot.can_play(duel, bot, stab))

    async def test_schneeritual_carries_verrat_to_the_opposing_turn(self):
        duel, human, bot = game(ext)
        duel.turntime, duel.priority = 7, 1
        human.stop_end = human.stop_start = bot.stop_end = bot.stop_start = True
        human.stats.leben = 300
        human.stats.attacken = [ext.AttackeBesitz(ext.Schwertschlag)]
        bot.stats.attacken = list(map(ext.AttackeBesitz, (ext.Schneesturm, ext.Metallschild,
                                                         ext.Verrat, ext.Finales_Ritual)))
        self.assertIsNone(await completed_bot.choose_move(duel))
        while duel.turntime < 11:
            await ext.passen(duel)
        self.assertEqual((duel.turntime, duel.priority), (11, 1))
        move = await completed_bot.choose_move(duel)
        self.assertEqual(move.slot, 2)
        await completed_bot.apply(duel, move)
        self.assertEqual((bot.stats.leben, human.stats.leben), (500, 210))

    async def test_tempo_calm_values_the_second_stack_against_recurring_verrat(self):
        duel, human, bot = game(ext)
        duel.turntime, duel.priority, duel.atkmod, duel.healmod = 17, 1, -30, -30
        human.stop_end = human.stop_start = human.stop_react = True
        bot.stop_end = bot.stop_start = bot.stop_react = True
        human.stats.leben, bot.stats.leben = 470, 365
        calm = ext.AttackeBesitz(ext.Ruhe, n_used=1, last_used=7)
        bot.stats.attacken = [calm, ext.AttackeBesitz(ext.Zweite_Chance), ext.AttackeBesitz(ext.Sicherer_Schlag),
                             ext.AttackeBesitz(ext.Über_dem_Horizont)]
        human.stats.attacken = [ext.AttackeBesitz(ext.Sicherer_Schlag, n_used=4, last_used=12)]
        bot.atk_known = human.stats.attacken[:]
        self.assertEqual((await completed_bot.choose_move(duel)).slot, 2)
        human.stats.attacken = [ext.AttackeBesitz(ext.Verrat, n_used=4, last_used=12)]
        bot.atk_known = human.stats.attacken[:]
        move = await completed_bot.choose_move(duel)
        self.assertEqual(move.slot, 0)
        await completed_bot.apply(duel, move)
        await ext.passen(duel)
        self.assertEqual((duel.atkmod, calm.n_used), (-60, 2))

    async def test_tempo_uses_pressure_or_second_calm_before_horizon(self):
        for monster_count, health, enemy_attack, expected in (
                (2, 260, ext.Freund_der_Tiere, ext.Sicherer_Schlag),
                (3, 105, ext.Sicherer_Schlag, ext.Ruhe)):
            with self.subTest(monsters=monster_count):
                duel, human, machine = game(ext)
                duel.turntime, duel.priority, duel.atkmod, duel.healmod = 37, 1, -30, -30
                human.stats.leben, machine.stats.leben = 110, health
                for player in (human, machine):
                    player.stop_start = player.stop_end = player.stop_react = True
                machine.stats.attacken = list(map(ext.AttackeBesitz, (
                    ext.Sicherer_Schlag, ext.Zweite_Chance, ext.Über_dem_Horizont, ext.Ruhe,
                )))
                machine.stats.attacken[3].n_used = 1
                human.stats.attacken = [ext.AttackeBesitz(enemy_attack)]
                machine.atk_known = human.stats.attacken[:]
                for _ in range(monster_count):
                    ext.monster(duel, human, 50, 50)
                move = await completed_bot.choose_move(duel)
                self.assertIs(machine.stats.attacken[move.slot].attacke, expected)
                await completed_bot.apply(duel, move)
                await ext.passen(duel)
                if expected is ext.Ruhe:
                    self.assertTrue(all(completed_bot.expected_damage(
                        duel, unit, unit.stats.attacken[0], machine) == 0 for unit in human.monster))
                else:
                    self.assertEqual(human.stats.leben, 20)

    async def test_bot_skips_equalization_when_the_same_finisher_is_already_lethal(self):
        duel, human, bot = game(ext)
        duel.turntime, duel.priority = 137, 1
        human.stats.leben, human.stats.maxLeben = 30, 400
        bot.stats.leben, bot.stats.maxLeben = 10, 400
        bot.stats.spiegelschilder = 2
        human.stats.geheimnisse = [ext.all_geheimnisse[0]] * 10
        bot.stats.geheimnisse = [ext.all_geheimnisse[4]] * 3
        equality, strike = map(ext.AttackeBesitz, (ext.Gleichheit, ext.Sicherer_Schlag))
        bot.stats.attacken = [equality, strike]
        self.assertTrue(completed_bot.can_play(duel, bot, equality))
        self.assertTrue(all(move is None or move.slot != 0 for move in completed_bot.moves(duel)))
        human.stats.geheimnisse = []
        lethal = await completed_bot.choose_move(duel)
        self.assertEqual(lethal.slot, 1)

        bot.stats.attacken = [equality, ext.AttackeBesitz(ext.Messerstich)]
        self.assertTrue(any(move is not None and move.slot == 0 for move in completed_bot.moves(duel)))

class OriginalRules(unittest.IsolatedAsyncioTestCase):
    def test_original_engine_identity(self):
        self.assertEqual(hashlib.sha256((ROOT/'public/py/engine.py').read_bytes()).hexdigest(),'46175e0741b442b022bad404490f55d502b0b2919763f751500950bc99656356')

    async def test_health_bids_both_pay_and_keep_200(self):
        g,a,b=game(eng);g.phase=1
        await eng.leben_zahlen(g,g.clients[0],999,g.clients[1],40)
        self.assertEqual((a.stats.leben,b.stats.leben,g.starting),(200,460,0))

    async def test_tempting_offer_maximum(self):
        g,a,b=game(eng);g.phase=0
        eng.atk_entschieden(g,g.clients[0],[eng.Verführerisches_Angebot],g.clients[1],[eng.Schwertschlag])
        self.assertEqual((a.stats.leben,a.stats.maxLeben),(400,400))
        self.assertIs(b.atk_known[0],a.stats.attacken[0])

    async def test_extra_preserves_normal_slot(self):
        g,a,b=game(eng);extra=eng.AttackeBesitz(eng.Messerstich);normal=eng.AttackeBesitz(eng.Schwertschlag)
        a.stats.attacken=[extra,normal]
        await eng.attacke_einsetzen(g,a,extra,t_1=b)
        self.assertEqual(a.stats.atk_eingesetzt,(False,False))
        await eng.attacke_einsetzen(g,a,normal,t_1=b)
        self.assertEqual((b.stats.leben,a.stats.atk_eingesetzt),(380,(True,False)))
        await eng.attacke_einsetzen(g,a,normal,t_1=b)
        self.assertEqual(b.stats.leben,380)

    async def test_reaction_counter_cancels_but_spends_use(self):
        g,a,b=game(eng);b.stop_react=True;b.stats.atk_eingesetzt=(True,False)
        sword=eng.AttackeBesitz(eng.Schwertschlag);counter=eng.AttackeBesitz(eng.Konter)
        a.stats.attacken=[sword];b.stats.attacken=[counter]
        await eng.attacke_einsetzen(g,a,sword,t_1=b)
        self.assertEqual((g.priority,g.reaktion),(1,True))
        await eng.attacke_einsetzen(g,b,counter,t_stk=0)
        self.assertEqual((g.stack.attacken[0].ausgeführt,b.stats.leben,counter.n_used),(2,500,1))
        self.assertEqual(a.stats.n_attacken,0)

    async def test_multi_hit_is_combined_and_modifiers_per_hit(self):
        g,a,b=game(eng);a.stats.wut=10;b.stats.attacken=[eng.AttackeBesitz(eng.Metallschild)]
        atk=eng.AttackeEingesetzt(eng.Messerwürfe,a,t_1=b)
        await eng.damage(g,20,atk,4)
        self.assertEqual(b.stats.leben,440)

    async def test_taunt_redirects_without_hitting_player(self):
        g,a,b=game(eng);eng.monster(g,b,0,50,True)
        await eng.damage(g,30,eng.AttackeEingesetzt(eng.Schwertschlag,a,t_1=b))
        self.assertEqual((b.stats.leben,b.monster[0].stats.leben),(500,20))

    async def test_fixed_damage_ignores_rage_and_no_damage_flag(self):
        g,a,b=game(eng);a.stats.wut=500;b.stats.reduction=100
        g.stack.attacken.append(eng.AttackeEingesetzt(eng.Sicherer_Schlag,a,t_1=b,nodmg=True))
        await eng.attacken_ausführen(g)
        self.assertEqual(b.stats.leben,410)

    async def test_self_damage_consumes_preparation_first(self):
        g,a,b=game(eng);a.stats.dmgmod=30
        g.stack.attacken.append(eng.AttackeEingesetzt(eng.Seelenschlag,a,t_1=b))
        await eng.attacken_ausführen(g)
        self.assertEqual((a.stats.leben,b.stats.leben,a.stats.dmgmod),(420,380,0))

    async def test_yellow_card_global_second_is_250(self):
        g,a,b=game(eng)
        for owner,target in [(a,b),(b,a)]:
            g.stack.attacken.append(eng.AttackeEingesetzt(eng.Gelbe_Karte,owner,t_1=target));await eng.attacken_ausführen(g)
        self.assertEqual((a.stats.leben,b.stats.leben,g.n_gelbe_Karte),(250,400,2))

    async def test_original_wip_is_noop(self):
        g,a,b=game(eng);eng.monster(g,a,50,50)
        g.stack.attacken.append(eng.AttackeEingesetzt(eng.Zellteilung,a,t_1=a.monster[0]));await eng.attacken_ausführen(g)
        self.assertEqual((len(a.monster),len(g.events)),(1,0))

    async def test_healing_secrets_heal_chosen_target_in_both_modes(self):
        for module in (eng,ext):
            for name in ('geheimnis3','geheimnis4'):
                g,a,b=game(module);a.stats.leben=300;b.stats.leben=350
                async def chosen():return a
                g.clients[1].client.getcharactertarget=chosen
                secret=module.Geheimnis(getattr(module,name),1);b.stats.geheimnisse.append(secret)
                await module.execute_geheimnis(g,secret,b)
                self.assertEqual((a.stats.leben,b.stats.leben),(400,350))

    async def test_existing_effects_match_completed(self):
        names=['Feuerkobold','Feurige_Waffen','Finale','Finales_Ritual','Freund_der_Tiere','Geheime_Mission',
               'Gelbe_Karte','Geschenk_des_Lebens','Gleichheit','Heilung','Karnickel',
               'Langsam_aber_sicher','Lebender_Baum','Lebender_Schild','Lehren','Letzte_Chance','Letzter_Wille',
               'Meister_der_Magie','Messerstich','Messerwürfe','Spiegelschild','Vorbereitung','Wand','Wut',
               'Über_dem_Horizont','Grüne_Karte','Neu_geboren','Ruhe','Sandsturm','Schwertschlag','Seelenschlag','Sicherer_Schlag']
        for name in names:
            results=[]
            for m in (eng,ext):
                g,a,b=game(m);a.stats.wut=10;a.stats.dmgmod=30
                m.monster(g,a,50,50);m.monster(g,b,0,150)
                attack=m.AttackeEingesetzt(getattr(m,name),a,t_1=b,t_2=a)
                g.stack.attacken.append(attack);await m.attacken_ausführen(g)
                results.append([(c.spieler.stats.leben,c.spieler.stats.maxLeben,c.spieler.stats.wut,c.spieler.stats.dmgmod,c.spieler.stats.n_attacken,c.spieler.stats.letzte_chancen,c.spieler.stats.spiegelschilder,[(n.stats.leben,n.stats.maxLeben,n.stats.spott) for n in c.spieler.monster]) for c in g.clients])
            self.assertEqual(results[0],results[1],name)

class CompletedRules(unittest.IsolatedAsyncioTestCase):
    async def test_step_ahead_cannot_spend_a_use_on_wut_or_feurige_waffen(self):
        for extra in (ext.Wut, ext.Feurige_Waffen):
            with self.subTest(extra=extra.name):
                duel, caster, opponent = game(ext)
                duel.reaktion = True
                pending = ext.AttackeEingesetzt(extra, opponent)
                duel.stack.attacken.append(pending)
                step = ext.AttackeBesitz(ext.Einen_Schritt_voraus)
                caster.stats.attacken = [step]
                self.assertFalse(completed_bot.can_play(duel, caster, step))
                with self.assertRaisesRegex(ValueError, 'valid stack target'):
                    await ext.attacke_einsetzen(duel, caster, step, t_stk=0)
                self.assertEqual(step.n_used, 0)
                self.assertEqual(duel.stack.attacken, [pending])
                self.assertEqual(pending.ausgeführt, 0)

    async def test_step_ahead_only_targets_a_counter_to_its_own_side(self):
        duel, caster, opponent = game(ext)
        duel.reaktion = True
        step = ext.AttackeBesitz(ext.Einen_Schritt_voraus)
        caster.stats.attacken = [step]
        duel.stack.attacken.extend([
            ext.AttackeEingesetzt(ext.Schwertschlag, caster, t_1=opponent),
            ext.AttackeEingesetzt(ext.Wut, opponent),
            ext.AttackeEingesetzt(ext.Konter, opponent, t_stk=0),
            ext.AttackeEingesetzt(ext.Zwei_Wünsche, opponent, t_stk=1),
        ])
        self.assertEqual(ext.counter_target_indices(duel, ext.Einen_Schritt_voraus, 0), [2])
        self.assertEqual(completed_bot.stack_targets(duel, 0, ext.Einen_Schritt_voraus), [2])

        async def choose_stack(choices):
            self.assertEqual(choices, [2])
            return 2

        duel.clients[0].client.getstacktarget = choose_stack
        await ext.attacke_gewählt(duel, caster, step)
        self.assertEqual(step.n_used, 1)
        self.assertEqual(duel.stack.attacken[2].ausgeführt, 2)
        self.assertEqual(opponent.stats.leben, 400)

    async def test_bitte_extra_checks_the_keywords_recorded_at_cast_time(self):
        duel, caster, opponent = game(ext)
        duel.reaktion = True
        duel.stack.attacken.append(ext.AttackeEingesetzt(
            ext.Schwertschlag, opponent, t_1=caster, played_keywords=['Extra'],
        ))
        counter = ext.AttackeBesitz(ext.Bitte_extra)
        caster.stats.attacken = [counter]
        await ext.attacke_einsetzen(duel, caster, counter, t_stk=0)
        self.assertEqual(duel.stack.attacken[0].ausgeführt, 2)
        self.assertEqual(caster.stats.leben, 500)

    async def test_schneller_can_spend_both_overlapping_slots_on_fixed_damage(self):
        duel, opponent, caster = game(ext)
        duel.turntime, duel.priority = 3, 1
        boost, strike = map(ext.AttackeBesitz, (ext.Schneller, ext.Sicherer_Schlag))
        caster.stats.attacken = [boost, strike]
        await ext.attacke_einsetzen(duel, caster, boost, t_1=caster, t_atk=strike)
        for _ in range(3):
            await ext.attacke_einsetzen(duel, caster, strike, t_1=opponent)
        self.assertEqual((strike.n_used, opponent.stats.leben, caster.stats.atk_eingesetzt),
                         (2, 320, (True, True)))
        while duel.turntime < 7:
            await ext.passen(duel)
        self.assertNotIn(ext.Schnell, strike.x_keywords)
        self.assertFalse(completed_bot.can_play(duel, caster, strike))

    async def test_hartes_training_grants_twenty_rage_in_completed(self):
        for engine, expected in ((eng, 15), (ext, 20)):
            with self.subTest(engine=engine.__name__):
                duel, caster, _ = game(engine)
                training = engine.AttackeBesitz(engine.Hartes_Training)
                caster.stats.attacken = [training]
                await engine.attacke_einsetzen(duel, caster, training)
                self.assertEqual(caster.stats.wut, expected)
                self.assertIn(str(expected), training.attacke.text)

    async def test_mind_control_keeps_delayed_targeting_with_its_caster(self):
        duel, caster, opponent = game(ext)
        mind_control = ext.AttackeBesitz(ext.Gedankenkontrolle)
        all_or_nothing = ext.AttackeBesitz(ext.Alles_oder_nichts)
        strike = ext.AttackeBesitz(ext.Sicherer_Schlag)
        mission = ext.AttackeBesitz(ext.Sichere_und_geheime_Mission)
        caster.stats.attacken = [mind_control]
        opponent.stats.attacken = [all_or_nothing, strike, mission]
        original_slots = opponent.stats.atk_eingesetzt

        async def choose_ability(copy_owner=None, mind_control_targets=None):
            self.assertEqual(duel.priority, caster.spieler_id)
            if copy_owner is None:
                self.assertIn(all_or_nothing, mind_control_targets)
                return opponent, all_or_nothing
            self.assertIs(copy_owner, opponent)
            return opponent, strike

        async def choose_character():
            self.assertEqual(duel.priority, caster.spieler_id)
            return opponent

        async def wrong_chooser():
            self.fail('The opponent must not choose the delayed strike target.')

        client = duel.clients[caster.spieler_id].client
        client.getatktarget = choose_ability
        client.getcharactertarget = choose_character
        duel.clients[opponent.spieler_id].client.getcharactertarget = wrong_chooser
        await ext.attacke_einsetzen(duel, caster, mind_control)

        mind_control_entry, forced_entry = duel.stack.attacken
        self.assertIs(mind_control_entry.t_1, opponent)
        self.assertIs(mind_control_entry.t_atk, all_or_nothing)
        self.assertIs(forced_entry.owner, opponent)
        self.assertNotIn(strike, opponent.stats.attacken)
        self.assertEqual(all_or_nothing.n_used, 1)
        self.assertEqual(opponent.stats.atk_eingesetzt, original_slots)
        self.assertEqual(len(duel.events), 2)
        await ext.passen(duel)
        self.assertEqual(duel.priority, opponent.spieler_id)
        await ext.attacke_einsetzen(duel, opponent, mission, t_1=caster)
        self.assertEqual(caster.stats.leben, 440)
        for event in duel.events:
            self.assertIs(event.event.owner, opponent)
            self.assertIs(event.event.t_1, opponent)
            duel.stack.attacken.append(event.event)
            await ext.attacken_ausführen(duel)
        self.assertEqual(opponent.stats.leben, 320)

    async def test_mind_control_uses_the_targets_second_chance_limit(self):
        for target_bonus, used, allowed in ((True, 1, True), (False, 1, False), (True, 2, False)):
            with self.subTest(target_bonus=target_bonus, used=used):
                duel, target, caster = game(ext)
                duel.turntime = 7
                duel.priority = caster.spieler_id
                duel.n_gelbe_Karte = 1
                yellow_card = ext.AttackeBesitz(ext.Gelbe_Karte)
                yellow_card.n_used = used
                target.stats.attacken = [yellow_card]
                if target_bonus:
                    target.stats.attacken.append(ext.AttackeBesitz(ext.Zweite_Chance))
                mind_control = ext.AttackeBesitz(ext.Gedankenkontrolle)
                caster.stats.attacken = [mind_control, ext.AttackeBesitz(ext.Zweite_Chance)]

                async def choose_ability(mind_control_targets):
                    self.assertIn(yellow_card, mind_control_targets)
                    return target, yellow_card

                async def choose_character():
                    return target

                client = duel.clients[caster.spieler_id].client
                client.getatktarget = choose_ability
                client.getcharactertarget = choose_character
                await ext.attacke_einsetzen(duel, caster, mind_control)

                self.assertEqual(yellow_card.n_used, used + int(allowed))
                self.assertEqual(target.stats.leben, 250 if allowed else 500)
                self.assertEqual(duel.n_gelbe_Karte, 2 if allowed else 1)

    async def test_mind_control_excludes_both_cards_with_its_name(self):
        for definition in (ext.Gedankenkontrolle, ext.Gedankenkontrolle2):
            with self.subTest(card_type=definition.type):
                duel, caster, opponent = game(ext)
                control = ext.AttackeBesitz(ext.Gedankenkontrolle)
                forbidden = ext.AttackeBesitz(definition)
                strike = ext.AttackeBesitz(ext.Sicherer_Schlag)
                caster.stats.attacken = [control]
                opponent.stats.attacken = [forbidden, strike]

                async def choose_ability(mind_control_targets):
                    self.assertEqual(mind_control_targets, [strike])
                    return opponent, forbidden

                duel.clients[0].client.getatktarget = choose_ability
                with self.assertRaisesRegex(ValueError, 'other than Gedankenkontrolle'):
                    await ext.attacke_einsetzen(duel, caster, control)
                self.assertEqual(forbidden.n_used, 0)
                self.assertEqual(len(duel.stack.attacken), 1)

    async def test_mind_control_reveals_when_no_valid_target_exists(self):
        duel, caster, opponent = game(ext)
        control = ext.AttackeBesitz(ext.Gedankenkontrolle)
        opponent.stats.attacken = [ext.AttackeBesitz(ext.Gedankenkontrolle)]
        caster.stats.attacken = [control]

        async def unexpected_prompt(**kwargs):
            self.fail('No target prompt is needed when every opposing ability is ineligible.')

        duel.clients[0].client.getatktarget = unexpected_prompt
        await ext.attacke_einsetzen(duel, caster, control)
        self.assertIn(opponent.stats.attacken[0], caster.atk_known)
        self.assertEqual(len(duel.stack.attacken), 1)
        self.assertIsNone(duel.stack.attacken[0].t_atk)

    async def test_prestige_restored_secret_six_copies_trigger_together(self):
        for boundary, pid in ((5, 1), (10, 0)):
            for monster_owner in (False, True):
                with self.subTest(boundary=boundary, monster_owner=monster_owner):
                    g, mage, enemy = game(ext)
                    player = (mage, enemy)[pid]
                    player.stop_start = True
                    owner = player
                    if monster_owner:
                        ext.monster(g, player, 0, 50)
                        owner = player.monster[0]
                    g.turntime = boundary - 1
                    secret = ext.all_geheimnisse[5]
                    import copy
                    owner.stats.ausgelöst.extend(copy.deepcopy(secret) for _ in range(4))
                    g.stack.attacken.append(ext.AttackeEingesetzt(ext.Prestige, owner))
                    await ext.attacken_ausführen(g)
                    self.assertEqual(len(owner.stats.geheimnisse), 4)
                    before = len(player.monster)
                    await ext.passen(g)
                    self.assertEqual(g.turntime, boundary)
                    self.assertEqual(len(player.monster), before + 4)
                    self.assertEqual(owner.stats.geheimnisse, [])
                    self.assertEqual(len(owner.stats.ausgelöst), 8)

    async def test_multiple_secret_eight_copies_trigger_without_retriggering_new_secrets(self):
        for boundary, pid in ((5, 1), (10, 0)):
            with self.subTest(boundary=boundary):
                g, mage, enemy = game(ext)
                owner = (mage, enemy)[pid]
                owner.stop_start = True
                g.turntime = boundary - 1
                for _ in range(4):
                    await ext.add_secret_to_secrets(g, owner, ext.all_geheimnisse[7])
                with patch.object(ext, 'get_rnd_secrt', return_value=ext.all_geheimnisse[7]):
                    await ext.passen(g)
                self.assertEqual(g.turntime, boundary)
                self.assertEqual(len(owner.stats.ausgelöst), 4)
                self.assertEqual(len(owner.stats.geheimnisse), 4)

    async def test_no_damage_secret_gained_at_turn_boundary_waits_for_the_next_opposing_turn(self):
        for boundary, pid in ((5, 1), (10, 0)):
            for index in (1, 3, 5):
                for scheduled in (False, True):
                    with self.subTest(boundary=boundary, secret=index+1, scheduled=scheduled):
                        g, mage, enemy = game(ext)
                        owner, opponent = (mage, enemy) if pid == 0 else (enemy, mage)
                        owner.stop_start = True
                        async def choose():
                            return opponent
                        g.clients[pid].client.getcharactertarget = choose
                        g.turntime = boundary - 1
                        secret = ext.all_geheimnisse[index]
                        if scheduled:
                            grant = ext.AttackeEingesetzt(ext.geheimnis8, owner)
                            g.events.append(ext.Event(boundary, grant))
                        else:
                            await ext.add_secret_to_secrets(g, owner, ext.all_geheimnisse[7])
                        with patch.object(ext, 'get_rnd_secrt', return_value=secret):
                            await ext.passen(g)
                        self.assertEqual(g.turntime, boundary)
                        self.assertEqual([held.attacke.name for held in owner.stats.geheimnisse], [secret.attacke.name])
                        self.assertNotIn(secret.attacke.name, [fired.attacke.name for fired in owner.stats.ausgelöst])
                        while g.turntime < boundary + 10:
                            await ext.passen(g)
                        self.assertEqual(owner.stats.geheimnisse, [])
                        self.assertIn(secret.attacke.name, [fired.attacke.name for fired in owner.stats.ausgelöst])

    async def test_lebenslehre_teaches_only_if_recipient_survives_the_response(self):
        for killed_in_response in (True, False):
            with self.subTest(killed_in_response=killed_in_response):
                g, mage, enemy = game(ext)
                ext.monster(g, mage, 0, 50)
                recipient = mage.monster[0]
                chosen = ext.AttackeBesitz(ext.Geschenk_des_Lebens)
                mage.stats.attacken = [chosen]
                lesson = ext.AttackeEingesetzt(ext.Lebenslehre, mage, t_1=mage, t_atk=chosen, t_2=recipient)
                g.stack.attacken.append(lesson)
                if killed_in_response:
                    g.stack.attacken.append(ext.AttackeEingesetzt(ext.Schwertschlag, enemy, t_1=recipient))
                await ext.attacken_ausführen(g)
                if not killed_in_response:
                    await ext.zerstöre_monster(g, recipient)
                ext.resurrect(g, mage)
                self.assertIs(mage.monster[0], recipient)
                self.assertEqual(any(a.attacke is ext.Geschenk_des_Lebens for a in recipient.stats.attacken),
                                 not killed_in_response)

    async def test_monster_lebenslehre_only_copies_its_own_eligible_abilities(self):
        for source in ('mage', 'other_monster', 'limited', 'super', 'self'):
            with self.subTest(source=source):
                g, mage, enemy = game(ext)
                ext.monster(g, mage, 0, 50)
                ext.monster(g, mage, 0, 50)
                caster, recipient = mage.monster
                caster.stats.atk_eingesetzt = (False, False)
                teach = ext.AttackeBesitz(ext.Lebenslehre)
                own_ability = ext.AttackeBesitz(ext.Geschenk_des_Lebens)
                limited = ext.AttackeBesitz(ext.Finale)
                shield = ext.AttackeBesitz(ext.Lebender_Schild)
                caster.stats.attacken = [teach, own_ability, limited, shield]
                mage_ability = ext.AttackeBesitz(ext.Schwertschlag)
                mage.stats.attacken = [mage_ability]
                other_ability = recipient.stats.attacken[0]
                target, chosen = {
                    'mage': (mage, mage_ability),
                    'other_monster': (recipient, other_ability),
                    'limited': (caster, limited),
                    'super': (caster, shield),
                    'self': (caster, own_ability)
                }[source]
                async def choose(copy_owner):
                    self.assertIs(copy_owner, caster)
                    return target, chosen
                async def choose_character():
                    return recipient
                g.clients[0].client.getatktarget = choose
                g.clients[0].client.getcharactertarget = choose_character
                if source != 'self':
                    with self.assertRaisesRegex(ValueError, 'casting character'):
                        await ext.attacke_gewählt(g, caster, teach)
                    self.assertEqual(teach.n_used, 0)
                    self.assertFalse(any(a.attacke is chosen.attacke for a in recipient.stats.attacken
                                         if a is not other_ability))
                else:
                    await ext.attacke_gewählt(g, caster, teach)
                    self.assertTrue(any(a.attacke is own_ability.attacke for a in recipient.stats.attacken))

    async def test_alles_oder_nichts_rejects_limited_super_and_other_characters(self):
        for definition, enemy_target in ((ext.Finale, False), (ext.Konter, False),
                                         (ext.Lebender_Schild, False), (ext.Hartes_Training, True)):
            with self.subTest(ability=definition.name, enemy=enemy_target):
                g, owner, enemy = game(ext)
                copy = ext.AttackeBesitz(ext.Alles_oder_nichts)
                chosen = ext.AttackeBesitz(definition)
                target = enemy if enemy_target else owner
                owner.stats.attacken = [copy]
                target.stats.attacken.append(chosen)

                async def choose(copy_owner):
                    self.assertIs(copy_owner, owner)
                    return target, chosen

                g.clients[0].client.getatktarget = choose
                with self.assertRaisesRegex(ValueError, 'limited-use or Super'):
                    await ext.attacke_gewählt(g, owner, copy)
                self.assertIn(chosen, target.stats.attacken)
                self.assertEqual(copy.n_used, 0)
                self.assertFalse(g.events)

    async def test_alles_oder_nichts_resolves_two_copies_after_the_next_opposing_turn(self):
        g, owner, enemy = game(ext)
        owner.stop_start = True
        copy = ext.AttackeBesitz(ext.Alles_oder_nichts)
        chosen = ext.AttackeBesitz(ext.Schwertschlag)
        owner.stats.attacken = [copy, chosen]
        chosen_targets = []

        async def choose(copy_owner):
            self.assertIs(copy_owner, owner)
            return owner, chosen

        async def choose_character():
            chosen_targets.append(enemy)
            return enemy

        g.clients[0].client.getatktarget = choose
        g.clients[0].client.getcharactertarget = choose_character
        await ext.attacke_gewählt(g, owner, copy)
        self.assertNotIn(chosen, owner.stats.attacken)
        self.assertEqual(chosen_targets, [enemy])
        self.assertEqual([event.time for event in g.events], [10, 10])
        await ext.passen(g)
        self.assertEqual((g.turntime, enemy.stats.leben), (6, 500))
        await ext.passen(g)
        self.assertEqual((g.turntime, enemy.stats.leben), (7, 500))
        await ext.passen(g)
        self.assertEqual((g.turntime, enemy.stats.leben), (10, 340))
        self.assertEqual(chosen_targets, [enemy])

    async def test_schnell_targets_revealed_before_counter_and_no_duplicate(self):
        g,a,b=game(ext); b.stop_react=True
        target=ext.AttackeBesitz(ext.Schwertschlag)
        fast=ext.AttackeBesitz(ext.Schnell_Atk)
        a.stats.attacken=[target,fast]
        async def choose(friendly_ability_pid=None):
            return a,target
        g.clients[0].client.getatktarget=choose
        await ext.attacke_gewählt(g,a,fast)
        self.assertIs(g.stack.attacken[-1].t_atk,target)
        self.assertEqual(g.stack.attacken[-1].ausgeführt,0)
        self.assertTrue(any(item is target for item in b.atk_known))
        await ext.ask_targets(g,g.clients[0].client,t_atk=True)
        self.assertEqual(sum(item is target for item in b.atk_known),1)
        g.stack.attacken[-1].ausgeführt=2
        await ext.attacken_ausführen(g)
        self.assertTrue(any(item is target for item in b.atk_known))
        self.assertNotIn(ext.Schnell,target.x_keywords)

    async def test_schnell_schedules_next_end_phase_and_expiry(self):
        for time,expected in ((0,3),(1,3),(2,3),(3,8),(4,8),(7,8),(8,13)):
            g,a,b=game(ext);g.turntime=time
            target=ext.AttackeBesitz(ext.Schwertschlag)
            g.stack.attacken.append(ext.AttackeEingesetzt(ext.Schnell_Atk,a,t_1=a,t_atk=target))
            await ext.attacken_ausführen(g)
            self.assertEqual([e.time for e in g.events],[expected,expected+2])
            self.assertNotIn(ext.Schnell,target.x_keywords)
            for i,should_have in ((0,True),(1,False)):
                g.turntime=g.events[i].time
                g.stack.attacken.append(g.events[i].event)
                await ext.attacken_ausführen(g)
                self.assertEqual(ext.Schnell in target.x_keywords,should_have)


    async def test_played_keywords_preserved_after_cast(self):
        g,a,b=game(ext)
        b.stop_react=True
        ab=ext.AttackeBesitz(ext.Messerstich);a.stats.attacken=[ab]
        ab.x_keywords.append(ext.Schnell)
        await ext.attacke_einsetzen(g,a,ab,t_1=b)
        ab.x_keywords.clear()
        self.assertEqual(set(g.stack.attacken[-1].played_keywords),{'Extra','Schnell'})



    async def test_shield_sword_without_pending_target(self):
        for resolved_history in (False, True):
            g,a,b=game(ext)
            if resolved_history:
                g.stack.attacken.append(ext.AttackeEingesetzt(ext.Schwertschlag,b,t_1=a,ausgeführt=1))
            async def choose_character(): return b
            async def forbidden_stack_prompt(): self.fail('No pending stack target should be requested')
            g.clients[0].client.getcharactertarget=choose_character
            g.clients[0].client.getstacktarget=forbidden_stack_prompt
            ab=ext.AttackeBesitz(ext.Schild_und_Schwert);a.stats.attacken=[ab]
            await ext.attacke_gewählt(g,a,ab)
            self.assertEqual((a.stats.leben,b.stats.leben,ab.n_used),(500,450,1))
            self.assertIsNone(g.stack.attacken[-1].t_stk)

    async def test_shield_sword_with_pending_target(self):
        g,a,b=game(ext)
        g.reaktion=True
        pending=ext.AttackeEingesetzt(ext.Schwertschlag,b,t_1=a)
        g.stack.attacken.append(pending)
        async def choose_character(): return b
        async def choose_stack(): return 0
        g.clients[0].client.getcharactertarget=choose_character
        g.clients[0].client.getstacktarget=choose_stack
        ab=ext.AttackeBesitz(ext.Schild_und_Schwert);a.stats.attacken=[ab]
        await ext.attacke_gewählt(g,a,ab)
        self.assertEqual((a.stats.leben,b.stats.leben,pending.mod),(450,450,-50))


    async def test_split_overkill(self):
        g,a,b=game(ext);ext.monster(g,b,0,50)
        g.stack.attacken.append(ext.AttackeEingesetzt(ext.Schuss_und_Schlag,a,t_1=b.monster[0],t_2=b))
        await ext.attacken_ausführen(g)
        self.assertEqual((b.stats.leben,len(b.monster)),(450,0))

    async def test_split_optional_second_target(self):
        g,a,b=game(ext);g.stack.attacken.append(ext.AttackeEingesetzt(ext.Schuss_und_Schlag,a,t_1=b))
        await ext.attacken_ausführen(g);self.assertEqual(b.stats.leben,430)

    async def test_split_prevention_has_no_overkill(self):
        g,a,b=game(ext);ext.monster(g,b,0,50);mon=b.monster[0];mon.stats.spiegelschilder=1
        g.stack.attacken.append(ext.AttackeEingesetzt(ext.Schuss_und_Schlag,a,t_1=mon,t_2=b))
        await ext.attacken_ausführen(g);self.assertEqual((b.stats.leben,mon.stats.leben),(470,50))

    async def test_division_due_time_and_copy_identity(self):
        g,a,b=game(ext);ext.monster(g,a,50,50);mon=a.monster[0]
        mon.stats.attacken.append(ext.AttackeBesitz(ext.Metallschild));mon.stats.leben=20
        mon.stats.attacken[0].n_used=4
        g.stack.attacken.append(ext.AttackeEingesetzt(ext.Zellteilung,a,t_1=mon))
        await ext.attacken_ausführen(g)
        self.assertEqual((len(a.monster),len(a.gy),g.events[0].time),(0,1,25))
        g.turntime=25;g.stack.attacken.append(g.events[0].event);await ext.attacken_ausführen(g)
        self.assertEqual(len(a.monster),2)
        self.assertIsNot(a.monster[0],a.monster[1])
        for twin in a.monster:
            self.assertEqual((twin.stats.leben,twin.stats.attacken[0].n_used,twin.stats.atk_eingesetzt),(50,0,(True,False)))
            self.assertIs(twin.stats.attacken[1].attacke,ext.Metallschild)

    async def test_healing_secret_uses_original_target_flow(self):
        g,a,b=game(ext);b.stats.geheimnisse.append(ext.Geheimnis(ext.geheimnis3,1))
        async def chosen():return b
        g.clients[1].client.getcharactertarget=chosen
        await ext.dmg(g,b,80,a)
        self.assertEqual((b.stats.leben,len(b.stats.geheimnisse),len(b.stats.ausgelöst)),(500,0,1))

class Adapter(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):await bridge.start(['Alpha','Beta'],'original',False)
    async def make_ready(self):
        await bridge.dispatch(0,'pick',{'base':['Schwertschlag','Konter','Metallschild','Messerstich']})
        await bridge.dispatch(1,'pick',{'base':['Finale','Heilung','Wand','Vorbereitung']})
        await bridge.dispatch(0,'bid',{'amount':5});await bridge.dispatch(1,'bid',{'amount':0})

    async def test_private_loadouts_and_bids(self):
        await self.make_ready();snap=bridge.snapshot(1)
        self.assertEqual([a['name'] for a in snap['players'][0]['attacks']],['Metallschild'])
        self.assertEqual(len(snap['players'][1]['attacks']),4)
        self.assertNotIn('payments',snap)
        self.assertNotIn('picks',snap)

    def test_stack_targets_preserve_the_exact_entry_for_both_viewers(self):
        duel = bridge.game
        alpha, beta = (client.spieler for client in duel.clients)
        duel.stack.attacken.extend([
            eng.AttackeEingesetzt(eng.Schwertschlag, alpha, t_1=beta),
            eng.AttackeEingesetzt(eng.Konter, beta, t_stk=0),
            eng.AttackeEingesetzt(eng.Einen_Schritt_voraus, alpha, t_stk=1),
            eng.AttackeEingesetzt(eng.Einen_Schritt_voraus, beta, t_stk=2),
        ])
        for viewer in (0, 1):
            entries = bridge.snapshot(viewer)['stack']
            self.assertEqual([a.get('target_stack_index') for a in entries], [None, 0, 1, 2])


    async def test_inspection_reveals_only_known_abilities(self):
        await self.make_ready()
        owner=bridge.game.clients[0].spieler
        observer=bridge.game.clients[1].spieler
        snap=bridge.snapshot(1)['players'][0]
        self.assertEqual(snap['attack_count'],4)
        self.assertEqual([a['name'] for a in snap['attacks']],['Metallschild'])
        observer.atk_known.append(owner.stats.attacken[0])
        self.assertEqual(len(bridge.snapshot(1)['players'][0]['attacks']),2)
        bridge.eng.verraten(bridge.game,observer)
        self.assertEqual(len(bridge.snapshot(1)['players'][0]['attacks']),4)


    async def test_cooldown_and_remaining_uses_visible_on_revealed_cards(self):
        await self.make_ready()
        g=bridge.game
        owner=g.clients[0].spieler
        other=g.clients[1].spieler
        g.turntime=2
        super_ab=owner.stats.attacken[1]
        super_ab.last_used=0
        super_ab.n_used=1
        self.assertEqual(bridge.ability(owner,super_ab)['cooldown'],3)
        self.assertNotIn('Konter',[a['name'] for a in bridge.snapshot(1)['players'][0]['attacks']])
        other.atk_known.append(super_ab)
        for viewer in (0,1):
            shown=next(a for a in bridge.snapshot(viewer)['players'][0]['attacks'] if a['name']=='Konter')
            self.assertEqual(shown['cooldown'],3)
        g.turntime=12
        self.assertEqual(bridge.ability(owner,super_ab)['cooldown'],2)
        g.turntime=32
        self.assertEqual(bridge.ability(owner,super_ab)['cooldown'],0)
        limited=other.stats.attacken[0]
        limited.n_used=1
        self.assertEqual((bridge.ability(other,limited)['used'],bridge.ability(other,limited)['limit']),(1,1))
        other.stats.attacken.append(bridge.eng.AttackeBesitz(bridge.eng.Zweite_Chance))
        self.assertEqual(bridge.ability(other,limited)['limit'],2)

    @patch.object(bridge, 'eng', ext)
    async def test_living_shield_uses_super_2_timing(self):
        await bridge.start(['Alpha','Beta'],'completed')
        await self.make_ready()
        g=bridge.game
        owner=g.clients[0].spieler
        enemy=g.clients[1].spieler
        shield=bridge.eng.AttackeBesitz(bridge.eng.Lebender_Schild)
        owner.stats.attacken.append(shield)
        g.starting=g.priority=0
        g.turntime=2
        owner.stats.atk_eingesetzt=(False,False)
        enemy.stop_react=False
        self.assertTrue(bridge.ability(owner,shield)['available'])
        await bridge.eng.attacke_einsetzen(g,owner,shield,t_1=owner)
        self.assertTrue(owner.stats.spott)
        self.assertEqual(bridge.ability(owner,shield)['keywords'],['Super2'])
        self.assertEqual(bridge.ability(owner,shield)['cooldown'],2)
        owner.stats.atk_eingesetzt=(False,False)
        for timestamp,cooldown in ((12,1),(22,0)):
            g.turntime=timestamp
            g.priority=0
            shown=bridge.ability(owner,shield)
            self.assertEqual((shown['cooldown'],shown['available']),(cooldown,cooldown==0))
        g.stack.attacken.append(ext.AttackeEingesetzt(ext.Waffen_weg,enemy))
        await ext.attacken_ausführen(g)
        self.assertEqual(bridge.ability(owner,shield)['cooldown'],2)
        self.assertFalse(bridge.ability(owner,shield)['available'])

    async def test_wachsames_auge_lock_uses_engine_reuse_timing(self):
        await self.make_ready()
        g=bridge.game
        a,b=[c.spieler for c in g.clients]
        target=b.stats.attacken[0]
        g.turntime=2
        g.stack.attacken.append(bridge.eng.AttackeEingesetzt(bridge.eng.Attacke_blocken,a,t_1=b,t_atk=target))
        await bridge.eng.attacken_ausführen(g)
        a.atk_known.append(target)
        self.assertGreater(bridge.ability(b,target)['cooldown'],0)
        self.assertEqual(bridge.snapshot(0)['players'][1]['attacks'][0]['cooldown'],bridge.ability(b,target)['cooldown'])
        g.turntime=target.last_used+10
        self.assertEqual(bridge.ability(b,target)['cooldown'],0)

    async def test_postgame_keeps_unrevealed_abilities_private(self):
        await self.make_ready()
        owner=bridge.game.clients[0].spieler
        observer=bridge.game.clients[1].spieler
        observer.atk_known.append(owner.stats.attacken[0])
        before=bridge.snapshot(1)['players'][0]
        await bridge.dispatch(0,'resign')
        after=bridge.snapshot(1)['players'][0]
        self.assertEqual([a['name'] for a in after['attacks']],['Schwertschlag','Metallschild'])
        self.assertEqual(after['attacks'],[{**a,'available':False} for a in before['attacks']])
        self.assertEqual(after['attack_count'],4)
        self.assertEqual(len(bridge.snapshot(0)['players'][0]['attacks']),4)

    async def test_watchful_eye_marks_lock_in_both_snapshots(self):
        with patch.object(bridge,'eng',ext):
            await bridge.start(['Alpha','Beta'],'completed')
            await bridge.dispatch(0,'pick',{'base':['Wachsames_Auge','Schwertschlag','Messerstich','Konter'],'flags':{}})
            await bridge.dispatch(1,'pick',{'base':['Finale','Verrat','Heilung','Wand'],'flags':{}})
            await bridge.dispatch(0,'bid',{'amount':5});await bridge.dispatch(1,'bid',{'amount':0})
            watcher,target=[c.spieler for c in bridge.game.clients]
            blocked=target.stats.attacken[0]

            async def choose(kind):
                self.assertEqual(kind,'ability')
                return {'char':{'pid':1,'kind':'player'},'ab_id':id(blocked)}

            bridge.game.clients[0].client.choose=choose
            await bridge.dispatch(0,'play',{'ab_id':id(watcher.stats.attacken[0])})
            for viewer in (0,1):
                snapshot=bridge.snapshot(viewer)
                self.assertEqual(snapshot['stack'][-1]['name'],'Wachsames Auge · Ability locked')
                self.assertEqual(snapshot['players'][1]['attacks'][0]['watch_lock'],2)
                self.assertEqual(snapshot['players'][1]['attacks'][1]['watch_lock'],0)
            bridge.restore(json.loads(json.dumps(bridge.checkpoint())))
            self.assertGreater(bridge.snapshot(1)['players'][1]['attacks'][0]['watch_lock'],0)
            bridge.game.turntime=27
            self.assertEqual(bridge.snapshot(1)['players'][1]['attacks'][0]['watch_lock'],0)

    async def test_super_cooldown_ticks_down_on_the_owners_turns(self):
        await self.make_ready()
        owner=bridge.game.clients[0].spieler
        counter=owner.stats.attacken[1]
        counter.last_used=2
        for time,turns in ((2,3),(12,2),(22,1),(32,0)):
            bridge.game.turntime=time
            shown=bridge.snapshot(0)['players'][0]['attacks'][1]
            self.assertEqual((shown['watch_lock'],shown['cooldown']),(0,turns))

    async def test_engine_notices_and_secrets_use_english_copy(self):
        await self.make_ready()
        owner=bridge.game.clients[0].spieler
        await eng.add_secret_to_secrets(bridge.game,owner,eng.all_geheimnisse[0])
        eng.monster(bridge.game,owner,50,50)
        await eng.add_secret_to_secrets(bridge.game,owner.monster[0],eng.all_geheimnisse[6])
        await bridge.game.clients[0].client.message('Attacke nicht einsetzbar – kein Priority')
        own,opponent=bridge.snapshot(0),bridge.snapshot(1)
        self.assertTrue(any(line.startswith('New secret 1 · Deal 100 damage') for line in own['log']))
        self.assertIn('Wait for your priority.',own['log'])
        self.assertEqual(len(own['players'][0]['secrets']),1)
        self.assertEqual(own['players'][0]['secrets'][0]['name'],'Secret 1')
        self.assertEqual(own['players'][0]['monsters'][0]['secrets'][0]['name'],'Secret 7')
        self.assertEqual(opponent['players'][0]['secrets'],[])
        self.assertEqual(opponent['players'][0]['monsters'][0]['secrets'],[])
        self.assertFalse(any(line.startswith('New secret') for line in opponent['log']))

    async def test_secret_effect_is_sent_only_with_its_target_prompt(self):
        for module, mode in ((eng, 'original'), (ext, 'completed')):
            with self.subTest(mode=mode), patch.object(bridge, 'eng', module):
                await bridge.start(['Alpha', 'Beta'], mode)
                await self.make_ready()
                owner = bridge.game.clients[1].spieler
                captured = []
                class Selection:
                    async def choose(self, pid, kind, payload):
                        captured.append((pid, kind, json.loads(payload)))
                        return json.dumps({'pid': 1, 'kind': 'player'})
                secret = module.all_geheimnisse[3]
                await module.add_secret_to_secrets(bridge.game, owner, secret)
                with patch.object(bridge, 'js', Selection()):
                    await module.execute_geheimnis(bridge.game, owner.stats.geheimnisse[0], owner)
                    await bridge.game.clients[1].client.getcharactertarget()
                self.assertEqual(captured[0][:2], (1, 'character'))
                self.assertEqual(captured[0][2]['target_secret'], {
                    'name': 'Secret 4', 'description': bridge.SECRET_SUMMARIES[3],
                })
                self.assertNotIn('target_secret', captured[1][2])
                self.assertNotIn('target_secret', bridge.snapshot(0))
                self.assertIsNone(bridge.game.clients[0].client.pending_secret_target)

    async def test_cycle_revival_preserves_wall_art_in_both_modes(self):
        for module, mode in ((eng, 'original'), (ext, 'completed')):
            with self.subTest(mode=mode), patch.object(bridge, 'eng', module):
                await bridge.start(['Alpha', 'Beta'], mode)
                await self.make_ready()
                mage = bridge.game.clients[0].spieler
                mage.stats.attacken.append(module.AttackeBesitz(module.Zyklus_des_Lebens))
                for _ in range(2):
                    module.monster(bridge.game, mage, 0, 50, True)
                for wall in list(mage.monster):
                    await module.zerstöre_monster(bridge.game, wall)
                self.assertEqual(len(mage.gy), 2)
                self.assertFalse(mage.monster)
                # Reconnect while both walls are buried.
                bridge.restore(json.loads(json.dumps(bridge.checkpoint())))
                mage = bridge.game.clients[0].spieler
                module.monster(bridge.game, mage, 50, 50)
                await module.zerstöre_monster(bridge.game, mage.monster[0])
                self.assertEqual(len(mage.gy), 1)
                self.assertEqual(len(mage.monster), 1)
                for viewer in (0, 1):
                    revived = bridge.snapshot(viewer)['players'][0]['monsters'][0]
                    self.assertEqual(revived['visual_kind'], 'wall')
                    self.assertFalse(revived['spott'])
                    self.assertEqual(revived['hp'], 50)
                # A second reconnect must not reclassify the revived wall.
                bridge.restore(json.loads(json.dumps(bridge.checkpoint())))
                self.assertEqual(bridge.snapshot(0)['players'][0]['monsters'][0]['visual_kind'], 'wall')

    async def test_stack_monster_names_survive_death_checkpoint_and_revival(self):
        await self.make_ready()
        owner, opponent = [c.spieler for c in bridge.game.clients]
        for _ in range(3):
            eng.monster(bridge.game, owner, 50, 50)
        first, second, third = owner.monster
        eng.monster(bridge.game, opponent, 50, 50)
        view = bridge.snapshot(1)
        self.assertEqual([m['name'] for m in view['players'][0]['monsters']],
                         ['Monster 1', 'Monster 2', 'Monster 3'])
        self.assertEqual(view['players'][1]['monsters'][0]['name'], 'Monster 1')
        lesson = eng.AttackeEingesetzt(eng.Lebenslehre, owner, t_1=owner, t_atk=owner.stats.attacken[0], t_2=second)
        strike = eng.AttackeEingesetzt(eng.Schwertschlag, opponent, t_1=third)
        bridge.game.stack.attacken.extend([lesson, strike])
        for monster in (first, second, third):
            await eng.zerstöre_monster(bridge.game, monster)
        bridge.restore(json.loads(json.dumps(bridge.checkpoint())))
        owner = bridge.game.clients[0].spieler
        eng.monster(bridge.game, owner, 50, 50)
        for viewer in (0,1):
            view = bridge.snapshot(viewer)
            self.assertEqual(view['players'][0]['monsters'][0]['name'], 'Monster 4')
            self.assertEqual(view['stack'][-2]['second_target'], 'Alpha · Monster 2')
            self.assertEqual(view['stack'][-1]['target'], 'Alpha · Monster 3')
        eng.resurrect(bridge.game, owner)
        revived = owner.monster[-1]
        originally_numbered = bridge.game.named_monsters[0]
        original_number = next(i for i, monster in enumerate(originally_numbered, 1) if monster is revived)
        self.assertIn(original_number, (1, 2, 3))
        self.assertEqual(bridge.snapshot(0)['players'][0]['monsters'][-1]['name'], f'Monster {original_number}')

    async def test_completed_numbers_summons_between_snapshots(self):
        with patch.object(bridge, 'eng', ext):
            await bridge.start(['Alpha', 'Beta'], 'completed')
            await self.make_ready()
            mage = bridge.game.clients[0].spieler
            for _ in range(3):
                ext.monster(bridge.game, mage, 50, 50)
            for monster in list(reversed(mage.monster)):
                await ext.zerstöre_monster(bridge.game, monster)
            ext.monster(bridge.game, mage, 50, 50)
            view = bridge.snapshot(0)
            self.assertEqual(view['players'][0]['monsters'][0]['name'], 'Monster 4')
            self.assertEqual([bridge.label(m) for m in mage.gy],
                             ['Alpha · Monster 3', 'Alpha · Monster 2', 'Alpha · Monster 1'])

    async def test_target_visibility_in_both_snapshots(self):
        await self.make_ready()
        owner=bridge.game.clients[0].spieler
        target=owner.stats.attacken[0]
        client=bridge.game.clients[0].client
        async def choose(kind):
            return {'char':{'pid':0,'kind':'player'},'ab_id':id(target)}
        client.choose=choose
        await client.getatktarget()
        self.assertIn('Schwertschlag',[a['name'] for a in bridge.snapshot(1)['players'][0]['attacks']])
        self.assertNotIn('Konter',[a['name'] for a in bridge.snapshot(1)['players'][0]['attacks']])
        bridge.game.stack.attacken.append(eng.AttackeEingesetzt(eng.Schnell_Atk,owner,t_1=owner,t_atk=target))
        for viewer in (0,1):
            self.assertEqual(bridge.snapshot(viewer)['stack'][-1]['target_ability'],'Schwertschlag')
            self.assertTrue(any('targets Alpha · Schwertschlag' in msg for msg in bridge.snapshot(viewer)['log']))

    async def test_fast_buffs_reject_enemy_targets_and_reveal_friendly_targets(self):
        for module, mode in ((eng, 'original'), (ext, 'completed')):
            for caster in (0, 1):
                for card in ('Schnell_Atk', 'Schneller'):
                    with self.subTest(mode=mode, caster=caster, card=card), patch.object(bridge, 'eng', module):
                        opponent = 1 - caster
                        await bridge.start(['Alpha', 'Beta'], mode)
                        await bridge.dispatch(caster, 'pick', {'base': [card, 'Schwertschlag', 'Messerstich', 'Heilung']})
                        await bridge.dispatch(opponent, 'pick', {'base': ['Metallschild', 'Konter', 'Finale', 'Wand']})
                        await bridge.dispatch(caster, 'bid', {'amount': 5})
                        await bridge.dispatch(opponent, 'bid', {'amount': 0})

                        client = bridge.game.clients[caster].client
                        mage = bridge.game.clients[caster].spieler
                        enemy = bridge.game.clients[opponent].spieler
                        buff, own_ability = mage.stats.attacken[:2]
                        enemy_ability, counter = enemy.stats.attacken[:2]
                        target_pid, target = opponent, enemy_ability

                        async def choose_ability(kind):
                            self.assertEqual(kind, f'ability:{caster}')
                            return {'char': {'pid': target_pid, 'kind': 'player'}, 'ab_id': id(target)}

                        client.choose = choose_ability
                        with self.assertRaisesRegex(ValueError, 'casting side'):
                            await bridge.dispatch(caster, 'play', {'ab_id': id(buff)})
                        self.assertFalse(bridge.game.stack.attacken)

                        target_pid, target = caster, own_ability
                        self.assertNotIn('Schwertschlag', [a['name'] for a in bridge.snapshot(opponent)['players'][caster]['attacks']])
                        await bridge.dispatch(caster, 'play', {'ab_id': id(buff)})
                        view = bridge.snapshot(opponent)
                        cast = view['stack'][-1]
                        self.assertEqual((view['priority'], cast['status']), (opponent, 0))
                        self.assertEqual(cast['target_ability'], 'Schwertschlag')
                        self.assertIn('Schwertschlag', [a['name'] for a in view['players'][caster]['attacks']])

                        async def choose_stack(kind, stack_targets=None):
                            self.assertEqual(kind, 'stack')
                            self.assertEqual(stack_targets, [cast['index']] if mode == 'completed' else None)
                            return cast['index']

                        bridge.game.clients[opponent].client.choose = choose_stack
                        await bridge.dispatch(opponent, 'play', {'ab_id': id(counter)})
                        await bridge.dispatch(caster, 'pass')
                        after = bridge.snapshot(opponent)
                        self.assertEqual(after['stack'][cast['index']]['status'], 2)
                        self.assertEqual([a['name'] for a in after['players'][caster]['attacks']].count('Schwertschlag'), 1)

    async def test_checkpoint_retains_identity_and_randomness(self):
        await self.make_ready();before=json.loads(json.dumps(bridge.checkpoint()))
        expected=eng.random.randint(1,999999);bridge.restore(before)
        self.assertEqual(eng.random.randint(1,999999),expected)
        player=bridge.game.clients[0].spieler
        self.assertIs(player.stats.attacken[2].attacke,eng.Metallschild)
        self.assertIs(bridge.game.clients[1].spieler.atk_known[0],player.stats.attacken[2])

    async def test_ownership_check(self):
        await self.make_ready();ab=bridge.game.clients[1].spieler.stats.attacken[0]
        with self.assertRaises(ValueError):await bridge.dispatch(0,'play',{'char':{'pid':1,'kind':'player'},'ab_id':id(ab)})

    async def test_pick_count_and_duplicate_validation(self):
        with self.assertRaises(ValueError):await bridge.dispatch(0,'pick',{'base':['Schwertschlag']*4})
        with self.assertRaises(ValueError):await bridge.dispatch(0,'pick',{'base':['Schwertschlag','Konter','Heilung','Immer_vorbereitet']})

    async def test_bid_rounds_down_and_cannot_change(self):
        await bridge.dispatch(0,'pick',{'base':['Schwertschlag','Konter','Heilung','Messerstich']})
        await bridge.dispatch(1,'pick',{'base':['Schwertschlag','Konter','Heilung','Messerstich']})
        await bridge.dispatch(0,'bid',{'amount':19})
        self.assertEqual(bridge.payments[0],15)
        with self.assertRaises(ValueError):await bridge.dispatch(0,'bid',{'amount':100})

    async def test_draw_and_rematch_require_both(self):
        await self.make_ready();await bridge.dispatch(0,'draw');self.assertEqual(bridge.game.phase,2)
        await bridge.dispatch(1,'draw');self.assertEqual(bridge.game.winner,'Tie')
        await bridge.dispatch(0,'rematch');self.assertEqual(bridge.game.phase,3)
        await bridge.dispatch(1,'rematch');self.assertEqual(bridge.game.phase,0)


class ExtraCycleRegression(unittest.IsolatedAsyncioTestCase):
    async def test_opposing_turn_overlap_sequences(self):
        for sequence in ('NENE', 'NEEN', 'ENEN', 'ENNE', 'NNEE', 'EENN'):
            with self.subTest(sequence=sequence):
                duel, active, reacting = game(ext)
                duel.priority = reacting.spieler_id
                reacting.stats.atk_eingesetzt = (False, False)
                normal = ext.AttackeBesitz(ext.Verrat)
                extra = ext.AttackeBesitz(ext.Messerstich, x_keywords=[ext.Schnell])
                reacting.stats.attacken = [normal, extra]
                accepted = []
                for letter in sequence:
                    ability = normal if letter == 'N' else extra
                    before = ability.n_used
                    await ext.attacke_einsetzen(duel, reacting, ability, t_1=active)
                    accepted.append(ability.n_used > before)
                self.assertEqual(all(accepted), sequence not in ('NNEE', 'EENN'))
                if all(accepted):
                    before = extra.n_used
                    await ext.attacke_einsetzen(duel, reacting, extra, t_1=active)
                    self.assertEqual(extra.n_used, before)

    async def test_extra_cannot_repeat_indefinitely_in_overlap(self):
        duel, active, reacting = game(ext)
        duel.priority = reacting.spieler_id
        reacting.stats.atk_eingesetzt = (True, False)
        extra = ext.AttackeBesitz(ext.Messerstich, x_keywords=[ext.Schnell])
        reacting.stats.attacken = [extra]
        for _ in range(5):
            await ext.attacke_einsetzen(duel, reacting, extra, t_1=active)
        self.assertEqual(extra.n_used, 2)
        self.assertEqual(reacting.stats.atk_eingesetzt, (True, False))
        self.assertEqual(extra.last_used, 5)

class TurnLimitRegression(unittest.IsolatedAsyncioTestCase):
    async def test_turn_fifty_ends_in_draw_even_with_unequal_hp(self):
        for start in (0, 1):
            with self.subTest(start=start):
                g, a, b = game(ext)
                g.starting = start
                g.turntime = 247
                a.stats.leben = 400
                b.stats.leben = 100
                await ext.passen(g)
                self.assertEqual((g.phase, g.winner, g.turntime), (3, 'Tie', 249))

    async def test_turn_fifty_end_windows_remain_playable(self):
        g, a, b = game(ext)
        g.turntime = 247
        a.stop_end = b.stop_end = True
        await ext.passen(g)
        self.assertEqual((g.phase, g.turntime), (2, 248))
        await ext.passen(g)
        self.assertEqual((g.phase, g.turntime), (2, 249))
        await ext.passen(g)
        self.assertEqual((g.phase, g.winner, g.turntime), (3, 'Tie', 249))

    async def test_lethal_damage_on_final_turn_still_wins(self):
        g, a, b = game(ext)
        g.turntime = 249
        b.stats.leben = 0
        await ext.passen(g)
        self.assertEqual((g.phase, g.winner), (3, a.name))

if __name__=='__main__':unittest.main()
