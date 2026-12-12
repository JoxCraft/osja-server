"""Local practice history, bid policy, and learning from revealed abilities."""

from math import exp

MAX_BIDS = 40
MAX_MATCHES = 32


def profile_from(data, valid_cards):
    profile = {'bids': [], 'matches': []}
    if not isinstance(data, dict):
        return profile
    bids = data.get('bids')
    if isinstance(bids, list):
        profile['bids'] = [bid for bid in bids[-MAX_BIDS:]
                           if type(bid) is int and 0 <= bid <= 300 and bid % 5 == 0]
    matches = data.get('matches')
    if isinstance(matches, list):
        for match in matches[-MAX_MATCHES:]:
            if not isinstance(match, dict) or match.get('result') not in (0, .5, 1):
                continue
            own, seen = match.get('own'), match.get('seen')
            if not isinstance(own, list) or not isinstance(seen, list):
                continue
            profile['matches'].append({
                'own': [card for card in own[:9] if isinstance(card, str) and card in valid_cards],
                'seen': sorted({card for card in seen[:24] if isinstance(card, str) and card in valid_cards}),
                'result': match['result'],
            })
    return profile


def record_bid(profile, bid):
    profile['bids'] = [*profile['bids'], bid][-MAX_BIDS:]


def record_match(profile, own, seen, result):
    match = dict(own=list(own), seen=sorted(set(seen))[:24], result=result)
    profile['matches'] = [*profile['matches'], match][-MAX_MATCHES:]


def bid_distribution(limit, history, initiative):
    # Both players pay. The equal-value continuous all-pay equilibrium mixes
    # uniformly from zero to the value of first move. Use its discrete version
    # as a prior, with a small tail for high bidders and recent data on top.
    bids = list(range(0, limit + 1, 5))
    ceiling = min(limit, max(5, round(initiative / 5) * 5))
    support = ceiling // 5 + 1
    weights = {bid: 1.7 * ((.92 / support if bid <= ceiling else 0) + .08 / len(bids))
               for bid in bids}
    for age, amount in enumerate(reversed(history[-MAX_BIDS:])):
        weights[min(limit, amount)] += .88 ** age
    total = sum(weights.values())
    return {bid: weight / total for bid, weight in weights.items()}


def bid_payoffs(limit, distribution, initiative):
    cumulative = 0
    expected = {}
    for bid in range(0, max(limit, max(distribution)) + 1, 5):
        tied = distribution.get(bid, 0)
        if bid <= limit:
            expected[bid] = initiative * (cumulative + .5 * tied) - bid
        cumulative += tied
    return expected


def choose_bid(initiative, own_limit, opponent_limit, history, rng):
    prior = bid_distribution(opponent_limit, history, initiative)
    expected = bid_payoffs(own_limit, prior, initiative)
    best = max(expected.values())
    # Mix nearby best replies and retain a little of the equilibrium prior so
    # a player cannot force the same bid on every game by repeating a number.
    plausible = [bid for bid, payoff in expected.items() if payoff >= best - 22]
    if rng.random() < .10:
        return rng.choice(list(range(0, min(own_limit, round(initiative / 5) * 5) + 1, 5)))
    temperature = 2.1 + 2.4 / (1 + .35 * len(history))
    return rng.choices(plausible, [exp((expected[bid] - best) / temperature) for bid in plausible])[0]


# Style is determined by the payoff engine, rather than by a support card that
# appears in several decks. This also lets variants share match evidence.
STYLES = (
    ('Opfer', 'sacrifice'), ('Lebenslehre', 'teaching'), ('Zyklus_des_Lebens', 'revival'),
    ('Alles_wird_gut', 'revival'), ('Zauberkunststück', 'secrets'), ('Zaubertrick', 'secrets'),
    ('Gelbe_Karte', 'yellow'),
    ('Langsam_aber_sicher', 'scaling'), ('Finale', 'finale'),
    ('Letzter_Wille', 'multihit'), ('Schild_und_Schwert', 'block'), ('Hartes_Training', 'training'),
    ('Gleichheit', 'equalization'), ('Finales_Ritual', 'ritual'),
    ('Schnell_Atk', 'fast extras'),
    ('Spiegelschild', 'reflect'), ('Waffen_weg', 'disruption'),
    ('Schneesturm', 'weather'), ('Ruhe', 'calm'), ('Freund_der_Tiere', 'summons'),
    ('Wachsames_Auge', 'lock'),
)


