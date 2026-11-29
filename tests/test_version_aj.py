# Version aj: loggen 2026-11-12 (time trial 19:38, race 20:09, time trial 20:31).
# Felen bekraftades med de har testerna mot version ai innan de rattades.
import random
import re
import unittest
from unittest import mock

import paketbyggare as P
from replikbank import Replikbank
from telemetri import Telemetri
from tests.hjalp import BANK, JAG, MAPP, Klocka, TestRadio, spelets_varv
from tests.test_logg_1030 import fran
from tests.test_version_z import Hjalp

TT = 18
TT_LAGE = dict(sessionstyp=TT, slitage=(0, 0, 0, 0), tt=(70233, 70080),
               tt_sektorer=(23000, 26000, 21080))
SETUP = {"framvinge": 50, "bakvinge": 27, "diff_pa": 95, "diff_av": 50, "fram_arb": 17,
         "bak_arb": 16, "fram_fjader": 38, "bak_fjader": 14, "bias": 56, "bromstryck": 100}
SIFFRA = re.compile(r"\d")


def tt(**kw):
    return dict(TT_LAGE, setup=dict(SETUP), **kw)


# ---------- 1 och 13: omstart av varvet ----------
class Omstart(Hjalp):
    def test_omstart_ger_inget_fel(self):
        # 19:48:50 och 30 ganger till: NameError: name 'data' is not defined
        self.starta(**TT_LAGE)
        self.s.plan.tavling.struket_varv[9] = 1
        self.s.motor._handelse("varv_omstart", 9)          # utan skyddet: felet syns
        self.assertNotIn(9, self.s.plan.tavling.struket_varv)

    def test_spelets_flagga_dröjer_kvar_efter_omstart(self):
        # 21:24:01 omstart direkt efter track limits, 21:25 \"spelet sager giltigt,
        # programmet hade ogiltigt\": spelets flagga lag kvar en stund efter omstarten.
        self.starta(varv=9, varvtid_ms=15000, forarstatus=1, **TT_LAGE)
        self.s.kor(2, prata=False, varv=9, varvtid_ms=17000, ogiltig=1, forarstatus=1, **TT_LAGE)
        self.s.kor(0.5, prata=False, varv=9, varvtid_ms=300, ogiltig=1, forarstatus=1,
                   **TT_LAGE)                                  # omstart, flaggan kvar
        self.s.kor(2, prata=False, varv=9, varvtid_ms=2300, ogiltig=0, forarstatus=1, **TT_LAGE)
        self.s.st += 90
        self.s.kor(0.5, prata=False, varv=10, varvtid_ms=100, sista_ms=71883, forarstatus=1,
                   **TT_LAGE)
        self.assertFalse(self.s.h.varv[-1]["ogiltig"], self.s.h.varv[-1])


# ---------- 6: setupraden i loggen ----------
class SetupLogg(unittest.TestCase):
    def test_bromstryck_ensamt_syns_i_loggen(self):
        # 21:16: bromstrycket andrades till 95 men ingen [setup]-rad skrevs
        t = Telemetri()
        t.spelare = JAG
        with mock.patch("builtins.print") as p:
            t.hantera(P.setup(10.0, 1, JAG, bromstryck=100))
            t.hantera(P.setup(11.0, 2, JAG, bromstryck=95))
            t.hantera(P.setup(12.0, 3, JAG, bromstryck=95, bak_fjader=12))
        rader = [c.args[0] for c in p.call_args_list if "[setup]" in str(c.args[0])]
        self.assertEqual(len(rader), 3, rader)
        self.assertIn("bromstryck 100 -> 95", rader[1])     # version ao: bara andringen


