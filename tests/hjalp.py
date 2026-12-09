# Hjalpmedel for testerna: falsk klocka, testradio utan ljud och ett komplett system.

import os
import random
import shutil
import sys
import tempfile
import unittest
from unittest import mock

MAPP = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if MAPP not in sys.path:
    sys.path.insert(0, MAPP)

import installningar as I              # noqa: E402
import shutil                           # noqa: E402
import tempfile                         # noqa: E402
I.MINNE = tempfile.mkdtemp(prefix="re_minne_")   # testerna skriver aldrig i din minnesmapp
import paketbyggare as P               # noqa: E402
from historik import Historik          # noqa: E402
from race_engineer import Motor        # noqa: E402
from radio import Radio                # noqa: E402
from radioplan import Radioplan        # noqa: E402
from rapporter import Rapporter        # noqa: E402
from replikbank import Replikbank      # noqa: E402
from samtal import Samtal              # noqa: E402
from telemetri import Telemetri        # noqa: E402

BANK = Replikbank(os.path.join(MAPP, "replikbank.xlsx"))
JAG = 3
# Straffalten i lage (spelarens bil). andras_straff: {bilindex: m_penalties} for andra bilar.
STRAFF_FALT = ("straff_sek", "varningar", "cc_varningar", "dt", "sg", "avtjana",
               "depa_aktiv", "depa_ms", "stopp_ms")


def bil_pa_plats(pos, jag_pos):
    """Bilindex pa placering pos med System:s ordning (spelaren pa jag_pos)."""
    ordning = [i for i in range(22) if i != JAG]
    ordning.insert(jag_pos - 1, JAG)
    return ordning[pos - 1]


def ar_malgang(text, pos):
    """True om text ar en malgangsreplik for placeringen pos."""
    for kod in ("malgang_vinst", "malgang_podium", "malgang_poang", "malgang_utanfor", "malgang"):
        for m in BANK.mallar.get(kod, []):
            if text.startswith(m.format(pos=pos)[:20]):
                return True
    return False


class Klocka:
    def __init__(self, t=1_000_000.0):
        self.t = t

    def __call__(self):
        return self.t

    def fram(self, s):
        self.t += s


class TestRadio(Radio):
    """Riktig kologik, men syntes och uppspelning flyttar bara den falska klockan."""

    def __init__(self, klocka, syntes_tid=0.3):
        self._tmp = tempfile.mkdtemp()
        super().__init__(self._tmp, None, 1.0, True, 2.0, 1, "cache", klocka=klocka,
                         starta=False)
        self.k = klocka
        self.syntes_tid = syntes_tid
        self.blockerad = False
        self.spelat = []           # dict: start, prio, text, giltig_till, fran_forare, hel
        self.under_syntes = []     # funktioner som kors (en gang) medan rosten raknas fram
        self.under_uppspelning = []

    def stada(self):
        shutil.rmtree(self._tmp, ignore_errors=True)

    def _visa(self, m):
        self.spelat.append({"start": self.k(), "prio": m.prio, "text": m.text,
                            "giltig_till": m.giltig_till, "fran_forare": m.fran_forare,
                            "skapad": m.skapad, "hel": None,
                            "stamning": getattr(m, "stamning", None),
                            "jubel": getattr(m, "jubel", 0.0),
                            "roll": getattr(m, "roll", None)})

    def _skapa_ljud(self, text, stamning=None, jubel=0.0, roll=None):
        self.k.fram(self.syntes_tid)
        while self.under_syntes:
            self.under_syntes.pop(0)()
        return "x.wav", 0.5 + 0.06 * len(text)

    def _spela(self, fil):
        pass

    def _stoppa_ljud(self):
        pass

    def _vanta(self, sek):
        self.k.fram(sek / 2)
        while self.under_uppspelning:
            self.under_uppspelning.pop(0)()
        if self._avbryt.is_set():
            self.spelat[-1]["hel"] = False
            return False
        self.k.fram(sek / 2)
        self.spelat[-1]["hel"] = True
        return True

    def tom(self, max_steg=50):
        """Spela allt som ar redo just nu."""
        for _ in range(max_steg):
            m = self.steg()
            self.kor_aterkopplingar()
            if m is None:
                return
        raise AssertionError("radion slutade aldrig prata")

    def texter(self):
        return [s["text"] for s in self.spelat]


