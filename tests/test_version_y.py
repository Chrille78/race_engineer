# Version y: taligenkanning (inspelningar, "say again", "did you mean", "spun out"),
# retire-fragan, domarna efter kontakt, varvtid efter mallinjen, genomgang efter racet.
import os
import shutil
import tempfile
import time
import unittest
from unittest import mock

import paketbyggare as P
from ptt import spara_inspelning
from radio import rensa_cache
from samtal import tolka
from tests.hjalp import BANK, JAG, SystemTest
from tests.test_logg_1030 import fran
from tests.test_logg_1101 import varv

TT = 18


class Hjalp(SystemTest):
    def fraga(self, text, sek=6, sakerhet=0.95, **kw):
        fore = len(self.s.radio.spelat)
        self.s.sag(text, sakerhet=sakerhet)
        self.s.kor(sek, **kw)
        return [x["text"] for x in self.s.radio.spelat[fore:] if x["fran_forare"]]


class Filer(unittest.TestCase):
    def setUp(self):
        self.mapp = tempfile.mkdtemp()

    def tearDown(self):
        shutil.rmtree(self.mapp, ignore_errors=True)

    def test_inspelningar_sparas_och_aldsta_tas_bort(self):
        for i in range(5):
            spara_inspelning(self.mapp, 16000, b"\0\0" * 1600, f"gap ahead {i}", 3,
                             nu=1_700_000_000 + i)
        filer = sorted(os.listdir(self.mapp))
        self.assertEqual(len(filer), 3, filer)
        self.assertIn("gap_ahead_4", filer[-1])
        self.assertIn("gap_ahead_2", filer[0])

    def test_gamla_cachefiler_tas_bort(self):
        gammal, ny = os.path.join(self.mapp, "a.wav"), os.path.join(self.mapp, "b.wav")
        for f in (gammal, ny):
            open(f, "wb").close()
        os.utime(gammal, (time.time() - 40 * 86400,) * 2)
        self.assertEqual(rensa_cache(self.mapp, 30), 1)
        self.assertEqual(os.listdir(self.mapp), ["b.wav"])


class Tal(Hjalp):
    def test_i_spun_out(self):
        # Loggen: 'i spin out' och 'spin spin' -> okand
        self.starta()
        svar = self.fraga("i spin out")
        self.assertIn(svar[0], BANK.mallar["svar_spunnit"])

    def test_rear_end_ar_oversteer(self):
        # Loggen: 'i lost grip in the rear end spin out' -> "Copy, noted. Nurse it for now."
        self.assertEqual(tolka("i lost grip in the rear end spin out")[0], "balans")
        self.starta()
        svar = self.fraga("i lost grip in the rear end")
        self.assertIn(svar[0], BANK.mallar["fraga_in_ut"])

    def test_say_again_upprepar(self):
        self.starta()
        self.fraga("gap ahead")
        forra = self.s.radio.texter()[-1]
        svar = self.fraga("say again")
        self.assertEqual(svar, [forra])

    def test_menade_du(self):
        self.starta()
        svar = self.fraga("check the")
        self.assertTrue(fran(svar, "fraga_menade"), svar)
        self.assertIn("check tires", svar[0])
        svar = self.fraga("yes")
        self.assertTrue(fran(svar, "svar_dack") or "percent" in svar[0], svar)

    def test_retire_osakert_fragar_forst(self):
        # Loggen: 'are retire' -> retire (0.67) bryter direkt
        self.starta()
        svar = self.fraga("are retire", sakerhet=0.67)
        self.assertIn(svar[0], BANK.mallar["fraga_retire"])
        self.assertFalse([b for b in self.s.samtal.beslut if "bryta" in b[2]])
        svar = self.fraga("yes")
        self.assertIn(svar[0], BANK.mallar["svar_retire"])

    def test_retire_sakert_bryter_efter_bekraftelse(self):
        # Version ag: alltid en bekraftelse forst (loggen 2026-11-07)
        self.starta()
        svar = self.fraga("retire the car", sakerhet=0.95)
        self.assertIn(svar[0], BANK.mallar["fraga_retire"])
        svar = self.fraga("yes", sakerhet=0.95)
        self.assertIn(svar[0], BANK.mallar["svar_retire"])

    def test_inget_nurse(self):
        for kod, texter in BANK.mallar.items():
            for t in texter:
                self.assertNotIn("nurse", t.lower(), kod)

    def test_chris_finns_i_nagra_repliker(self):
        for kod in ("egen_incident", "tt_nytt_pb", "genomgang_intro", "svar_radio_check"):
            self.assertTrue([t for t in BANK.mallar[kod] if "Chris" in t], kod)