# ---------- 15: upprepningar ----------
class Upprepning(unittest.TestCase):
    def test_valet_gar_inte_i_fast_ordning(self):
        # 32 uppmuntringar, bara 9 olika, i exakt samma ordning varje gang
        random.seed(3)
        bank = Replikbank.__new__(Replikbank)
        bank._nyligen = {}
        alla = [f"rad {i}" for i in range(8)]
        val = [bank._valj("x", alla) for _ in range(32)]
        omgangar = [tuple(val[i:i + 8]) for i in range(0, 32, 8)]
        self.assertGreater(len(set(omgangar)), 1, omgangar)
        for i in range(len(val) - 2):
            self.assertEqual(len(set(val[i:i + 3])), 3, val)   # aldrig samma inom tre

    def test_manga_uppmuntringar(self):
        self.assertGreaterEqual(len(set(BANK.mallar["uppmuntran"])), 40)

    def test_uppmuntran_utan_siffror(self):
        self.assertFalse([t for t in BANK.mallar["uppmuntran"] if SIFFRA.search(t)])

    def test_upprepningslistan(self):
        from race_engineer import upprepningar
        k = Klocka()
        r = TestRadio(k)
        for text in ["A.", "B.", "A.", "C.", "A.", "B.", "B.", "A."]:
            r.sag(text, 2)
            r.tom()
        rader = upprepningar(r, minst=3)
        r.stada()
        self.assertEqual(rader[0], "  [upprepning] 4x 'A.'")
        self.assertEqual(rader[1], "  [upprepning] 3x 'B.'")
        self.assertEqual(len(rader), 2)


# ---------- 5: box ----------
VINGE = {"front right wing": 100}


class Box(Hjalp):
    def starta(self, **kw):
        super().starta(delar=VINGE, **kw)     # som i racet: framvingen var borta

    def test_i_have_to_box(self):
        # 20:11:31 'i have to box' (1.00) -> "Didn't catch that. Say again?"
        self.starta()
        svar = self.fraga("i have to box", sakerhet=1.0)
        self.assertFalse(fran(svar, "svar_otydlig"), svar)
        self.assertEqual(self.s.samtal.box_varv, 5)

    def test_box_box_box(self):
        # 20:11:39 'box box box box box box box box' (1.00)
        self.starta()
        self.fraga("box box box box box box box box", sakerhet=1.0)
        self.assertEqual(self.s.samtal.box_varv, 5)

    def test_otydlig_box_far_en_bekraftelsefraga(self):
        # 20:11:22 'me box' (1.00) och 20:11:07 'the damage to box' (0.74)
        for text, sak in (("me box", 1.0), ("the damage to box", 0.74)):
            with self.subTest(text=text):
                self.setUp()
                self.starta()
                svar = self.fraga(text, sakerhet=sak)
                self.assertTrue(fran(svar, "fraga_box_bekrafta"), svar)
                self.assertIsNone(self.s.samtal.box_varv)
                self.fraga("yes")
                self.assertEqual(self.s.samtal.box_varv, 5)
                self.tearDown()

    def test_nej_pa_bekraftelsen(self):
        self.starta()
        self.fraga("me box", sakerhet=1.0)
        self.fraga("no")
        self.assertIsNone(self.s.samtal.box_varv)


# ---------- 2: grip ----------
class Grepp(Hjalp):
    def test_need_more_grip(self):
        # 19:59:44 'need more grip' -> okand, 20:00:00 'i many more grip on the car' -> okand
        for text in ("need more grip", "more grip on it", "i need more grip on the car",
                     "grip"):
            with self.subTest(text=text):
                self.setUp()
                self.starta(**TT_LAGE)
                svar = self.fraga(text, **TT_LAGE)
                self.assertTrue(fran(svar, "fraga_fram_bak"), svar)
                self.tearDown()

    def test_rear_ger_oversteer(self):
        self.starta(**TT_LAGE)
        self.fraga("need more grip", **TT_LAGE)
        svar = self.fraga("the rear", **TT_LAGE)
        self.assertTrue(fran(svar, "fraga_in_ut"), svar)
        with mock.patch.object(self.s.plan.dack, "balans", return_value="Advice.") as b:
            self.fraga("exit", **TT_LAGE)
        self.assertEqual(b.call_args[0][:2], ("over", "ut"))

    def test_grip_pa_bilfragan(self):
        # 19:55:29 "How does the car feel?" -> 'more grip on it' -> okand
        self.starta(**TT_LAGE)
        self.s.samtal.vanta_svar("fraga_bil", {"bra": lambda: "Good.",
                                               "dalig": self.s.samtal.dalig_svar},
                                 text="How's the car?")
        svar = self.fraga("more grip on it", **TT_LAGE)
        self.assertTrue(fran(svar, "fraga_fram_bak"), svar)


