# Time trial- och raceloggen 2026-11-01 (version u) och onskemalen: setupforslag i garaget
# och vad skadorna gor med bilen.
import unittest
from unittest import mock

import paketbyggare as P
from telemetri import Telemetri
from tests.hjalp import BANK, SystemTest
from tests.test_logg_1030 import fran

TT = 18
SETUP = dict(framvinge=28, bakvinge=25, diff_pa=60, diff_av=50, fram_arb=10, bak_arb=8,
             bak_fjader=20, bromstryck=100, bias=56)


class Hjalp(SystemTest):
    def fraga(self, text, sek=6, **kw):
        fore = len(self.s.radio.spelat)
        self.s.sag(text)
        self.s.kor(sek, **kw)
        return [x["text"] for x in self.s.radio.spelat[fore:] if x["fran_forare"]]


class TimeTrial(Hjalp):
    def test_inget_slitage_i_time_trial(self):
        # Loggen: "Softs, 3 laps old, 0 percent worn." och "Tyres are at 0 percent"
        self.starta(sessionstyp=TT, slitage=(0, 0, 0, 0), dacktyp=16)
        svar = self.fraga("check tires", sessionstyp=TT, slitage=(0, 0, 0, 0), dacktyp=16)
        self.assertEqual(len(svar), 1, svar)
        self.assertNotIn("percent", svar[0])
        self.assertTrue(fran(svar, "svar_dacktemp"), svar)
        self.s.kor(200, sessionstyp=TT, slitage=(0, 0, 0, 0), dacktyp=16)
        self.assertFalse([x for x in self.s.radio.texter() if "worn" in x],
                         self.s.radio.texter())

    def test_setupforslag_med_dina_varden(self):
        # Version aj: i garaget (siffror), en andring i taget
        self.starta(sessionstyp=TT, setup=SETUP)
        self.s.kor(1, prata=False, forarstatus=0, fart=0, sessionstyp=TT, setup=SETUP)
        svar = self.fraga("understeer mid corner", sessionstyp=TT, setup=SETUP, forarstatus=0,
                          fart=0)
        self.assertTrue(fran(svar, "setup_intro"), svar)
        # version an: minsta ingreppet forst (krangningshammaren fram), sedan framvingen
        self.assertIn("10 to 8", svar[0])
        self.assertNotIn("28 to 30", svar[0])               # bara en andring
        svar = self.fraga("understeer on exit", sessionstyp=TT, setup=SETUP, forarstatus=0,
                          fart=0)
        self.assertIn("60 to 55", svar[0])                  # diff pa gas

    def test_setupforslag_utan_setupdata(self):
        self.starta(sessionstyp=TT)
        svar = self.fraga("oversteer mid corner", sessionstyp=TT)
        self.assertTrue([x for x in svar
                         if any(m in x for m in BANK.mallar["setup_bak_arb_ner_utan"])], svar)
        # version an: krangningshammaren bak forst, bakvingen som andra steg

    def test_vid_gransen_hoppas_andringen_over(self):
        setup = dict(SETUP, framvinge=50)
        self.starta(sessionstyp=TT, setup=setup)
        self.s.kor(1, prata=False, forarstatus=0, fart=0, sessionstyp=TT, setup=setup)
        svar = self.fraga("understeer mid corner", sessionstyp=TT, setup=setup, forarstatus=0,
                          fart=0)                       # version aj: siffror i garaget
        self.assertNotIn("Front wing up", svar[0])
        self.assertIn("10 to 8", svar[0])

    def test_skadan_forklarar_understyrningen(self):
        self.starta(sessionstyp=TT, setup=SETUP, delar={"front left wing": 61})
        svar = self.fraga("understeer on entry", sessionstyp=TT, setup=SETUP,
                          delar={"front left wing": 61})
        self.assertIn("61", svar[0])
        self.assertTrue(any(m in svar[0] for m in BANK.mallar["balans_skada"]), svar)

    def test_racet_ger_fortfarande_racerad(self):
        self.starta(setup=SETUP)
        svar = self.fraga("understeer on exit", setup=SETUP)
        self.assertIn(svar[0], BANK.mallar["balans_under_ut"])

    def test_setup_loggas_en_gang(self):
        t = Telemetri()
        with mock.patch("builtins.print") as p:
            t.hantera(P.setup(1.0, 1, framvinge=28))
            t.hantera(P.setup(1.5, 2, framvinge=28))
            t.hantera(P.setup(2.0, 3, framvinge=30))
        rader = [" ".join(str(a) for a in c.args) for c in p.call_args_list]
        setup = [r for r in rader if "[setup]" in r]
        self.assertEqual(len(setup), 2, rader)
        self.assertIn("28/25", setup[0])
        self.assertIn("framvinge 28 -> 30", setup[1])     # version ao: bara andringen