class System:
    """Hela ingenjoren utom natverk, mikrofon och ljudkort."""

    def __init__(self, klocka, inst=I):
        self.k = klocka
        self.radio = TestRadio(klocka)
        from radio import stamning_av                       # version ak
        self.radio.stamning_for = lambda text: stamning_av(BANK.koder_i(text))
        self.t, self.h = Telemetri(), Historik()
        self.rapp = Rapporter(self.t, self.h, BANK)
        self.samtal = Samtal(self.t, self.h, BANK, self.rapp, self.radio, 5)
        self.plan = Radioplan(self.t, self.h, BANK, self.rapp, self.radio, self.samtal, inst)
        self.motor = Motor(self.t, self.h, self.rapp, self.radio, self.samtal, self.plan)
        self.st = 100.0
        self.frame = 0
        self.lage = dict(varv=5, distans=1000.0, pos=4, sista_ms=92000, fram_ms=1500,
                         bak_ms=900, ledare_ms=12000, pit=0, resultat=2, vader=0,
                         bantemp=31, lufttemp=22, sessionstyp=15, varv_totalt=20, sc=0,
                         prognos=((0, 0, 0), (10, 0, 0), (20, 1, 0)), pit_fonster=(12, 15, 9),
                         dacktyp=17, dackalder=4, bransle=0.8, slitage=(20, 21, 19, 18),
                         delar={}, fart=250, namn=True, uid=123456789)

    def paketomgang(self, med_session=True, **andra):
        """Skickar en full uppsattning paket for nuvarande lage."""
        self.lage.update(andra)
        L, st, f = self.lage, self.st, self.frame
        bilar = [None] * 24
        pos_lista = [i for i in range(22) if i != JAG]
        pos_lista.insert(L["pos"] - 1, JAG)
        for p, i in enumerate(pos_lista):
            pos = p + 1
            if i == JAG:
                bilar[i] = P.bil(pos=pos, varv=L["varv"], distans=L["distans"],
                                 sista_ms=L["sista_ms"], fram_ms=L["fram_ms"] if pos > 1 else 0,
                                 ledare_ms=L["ledare_ms"] if pos > 1 else 0, pit=L["pit"],
                                 resultat=L["resultat"], grid=L.get("grid"),
                                 ogiltig=L.get("ogiltig", 0),
                                 forarstatus=L.get("forarstatus", 4),
                                 **{k: L.get(k, 0) for k in STRAFF_FALT})
                bilar[i].update({k: L[k] for k in ("varvtid_ms", "sektor", "s1_ms", "s2_ms")
                                 if k in L})
            else:
                bilar[i] = P.bil(pos=pos, varv=L.get("andras_varv", {}).get(i, L["varv"]),
                                 distans=L.get("andras_distans", {}).get(i, L["distans"]),
                                 sista_ms=L.get("andras_sista_ms", {}).get(i, 93000),
                                 fram_ms=L.get("andras_fram_ms", {}).get(
                                     i, L["bak_ms"] if pos == L["pos"] + 1 else 1000), straff_sek=L.get("andras_straff", {}).get(i, 0),
                                 pit=L.get("andras_pit", {}).get(i, 0),
                                 stopp=L.get("andras_stopp", {}).get(i, 0),
                                 resultat=L.get("andras_resultat", {}).get(i, 2))
        u = [P.lap(st, f, bilar, JAG, L["uid"]),
             P.tele(st, f, L["fart"], JAG, L["uid"], ytor=L.get("ytor", (0, 0, 0, 0)),
                    innertemp=L.get("innertemp", (95, 95, 95, 95)),
                    yttemp=L.get("yttemp", (95, 95, 95, 95)),
                    bromstemp=L.get("bromstemp", (500, 500, 500, 500))),
             P.status(st, f, JAG, L["uid"], L["bransle"], L["dacktyp"], L["dackalder"],
                      fia=L.get("fia", 0), bromsbalans=L.get("bromsbalans", 56),
                      andras_dack=L.get("andras_dack"), **L.get("ers", {})),
             P.skada(st, f, L["slitage"], L["delar"], spelare=JAG, uid=L["uid"],
                     dackskada=L.get("dackskada", (0, 0, 0, 0)),
                     blasor=L.get("blasor", (0, 0, 0, 0)), ers_fel=L.get("ers_fel", 0))]
        if L.get("overtake") is not None:     # (tillganglig, aktiv, avstand, {bil: aktiv})
            ot, oa, avst, andra = L["overtake"]
            u.append(P.tele2(st, f, JAG, ot, oa, L["uid"], avst, andra))
        if L.get("tt") is not None:
            u.append(P.tidskorning(st, f, *L["tt"], spelare=JAG, uid=L["uid"],
                                   pb_sektorer=L.get("tt_sektorer", (0, 0, 0))))
        if L.get("setup") is not None:
            u.append(P.setup(st, f, JAG, L["uid"], **L["setup"]))
        if med_session:
            u.append(P.session(st, f, JAG, L["uid"], L["vader"], L["bantemp"], L["lufttemp"],
                               L["varv_totalt"], 5000, L["sessionstyp"], 1800, L["sc"],
                               L["prognos"], L["pit_fonster"], bana=L.get("bana", 11)))
            if L["namn"]:
                u.append(P.deltagare(st, f, ["NORRIS", "PIASTRI", "VERSTAPPEN", "Player",
                                             "LECLERC", "HAMILTON", "RUSSELL"] + ["X"] * 15,
                                     JAG, L["uid"], team=L.get("team")))
        for p in u:
            self.motor.paket(p)

    def skicka(self, *paket):
        for p in paket:
            self.motor.paket(p)

    def kor(self, sek, steg=0.25, prata=True, **andra):
        """Kor 'sek' sekunder: paket, tick och radio. Radion flyttar klockan nar den pratar."""
        self.lage.update(andra)
        slut = self.k() + sek
        n = 0
        while self.k() < slut:
            fore = self.k()
            self.paketomgang(med_session=(n % 2 == 0))
            self.motor.tick(self.k())
            if prata:
                m = self.radio.steg()
                self.radio.kor_aterkopplingar()
                if m is None:
                    self.k.fram(steg)
            else:
                self.k.fram(steg)
            self.st += self.k() - fore
            self.frame += 1
            n += 1

    def sag(self, text, sakerhet=0.95, sek=1.5, okanda=0):
        """Som om du hallit PTT och sagt text."""
        self.radio.ptt_tryck()
        self.k.fram(sek)
        self.radio.ptt_slapp()
        self.motor.inkommande.put((text, sakerhet, sek, okanda))
        self.motor.lyssna_av()

    def stada(self):
        self.radio.stada()