# ---------- 3: rattelse behaller in/ut ----------
class Rattelse(Hjalp):
    def test_understeer_not_oversteer_behaller_exit(self):
        # 19:47:21 oversteer on exit -> rad. 19:47:39 'it understeer not oversteer' ->
        # "Is that braking or traction?" fast exit redan var sagt
        lage = tt()
        self.starta(**lage)
        self.fraga("oversteer on exit", **lage)
        with mock.patch.object(self.s.plan.dack, "balans", return_value="Advice.") as b:
            svar = self.fraga("it understeer not oversteer", **lage)
        self.assertFalse(fran(svar, "fraga_in_ut"), svar)
        self.assertEqual(b.call_args[0][:2], ("under", "ut"))

    def test_ny_balans_lang_tid_efter_fragar_igen(self):
        lage = tt()
        self.starta(**lage)
        self.fraga("oversteer on exit", **lage)
        self.s.kor(120, **lage)
        svar = self.fraga("understeer", **lage)
        self.assertTrue(fran(svar, "fraga_in_ut"), svar)


# ---------- 4 och 14: en andring i taget, siffror i garaget ----------
class EnAndring(Hjalp):
    def garaget(self, **lage):
        self.s.kor(1, prata=False, forarstatus=0, fart=0, **lage)
        self.assertFalse(self.s.motor.aktiv)

    def test_ett_rad_i_taget(self):
        # 19:47:21 "Soften the rear suspension, 14 to 12. Rear wing up, 27 to 29.
        # Change one thing at a time" - tva andringar och "en i taget" i samma mening
        lage = tt()
        self.starta(**lage)
        self.garaget(**lage)
        svar = self.fraga("oversteer on exit", **lage)
        self.assertTrue(svar, svar)
        self.assertIn("14 to 12", svar[0])
        self.assertNotIn("27 to 29", svar[0])
        self.assertFalse(fran(svar, "setup_en_i_taget"), svar)

    def test_nasta_steg_nar_forsta_ar_gjord(self):
        lage = tt()
        self.starta(**lage)
        self.garaget(**lage)
        self.fraga("oversteer on exit", **lage)
        lage["setup"]["bak_fjader"] = 12                # du gjorde andringen
        self.s.kor(1, prata=False, forarstatus=0, fart=0, **lage)
        svar = self.fraga("oversteer on exit", **lage)
        self.assertIn("95 to 90", svar[0])     # version an: diffen pa gas ar steg tva

    def test_samma_steg_om_andringen_inte_gjorts(self):
        lage = tt()
        self.starta(**lage)
        self.garaget(**lage)
        self.fraga("oversteer on exit", **lage)
        svar = self.fraga("oversteer on exit", **lage)
        self.assertIn("14 to 12", svar[0])

    def test_inga_siffror_medan_du_kor(self):
        lage = tt()
        self.starta(**lage)
        svar = self.fraga("oversteer on exit", **lage)
        self.assertTrue(svar, svar)
        self.assertFalse(SIFFRA.search(svar[0]), svar)

    def test_siffrorna_kommer_i_garaget(self):
        lage = tt()
        self.starta(**lage)
        self.fraga("oversteer on exit", **lage)
        fore = len(self.s.radio.spelat)
        self.s.kor(4, forarstatus=0, fart=0, **lage)
        texter = [x["text"] for x in self.s.radio.spelat[fore:]]
        self.assertTrue([t for t in texter if "14 to 12" in t], texter)


# ---------- 10: missforstand ----------
class Missforstand(Hjalp):
    def test_spin_out_of_the_corner(self):
        # 20:59:20 'a spin wing out of the corner' -> skada -> "Car's clean, no damage."
        self.starta(**TT_LAGE)
        with mock.patch.object(self.s.plan.dack, "balans", return_value="Advice.") as b:
            svar = self.fraga("a spin wing out of the corner", **TT_LAGE)
        self.assertFalse(fran(svar, "svar_skada_ingen"), svar)
        self.assertEqual(b.call_args[0][:2], ("over", "ut"))

    def test_forstar_inte_upprepar_inte_samma_svar(self):
        # 20:59:34-20:59:55: "Car's clean, no damage." tre ganger
        self.starta(**TT_LAGE)
        forsta = self.fraga("any damage", **TT_LAGE)
        svar = self.fraga("i don't understand", **TT_LAGE)
        self.assertTrue(svar, svar)
        self.assertNotEqual(svar[0], forsta[0], svar)
        self.assertTrue(fran(svar, "svar_missforstand"), svar)
        svar2 = self.fraga("i don't understand", **TT_LAGE)
        self.assertNotEqual(svar2[0], forsta[0], svar2)