class Skador(Hjalp):
    def test_skadesvaret_sager_vad_skadan_gor(self):
        # Loggen: "71 percent damage to the floor. Front left wing is at 61 percent damage."
        self.starta(delar={"floor": 71, "front left wing": 61})
        svar = self.fraga("how's the car", delar={"floor": 71, "front left wing": 61})
        effekter = BANK.mallar["skada_effekt_golv"] + BANK.mallar.get("skada_effekt_golv_stor", [])
        self.assertTrue(any(m in svar[0] for m in effekter), svar)   # 71 %: stor (punkt 168)

    def test_liten_skada_ingen_effekt(self):
        self.starta(delar={"sidepod": 6})
        svar = self.fraga("any damage", delar={"sidepod": 6})
        self.assertFalse(any(m in svar[0] for m in BANK.mallar["skada_effekt_sidokapa"]), svar)

    def test_skadeanropet_namner_delen_och_effekten(self):
        self.starta(delar={"front right wing": 0})
        self.s.kor(1)
        self.s.kor(8, delar={"front right wing": 30})
        t = [x for x in self.s.radio.texter() if "front right wing" in x.lower()]   # aj
        self.assertTrue(t, self.s.radio.texter())
        self.assertTrue(any(m in t[0] for m in BANK.mallar["skada_effekt_framvinge"]), t)


class IngetGrepp(Hjalp):
    def test_no_grip_med_skada(self):
        self.starta(delar={"front left wing": 61})
        svar = self.fraga("no grip", delar={"front left wing": 61})
        self.assertIn("61", svar[0])
        effekter = (BANK.mallar["skada_effekt_framvinge"]
                    + BANK.mallar.get("skada_effekt_framvinge_stor", []))
        self.assertTrue(any(m in svar[0] for m in effekter), svar)   # 61 %: stor (punkt 168)

    def test_no_grip_med_kalla_dack(self):
        self.starta(dackalder=5)
        self.s.kor(30, dackalder=5, innertemp=(85, 85, 70, 72))
        svar = self.fraga("no grip", dackalder=5, innertemp=(85, 85, 70, 72))
        self.assertTrue(fran(svar, "dalig_kalla"), svar)
        self.assertIn("ronts", svar[0])                 # version aj: utan temperatur

    def test_feels_bad_utan_forklaring_fragar_sedan_rad(self):
        # Loggen: "the car feels bad" -> "Understood, noted."
        self.starta()
        svar = self.fraga("the car feels bad")
        self.assertIn(svar[0], BANK.mallar["fraga_vad"])
        svar = self.fraga("understeer on exit")
        self.assertIn(svar[0], BANK.mallar["balans_under_ut"])


