from __future__ import annotations
from dataclasses import dataclass, field, replace
import random
import copy


@dataclass()
class Geheimnis:
    attacke: Attacke
    trigger: int = 4  #0, before attack 1,after attack 2,no dmg eot 3, begin of turn 4 else
    mod: int = 0
    acquired_at: int = -1


@dataclass(frozen=True)
class Keyword:
    name: str
    text: str
    category: int
    value: int | None = None


@dataclass(frozen=True)
class Attacke:
    name: str
    text: str
    type: int  #0 für normale Attacke, 1 für Rangelei, 2 für background Attacke (hauptsächlich für events)
    targets: list[bool] = field(default_factory=lambda: [0, 0, 0, 0])  #t_1, t_atk, t_stk, t_2
    keywords: list[Keyword] = field(default_factory=list)
    extra_info: int = 0


@dataclass
class AttackeBesitz:
    attacke: Attacke
    x_keywords: list[Keyword] = field(default_factory=list)
    n_used: int = 0
    last_used: int = -100  #Zeit des Zugebeginnes, dem das Zeitfenster gehört, in welchem die Attacke verwendet wurde
    watch_lock_stamp: int | None = None


@dataclass
class Stats:
    leben: int = 500
    maxLeben: int = 500
    spott: bool = 0  # wenn ein charakter ohne spott schaden bekommen sollte, kriegt stattdessen ein zufälliger
    # charakter mit Spott Schaden
    wut: int = 0
    heil_wut: int = 0
    reduction: int = 0
    atk_eingesetzt: (bool, bool) = (False, False)  #vorher/nachher window, resettet am eigenen zuganfang dort nur window 1
    # nutzbar
    dmgmod: int = 0
    n_selbstschaden: int = 0
    n_attacken: int = 0
    geheimnisse: list[Geheimnis] = field(default_factory=list)
    ausgelöst: list[Geheimnis] = field(default_factory=list)
    attacken: list[AttackeBesitz] = field(default_factory=list)
    took_dmg_this_turn: bool = False
    letzte_chancen: int = 0
    spiegelschilder: int = 0


@dataclass
class Monster:
    stats: Stats
    spieler_id: int
    is_monster: bool = True


@dataclass
class Spieler:
    spieler_id: int
    name: str
    monster: list[Monster] = field(default_factory=list)
    stats: Stats = field(default_factory=Stats)
    gy: list[Monster] = field(default_factory=list)
    atk_known: list[AttackeBesitz] = field(default_factory=list)
    stop_start: bool = 0  #Spieler möchte Priority am Zuganfang kriegen
    stop_end: bool = 0  #Spieler möchte Priority an der Zugmitte kriegen
    stop_react: bool = 0  #Spieler möchte Priority als Reaktion auf den Gegner kriegen
    is_monster: bool = False


@dataclass
class AttackeEingesetzt:
    attacke: Attacke
    owner: Spieler | Monster
    ausgeführt: int = 0  #0 bei auf dem stack, 1 bei ausgeführt, 2 bei gekontert
    mod: int = 0
    t_1: Spieler | Monster | None = None  #Charaktertarget 1
    t_atk: AttackeBesitz | None = None  #Attackentarget von dem t_1
    t_stk: int | None = None  #Stacktarget
    t_2: Spieler | Monster | None = None  #Charaktertarget 2 / Optional
    nodmg: bool = False
    played_keywords: list[str] | None = None  # Display-only snapshot at cast time.
    target_chooser_pid: int | None = None


@dataclass
class Stack:
    attacken: list[AttackeEingesetzt] = field(default_factory=list)


@dataclass
class Event:
    time: int
    event: AttackeEingesetzt


Einmalig = Keyword(name="Einmalig", text="kann nur einmal eingesetzt werden", category=0, value=1)
Zweimalig = Keyword(name="Zweimalig", text="kann nur zweimal eingesetzt werden", category=0, value=2)
Dreimalig = Keyword(name="Dreimalig", text="kann nur dreimal eingesetzt werden", category=0, value=3)
Super3 = Keyword(name="Super3", text="kann nur alle drei Züge eingesetzt werden", category=1, value=3)
Passiv = Keyword(name="Passiv", text="hat einen passiven Effekt", category=2)
Extra = Keyword(name="Extra", text="kann zusätzlich zu deiner einen Attacke pro Zeitslot eingesetzt werden", category=3)
Schnell = Keyword(name="Schnell", text="kann auch an anderen Zeitpunkten als deiner Zugmitte gespielt werden",
                  category=4)
nicht_Schnell = Keyword(name="nicht Schnell", text="kann immer nur in deiner Zugmitte eingesetzt werden", category=5)
kein_Schaden = Keyword(name="kein Schaden", text="Attacke kann keinen Schaden machen", category=6)
nicht_konterbar = Keyword(name="nicht konterbar", text="Attacke kann nicht gekontert werden", category=7)
nicht_veränderbar = Keyword(name="nicht veränderbar", text="Schaden der Attacke kann nicht verändert werden",
                            category=8)

Alles_oder_nichts = Attacke(name="Alles oder nichts",
                            text="Wähle eine deiner nicht Xmalig- und nicht Superattacken und "
                                 "entferne sie vom Spiel. Führe sie am Ende des nächsten gegnerischen Zuges "
                                 "zweimal aus",
                            keywords=[Einmalig], type=0, targets=[True, True, 0, 0])
Alles_wird_gut = Attacke(name="Alles wird gut!", text="Belebe zwei zufällige Monster wieder", keywords=[Einmalig],
                         type=0)
Bitte_extra = Attacke(name="Bitte extra!", text="Kontere eine Extra Attacke", keywords=[Extra, Schnell, Dreimalig],
                      type=0, targets=[0, 0, True, 0])
Feuerkobold = Attacke(name="Feuerkobold", text='Beschwöre ein 0/50 Monster. Verursache 50 Schaden', keywords=[],
                      type=0, targets=[True, 0, 0, 0])
Feurige_Waffen = Attacke(name="Feurige Waffen", text="Erhalte 10 Wut", keywords=[Einmalig, Extra], type=0)
Finale = Attacke(name="Finale", text="150 Schaden", keywords=[Einmalig], type=0, targets=[True, 0, 0, 0])
Finales_Ritual = Attacke(name="Finales Ritual", text="(Menge dir Zugefügtem Schaden in deinem eigenen Zug) Schaden",
                         keywords=[Einmalig], type=0, targets=[True, 0, 0, 0])
Freund_der_Tiere = Attacke(name="Freund der Tiere", text="Beschwöre ein 50/50 Monster", keywords=[], type=0)
Gedankenkontrolle = Attacke(name="Gedankenkontrolle",
                            text="Dein Gegner verrät dir seine Attacken. Wähle dann eine seiner Attacken, setze sie "
                                 "ein, so als würde sie der Gegner einsetzen. Gedankenkontrolle ist kein gültiges Ziel.",
                            keywords=[Dreimalig], type=0)
Geheime_Mission = Attacke(name="Geheime Mission", text="90 Schaden", keywords=[nicht_konterbar], type=0,
                          targets=[True, 0, 0, 0])
Gelbe_Karte = Attacke(name="Gelbe Karte",
                      text="100 Schaden. Ist dies die genau zweite ausgeführte gelbe Karte? Stattdessen 250 Schaden",
                      keywords=[Einmalig], type=0, targets=[True, 0, 0, 0])
Geschenk_des_Lebens = Attacke(name="Geschenk des Lebens", text="Verleihe allen freundlichen Monstern +50 Leben",
                              keywords=[], type=0)
Gleichheit = Attacke(name="Gleichheit", text="Gleiche die Leben deines Gegners deinen Leben an",
                     keywords=[nicht_Schnell], type=0)
HARTES_TRAINING_RAGE = 20
Hartes_Training = Attacke(name="Hartes Training", text=f"Erhalte {HARTES_TRAINING_RAGE} Wut", keywords=[], type=0)
Heilung = Attacke(name="Heilung", text="Heile 100 Leben", keywords=[Super3], type=0, targets=[True, 0, 0, 0])
Immer_vorbereitet = Attacke(name="Immer vorbereitet",
                            text="Wähle vor Spielbeginn 3 Rangeleien und füge sie zu deinen Attacken hinzu",
                            keywords=[Passiv], type=0)
Karnickel = Attacke(name="Karnickel", text="Beschwöre drei 0/10 Monster", keywords=[], type=0)
Konter = Attacke(name="Konter", text="Kontere eine Attacke", keywords=[Schnell, Super3], type=0,
                 targets=[0, 0, True, 0])
Langsam_aber_sicher = Attacke(name="Langsam, aber sicher",
                              text="10 * (Anzahl von dir erfolgreich ausgeführter Attacken) Schaden", keywords=[],
                              type=0, targets=[True, 0, 0, 0])
Lebender_Baum = Attacke(name="Lebender Baum", text="Beschwöre ein 0/150 Monster", keywords=[Super3], type=0)
Super2 = Keyword(name="Super2", text="kann nur alle zwei Züge eingesetzt werden", category=1, value=2)
Lebender_Schild = Attacke(name="Lebender Schild", text="Wähle einen Charakter. Verleihe ihm Spott",
                          keywords=[Super2], type=0, targets=[True, 0, 0, 0])