# ---------- 11: enordssvar ----------
class Enordssvar(Hjalp):
    def test_throttle_med_lag_sakerhet(self):
        # 21:19:04 "On the brakes or on the throttle?" -> 'throttle' (osaker 0.50)
        self.starta(**TT_LAGE)
        self.fraga("understeer", **TT_LAGE)
        with mock.patch.object(self.s.plan.dack, "balans", return_value="Advice.") as b:
            svar = self.fraga("throttle", sakerhet=0.50, **TT_LAGE)
        self.assertFalse(fran(svar, "svar_otydlig"), svar)
        self.assertEqual(b.call_args[0][:2], ("under", "ut"))

    def test_lag_sakerhet_utan_fraga_ar_fortfarande_otydlig(self):
        self.starta(**TT_LAGE)
        svar = self.fraga("throttle", sakerhet=0.50, **TT_LAGE)
        self.assertTrue(fran(svar, "svar_otydlig"), svar)


# ---------- 12 och 7: bilfragan och vingskadan ----------
class Kontakt(Hjalp):
    def kontakt(self, grad, bil=5):
        self.s.skicka(P.kollision(self.s.st, self.s.frame, JAG, bil, grad, spelare=JAG))

    def test_bilfragan_vantar_efter_senaste_kontakten(self):
        # 20:10:39 hard kontakt, 20:10:43 ny kontakt, 20:10:57 "How's the car feeling?"
        # (14 s efter den senaste). En latt kontakt startade inte om vantan.
        self.starta(bak_ms=2500)
        self.kontakt(2)
        self.s.kor(36, sektor=0)
        self.kontakt(0, bil=6)
        self.s.kor(14, sektor=1)
        fragor = [t for t in self.s.radio.texter() if t in BANK.mallar["fraga_bil"]]
        self.assertFalse(fragor, self.s.radio.texter())
        self.s.kor(30, sektor=2)
        fragor = [t for t in self.s.radio.texter() if t in BANK.mallar["fraga_bil"]]
        self.assertTrue(fragor, self.s.radio.texter())

    def test_egen_incident_startar_om_vantan(self):
        self.starta(bak_ms=2500)
        self.kontakt(2)
        self.s.kor(36, sektor=0)
        self.s.kor(1, ytor=(4, 4, 4, 4), fart=80)
        self.s.kor(14, sektor=1)
        fragor = [t for t in self.s.radio.texter() if t in BANK.mallar["fraga_bil"]]
        self.assertFalse(fragor, self.s.radio.texter())

    def test_kraftig_vingskada_sager_inte_manage_it(self):
        # 20:10:41 "Manage it for now. Front right wing at 100 percent."
        self.starta(bak_ms=2500)
        for _ in range(15):
            self.s.kor(1, delar={"front right wing": 0})
            self.s.kor(1, delar={"front right wing": 100})
            self.s.kor(8)
            t = " ".join(self.s.radio.texter()).lower()
            self.assertNotIn("manage it", t)
            self.assertNotIn("nurse it", t)
            self.s.plan.senast_sit.clear()
            self.s.samtal.fraga = None
            self.s.plan.vinge_fragad = 0

    def test_vingfragan_gar_fore_bilfragan(self):
        # 20:10:57 "How's the car feeling?" fast framvingen var helt borta
        self.starta(bak_ms=2500)
        s = self.s.samtal
        self.s.plan.planera_bilfraga({"bra": lambda: "Good.", "dalig": s.dalig_svar})
        with mock.patch.object(s, "far_fraga", return_value=False):
            self.s.kor(1, delar={"front right wing": 0})
            self.s.kor(1, delar={"front right wing": 100})
            self.s.kor(32, sektor=1)
        self.s.kor(10, sektor=2)
        self.assertEqual(s.fraga and s.fraga["kod"], "fraga_vinge", self.s.radio.texter())
        fragor = [t for t in self.s.radio.texter() if t in BANK.mallar["fraga_bil"]]
        self.assertFalse(fragor, self.s.radio.texter())

    def test_skadan_i_ord(self):
        self.starta(bak_ms=2500)
        self.s.kor(1, delar={"front right wing": 0})
        self.s.kor(1, delar={"front right wing": 100})
        self.s.kor(8)
        skada = [t for t in self.s.radio.texter() if "wing" in t.lower()]
        self.assertTrue(skada, self.s.radio.texter())
        self.assertNotIn("percent", skada[0])


