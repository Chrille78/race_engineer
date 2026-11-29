# Fas 2 steg 3 (dack och balans) och steg 4 (rivaler), version u.
import json
import os
import unittest
from unittest import mock

from samtal import FRASER
from tests.hjalp import BANK, SystemTest
from tests.test_logg_1030 import fran

MAPP = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FL_VARM = (95, 95, 121, 96)      # BV, BH, FV, FH: vanster fram 121 C


class Hjalp(SystemTest):
    def fraga(self, text, sek=6, **kw):
        fore = len(self.s.radio.spelat)
        self.s.sag(text)
        self.s.kor(sek, **kw)
        return [x["text"] for x in self.s.radio.spelat[fore:] if x["fran_forare"]]

    def texter(self):
        return self.s.radio.texter()


# ------------------------------------------------------------------ Temperaturer
class Temperaturer(Hjalp):
    def test_varmt_dack_sags_efter_en_stund(self):
        self.starta(dackalder=5)
        self.s.kor(30, dackalder=5, innertemp=FL_VARM)
        rad = fran(self.texter(), "dack_varm")
        self.assertEqual(len(rad), 1, self.texter())
        self.assertIn("front left", rad[0].lower())
        self.assertNotIn("121", rad[0])     # version aj: inga temperaturer medan du kor

    def test_kort_topp_sags_inte(self):
        self.starta(dackalder=5)
        self.s.kor(12, dackalder=5, innertemp=FL_VARM)
        self.s.kor(30, dackalder=5, innertemp=(95, 95, 95, 95))
        self.assertFalse(fran(self.texter(), "dack_varm"), self.texter())

    def test_inte_pa_inters(self):
        self.starta(dacktyp=7, dackalder=5, vader=3)
        self.s.kor(40, dacktyp=7, dackalder=5, vader=3, innertemp=FL_VARM)
        self.assertFalse(fran(self.texter(), "dack_varm"), self.texter())

    def test_kalla_framdack(self):
        self.starta(dackalder=5)
        self.s.kor(30, dackalder=5, innertemp=(95, 95, 72, 74))
        rad = fran(self.texter(), "dack_kall")
        self.assertTrue(rad, self.texter())
        self.assertIn("fronts", rad[0].lower())
        self.assertNotIn("73", rad[0])      # version aj

    def test_inte_pa_utvarvet(self):
        self.starta(dackalder=0)
        self.s.kor(40, dackalder=0, innertemp=(70, 70, 70, 70))
        self.assertFalse(fran(self.texter(), "dack_kall"), self.texter())

    def test_kalla_dack_under_safety_car_en_gang(self):
        self.starta(dackalder=5)
        self.s.kor(60, dackalder=5, sc=1, innertemp=(70, 70, 75, 75))
        rad = fran(self.texter(), "dack_sc_kall")
        self.assertEqual(len(rad), 1, self.texter())
        self.assertFalse(fran(self.texter(), "dack_kall"), self.texter())

    def test_svar_pa_temperaturer(self):
        self.starta()
        self.s.kor(40, innertemp=(100, 100, 90, 92), bromstemp=(400, 400, 600, 600))
        svar = self.fraga("tire temps", innertemp=(100, 100, 90, 92),
                          bromstemp=(400, 400, 600, 600))
        self.assertEqual(len(svar), 1, svar)
        self.assertIn("91", svar[0]); self.assertIn("100", svar[0]); self.assertIn("600", svar[0])


# ------------------------------------------------------------------ Blasor och skador
class BlasorOchSkador(Hjalp):
    def test_blasor_en_gang_per_steg(self):
        self.starta()
        self.s.kor(20, blasor=(0, 0, 12, 0))
        self.s.kor(20, blasor=(0, 0, 14, 0))
        self.assertEqual(len(fran(self.texter(), "dack_blasor")), 1, self.texter())
        self.s.kor(20, blasor=(0, 0, 31, 0))
        rad = fran(self.texter(), "dack_blasor")
        self.assertEqual(len(rad), 2, self.texter())
        self.assertIn("front left", rad[1].lower())

    def test_dackskada_sags_direkt(self):
        self.starta()
        self.s.kor(2)
        self.s.kor(4, dackskada=(0, 45, 0, 0))
        rad = fran(self.texter(), "dack_skada")
        self.assertTrue(rad, self.texter())
        self.assertIn("rear right", rad[0].lower()); self.assertIn("45", rad[0])