class JaOchNej(Hjalp):
    def vingfraga(self):
        b = BANK
        self.s.samtal.vanta_svar("fraga_vinge", {"ja": lambda: "Box this lap.",
                                                 "nej": lambda: b.mall("svar_stanna_ute")})

    def test_no_i_want_to_box_ar_otydligt(self):
        # Loggen: 'no i want to box' -> nej, "Understood, staying out."
        self.starta()
        self.vingfraga()
        svar = self.fraga("no i want to box")
        self.assertIn(svar[0], BANK.mallar["svar_otydlig"])
        self.assertFalse([b for b in self.s.samtal.beslut if "fraga_vinge" in b[2]])

    def test_no_box_ar_ett_nej(self):
        self.starta()
        self.vingfraga()
        svar = self.fraga("no box")
        self.assertIn(svar[0], BANK.mallar["svar_stanna_ute"])


if __name__ == "__main__":
    unittest.main()


# ------------------------------------------------------------------ Basta tiden (time trial)
from historik import Historik   # noqa: E402
from tests.hjalp import JAG     # noqa: E402


def varv(nr, tid, ogiltig=False):
    return {"nr": nr, "tid": tid, "ogiltig": ogiltig, "pit": False, "sc": False, "pos": 1,
            "slitage": 0, "dacktyp": 16, "dackalder": 3, "bransle": 1.0, "fram": None,
            "bak": None, "stopp": 0, "sessionstid": 0}


class BastaTiden(Hjalp):
    def test_spelet_ratar_programmets_ogiltiga_varv(self):
        # Loggen: "Last lap 1 11.7" och sedan "Your best is 1 12.0" (personbasta 1:11.689)
        h = Historik()
        for v in (varv(11, 72.004), varv(12, 75.2), varv(13, 71.689, ogiltig=True)):
            h.lagg_till(v)
        self.assertAlmostEqual(h.basta(), 72.004)
        with mock.patch("builtins.print"):
            h.spelets_giltighet({11: (72004, True), 12: (75200, True), 13: (71689, True)})
        self.assertAlmostEqual(h.basta(), 71.689)

    def test_annan_tid_andrar_inget(self):
        h = Historik()
        h.lagg_till(varv(13, 71.689, ogiltig=True))
        h.spelets_giltighet({13: (71900, True)})
        self.assertTrue(h.varv[0]["ogiltig"])

    def test_spelarens_historik_skickar_giltigheten(self):
        t = Telemetri()
        t.hantera(P.lap(1.0, 1, [P.bil(pos=1, varv=3)] + [None] * 23))
        t.hamta_handelser()
        t.hantera(P.historik(1.5, 2, 0, [(72004, (24000, 24000, 24004), 0x0F),
                                         (71689, (23900, 23900, 23889), 0x0F)]))
        h = dict(t.hamta_handelser()).get("varv_giltighet")
        self.assertEqual(h, {1: (72004, True), 2: (71689, True)})

    def test_time_trial_sager_spelets_basta_och_pb(self):
        self.starta(sessionstyp=TT, tt=(72004, 71689))
        self.s.h.lagg_till(varv(14, 76.0))
        svar = self.fraga("last lap time", sessionstyp=TT, tt=(72004, 71689))
        self.assertIn("1 12.004", svar[0]); self.assertIn("1 11.689", svar[0])

    def test_nytt_personbasta_sags(self):
        self.starta(sessionstyp=TT, tt=(72004, 71900))
        self.s.kor(3, sessionstyp=TT, tt=(71689, 71689))
        rad = fran(self.s.radio.texter(), "tt_nytt_pb_kort")      # version aj: i ord
        self.assertEqual(len(rad), 1, self.s.radio.texter())
        self.assertIn("two tenths", rad[0]); self.assertNotIn("1 11.689", rad[0])
        self.assertFalse(fran(self.s.radio.texter(), "tt_nytt_sessionsbasta_kort"))

    def test_sessionsbasta_utan_pb(self):
        self.starta(sessionstyp=TT, tt=(73000, 71689))
        self.s.kor(7, sessionstyp=TT, tt=(72500, 71689))   # version ak: vantar 4 s pa PB
        rad = fran(self.s.radio.texter(), "tt_nytt_sessionsbasta_kort")   # version aj
        self.assertTrue(rad, self.s.radio.texter())
        self.assertIn("five tenths", rad[0])