# ---------- 9: setupjamforelsen och sektortappet ----------
class SetupJamfor(Hjalp):
    def test_jamforelsen_utan_installningar_och_en_sektor(self):
        sj = self.s.plan.setupjamfor
        self.starta(setup={"framvinge": 45, "bakvinge": 25}, **TT_LAGE)
        sj.runs = [{"setup": {"framvinge": 45, "bakvinge": 25}, "basta": [23.2, 26.1, 21.3]},
                   {"setup": {"framvinge": 45, "bakvinge": 30}, "basta": [None, None, None]}]
        self.s.t.setup = {"framvinge": 45, "bakvinge": 30}
        sj._i_garaget = False
        self.s.t.sektorer[self.s.t.spelare] = {"varv": 9, "s": (23.25, 26.6, 21.05),
                                              "giltig": True}
        with mock.patch.object(self.s.plan.dack, "i_garaget", return_value=True):
            sj.tick()
        text = sj.rad[1]
        self.assertNotIn("rear wing", text)
        self.assertNotIn("25 to 30", text)
        self.assertEqual(len(re.findall(r"sector \d", text.lower())), 1, text)

    def test_varv_med_incident_raknas_inte(self):
        # 21:20:14 "Sector 1 is 13.4 seconds slower" (varvet hade en snurr)
        sj = self.s.plan.setupjamfor
        self.starta(setup={"framvinge": 45, "bakvinge": 25}, **TT_LAGE)
        sj.runs = [{"setup": {"framvinge": 45, "bakvinge": 25}, "basta": [23.2, 26.1, 21.3]},
                   {"setup": {"framvinge": 45, "bakvinge": 30}, "basta": [None, None, None]}]
        self.s.t.setup = {"framvinge": 45, "bakvinge": 30}
        sj._i_garaget = False
        self.s.h.varv.append({"nr": 9, "tid": 84.0, "ogiltig": False, "incident": True,
                              "pit": False, "sc": False})
        self.s.t.sektorer[self.s.t.spelare] = {"varv": 9, "s": (36.6, 26.1, 21.3),
                                              "giltig": True}
        with mock.patch.object(self.s.plan.dack, "i_garaget", return_value=True):
            sj.tick()
        self.assertIsNone(sj.rad)

    def test_orimlig_skillnad_namns_inte(self):
        sj = self.s.plan.setupjamfor
        self.starta(setup={"framvinge": 45, "bakvinge": 25}, **TT_LAGE)
        sj.runs = [{"setup": {"framvinge": 45, "bakvinge": 25}, "basta": [23.2, 26.1, 21.3]},
                   {"setup": {"framvinge": 45, "bakvinge": 30}, "basta": [None, None, None]}]
        self.s.t.setup = {"framvinge": 45, "bakvinge": 30}
        sj._i_garaget = False
        self.s.t.sektorer[self.s.t.spelare] = {"varv": 9, "s": (36.6, 26.1, 21.3),
                                              "giltig": True}
        with mock.patch.object(self.s.plan.dack, "i_garaget", return_value=True):
            sj.tick()
        self.assertIsNone(sj.rad)

    def test_sektortapp_pa_varv_med_incident(self):
        # 20:44:04 "Lost 15.3 seconds in sector 2 that lap." efter "That one had a moment"
        self.starta(**TT_LAGE)
        jag = self.s.t.jag()
        self.s.h.varv.append({"nr": jag.varv - 1, "tid": 93.5, "ogiltig": False,
                              "incident": True, "pit": False, "sc": False})
        self.s.t.sektorer[self.s.t.spelare] = {
            "varv": jag.varv - 1, "s": (23.2, 41.4, 21.3), "basta": (23.2, 26.1, 21.3),
            "giltig": True, "nu": self.k(), "basta_varv": (1, 1, 1), "basta_hela": 1}
        self.assertIsNone(self.s.rapp.sektor_text(self.s.rapp.sektor_info()))