# ------------------------------------------------------------------ Hur lange dacken racker
class DackKvar(Hjalp):
    def test_varv_kvar_i_dacksvaret(self):
        self.starta(slitage=(20, 21, 30, 25))
        with mock.patch.object(self.s.h, "slitage_takt", return_value=5.0):
            svar = self.fraga("how long will the tires last", slitage=(20, 21, 30, 25))
            self.assertEqual(len(svar), 1, svar)
            self.assertIn("9", svar[0])                      # (75 - 30) / 5
            svar = self.fraga("check tires", slitage=(20, 21, 30, 25))
            self.assertIn("9", svar[0])

    def test_for_tidigt_utan_takt(self):
        self.starta()
        with mock.patch.object(self.s.h, "slitage_takt", return_value=None):
            svar = self.fraga("how many laps on these tires")
        self.assertIn(svar[0], BANK.mallar["svar_dack_for_tidigt"])


# ------------------------------------------------------------------ Balans
class Balans(Hjalp):
    def test_understeer_pa_utgangen_ger_diffrad(self):
        self.starta()
        svar = self.fraga("understeer on exit")
        self.assertEqual(len(svar), 1, svar)
        self.assertIn(svar[0], BANK.mallar["balans_under_ut"])

    def test_utan_kurvdel_fragar_han(self):
        self.starta()
        svar = self.fraga("understeer")
        self.assertIn(svar[0], BANK.mallar["fraga_in_ut"])
        svar = self.fraga("on exit")
        self.assertIn(svar[0], BANK.mallar["balans_under_ut"])

    def test_oversteer_pa_inbromsningen_namner_bromsbalansen(self):
        self.starta(bromsbalans=57)
        svar = self.fraga("oversteer on entry", bromsbalans=57)
        self.assertTrue(fran(svar, "balans_over_in"), svar)
        self.assertIn("57", svar[0])

    def test_slitna_bakdack_ar_en_del_av_forklaringen(self):
        self.starta(slitage=(46, 44, 20, 21))
        svar = self.fraga("the rear is loose on exit", slitage=(46, 44, 20, 21))
        self.assertIn("rears", svar[0].lower()); self.assertIn("worn", svar[0])   # version aj

    def test_hjulspinn_och_lasning(self):
        self.starta()
        self.assertIn(self.fraga("wheel spin")[0], BANK.mallar["balans_spinn"])
        svar = self.fraga("locking the fronts")[0]
        self.assertTrue(fran([svar], "balans_lock_fram"), svar)
        self.assertIn("56", svar)

    def test_svar_pa_hur_kanns_bilen_ger_rad(self):
        self.starta()
        b = BANK
        self.s.samtal.vanta_svar("fraga_bil", {"bra": lambda: b.mall("svar_noterat_bra"),
                                               "dalig": lambda: b.mall("svar_noterat_dalig")})
        svar = self.fraga("understeer on entry")
        self.assertTrue(fran(svar, "balans_under_in"), svar)

    def test_bromsbalans(self):
        self.starta(bromsbalans=55)
        svar = self.fraga("brake bias", bromsbalans=55)
        self.assertIn("55", svar[0])


# ------------------------------------------------------------------ Rivaler
HAMILTON, RUSSELL = 5, 6           # med pos=6: framfor och bakom


class Rivaler(Hjalp):
    def test_bilen_framfor_stannar_och_kommer_ut_bakom(self):
        s = self.s
        self.starta(pos=6, dackalder=12, andras_dack={HAMILTON: (17, 12)})
        s.kor(3, pos=6)
        s.kor(4, andras_pit={HAMILTON: 1})
        t = self.texter()
        self.assertTrue([x for x in t if x.startswith("Hamilton") and fran([x], "rival_in_fram")],
                        t)
        self.assertTrue([x for x in t if any(m in x for m in BANK.mallar["rival_in_fram_push"])],
                        t)
        # ute igen, nu bakom oss pa harda
        s.kor(8, pos=5, andras_pit={}, andras_dack={HAMILTON: (18, 0)})
        rad = fran(self.texter(), "rival_ut_bakom_dack")
        self.assertTrue(rad, self.texter())
        self.assertIn("hard", rad[0]); self.assertIn("P6", rad[0])
        # forsta hela varvet efter utvarvet: 2 s snabbare = undercut-hot
        s.kor(12, pos=5, sista_ms=92000, andras_varv={HAMILTON: 7},  # version ap: 4 -> 12 s
              andras_sista_ms={HAMILTON: 90000})                     # (paus efter tva i rad)
        rad = fran(self.texter(), "rival_undercut_dack")
        self.assertTrue(rad, self.texter())
        self.assertIn("2.0", rad[0])

    def test_ingen_undercut_om_han_inte_ar_snabbare(self):
        s = self.s
        self.starta(pos=6)
        s.kor(3, pos=6)
        s.kor(4, andras_pit={HAMILTON: 1})
        s.kor(8, pos=5, andras_pit={}, andras_dack={HAMILTON: (18, 0)})
        s.kor(4, pos=5, sista_ms=92000, andras_varv={HAMILTON: 7},
              andras_sista_ms={HAMILTON: 92300})
        self.assertFalse(fran(self.texter(), "rival_undercut")
                         + fran(self.texter(), "rival_undercut_dack"), self.texter())

    def test_bilen_bakom_stannar(self):
        self.starta(pos=6)
        self.s.kor(3, pos=6)
        self.s.kor(4, andras_pit={RUSSELL: 1})
        t = self.texter()
        self.assertTrue([x for x in t if x.startswith("Russell") and fran([x], "rival_in_bak")], t)

    def test_bil_langre_fram_ar_inte_intressant(self):
        self.starta(pos=6)
        self.s.kor(3, pos=6)
        self.s.kor(4, andras_pit={2: 1})
        self.assertFalse(fran(self.texter(), "rival_in_fram") + fran(self.texter(), "rival_in_bak"))

    def test_fraga_om_hans_dack(self):
        self.starta(pos=6, dacktyp=17, dackalder=5, andras_dack={HAMILTON: (18, 20)})
        svar = self.fraga("what tires is he on", pos=6, andras_dack={HAMILTON: (18, 20)})
        self.assertTrue(fran(svar, "rival_dack_jamfor"), svar)
        for ord_ in ("Hamilton", "hards", "20 laps old", "mediums", "5 laps old"):
            self.assertIn(ord_, svar[0])
        self.s.kor(2, andras_dack={RUSSELL: (16, 1)})
        svar = self.fraga("what tires is the car behind on")
        self.assertIn("Russell", svar[0]); self.assertIn("1 lap old", svar[0])

    def test_dackskillnad_i_rutinradion(self):
        self.starta(pos=6, dackalder=4, andras_dack={HAMILTON: (18, 22)})
        self.s.kor(300, pos=6, dackalder=4, andras_dack={HAMILTON: (18, 22)})
        # version al: i rutinradion som taktik utan siffror (han ar pa hardare dack)
        self.assertTrue(fran(self.texter(), "rival_taktik_fram_hardare")
                        or fran(self.texter(), "rival_taktik_bak_hardare"), self.texter())