class SystemTest(unittest.TestCase):
    """Bas for tester som behover hela systemet med falsk klocka."""

    def setUp(self):
        random.seed(int(os.environ.get("RE_SEED", "7")))
        shutil.rmtree(I.MINNE, ignore_errors=True)    # varje test borjar utan minne
        self.k = Klocka()
        self._patch = mock.patch("time.time", self.k)
        self._patch.start()
        self.s = System(self.k)
        self._tyst = mock.patch("builtins.print")
        self._tyst.start()

    def tearDown(self):
        self._tyst.stop()
        self._patch.stop()
        self.s.stada()

    def starta(self, sek=3, **lage):
        """Kom igang: aktiv korning, ingen radio an."""
        self.s.kor(sek, prata=False, **lage)
        self.assertTrue(self.s.motor.aktiv, "systemet blev inte aktivt")
        self.s.radio.tysta()
        self.s.radio.kor_aterkopplingar()
        self.s.radio.spelat.clear()


def spelets_varv(system, varv):
    """Skickar spelets Session History for dina avslutade varv: {nr: (ms, giltigt)}."""
    n = max(varv)
    rader = []
    for nr in range(1, n + 1):
        ms, giltigt = varv.get(nr, (90000, True))
        rader.append((ms, (ms // 3, ms // 3, ms - 2 * (ms // 3)), 0x0F if giltigt else 0))
    system.skicka(P.historik(system.st, system.frame, JAG, rader, spelare=JAG))