Lebenslehre = Attacke(name="Lebenslehre", text="Verleihe einem Monster eine deiner nicht Xmalig- nicht Superattacken",
                      keywords=[], type=0, targets=[True, True, 0, True])
Lehren = Attacke(name="Lehren", text="Verleihe einem Charakter die Attacke Schwertschlag", keywords=[], type=0,
                 targets=[True, 0, 0, 0])
Letzte_Chance = Attacke(name="Letzte Chance",
                        text="Wenn du das nächste Mal tödlichen Schaden bekommen würdest, negiere jenen Schaden und "
                             "heile dir 50 Leben",
                        keywords=[Einmalig], type=0)
Letzter_Wille = Attacke(name="Letzter Wille", text="5 Mal 20 Schaden", keywords=[Einmalig], type=0,
                        targets=[True, 0, 0, 0])
Meister_der_Magie = Attacke(name="Meister der Magie", text="30*(Anzahl ausgelöster Geheimnisse) Schaden", keywords=[],
                            type=0, targets=[True, 0, 0, 0])
Messerstich = Attacke(name="Messerstich", text="20 Schaden", keywords=[Extra], type=0, targets=[True, 0, 0, 0])
Messerwürfe = Attacke(name="Messerwürfe", text="4 Mal 20 Schaden", keywords=[], type=0, targets=[True, 0, 0, 0])
Metallschild = Attacke(name="Metallschild", text="Attacken des Gegners machen 15 Schaden weniger", keywords=[Passiv],
                       type=0)
Opfer = Attacke(name="Opfer",
                text="Vernichte ein freundliches Monster. Alle befreundeten Charaktere erhalten seine Leben",
                keywords=[], type=0, targets=[True, 0, 0, 0])
Prestige = Attacke(name="Prestige", text="erhalte alle in diesen Spiel ausgelösten Geheimnisse", keywords=[Einmalig],
                   type=0)
Schild_und_Schwert = Attacke(name="Schild und Schwert", text="Verhindere 50 Schaden. 50 Schaden", keywords=[Schnell],
                             type=0, targets=[True, 0, True, 0])
Schneesturm = Attacke(name="Schneesturm",
                      text="Jedes Mal wenn ein Spieler eine Attacke in seinem eigenen Zug erfolgreich ausführt "
                           "erleidet er 10 Schaden. Jedes Mal wenn ein Spieler eine Attacke im Zug seines Gegners "
                           "erfolgreich ausführt, erleidet dieser Gegner 10 Schaden",
                      keywords=[Passiv], type=0)
Schnell_Atk = Attacke(name="Schnell", text="Verleihe einer deiner Attacken zu Beginn der nächsten Endphase bis zum Ende dieses Zuges Schnell.",
                      keywords=[Extra, Schnell], type=0, targets=[True, True, 0, 0])
Schneller = Attacke(name="Schneller",
                    text="Verleihe eine deiner Attacken in diesem Zug schnell und „Diese Attacke kann keinem Gegner "
                         "Schaden machen“",
                    keywords=[Extra, Schnell], type=0, targets=[True, True, 0, 0])
Schwertschlag = Attacke(name="Schwertschlag", text="100 Schaden", keywords=[], type=0, targets=[True, 0, 0, 0])
Seelenschlag = Attacke(name="Seelenschlag", text="120 Schaden. Du erleidest 50 Schaden", keywords=[], type=0,
                       targets=[True, 0, 0, 0])
Sichere_und_geheime_Mission = Attacke(name="Sichere und geheime Mission",
                                      text="60 Schaden", keywords=[Schnell, nicht_konterbar, nicht_veränderbar],
                                      type=0, targets=[True, 0, 0, 0])
Sicherer_Schlag = Attacke(name="Sicherer Schlag", text="90 Schaden", keywords=[nicht_veränderbar], type=0,
                          targets=[True, 0, 0, 0])
Spiegelschild = Attacke(name="Spiegelschild",
                        text="Wenn du das nächste Mal durch einen Gegner Schaden bekommen würdest, kriegt stattdessen "
                             "dieser Gegner so viel Schaden",
                        keywords=[Einmalig], type=0)
Verführerisches_Angebot = Attacke(name="Verführerisches Angebot",
                                  text="Du hast 100 Leben weniger. Du kannst 2 Attacken mehr haben", keywords=[Passiv],
                                  type=0)
Verrat = Attacke(name="Verrat", text="80 Schaden", keywords=[Schnell], type=0, targets=[True, 0, 0, 0])
Vorbereitung = Attacke(name="Vorbereitung", text="Deine nächste Attacke die Schadenmacht, verursacht +30 Schaden",
                       keywords=[], type=0)
Wachsames_Auge = Attacke(name="Wachsames Auge",
                         text="Dein Gegner verrät dir seine Attacken, wähle eine Attacke eines Gegners aus. Er kann sie für 2 "
                              "Züge nicht einsetzen",
                         keywords=[Einmalig, Extra], type=0)
Waffen_weg = Attacke(name="Waffen weg!", text="Dein Gegner führt alle seine Attacken aus, sie haben keinen Effekt",
                     keywords=[Einmalig, Extra], type=0)
Wand = Attacke(name="Wand", text="Beschwöre ein 0/50 Monster mit Spott", keywords=[Zweimalig], type=0)
Wut = Attacke(name="Wut", text="Deine nächste Attacke die Schaden macht, verursacht +20 Schaden",
              keywords=[Einmalig, Extra], type=0)
Zauberkunststück = Attacke(name="Zauberkunststück",
                           text='Erhalte beim Wählen dieser Attacke drei Kopien der Attacke: "erhalte ein zufälliges '
                                'Gehemnis der Nummern 1-7, du weißt im voraus welches du bekommst"', keywords=[],
                           type=0)
Zaubertrick = Attacke(name="Zaubertrick", text="erhalte ein zufälliges Geheimnis", keywords=[], type=0)
Zellteilung = Attacke(name="Zellteilung (WIP)",
                      text="Opfere eines deiner Monster. Beschwöre das geopferte Monster am Ende deines Übernächsten "
                           "Zuges zweimal",
                      keywords=[], type=0, targets=[True, 0, 0, 0])
Zwei_Wünsche = Attacke(name="Zwei Wünsche", text="Kontere eine Attacke", keywords=[Zweimalig, Schnell], type=0,
                       targets=[0, 0, True, 0])
Zweite_Chance = Attacke(name="Zweite Chance", text="Deine X-maligen Attacken sind (X+1)-malig", keywords=[Passiv],
                        type=0)
Zyklus_des_Lebens = Attacke(name="Zyklus des Lebens",
                            text="Jedes Mal, wenn eines deiner Monster ohne Spott stirbt, während Monster in deinem "
                                 "Friedhof sind: belebe eines deiner Monster ohne Spott wider, anstatt das sterbende "
                                 "Monster in den Friedhof zu legen",
                            keywords=[Passiv], type=0)
Über_dem_Horizont = Attacke(name="Über dem Horizont", text="erhalte 120 Leben", keywords=[Einmalig, Schnell], type=0,
                            targets=[True, 0, 0, 0])
Doppelter_Spott = Attacke(name="Doppelter Spott", text="Verleihe 1-2 Gegnern Spott",
                          keywords=[Zweimalig, Extra], type=1, targets=[True, 0, 0, True])
Einen_Schritt_voraus = Attacke(name="Einen Schritt voraus",
                               text="Kontere eine Attacke, die eine deiner Attacken kontert",
                               keywords=[Zweimalig, Extra, Schnell], type=1, targets=[0, 0, True, 0])
Gedankenkontrolle2 = Attacke(name="Gedankenkontrolle",
                             text='Dein Gegner setzt die Attacke ein: "Füge dir selbst 60 Schaden zu"', keywords=[],
                             type=1, targets=[True, 0, 0, 0])
Geschwindigkeitstraining = Attacke(name="Geschwindigkeitstraining", text="Verleihe einer Attacke schnell", keywords=[],
                                   type=1, targets=[True, True, 0, 0])
Grüne_Karte = Attacke(name="Grüne Karte", text="In diesem Spiel wurde eine gelbe Karte weniger ausgespielt",
                      keywords=[Einmalig, Extra], type=1)
Grüne_Wiese = Attacke(name="Grüne Wiese",
                      text="Wenn Charaktere eine Attacke nicht in ihrem eigenen Zug ausführen, verursachen jene "
                           "Attacken 20 Schaden weniger",
                      keywords=[Passiv], type=1)
Gutes_Auge = Attacke(name="Gutes Auge", text="Übernimm die Kontrolle über zwei zufällige Geheimnisse",
                     keywords=[Einmalig], type=1, targets=[True, 0, 0, 0])
Heilung2 = Attacke(name="Heilung", text="Heile 80 Leben", keywords=[Super3], type=1, targets=[True, 0, 0, 0])
Neu_geboren = Attacke(name="Neu geboren", text="Setze die Leben eines Gegners auf 500", keywords=[Extra],
                      type=1)