# ------------------------------------------------------------------ Taligenkanningen
class Ordforrad(unittest.TestCase):
    def test_alla_fraser_finns_i_taligenkanningen(self):
        modell = os.path.join(MAPP, "vosk-model-small-en-us-0.15")
        try:
            import vosk
        except ImportError:
            self.skipTest("vosk saknas")
        if not os.path.isdir(modell):
            self.skipTest("taligenkanningsmodellen saknas")
        import subprocess
        import sys
        kod = ("import vosk, json, sys; vosk.SetLogLevel(0); "
               "m = vosk.Model(sys.argv[1]); "
               "vosk.KaldiRecognizer(m, 16000, json.dumps(json.loads(sys.argv[2]) + ['[unk]']))")
        ord_ = sorted({w for f in FRASER for w in f.lower().split()})
        r = subprocess.run([sys.executable, "-c", kod, modell, json.dumps(ord_)],
                           capture_output=True, text=True, timeout=120)
        saknas = [rad for rad in r.stderr.splitlines() if "missing in vocabulary" in rad]
        self.assertEqual(saknas, [])


if __name__ == "__main__":
    unittest.main()


class DepaKortFil(SystemTest):
    def test_kort_depafil_ger_anda_dackbytet(self):
        # Simulatorn: utfarten kom 1 s efter boxen, sa stopp-raden hann aldrig sagas
        s = self.s
        self.starta(varv=8, pos=6, dacktyp=17, dackalder=12)
        s.kor(1, pit=1, fart=80)
        s.kor(2, pit=2, fart=0, stopp_ms=1500)
        s.kor(0.5, pit=2, fart=80, stopp_ms=2600, dacktyp=18, dackalder=0)
        s.kor(8, pit=0, fart=200)
        t = s.radio.texter()
        self.assertTrue(fran(t, "depa_stopp_dack"), t)
        self.assertTrue([x for x in t if any(m in x for m in BANK.mallar["depa_ut_kalla"])], t)

    def test_tidsstraff_avtjanat_vid_stoppet(self):
        s = self.s
        self.starta(varv=8, pos=6, dacktyp=17, dackalder=12, straff_sek=5)
        s.kor(1, pit=1, fart=80, straff_sek=5)
        s.kor(3, pit=2, fart=0, stopp_ms=4000, straff_sek=5)
        s.kor(1, pit=2, fart=0, stopp_ms=7600, straff_sek=0, dacktyp=18, dackalder=0)
        s.kor(4, pit=2, fart=80, stopp_ms=7600, straff_sek=0)
        s.kor(8, pit=0, fart=200, straff_sek=0)
        t = s.radio.texter()
        self.assertFalse([x for x in t if "7.6" in x], t)          # ingen "7.6 second stop"
        rad = fran(t, "depa_ut_tidsstraff")
        self.assertTrue(rad, t)
        self.assertIn("5", rad[0])