def style(cards):
    if 'Schneller' in cards and 'Sicherer_Schlag' in cards:
        return 'swift'
    return next((name for key, name in STYLES if key in cards), 'pressure')


# Mutations retain the deck's core and preserve its signature skirmishes. These
# alternatives are selected only from cards actually revealed by an opponent.
FLEX_SKIRMISHES = {
    'calm': ('Einen_Schritt_voraus', 'Grüne_Wiese', 'Sandsturm', 'Wieder_normal', 'Heilung2'),
    'scaling': ('Einen_Schritt_voraus', 'Grüne_Karte', 'Wachsames_Auge2'),
    'yellow': ('Einen_Schritt_voraus', 'Sandsturm', 'Heilung2', 'Wieder_normal'),
    'secrets': ('Sandsturm', 'Heilung2', 'Wieder_normal', 'Einen_Schritt_voraus'),
    'revival': ('Sandsturm', 'Wieder_normal', 'Heilung2', 'Grüne_Wiese'),
    'reflect': ('Wieder_normal', 'Einen_Schritt_voraus', 'Sandsturm', 'Heilung2'),
    'disruption': ('Wieder_normal', 'Einen_Schritt_voraus', 'Sandsturm', 'Heilung2'),
    'training': ('Einen_Schritt_voraus', 'Wieder_normal', 'Heilung2', 'Sandsturm'),
    'swift': ('Wieder_normal', 'Einen_Schritt_voraus', 'Sandsturm', 'Heilung2'),
    'pressure': ('Grüne_Wiese', 'Wieder_normal', 'Heilung2', 'Sandsturm', 'Einen_Schritt_voraus'),
}
SIGNATURE_SKIRMISHES = frozenset(('Ruhe', 'Sandsturm', 'Grüne_Karte', 'Geschwindigkeitstraining',
                                  'Schuss_und_Schlag'))


def learned_variants(roster, history):
    exposed = {}
    for age, match in enumerate(reversed(history)):
        for card in match['seen']:
            exposed[card] = exposed.get(card, 0) + (.7 + .6 * (1 - match['result'])) * .93 ** age
    variants = []
    for base, skirmishes in roster:
        flex = FLEX_SKIRMISHES.get(style(base + skirmishes), ())
        replacement = max((card for card in flex if card not in skirmishes),
                          key=lambda card: exposed.get(card, 0), default=None)
        outgoing = min((card for card in skirmishes if card in flex and card not in SIGNATURE_SKIRMISHES),
                       key=lambda card: exposed.get(card, 0), default=None)
        if replacement and outgoing and exposed.get(replacement, 0) >= 1.2 + exposed.get(outgoing, 0):
            variant = (base, tuple(replacement if card == outgoing else card for card in skirmishes))
            if variant not in roster and variant not in variants:
                variants.append(variant)
    return tuple(variants[:5])


def choose_loadout(pool, previous, history, rng):
    if not history:
        return rng.choice(pool)
    prior_style = style(previous)
    alternative_styles = {style(base + skirmishes) for base, skirmishes in pool} - {prior_style}
    weights = []
    recent = set(history[-1]['seen'])
    recent_style = style(recent)
    for base, skirmishes in pool:
        signature = base + skirmishes
        family = style(signature)
        wins = losses = 1.5
        for age, match in enumerate(reversed(history)):
            if style(match['own']) != family:
                continue
            weight = (.93 ** age) * (1.0 if tuple(match['own']) == signature else .45)
            seen = set(match['seen'])
            if seen and recent:
                # Reveals can be incomplete even with the same opposing build.
                similarity = len(seen & recent) / max(len(seen), len(recent))
                weight *= .65 + 1.55 * similarity + .35 * (style(seen) == recent_style)
            wins += weight * match['result']
            losses += weight * (1 - match['result'])
        sampled = rng.betavariate(wins, losses)
        variety = .2 if family == prior_style and alternative_styles else 1
        weights.append(variety * (.12 + sampled ** 3))
    return rng.choices(pool, weights)[0]