Ruhe = Attacke(name="Ruhe", text="Alle Attacken machen ab jetzt 30 Schaden weniger und geben 30 Leben weniger",
               keywords=[Einmalig, Schnell], type=1)
Sandsturm = Attacke(name="Sandsturm", text="Füge allen Gegnern 50 Schaden zu", keywords=[], type=1)
Schuss_und_Schlag = Attacke(name="Schuss und Schlag (WIP)",
                            text="Wähle bis zu zwei Ziele. Ziel 1 kriegt 70 Schaden und Ziel 2 30 + überschüssigen "
                                 "Schaden",
                            keywords=[], type=1, targets=[True, 0, 0, True])
Schwertschlag2 = Attacke(name="Schwertschlag", text="80 Schaden", keywords=[], type=1, targets=[True, 0, 0, 0])
Wachsames_Auge2 = Attacke(name="Wachsames Auge", text="Dein Gegner verrät dir seine Attacken",
                          keywords=[Einmalig, Extra], type=1)
Wieder_normal = Attacke(name="Wieder normal", text="Zerstöre eine Passivattacke", keywords=[Schnell], type=1,
                        targets=[True, True, 0, 0])

erhalte_Schnell = Attacke(name="Event - erhalte Schnell", text="verleihe einer Attacke schnell", type=2)
entferne_Schnell = Attacke(name="Event - entferne Schnell", text="entferne Schnell von einer Attacke", type=2)
entferne_Schnell_Schaden = Attacke(name='Event - Effekt von "Schneller" abgelaufen'
                                   , text="entferne Schnell und Attacke kann keinen Schaden machen von einer Attacke",
                                   type=2)
entferne_Wut = Attacke(name="Event - entferne Wut", text="entferne 10 Wut", type=2)

geheimnis1 = Attacke(name="Geheimnis - Bevor ein Gegner dir durch eine Attacke Schaden macht, verursache 100 Schaden",
                     text="Bevor ein Gegner dir Schaden durch eine Attacke macht, verursache 100 Schaden", type=2,
                     targets=[True, 0, 0, 0])

geheimnis2 = Attacke(
    name="Geheimnis - Wenn du im Zug eines Gegners keinen Schaden durch eine Attacke bekommst, verursache 100 Schaden",
    text="Wenn du im Zug eines Gegners keinen Schaden durch eine Attacke bekommst, verursache 100 Schaden", type=2,
    targets=[True, 0, 0, 0])

geheimnis3 = Attacke(name="Geheimnis - Wenn ein Gegner dir durch eine Attacke Schaden macht, heile 100 Leben",
                     text="Wenn ein Gegner dir durch eine Attacke Schaden macht, heile 100 Leben", type=2,
                     targets=[True, 0, 0, 0])

geheimnis4 = Attacke(
    name="Geheimnis - Wenn du im Zug eines Gegners keinen Schaden durch eine Attacke bekommst, heile 100 Leben",
    text="Wenn du im Zug eines Gegners keinen Schaden durch eine Attacke bekommst, heile 100 Leben", type=2
    , targets=[True, 0, 0, 0])

geheimnis5 = Attacke(name="Geheimnis - Nachdem du Schaden durch eine Attacke bekommst, beschwöre ein 50/50 Monster",
                     text="Nachdem du Schaden durch eine Attacke bekommst, beschwöre ein 50/50 Monster", type=2)

geheimnis6 = Attacke(
    name="Geheimnis - Wenn du im Zug des Gegners keinen Schaden durch eine Attacke bekommst, beschwöre ein 50/50 Monster",
    text="Wenn du im Zug des Gegners keinen Schaden durch eine Attacke bekommst, beschwöre ein 50/50 Monster", type=2)

geheimnis7 = Attacke(
    name="Geheimnis - Wenn du durch eine Attacke des Gegners Schaden bekommen würdest, verhindere 150 des Schadens",
    text="Wenn du durch eine Attacke des Gegners Schaden bekommen würdest, verhindere 150 des Schadens", type=2)

geheimnis8 = Attacke(name="Geheimnis - Erhalte zu beginn deines Zuges ein zufälliges Geheimnis",
                     text="Wähle zu Beginn deines Zuges erhalte ein zufälliges Geheimnis", type=2)

geheimnis9 = Attacke(
    name="Geheimnis - Wenn ein Gegner dir durch eine Attacke tödlichen Schaden machen würde, verhindere jenen Schaden",
    text="Wenn ein Gegner dir durch eine Attacke tödlichen Schaden machen würde, verhindere jenen Schade", type=2)

geheimnis10 = Attacke(
    name="Geheimnis - Wenn ein Gegner dir durch eine Attacke Schaden verursachen würde, lenke den Schaden um",
    text="Geheimnis - Wenn ein Gegner dir durch eine Attacke Schaden verursachen würde, lenke den Schaden um",
    type=2, targets=[True, 0, 0, 0])

all_geheimnisse = [Geheimnis(geheimnis1, 0), Geheimnis(geheimnis2, 2), Geheimnis(geheimnis3, 1),
                   Geheimnis(geheimnis4, 2),
                   Geheimnis(geheimnis5, 1), Geheimnis(geheimnis6, 2), Geheimnis(geheimnis7), Geheimnis(geheimnis8, 3),
                   Geheimnis(geheimnis9), Geheimnis(geheimnis10)]

Zauberkunstück_Teil1 = Attacke(name="Zauberkunstück - Teil 1/3", text="Wirke eines der Geheimnisse von 1-7, du weißt "
                                                                      "genau welches", type=2)
Zauberkunstück_Teil2 = Attacke(name="Zauberkunstück - Teil 2/3", text="Wirke eines der Geheimnisse von 1-7, du weißt "
                                                                      "genau welches", type=2)
Zauberkunstück_Teil3 = Attacke(name="Zauberkunstück - Teil 3/3", text="Wirke eines der Geheimnisse von 1-7, du weißt"
                                                                      " genau welches", type=2)

Zyklus_des_Lebens_trigger = Attacke(name="Event - Zyklus des Lebens", text="Belebe ein Monster wider", type=2)

Attacke_blocken = Attacke(name="Attacke für zwei Züge nicht einsetzbar", text="Attacke für zwei Züge nicht einsetzbar",type = 2, targets=[True,True,0,0]) 


@dataclass
class Client:
    client: object
    spieler: Spieler


@dataclass
class Lobby:
    id: str
    clients: list[Client]
    starting: int | None = None
    priority: int | None = None
    phase: int = 0  #phase, 0 pre-game phase, 1 leben Zahlen phase, 2 kampf phase, 3 kampf ende phase
    reaktion: bool = False
    turntime: int = -1  #0 turn beginning1, 1 turn beginning2, 2 turn mitte1, 3 turn ende2, 4 turn ende1, 5 next turn
    events: list[Event] = field(default_factory=list)
    stack: Stack = field(default_factory=Stack)
    winner: str | None = None
    n_gelbe_Karte: int = 0
    atkmod: int = 0
    healmod: int = 0


lobbies = []


def ability_target_owner(ability: Attacke, owner: Spieler | Monster) -> int | None:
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


async def attacke_gewählt(lobby: Lobby, owner: Spieler | Monster, attacke: AttackeBesitz):
    if lobby.phase == 2:
        l = attacke.attacke.targets
        t_1, t_atk, t_stk, t_2 = await ask_targets(lobby, lobby.clients[owner.spieler_id].client, l[0], l[1], l[2],
                                                   l[3], optional_stack=attacke.attacke.name == "Schild und Schwert",
                                                   friendly_ability_pid=ability_target_owner(attacke.attacke, owner),
                                                   copy_owner=owner if attacke.attacke.name in (Alles_oder_nichts.name, Lebenslehre.name) else None,
                                                   stack_counter=(attacke.attacke, owner.spieler_id))
        await attacke_einsetzen(lobby, owner, attacke, t_1, t_atk, t_stk, t_2)


async def spieler_beitreten(lobbycode: str, spielername: str, client):
    found = False
    for lobby in lobbies:
        if lobby.id == lobbycode:
            match len(lobby.clients):
                case 0:
                    found = True
                    lobby.clients.append(Client(client=client, spieler=Spieler(name=spielername, spieler_id=0)))
                case 1:
                    found = True
                    lobby.clients.append(Client(client=client, spieler=Spieler(name=spielername, spieler_id=1)))
                case 2:
                    await client.message("Lobby ist bereits voll")
                    return False
    if not found:
        lobbies.append(Lobby(lobbycode, [Client(client=client, spieler=Spieler(name=spielername, spieler_id=0))]))
    return True