class Skadeordning(Hjalp):
    def test_delen_fore_fragan(self):
        # Loggen: "... Let us know about the balance. Front left wing damage, 10 percent ..."
        self.starta()
        self.s.t.ny_skada = ("front left wing", 10)
        text = self.s.plan._skada_med_effekt(
            "Heads up, we're registering a damage warning. Let us know about the balance.")
        self.assertTrue(text.endswith("Let us know about the balance."), text)
        self.assertIn("front left wing", text.lower())
        self.assertNotIn("percent", text)            # version aj: i ord


class Domarna(Hjalp):
    def kontakt(self, annan=0):
        self.s.skicka(P.kollision(self.s.st, self.s.frame, JAG, annan, 2, spelare=JAG))

    def test_kontakt_utan_straff_till_domarna(self):
        self.starta()
        self.kontakt()
        self.s.kor(26)                     # version ah: harda kontakter, efter 20 s
        rad = fran(self.s.radio.texter(), "kontakt_domare")
        self.assertTrue(rad, self.s.radio.texter())
        self.assertIn("Norris", rad[0])

    def test_eget_straff_inget_domarsnack(self):
        self.starta()
        self.kontakt()
        self.s.kor(3)
        self.s.skicka(P.straff(self.s.st, self.s.frame, 5, 4, JAG, annan=0, spelare=JAG))
        self.s.kor(12)
        self.assertFalse(fran(self.s.radio.texter(), "kontakt_domare"), self.s.radio.texter())

    def test_den_andra_fick_skulden(self):
        self.starta()
        self.kontakt()
        self.s.kor(3)
        self.s.skicka(P.straff(self.s.st, self.s.frame, 5, 4, 0, annan=JAG, spelare=JAG))
        self.s.kor(10)
        t = self.s.radio.texter()
        rad = fran(t, "domare_mot_dig_varning")
        self.assertTrue(rad, t)
        self.assertIn("Norris", rad[0]); self.assertIn("Not your fault", rad[0])
        self.assertFalse(fran(t, "kontakt_domare"), t)


class Varvtid(Hjalp):
    def test_varvtiden_direkt_efter_mallinjen_i_time_trial(self):
        self.starta(sessionstyp=TT, varv=5)
        self.s.st += 90                    # version ag: ett varv tar sin tid (sessionstiden)
        self.s.kor(3, varv=6, sista_ms=90000, sessionstyp=TT)
        self.s.st += 90
        self.s.kor(3, varv=7, sista_ms=89500, sessionstyp=TT)
        start = self.k()
        self.s.st += 90
        self.s.kor(0.5, varv=8, sista_ms=89800, sessionstyp=TT)
        from tests.hjalp import spelets_varv             # version ah: spelets besked
        spelets_varv(self.s, {6: (90000, True), 7: (89800, True)})
        self.s.kor(3.5, varv=8, sista_ms=89800, sessionstyp=TT)
        # Version aj: ingen tid nar ingen fragat. Ett varv utan nagot att saga ger tystnad.
        rad = [x for x in self.s.radio.spelat if x["start"] >= start and "1 29.8" in x["text"]]
        self.assertFalse(rad, self.s.radio.texter())
        svar = self.fraga("last lap time", sessionstyp=TT, varv=8, sista_ms=89800)
        self.assertTrue(svar and "1 29.8" in svar[0], svar)

    def test_inte_i_race(self):
        self.starta(varv=5)
        start = self.k()
        self.s.kor(4, varv=6, sista_ms=89800)
        self.assertFalse([x for x in self.s.radio.spelat
                          if x["start"] >= start and "1 29.8" in x["text"]])


class Genomgang(Hjalp):
    def test_genomgang_efter_malgang(self):
        self.starta(varv=20, pos=5)
        for nr, tid in ((2, 92.5), (3, 91.2), (4, 91.9)):
            self.s.h.lagg_till(varv(nr, tid))
        self.s.t.jag().stopp = 1
        self.s.t.jag().straff_sek = 5
        self.s.plan.malgang()
        self.s.kor(30, prata=True)
        # Version ad: genomgangen ar en del av berattelsen efter racet
        t = [x for x in self.s.radio.texter()
             if any(i in x for i in BANK.mallar["genomgang_intro"] + BANK.mallar["berattelse_intro"])]
        self.assertTrue(t, self.s.radio.texter())
        self.assertIn("1 31.2", t[0]); self.assertIn("lap 3", t[0])
        self.assertIn("one stop", t[0].lower()); self.assertIn("5 seconds", t[0])


if __name__ == "__main__":
    unittest.main()