# ---------- 14: farre siffror ----------
class FarreSiffror(Hjalp):
    def test_rutinvarvtiden_utan_tider(self):
        # 20:34:38 "Lap time 1 18.6. That one won't count though ... Your personal best
        # is 1 18.236. Deleted for track limits." - tre tal i en replik
        self.s.h.varv = [{"nr": n, "tid": 78.6 + n / 10, "ogiltig": n == 4, "incident": False,
                          "pit": False, "sc": False} for n in range(2, 5)]
        self.s.t.tt_session = 78236
        with mock.patch.object(self.s.t, "ar_tidskorning", return_value=True):
            text = self.s.rapp.tempo(rutin=True)
        self.assertTrue(text)
        self.assertFalse(SIFFRA.search(text), text)

    def test_struket_sags_inte_tva_ganger(self):
        # 20:34:38 "... the lap was deleted. ... Deleted for track limits."
        for t in BANK.mallar["varv_struket_banan"]:
            self.assertNotIn("delet", t.lower())

    def test_tempo_pa_fraga_har_tiden(self):
        self.s.h.varv = [{"nr": n, "tid": 78.6 + n / 10, "ogiltig": False, "incident": False,
                          "pit": False, "sc": False} for n in range(2, 5)]
        text = self.s.rapp.tempo()
        self.assertIn("1 19.0", text)

    def test_pb_utan_hela_tiden(self):
        # 19:51:59 "New personal best! 1 30.037, 0.184 quicker than before."
        self.starta(**TT_LAGE)
        self.s.plan.tt_basta("nytt_pb", 90221, 90037)
        self.s.radio.tom()
        t = self.s.radio.texter()
        self.assertTrue(t, t)
        self.assertNotIn("30", t[0])
        self.assertIn("two tenths", t[0])

    def test_malvarvet_i_ord(self):
        # 19:58:01 "Your best sectors add up to a 1 29.650. That's 0.247 under your PB"
        self.starta(**TT_LAGE)
        c = self.s.plan.coach
        self.s.t.tt_pb = 89897
        with mock.patch.object(c, "malvarv_ms", return_value=89650):
            rutin = c.malvarv_text(None)
            fraga = c.malvarv_text(None, fraga=True)
        self.assertFalse(SIFFRA.search(rutin), rutin)
        self.assertIn("two tenths", rutin)
        self.assertIn("29.650", fraga)

    def test_avstand_avrundas_i_rutinradion(self):
        self.starta(fram_ms=2200)
        text = self.s.rapp.fram(rutin=True)
        self.assertNotIn("2.2", text)
        self.assertIn("two seconds", text)
        self.assertIn("2.2", self.s.rapp.fram())

    def test_lagesbeskedet_efter_incident(self):
        # 20:11:12 "Okay, you're P22 now, 13 down. Ocon ahead, 2.2 seconds."
        for t in BANK.mallar["efter_incident_tapp"]:
            self.assertNotIn("{n}", t)
        from rapporter import gap_rund
        self.assertEqual(gap_rund(2.2), "about two seconds")
        self.assertEqual(gap_rund(0.4), "four tenths")
        self.assertEqual(gap_rund(18.1), "about 18 seconds")

    def test_larmen_utan_temperaturer(self):
        for kod in ("dack_kall", "dack_varm", "dack_sc_kall", "garage_kalla", "bromsar_varma",
                    "balans_kalla", "balans_varma", "balans_slitna", "dalig_kalla",
                    "dalig_varma", "dalig_slitna"):
            for t in BANK.mallar[kod]:
                self.assertNotRegex(t, r"\{(temp|slitage)\}", (kod, t))


if __name__ == "__main__":
    unittest.main()