def atk_entschieden(lobby: Lobby, c1: Client, atken1: list[Attacke], c2: Client, atken2: list[Attacke]):
    if lobby.phase == 0:
        lobby.phase = 1
        for atk in atken1:
            if atk.name != "Zauberkunststück":
                b_atk = AttackeBesitz(attacke=atk)
                c1.spieler.stats.attacken.append(b_atk)
                if Passiv in atk.keywords:
                    c2.spieler.atk_known.append(b_atk)
            else:
                b_atk = AttackeBesitz(attacke=replace(Zauberkunstück_Teil1, type=0))
                c1.spieler.stats.attacken.append(b_atk)
                b_atk = AttackeBesitz(attacke=replace(Zauberkunstück_Teil2, type=0))
                c1.spieler.stats.attacken.append(b_atk)
                b_atk = AttackeBesitz(attacke=replace(Zauberkunstück_Teil3, type=0))
                c1.spieler.stats.attacken.append(b_atk)
        for atk in atken2:
            if atk.name != "Zauberkunststück":
                b_atk = AttackeBesitz(attacke=atk)
                c2.spieler.stats.attacken.append(b_atk)
                if Passiv in atk.keywords:
                    c1.spieler.atk_known.append(b_atk)
            else:
                b_atk = AttackeBesitz(attacke=replace(Zauberkunstück_Teil1, type=0))
                c2.spieler.stats.attacken.append(b_atk)
                b_atk = AttackeBesitz(attacke=replace(Zauberkunstück_Teil2, type=0))
                c2.spieler.stats.attacken.append(b_atk)
                b_atk = AttackeBesitz(attacke=replace(Zauberkunstück_Teil3, type=0))
                c2.spieler.stats.attacken.append(b_atk)

        apply_passives(c1.spieler)
        apply_passives(c2.spieler)


def apply_passives(spieler: Spieler):
    if any(ab.attacke is Verführerisches_Angebot for ab in spieler.stats.attacken):
        spieler.stats.maxLeben = 400
        spieler.stats.leben = min(spieler.stats.leben, spieler.stats.maxLeben)


async def leben_zahlen(lobby: Lobby, c1: Client, pay1: int, c2: Client, pay2: int):
    if lobby.phase == 1:
        lobby.phase = 2
        pay1 = max(0, min(pay1, c1.spieler.stats.leben - 200))
        pay2 = max(0, min(pay2, c2.spieler.stats.leben - 200))
        c1.spieler.stats.leben -= pay1
        c2.spieler.stats.leben -= pay2
        if pay1 > pay2:
            lobby.starting = lobby.priority = lobby.clients.index(c1)
            c2.spieler.stats.atk_eingesetzt = (True, False)
        elif pay2 > pay1:
            lobby.starting = lobby.priority = lobby.clients.index(c2)
            c1.spieler.stats.atk_eingesetzt = (True, False)
        else:
            start = random.randint(0, len(lobby.clients) - 1)
            lobby.starting = lobby.priority = start
            lobby.clients[start - 1].spieler.stats.atk_eingesetzt = (True, False)
        await passen(lobby)


async def get_new_zauberkunstück_teil(lobby: Lobby, owner: Spieler | Monster, attacke: AttackeBesitz):
    s = get_rnd_secrt(7)
    attacke.attacke = replace(attacke.attacke, extra_info=all_geheimnisse.index(s))
    await lobby.clients[owner.spieler_id].client.message("Teil " + attacke.attacke.name[-3] + ": " + s.attacke.text)


async def passen(lobby: Lobby):
    if lobby.phase == 2:
        if not lobby.reaktion:
            found = False
            while not found:
                # Turn indices are zero-based; 249 is End II of displayed turn 50.
                if lobby.turntime >= 249:
                    await check_winner(lobby)
                    if lobby.winner is None:
                        lobby.phase = 3
                        lobby.winner = "Tie"
                        for client in lobby.clients:
                            await client.client.message("Turn limit reached: draw after 50 turns.")
                            await client.client.win()
                    return
                lobby.turntime += 1
                triggered = []
                for event in lobby.events:
                    if event.time == lobby.turntime:
                        lobby.stack.attacken.append(event.event)
                        triggered.append(event)
                for event in triggered:
                    lobby.events.remove(event)
                await attacken_ausführen(lobby)
                match lobby.turntime % 10:
                    case 0:
                        pl = lobby.clients[lobby.starting].spieler
                        #check eot no dmg secret trigger
                        if not pl.stats.took_dmg_this_turn:
                            for geheimnis in list(pl.stats.geheimnisse):
                                if geheimnis.trigger == 2 and 0 < lobby.turntime and geheimnis.acquired_at < lobby.turntime:
                                    await execute_geheimnis(lobby, geheimnis, pl)
                        for mon in pl.monster:
                            if not mon.stats.took_dmg_this_turn:
                                for geheimnis in list(mon.stats.geheimnisse):
                                    if geheimnis.trigger == 2 and 0 < lobby.turntime and geheimnis.acquired_at < lobby.turntime:
                                        await execute_geheimnis(lobby, geheimnis, mon)
                        #reset no dmg of other player
                        lobby.clients[lobby.starting - 1].spieler.stats.took_dmg_this_turn = False
                        for mon in lobby.clients[lobby.starting - 1].spieler.monster:
                            mon.stats.took_dmg_this_turn = False
                        #reset zauberkünstück teil
                        for attacke in pl.stats.attacken:
                            if attacke.attacke.name[:-3] == Zauberkunstück_Teil1.name[:-3]:
                                await get_new_zauberkunstück_teil(lobby, pl, attacke)
                        for mon in pl.monster:
                            for attacke in mon.stats.attacken:
                                if attacke.attacke.name[:-3] == Zauberkunstück_Teil1.name[:-3]:
                                    await get_new_zauberkunstück_teil(lobby, mon, attacke)
                        #trigger bot secrets
                        for geheimnis in list(pl.stats.geheimnisse):
                            if geheimnis.trigger == 3:
                                await execute_geheimnis(lobby, geheimnis, pl)
                        for mon in pl.monster:
                            for geheimnis in list(mon.stats.geheimnisse):
                                if geheimnis.trigger == 3:
                                    await execute_geheimnis(lobby, geheimnis, mon)
                        #normal
                        if pl.stop_start:
                            found = True
                            lobby.priority = lobby.starting
                        pl.stats.atk_eingesetzt = (pl.stats.atk_eingesetzt[1], False)
                        for monster in pl.monster:
                            monster.stats.atk_eingesetzt = (monster.stats.atk_eingesetzt[1], False)
                    case 6:
                        if lobby.clients[lobby.starting].spieler.stop_start:
                            found = True
                            lobby.priority = lobby.starting
                    case 1:
                        if lobby.clients[lobby.starting - 1].spieler.stop_start:
                            found = True
                            lobby.priority = (lobby.starting - 1) % 2
                    case 5:
                        pl = lobby.clients[lobby.starting - 1].spieler
                        # check eot no dmg secret trigger
                        if not pl.stats.took_dmg_this_turn:
                            for geheimnis in list(pl.stats.geheimnisse):
                                if geheimnis.trigger == 2 and 0 < lobby.turntime and geheimnis.acquired_at < lobby.turntime:
                                    await execute_geheimnis(lobby, geheimnis, pl)
                        for mon in pl.monster:
                            if not mon.stats.took_dmg_this_turn:
                                for geheimnis in list(mon.stats.geheimnisse):
                                    if geheimnis.trigger == 2 and 0 < lobby.turntime and geheimnis.acquired_at < lobby.turntime:
                                        await execute_geheimnis(lobby, geheimnis, mon)
                        # reset no dmg of other player
                        lobby.clients[lobby.starting].spieler.stats.took_dmg_this_turn = False
                        for mon in lobby.clients[lobby.starting].spieler.monster:
                            mon.stats.took_dmg_this_turn = False
                        # reset zauberkünstück teil
                        for attacke in pl.stats.attacken:
                            if attacke.attacke.name[:-3] == Zauberkunstück_Teil1.name[:-3]:
                                await get_new_zauberkunstück_teil(lobby, pl, attacke)
                        for mon in pl.monster:
                            for attacke in mon.stats.attacken:
                                if attacke.attacke.name[:-3] == Zauberkunstück_Teil1.name[:-3]:
                                    await get_new_zauberkunstück_teil(lobby, mon, attacke)
                        # trigger bot secrets
                        for geheimnis in list(pl.stats.geheimnisse):
                            if geheimnis.trigger == 3:
                                await execute_geheimnis(lobby, geheimnis, pl)
                        for mon in pl.monster:
                            for geheimnis in list(mon.stats.geheimnisse):
                                if geheimnis.trigger == 3:
                                    await execute_geheimnis(lobby, geheimnis, mon)
                        # normal
                        if pl.stop_start:
                            found = True
                            lobby.priority = (lobby.starting - 1) % 2
                        pl.stats.atk_eingesetzt = (pl.stats.atk_eingesetzt[1], False)
                        for monster in pl.monster:
                            monster.stats.atk_eingesetzt = (monster.stats.atk_eingesetzt[1], False)
                    case 2:
                        found = True
                        lobby.priority = lobby.starting
                    case 3 | 9:
                        if lobby.clients[lobby.starting - 1].spieler.stop_end:
                            found = True
                            lobby.priority = (lobby.starting - 1) % 2
                    case 4 | 8:
                        if lobby.clients[lobby.starting].spieler.stop_end:
                            found = True
                            lobby.priority = lobby.starting
                    case 7:
                        found = True
                        lobby.priority = (lobby.starting - 1) % 2
        else:
            await attacken_ausführen(lobby)
            lobby.reaktion = False
            lobby.priority = int((lobby.turntime % 2) != lobby.starting)


def is_possible(keys: set[Keyword], last: int, n_used: int, zweite_chance: bool, is_normal: bool, is_my_turn: bool,
                is_first_slot: bool, is_attack_left: bool):
    if last < 0:
        return False
    if last <= 1 and (is_first_slot or is_my_turn):
        return False
    extra = False
    schnell = False
    nicht_schnell = False
    for key in keys:
        match key.category:
            case 0:
                if n_used >= key.value + zweite_chance:
                    return False
            case 1:
                if (last - ((not is_my_turn) * (2 * (is_first_slot) - 1))) // 2 < key.value:
                    return False
                # last = Differenz in ZÜGEN  seit letzter Nutzung.
                # Eigener Zug:     last//2 < key.value
                # Gegnerzug:       is_first_slot prüft, ob wir schon im nächsten Zeitfenster sind,
                #                  Anpassung per ((not is_my_turn) * (2 * is_first_slot - 1))
            case 2:
                return False
            case 3:
                extra = True
            case 4:
                schnell = True
            case 5:
                nicht_schnell = True
    if not extra:
        if is_my_turn:
            if not is_first_slot:
                return False
        elif not is_attack_left:
            return False
    if not ((schnell and not nicht_schnell) or is_normal):
        return False
    return True


def is_my_turn(lobby: Lobby, character: Spieler | Monster):
    id = character.spieler_id
    start = lobby.starting
    time = lobby.turntime
    return (time // 5) % 2 != (id == start)


async def execute_geheimnis(lobby: Lobby, geheimnis: Geheimnis, owner: Spieler | Monster):
    if geheimnis in owner.stats.geheimnisse:
        old_prio = lobby.priority
        lobby.priority = owner.spieler_id
        for client in lobby.clients:
            await client.client.message("Frage nach Zielen für " + geheimnis.attacke.name + " (" + lobby.clients[
                owner.spieler_id].spieler.name + ")")
        g_t = geheimnis.attacke.targets
        owner.stats.ausgelöst.append(geheimnis)
        owner.stats.geheimnisse.remove(geheimnis)
        t_1, t_atk, t_stk, t_2 = await ask_targets(
            lobby, lobby.clients[owner.spieler_id].client, g_t[0], g_t[1], g_t[2], g_t[3]
        )
        atk = AttackeEingesetzt(
            attacke=geheimnis.attacke, owner=owner,
            t_1=t_1, t_atk=t_atk, t_stk=t_stk, t_2=t_2, mod=geheimnis.mod
        )
        lobby.stack.attacken.append(atk)
        lobby.priority = old_prio
        await attacken_ausführen(lobby)


async def cst_rnd_secrt(lobby: Lobby, target: Spieler | Monster):
    s = get_rnd_secrt()
    await add_secret_to_secrets(lobby, target, s)


async def dmg(lobby: Lobby, target: Spieler | Monster, damg: int, owner: Spieler | Monster, veränderbar: bool = True):
    if not target_present(lobby, target):
        return
    before_dmg = []
    after_dmg = []
    iceblock: Geheimnis | None = None
    reflect: Geheimnis | None = None
    onefivezero: Geheimnis | None = None
    if damg > 0:
        for geheimnis in target.stats.geheimnisse:
            match geheimnis.trigger:
                case 0:
                    before_dmg.append(geheimnis)
                case 1:
                    after_dmg.append(geheimnis)
        for geheimnis in before_dmg:
            await execute_geheimnis(lobby, geheimnis, target)
        for geheimnis in target.stats.geheimnisse:
            match geheimnis.attacke.name:
                case geheimnis9.name:
                    iceblock = geheimnis
                case geheimnis10.name:
                    reflect = geheimnis
                case geheimnis7.name:
                    onefivezero = geheimnis
        if reflect and owner.spieler_id != target.spieler_id:
            reflect.mod = damg
            damg = 0
            await execute_geheimnis(lobby, reflect, target)
        elif target.stats.spiegelschilder > 0 and owner.spieler_id != target.spieler_id:
            target.stats.spiegelschilder -= 1
            if not any(ab.attacke.name == Spiegelschild.name and kein_Schaden in ab.x_keywords for ab in
                       target.stats.attacken):
                await damage(lobby, damg, AttackeEingesetzt(attacke=Schwertschlag, owner=owner, t_1=owner))
            damg = 0
        elif damg >= target.stats.leben and iceblock and owner.spieler_id != target.spieler_id:
            damg = 0
            await execute_geheimnis(lobby, iceblock, target)
        elif damg >= target.stats.leben and target.stats.letzte_chancen > 0:
            damg = 0
            target.stats.letzte_chancen -= 1
            heilen(lobby, AttackeEingesetzt(attacke=Heilung, owner=target, t_1=target), 50)
        elif onefivezero and veränderbar and owner.spieler_id != target.spieler_id:
            damg = max(0, damg - 150)
            await execute_geheimnis(lobby, onefivezero, target)
        if damg > 0:
            target.stats.leben -= damg
            if is_my_turn(lobby, target):
                target.stats.n_selbstschaden += damg
            target.stats.took_dmg_this_turn = True
            for geheimnis in after_dmg:
                await execute_geheimnis(lobby, geheimnis, target)
            if target.is_monster:
                await check_monster(lobby, target)
            else:
                await check_winner(lobby)


def get_rnd_secrt(end: int = len(all_geheimnisse)):
    return random.choice(all_geheimnisse[:end])


async def attacke_einsetzen(lobby: Lobby, owner: Spieler | Monster, attacke: AttackeBesitz,
                            t_1: Spieler | Monster | None = None, t_atk: AttackeBesitz | None = None,
                            t_stk: int | None = None, t_2: Spieler | Monster | None = None):
    if lobby.phase == 2:
        id = owner.spieler_id
        if lobby.priority == id:
            start = lobby.starting
            time = lobby.turntime
            imt = ((time // 5) % 2 != (id == start))
            is_main = imt and ((time % 5) == 2)
            keys = set(attacke.attacke.keywords) | set(attacke.x_keywords)
            eingesetzt = owner.stats.atk_eingesetzt
            if is_possible(keys, time // 5 - attacke.last_used // 5, attacke.n_used,
                           any(ab.attacke is Zweite_Chance for ab in owner.stats.attacken),
                           (not lobby.reaktion and is_main), imt, not eingesetzt[0],
                           not (eingesetzt == (True, True))):
                if (is_konter_attacke(attacke.attacke) and
                        t_stk not in counter_target_indices(lobby, attacke.attacke, owner.spieler_id)):
                    raise ValueError(f"Choose a valid stack target for {attacke.attacke.name}.")
                attacke.n_used += 1
                if Extra in keys:
                    # In the opposing-turn overlap, spend the older cycle first.
                    # If it is already spent, stamp the upcoming cycle instead.
                    # Extra never consumes a normal slot.
                    if eingesetzt == (True, True) or (
                            not imt and eingesetzt == (True, False)
                            and time // 5 - attacke.last_used // 5 == 1):
                        attacke.last_used = (time // 5 + 1) * 5
                    else:
                        attacke.last_used = (time // 5 - (not imt)) * 5
                else:
                    if eingesetzt == (True, False):
                        attacke.last_used = (time // 5 + 1) * 5
                        owner.stats.atk_eingesetzt = (True, True)
                    else:
                        attacke.last_used = (time // 5 - (not imt)) * 5
                        owner.stats.atk_eingesetzt = (True, False)
                if kein_Schaden in keys:
                    e_atk = AttackeEingesetzt(attacke=attacke.attacke, owner=owner,
                                              t_1=t_1, t_atk=t_atk, t_stk=t_stk, t_2=t_2, nodmg=True)
                else:
                    e_atk = AttackeEingesetzt(attacke=attacke.attacke, owner=owner,
                                              t_1=t_1, t_atk=t_atk, t_stk=t_stk, t_2=t_2)
                e_atk.played_keywords = sorted(k.name for k in keys)
                if (not owner.is_monster) and (attacke not in lobby.clients[id - 1].spieler.atk_known):
                    lobby.clients[id - 1].spieler.atk_known.append(attacke)
                lobby.stack.attacken.append(e_atk)
                if lobby.clients[id - 1].spieler.stop_react:
                    lobby.reaktion = True
                    lobby.priority = (id - 1) % 2
                else:
                    if lobby.reaktion:
                        await passen(lobby)
                    else:
                        await attacken_ausführen(lobby)
            # am Ende von attacke_einsetzen(...)

            else:
                # vorher:
                # await lobby.clients[id].client.message("Attacke nicht einsetzbar")
                reason = "kein Priority" if lobby.priority != id else "Bedingungen (Fenster/Keywords) nicht erfüllt"
                await lobby.clients[id].client.message(f"Attacke nicht einsetzbar – {reason}")
        else:
            await lobby.clients[id].client.message("Attacke nicht einsetzbar – kein Priority")


def target_present(lobby: Lobby, target: Spieler | Monster):
    return not target.is_monster or any(
        monster is target for monster in lobby.clients[target.spieler_id].spieler.monster
    )


def other_spott(lobby: Lobby, target: Spieler | Monster):
    if not target_present(lobby, target) or target.stats.spott:
        return target
    else:
        if target.is_monster:
            pl = lobby.clients[target.spieler_id].spieler
            possibles = []
            if pl.stats.spott:
                possibles.append(pl)
            for mon in pl.monster:
                if mon.stats.spott:
                    possibles.append(mon)
            if not possibles:
                return target
            else:
                return random.choice(possibles)
        else:
            possibles = []
            for mon in target.monster:
                if mon.stats.spott:
                    possibles.append(mon)
            if not possibles:
                return target
            else:
                return random.choice(possibles)


def real_damage_calc(lobby: Lobby, damage: int, attacke: AttackeEingesetzt, target: Spieler | Monster, anzahl: int = 1):
    if attacke.nodmg:
        return 0
    else:
        owner = attacke.owner
        mod = owner.stats.dmgmod
        owner.stats.dmgmod = 0
        if is_my_turn(lobby, owner):
            return max(0, damage + owner.stats.wut + mod + lobby.atkmod - target.stats.reduction - (
                    sum(ab.attacke is Metallschild for ab in target.stats.attacken) * 15)) * anzahl + attacke.mod
        else:
            wiesen = 0
            for client in lobby.clients:
                for atk in client.spieler.stats.attacken:
                    if atk.attacke is Grüne_Wiese:
                        wiesen += 1
                for mon in client.spieler.monster:
                    for atk in mon.stats.attacken:
                        if atk.attacke is Grüne_Wiese:
                            wiesen += 1
            return max(0, damage + owner.stats.wut + mod + lobby.atkmod - target.stats.reduction - (
                    sum(ab.attacke is Metallschild for ab in target.stats.attacken) * 15) - (
                               wiesen * 20)) * anzahl + attacke.mod


async def damage(lobby: Lobby, damage: int, attacke: AttackeEingesetzt, anzahl: int = 1):
    target = attacke.t_1
    if not target_present(lobby, target):
        return
    target = other_spott(lobby, target)
    damage = real_damage_calc(lobby, damage, attacke, target, anzahl)
    await dmg(lobby, target, damage, attacke.owner)


async def all_damage(lobby: Lobby, damage: int, attacke: AttackeEingesetzt):
    target = lobby.clients[attacke.owner.spieler_id - 1].spieler
    damg = real_damage_calc(lobby, damage, attacke, target)
    await dmg(lobby, target, damg, attacke.owner)
    attacke.mod = 0
    mons = []
    for mon in target.monster:
        mons.append(mon)
    for mon in mons:
        monster_damage = real_damage_calc(lobby, damage, attacke, mon)
        await dmg(lobby, mon, monster_damage, attacke.owner)


async def add_secret_to_secrets(lobby: Lobby, target: Spieler | Monster, secret: Geheimnis):
    await lobby.clients[target.spieler_id].client.message("Neu: " + secret.attacke.name)
    gained = copy.deepcopy(secret)
    gained.acquired_at = lobby.turntime
    target.stats.geheimnisse.append(gained)


def add_wut(target: Spieler | Monster, mod: int):
    target.stats.wut += mod


def dmg_mod(target: Spieler | Monster, mod: int):
    target.stats.dmgmod += mod


def ist_konterbar(attacke: Attacke):
    if nicht_konterbar in attacke.keywords:
        return False
    else:
        return True


async def zerstöre_monster(lobby: Lobby, monster: Monster):
    monster.stats.leben = 0
    await check_monster(lobby, monster)


async def check_monster(lobby: Lobby, monster: Monster):
    owner = lobby.clients[monster.spieler_id].spieler
    zyklus = False
    if monster.stats.leben <= 0:
        for index, current in enumerate(owner.monster):
            if current is monster:
                owner.monster.pop(index)
                break
        else:
            return
        if not monster.stats.spott:
            if any(ab.attacke.name == Zyklus_des_Lebens.name for ab in owner.stats.attacken):
                if len(owner.gy) > 0:
                    zyklus = True
                    lobby.stack.attacken.append(AttackeEingesetzt(attacke=Zyklus_des_Lebens_trigger, owner=owner))
        if zyklus:
            await attacken_ausführen(lobby)
        else:
            owner.gy.append(monster)


async def check_winner(lobby: Lobby):
    if lobby.winner is None:
        survivors = []
        for client in lobby.clients:
            if client.spieler.stats.leben > 0:
                survivors.append(client.spieler.name)
        l = len(survivors)
        if l == 0:
            lobby.phase = 3
            lobby.winner = "Tie"
            for client in lobby.clients:
                await client.client.win()
        elif l == 1:
            lobby.phase = 3
            lobby.winner = survivors[0]
            for client in lobby.clients:
                await client.client.win()


def block(lobby: Lobby, target: int, mod: int):
    lobby.stack.attacken[target].mod -= mod


def real_heal_calc(lobby: Lobby, attacke: AttackeEingesetzt, mod: int):
    return max(0, min(mod + lobby.healmod + attacke.owner.stats.heil_wut,
                      attacke.t_1.stats.maxLeben - attacke.t_1.stats.leben))


def heilen(lobby: Lobby, attacke: AttackeEingesetzt, mod: int):
    mod = real_heal_calc(lobby, attacke, mod)
    attacke.t_1.stats.leben += mod


def summon_monster(lobby: Lobby, monster: Monster):
    if not hasattr(lobby, 'named_monsters'):
        lobby.named_monsters = [[*client.spieler.gy, *client.spieler.monster] for client in lobby.clients]
    lobby.named_monsters[monster.spieler_id].append(monster)
    lobby.clients[monster.spieler_id].spieler.monster.append(monster)


def monster(lobby: Lobby, owner: Spieler | Monster, angriff: int, leben: int, spott: bool = 0):
    summon_monster(lobby,
        Monster(stats=Stats(leben=leben, maxLeben=leben, spott=spott, atk_eingesetzt=(True, False), attacken=[
            AttackeBesitz(Attacke(name="Schaden", text=str(angriff) + " Schaden", type=0, targets=[True, 0, 0, 0]))]),
                spieler_id=owner.spieler_id))


def resurrect(lobby: Lobby, target: Spieler | Monster, spott_allowed: bool = True):
    sp = lobby.clients[target.spieler_id].spieler
    if sp.gy:
        mon = random.choice(sp.gy)
        mon.stats = Stats(leben=mon.stats.maxLeben, maxLeben=mon.stats.maxLeben, attacken=mon.stats.attacken,
                          spott=mon.stats.spott and spott_allowed, atk_eingesetzt=(True, False))
        sp.monster.append(mon)
        sp.gy.remove(mon)


def konter(lobby: Lobby, target: int):
    atk = lobby.stack.attacken[target]
    if atk.ausgeführt == 0:
        if ist_konterbar(atk.attacke):
            atk.ausgeführt = 2


def lehre(target1: Spieler | Monster, target2: Attacke):
    atk = AttackeBesitz(attacke=target2)
    target1.stats.attacken.append(atk)


def erhalte_leben(target: Spieler | Monster, mod):
    target.stats.maxLeben += mod
    target.stats.leben += mod


def stack_entry_is_extra(entry: AttackeEingesetzt):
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


def is_konter_attacke(attacke: Attacke):
    if attacke.name in ["Konter", "Einen Schritt voraus", "Zwei Wünsche", "Bitte extra!"]:
        return True
    return False


def verraten(lobby: Lobby, owner: Spieler | Monster):
    for attacke in lobby.clients[owner.spieler_id - 1].spieler.stats.attacken:
        if attacke not in lobby.clients[owner.spieler_id].spieler.atk_known:
            lobby.clients[owner.spieler_id].spieler.atk_known.append(attacke)


def add_key(keyword: Keyword, atk: AttackeBesitz):
    if keyword not in atk.x_keywords:
        atk.x_keywords.append(keyword)


def remove_key(keyword: Keyword, atk: AttackeBesitz):
    if keyword in atk.x_keywords:
        atk.x_keywords.remove(keyword)


def attacke_zerstören(target1: Spieler | Monster, target2: AttackeBesitz):
    if target2 in target1.stats.attacken:
        target1.stats.attacken.remove(target2)


async def attacken_ausführen(lobby: Lobby):
    if lobby.phase == 2:
        stk_atk = lobby.stack.attacken
        counter = len(stk_atk) - 1
        if stk_atk:
            while stk_atk[counter].ausgeführt != 1:
                atk = stk_atk[counter]
                if atk.ausgeführt == 0:
                    atk.ausgeführt = 1
                    if atk.attacke.type != 2:
                        atk.owner.stats.n_attacken += 1
                        if not atk.owner.is_monster:
                            stürme = 0
                            for client in lobby.clients:
                                for attacke in client.spieler.stats.attacken:
                                    if attacke.attacke is Schneesturm:
                                        stürme += 1
                                for mon in client.spieler.monster:
                                    for attacke in mon.stats.attacken:
                                        if attacke.attacke is Schneesturm:
                                            stürme += 1
                            if stürme > 0:
                                if is_my_turn(lobby, atk.owner):
                                    atk.owner.stats.leben -= stürme * 10
                                else:
                                    lobby.clients[atk.owner.spieler_id - 1].spieler.stats.leben -= stürme * 10
                                await check_winner(lobby)
                    chooser_pid = atk.owner.spieler_id if atk.target_chooser_pid is None else atk.target_chooser_pid
                    match atk.attacke.name:
                        case "Alles oder nichts":
                            if atk.t_1 is atk.owner and atk.t_atk is not None and can_copy_alles(atk.owner, atk.t_atk):
                                dupe = replace(atk.t_atk, attacke=replace(atk.t_atk.attacke, type=2))
                                attacke_zerstören(atk.t_1, atk.t_atk)
                                l_ask = dupe.attacke.targets
                                t_1, t_atk, t_stk, t_2 = await ask_targets(lobby,
                                                                           lobby.clients[chooser_pid].client,
                                                                           l_ask[0], l_ask[1], l_ask[2], l_ask[3],
                                                                           optional_stack=dupe.attacke.name == "Schild und Schwert",
                                                                           friendly_ability_pid=ability_target_owner(dupe.attacke, atk.owner),
                                                                           copy_owner=atk.owner if dupe.attacke.name == Lebenslehre.name else None)
                                a_e = AttackeEingesetzt(attacke=dupe.attacke, owner=atk.owner, t_1=t_1,
                                                        t_atk=t_atk, t_stk=t_stk, t_2=t_2)
                                a_e2 = AttackeEingesetzt(attacke=dupe.attacke, owner=atk.owner, t_1=t_1,
                                                         t_atk=t_atk, t_stk=t_stk, t_2=t_2)
                                ev = Event(time=(lobby.turntime // 5) * 5 + 15 - (5 * is_my_turn(lobby, atk.owner)),
                                           event=a_e)
                                lobby.events.append(ev)
                                lobby.events.append(replace(ev, event=a_e2))
                        case "Alles wird gut!":
                            resurrect(lobby, atk.owner)
                            resurrect(lobby, atk.owner)
                        case "Bitte extra!":
                            if stack_entry_is_extra(lobby.stack.attacken[atk.t_stk]):
                                konter(lobby, atk.t_stk)
                        case "Feuerkobold":
                            monster(lobby, atk.owner, 0, 50)
                            await damage(lobby, 50, atk)
                        case "Feurige Waffen":
                            atk.owner.stats.wut += 10
                        case "Finale":
                            await damage(lobby, 150, atk)
                        case "Finales Ritual":
                            await damage(lobby, atk.owner.stats.n_selbstschaden, atk)
                        case "Freund der Tiere":
                            monster(lobby, atk.owner, 50, 50)
                        case "Gedankenkontrolle":
                            if atk.attacke.type == 0:
                                verraten(lobby, atk.owner)
                                old_prio = lobby.priority
                                opponent = lobby.clients[1 - atk.owner.spieler_id].spieler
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
                                atk.t_1, atk.t_atk = t_1, t_atk
                                if t_atk is not None:
                                    id = t_1.spieler_id
                                    start = lobby.starting
                                    time = lobby.turntime
                                    last = time // 5 - t_atk.last_used // 5
                                    eingesetzt = t_1.stats.atk_eingesetzt
                                    is_first_slot = not eingesetzt[0]
                                    imt = ((time // 5) % 2 != (id == start))
                                    keys = set(t_atk.attacke.keywords) | set(t_atk.x_keywords)
                                    zweite_chance = any(ab.attacke is Zweite_Chance for ab in t_1.stats.attacken)
                                    allowed = True
                                    for key in keys:
                                        if key.category == 0:
                                            if t_atk.n_used >= key.value + zweite_chance:
                                                allowed = False
                                        if key.category == 1:
                                            if (last - ((not imt) * (2 * (is_first_slot) - 1))) // 2 < key.value:
                                                allowed = False
                                            else:
                                                if Extra in keys:
                                                    if eingesetzt == (True, True):
                                                        t_atk.last_used = (time // 5 + 1) * 5
                                                    else:
                                                        t_atk.last_used = (time // 5 - (not imt)) * 5
                                                else:
                                                    if eingesetzt == (True, False):
                                                        t_atk.last_used = (time // 5 + 1) * 5
                                                    else:
                                                        t_atk.last_used = (time // 5 - (not imt)) * 5
                                        if key.category == 2:
                                            allowed = False
                                    if allowed:
                                        t_atk.n_used += 1
                                        a,b,c,d = await ask_targets(lobby,client=lobby.clients[chooser_pid].client,
                                                          t_1=t_atk.attacke.targets[0],t_atk=t_atk.attacke.targets[1],
                                                          t_stk=t_atk.attacke.targets[2],t_2=t_atk.attacke.targets[3],
                                                          optional_stack=t_atk.attacke.name == "Schild und Schwert",
                                                          friendly_ability_pid=ability_target_owner(t_atk.attacke, t_1),
                                                          copy_owner=t_1 if t_atk.attacke.name in (Alles_oder_nichts.name, Lebenslehre.name) else None,
                                                          stack_counter=(t_atk.attacke, t_1.spieler_id))
                                        if kein_Schaden in keys:
                                            e_atk = AttackeEingesetzt(attacke=t_atk.attacke, owner=t_1,
                                                                      t_1=a, t_atk=b, t_stk=c, t_2=d,
                                                                      nodmg=True)
                                        else:
                                            e_atk = AttackeEingesetzt(attacke=t_atk.attacke, owner=t_1,
                                                                      t_1=a, t_atk=b, t_stk=c, t_2=d)
                                        e_atk.played_keywords = sorted(k.name for k in keys)
                                        e_atk.target_chooser_pid = chooser_pid
                                        lobby.stack.attacken.append(e_atk)
                                        await attacken_ausführen(lobby)
                                    else:
                                        # vorher:
                                        # await lobby.clients[id].client.message("Attacke nicht einsetzbar")
                                        reason = "kein Priority" if lobby.priority != id else "Bedingungen (Fenster/Keywords) nicht erfüllt"
                                        await lobby.clients[id].client.message(f"Attacke nicht einsetzbar – {reason}")
                                lobby.priority = old_prio
                            else:
                                atk.owner = atk.t_1
                                await damage(lobby, 60, atk)
                        case "Geheime Mission":
                            await damage(lobby, 90, atk)
                        case "Gelbe Karte":
                            lobby.n_gelbe_Karte += 1
                            if lobby.n_gelbe_Karte != 2:
                                await damage(lobby, 100, atk)
                            else:
                                await damage(lobby, 250, atk)
                        case "Geschenk des Lebens":
                            for mon in lobby.clients[atk.owner.spieler_id].spieler.monster:
                                erhalte_leben(mon, 50)
                        case "Gleichheit":
                            target_stats = lobby.clients[atk.owner.spieler_id - 1].spieler.stats
                            source_stats = lobby.clients[atk.owner.spieler_id].spieler.stats
                            target_stats.visual_equalized = getattr(target_stats, "visual_equalized", 0) + 1
                            target_stats.visual_equalized_delta = getattr(target_stats, "visual_equalized_delta", 0) + source_stats.leben - target_stats.leben
                            lobby.clients[atk.owner.spieler_id - 1].spieler.stats.leben = lobby.clients[
                                atk.owner.spieler_id].spieler.stats.leben
                            lobby.clients[atk.owner.spieler_id - 1].spieler.stats.maxLeben = lobby.clients[
                                atk.owner.spieler_id].spieler.stats.maxLeben
                        case "Hartes Training":
                            add_wut(atk.owner, HARTES_TRAINING_RAGE)
                        case "Heilung":
                            if atk.attacke.type == 0:
                                heilen(lobby, atk, 100)
                            else:
                                heilen(lobby, atk, 80)
                        case "Karnickel":
                            monster(lobby, atk.owner, 0, 10)
                            monster(lobby, atk.owner, 0, 10)
                            monster(lobby, atk.owner, 0, 10)
                        case "Konter":
                            konter(lobby, atk.t_stk)
                        case "Langsam, aber sicher":
                            await damage(lobby, 10 * atk.owner.stats.n_attacken, atk)
                        case "Lebender Baum":
                            monster(lobby, atk.owner, 0, 150)
                        case "Lebender Schild":
                            atk.t_1.stats.spott = 1
                        case "Lebenslehre":
                            recipient = atk.t_2
                            present = recipient is not None and (not recipient.is_monster or any(
                                monster is recipient for monster in lobby.clients[recipient.spieler_id].spieler.monster
                            ))
                            if present and atk.t_1 is atk.owner and atk.t_atk is not None and can_copy_alles(atk.owner, atk.t_atk):
                                lehre(recipient, atk.t_atk.attacke)
                                known = lobby.clients[1 - atk.owner.spieler_id].spieler.atk_known
                                if not any(item is atk.t_atk for item in known):
                                    known.append(atk.t_atk)
                        case "Lehren":
                            lehre(atk.t_1, Schwertschlag)
                        case "Letzte Chance":
                            atk.owner.stats.letzte_chancen += 1
                        case "Letzter Wille":
                            await damage(lobby, 20, atk, 5)
                        case "Meister der Magie":
                            await damage(lobby, len(atk.owner.stats.ausgelöst) * 30, atk)
                        case "Messerstich":
                            await damage(lobby, 20, atk)
                        case "Messerwürfe":
                            await damage(lobby, 20, atk, 4)
                        case "Opfer":
                            if (atk.t_1.is_monster and atk.t_1.spieler_id == atk.owner.spieler_id
                                    and target_present(lobby, atk.t_1)):
                                leben = atk.t_1.stats.leben
                                sp = lobby.clients[atk.owner.spieler_id].spieler
                                erhalte_leben(sp, leben)
                                await zerstöre_monster(lobby, atk.t_1)
                                for mon in sp.monster:
                                    erhalte_leben(mon, leben)
                        case "Prestige":
                            for scrt in atk.owner.stats.ausgelöst:
                                await add_secret_to_secrets(lobby, atk.owner, scrt)
                        case "Schild und Schwert":
                            await damage(lobby, 50, atk)
                            if (atk.t_stk is not None and 0 <= atk.t_stk < len(lobby.stack.attacken)
                                    and lobby.stack.attacken[atk.t_stk].ausgeführt == 0):
                                block(lobby, atk.t_stk, 50)
                        case "Schnell":
                            end_time = (lobby.turntime // 5 + (lobby.turntime % 5 >= 3)) * 5 + 3
                            lobby.events.append(
                                Event(end_time, AttackeEingesetzt(attacke=erhalte_Schnell, owner=atk.owner,
                                                                  t_atk=atk.t_atk)))
                            lobby.events.append(
                                Event(end_time + 2, AttackeEingesetzt(attacke=entferne_Schnell, owner=atk.owner,
                                                                      t_atk=atk.t_atk)))
                        case "Schneller":
                            add_key(Schnell, atk.t_atk)
                            add_key(kein_Schaden, atk.t_atk)
                            lobby.events.append(Event((lobby.turntime // 5) * 5 + 5, AttackeEingesetzt(
                                attacke=entferne_Schnell_Schaden, owner=atk.owner, t_atk=atk.t_atk)))
                        case "Schwertschlag":
                            if atk.attacke.type == 0:
                                await damage(lobby, 100, atk)
                            else:
                                await damage(lobby, 80, atk)
                        case "Seelenschlag":
                            old_target = atk.t_1
                            atk.t_1 = atk.owner
                            await damage(lobby, 50, atk)
                            atk.t_1 = old_target
                            await damage(lobby, 120, atk)
                        case "Sichere und geheime Mission":
                            target = other_spott(lobby, atk.t_1)
                            await dmg(lobby, target, 60, atk.owner, False)
                        case "Sicherer Schlag":
                            target = other_spott(lobby, atk.t_1)
                            await dmg(lobby, target, 90, atk.owner, False)
                        case "Spiegelschild":
                            atk.owner.stats.spiegelschilder += 1
                        case "Verrat":
                            await damage(lobby, 80, atk)
                        case "Vorbereitung":
                            dmg_mod(atk.owner, 30)
                        case "Wachsames Auge":
                            if atk.attacke.type == 0:
                                verraten(lobby, atk.owner)
                                t_1, t_atk, _, _ = await ask_targets(lobby=lobby,
                                                                     client=lobby.clients[chooser_pid].client,
                                                                     t_1=True, t_atk=True)
                                lobby.stack.attacken.append(AttackeEingesetzt(attacke=Attacke_blocken, owner=atk.owner, t_1=t_1,
                                                        t_atk=t_atk))
                                await attacken_ausführen(lobby)
                            else:
                                verraten(lobby, atk.owner)
                        case "Waffen weg!":
                            sp = lobby.clients[atk.owner.spieler_id - 1].spieler
                            for ab in sp.stats.attacken:
                                keys = set(ab.attacke.keywords) | set(ab.x_keywords)
                                if any(k.category == 0 for k in keys):  # Xmalig
                                    ab.n_used += 1
                                if any(k.category == 1 for k in keys):  # SuperN
                                    ab.last_used = (lobby.turntime // 5 - (not is_my_turn(lobby, sp))) * 5 \
                                        if sp.stats.atk_eingesetzt == (False, False) else (lobby.turntime // 5 + (
                                        not is_my_turn(lobby, sp))) * 5
                            verraten(lobby, atk.owner)
                        case "Wand":
                            monster(lobby, atk.owner, 0, 50, True)
                        case "Wut":
                            dmg_mod(atk.owner, 20)
                        case "Zauberkunstück - Teil 1/3" | "Zauberkunstück - Teil 2/3" | "Zauberkunstück - Teil 3/3":
                            await add_secret_to_secrets(lobby, atk.owner, all_geheimnisse[atk.attacke.extra_info])
                        case "Zaubertrick":
                            await cst_rnd_secrt(lobby, atk.owner)
                        case "Zellteilung" | "Zellteilung (WIP)":
                            await completed_cell_division(lobby, atk)
                        case "Event - Zellteilung":
                            completed_summon_twins(lobby, atk)
                        case "Zwei Wünsche":
                            konter(lobby, atk.t_stk)
                        case "Über dem Horizont":
                            erhalte_leben(atk.t_1, 120)
                        case "Doppelter Spott":
                            if atk.t_1.spieler_id != atk.owner.spieler_id:
                                atk.t_1.stats.spott = 1
                            if atk.t_1 != atk.t_2:
                                if atk.t_2.spieler_id != atk.owner.spieler_id:
                                    atk.t_2.stats.spott = 1
                        case "Einen Schritt voraus":
                            if is_konter_attacke(lobby.stack.attacken[atk.t_stk].attacke):
                                konter(lobby, atk.t_stk)
                        case "Geschwindigkeitstraining":
                            add_key(Schnell, atk.t_atk)
                        case "Grüne Karte":
                            lobby.n_gelbe_Karte = max(0, lobby.n_gelbe_Karte - 1)
                        case "Gutes Auge":
                            for _ in range(2):
                                l = atk.t_1.stats.geheimnisse
                                if l:
                                    g = random.choice(l)
                                    await add_secret_to_secrets(lobby, atk.owner, g)
                                    l.remove(g)
                        case "Neu geboren":
                            lobby.clients[atk.owner.spieler_id - 1].spieler.stats.leben = 500
                            lobby.clients[atk.owner.spieler_id - 1].spieler.stats.maxLeben = 500
                        case "Ruhe":
                            lobby.atkmod -= 30
                            lobby.healmod -= 30
                        case "Sandsturm":
                            await all_damage(lobby, 50, atk)
                        case "Schuss und Schlag" | "Schuss und Schlag (WIP)":
                            await completed_split_strike(lobby, atk)
                        case "Wieder normal":
                            if Passiv in atk.t_atk.x_keywords or Passiv in atk.t_atk.attacke.keywords:
                                attacke_zerstören(atk.t_1, atk.t_atk)
                        case "Schaden":
                            await damage(lobby, int(atk.attacke.text.split(" ")[0]), atk)
                        case "Event - erhalte Schnell":
                            add_key(Schnell, atk.t_atk)
                        case "Event - entferne Schnell":
                            remove_key(Schnell, atk.t_atk)
                        case 'Event - Effekt von "Schneller" abgelaufen':
                            remove_key(Schnell, atk.t_atk)
                            remove_key(kein_Schaden, atk.t_atk)
                        case "Event - entferne Wut":
                            add_wut(atk.owner, -10)
                        case geheimnis1.name | geheimnis2.name:
                            await damage(lobby, 100, atk)
                        case geheimnis3.name | geheimnis4.name:
                            heilen(lobby, atk, 100)
                        case geheimnis5.name | geheimnis6.name:
                            monster(lobby, atk.owner, 50, 50)
                        case geheimnis10.name:
                            await damage(lobby, 0, atk)
                        case geheimnis8.name:
                            await cst_rnd_secrt(lobby, atk.owner)
                        case Zyklus_des_Lebens_trigger.name:
                            resurrect(lobby, atk.owner, False)
                        case "Attacke für zwei Züge nicht einsetzbar":
                            if atk.t_1.spieler_id != atk.owner.spieler_id:
                                    keys = set(atk.t_atk.attacke.keywords) | set(atk.t_atk.x_keywords)
                                    eingesetzt = atk.t_1.stats.atk_eingesetzt
                                    time = lobby.turntime
                                    imt = is_my_turn(lobby, atk.t_1)
                                    if Extra in keys:
                                        const = (time - atk.t_atk.last_used) // 5
                                        if imt:
                                            if const > 0:
                                                atk.t_atk.last_used = (time // 5 + 2) * 5
                                            else:
                                                atk.t_atk.last_used = (time // 5 + 4) * 5
                                        else:
                                            if const > 1:
                                                atk.t_atk.last_used = (time // 5 + 1) * 5
                                            elif const > -1:
                                                atk.t_atk.last_used = (time // 5 + 3) * 5
                                            else:
                                                atk.t_atk.last_used = (time // 5 + 5) * 5
                                    else:
                                        match eingesetzt:
                                            case (False, False):
                                                atk.t_atk.last_used = (time // 5 + 2 - (not imt)) * 5
                                            case (True, False):
                                                atk.t_atk.last_used = (time // 5 + 4 - (not imt)) * 5
                                            case (True, True):
                                                atk.t_atk.last_used = (time // 5 + 5) * 5
                                    atk.t_atk.watch_lock_stamp = atk.t_atk.last_used
                if counter > 0:
                    counter -= 1
                else:
                    break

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
