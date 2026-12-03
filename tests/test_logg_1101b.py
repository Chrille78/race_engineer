# Time trial-loggen 2026-11-01 (version w): strukna varv, snurr och stora tapp.
import unittest

import paketbyggare as P
from samtal import tolka
from tests.hjalp import BANK, JAG, SystemTest
from tests.test_logg_1030 import fran

TT = 18
GRUS, ASFALT = (4, 4, 4, 4), (0, 0, 0, 0)


class Hjalp(SystemTest):
    def fraga(self, text, sek=6, **kw):
        fore = len(self.s.radio.spelat)
        self.s.sag(text)
        self.s.kor(sek, **kw)
        return [x["text"] for x in self.s.radio.spelat[fore:] if x["fran_forare"]]

    def straff(self, typ, brott):
        self.s.skicka(P.straff(self.s.st, self.s.frame, typ, brott, JAG, spelare=JAG))

    def varv(self, nr, ms, sek=3, **kw):
        self.s.kor(sek, varv=nr, sista_ms=ms, **kw)


class StruketVarv(Hjalp):
    def test_utan_orsak_sags_i_time_trial(self):
        # Loggen 2026-11-01: inget sades. Version ah: det sags med varvtiden vid mallinjen,
        # nar spelets slutgiltiga besked kommit (inte direkt, loggen 2026-11-07).
        from tests.hjalp import spelets_varv
        self.starta(sessionstyp=TT, varv=5)
        self.straff(12, 26)
        tidigt = self.hort_alla(4)
        self.assertFalse(fran(tidigt, "varv_struket"), tidigt)
        self.s.st += 90
        self.s.kor(1, varv=6, sista_ms=90500, sessionstyp=TT)
        spelets_varv(self.s, {5: (90500, False)})
        texter = self.hort_alla(6)
        rad = [t for t in texter if fran([t], "svar_tempo_ogiltig_kort")]   # version aj
        self.assertTrue(rad and "track limits" in rad[0].lower(), texter)

    def test_vaggkorning_raknas(self):
        from tests.hjalp import spelets_varv
        self.starta(sessionstyp=TT, varv=5)
        self.straff(12, 30)
        self.s.st += 90
        self.s.kor(4, sessionstyp=TT)
        self.s.kor(1, varv=6, sista_ms=90500, sessionstyp=TT)
        spelets_varv(self.s, {5: (90500, False)})
        texter = self.hort_alla(6)
        # Version as (avsiktligt nytt): brott 30 ar vaggen, inte track limits
        # (loggen 2026-12-03 20:27:23). Varvet namns fortfarande som struket.
        self.assertTrue(fran(texter, "svar_tempo_ogiltig_kort") or fran(texter, "svar_tempo_ogiltig")
                        or [t for t in texter if "deleted" in t.lower() or "gone" in t.lower()], texter)
        self.assertTrue([t for t in texter
                         if any(m in t for m in BANK.mallar["varv_struket_vagg"])], texter)
        self.assertFalse([t for t in texter if "track limits" in t.lower()], texter)

    def hort_alla(self, sek):
        fore = len(self.s.radio.spelat)
        self.s.kor(sek, sessionstyp=TT)
        return [x["text"] for x in self.s.radio.spelat[fore:]]

    def test_inte_i_race(self):
        self.starta()
        self.straff(12, 26)
        self.s.kor(4)
        self.assertFalse([x for x in self.s.radio.texter() if x in BANK.mallar["varv_struket"]])

    def test_varvtiden_sager_att_varvet_inte_raknas(self):
        # Loggen: "Last lap 1 30.1. Your personal best is 1 30.308." (varvet var struket)
        self.starta(sessionstyp=TT, varv=5, tt=(90308, 90308))
        self.varv(6, 90500, sessionstyp=TT)
        self.straff(12, 26)
        self.s.kor(1, sessionstyp=TT, ogiltig=1)       # version ag: spelets flagga
        self.varv(7, 90100, sessionstyp=TT)
        from tests.hjalp import spelets_varv            # version ah: spelets besked
        spelets_varv(self.s, {5: (90500, True), 6: (90100, False)})
        svar = self.fraga("last lap time", sessionstyp=TT)
        self.assertTrue(any(m in svar[0] for m in BANK.mallar["svar_tempo_ogiltig"]), svar)


class Snurr(Hjalp):
    def tre_rena(self):
        self.starta(sessionstyp=TT, varv=5)
        self.varv(6, 90000, sessionstyp=TT)
        self.varv(7, 90200, sessionstyp=TT)
        self.varv(8, 90100, sessionstyp=TT)

    def test_varv_med_snurr(self):
        self.tre_rena()
        self.s.kor(2, ytor=GRUS, fart=40, sessionstyp=TT)
        self.varv(9, 97000, ytor=ASFALT, fart=250, sessionstyp=TT)
        svar = self.fraga("last lap time", sessionstyp=TT)
        self.assertTrue(any(m in svar[0] for m in BANK.mallar["svar_tempo_incident"]), svar)

    def test_snurret_rakas_inte_in_i_snittet(self):
        # Loggen: "That was a 1 29.7. 6.9 seconds up on your average."
        self.tre_rena()
        self.s.kor(2, ytor=GRUS, fart=40, sessionstyp=TT)
        self.varv(10 - 1, 104300, ytor=ASFALT, fart=250, sessionstyp=TT)
        self.varv(10, 90050, sessionstyp=TT)
        t = self.s.h.tempo()
        self.assertIsNotNone(t["diff"])
        self.assertLess(abs(t["diff"]), 0.3, t)

    def test_stort_tapp_utan_kand_orsak(self):
        self.tre_rena()
        self.varv(9, 94200, sessionstyp=TT)
        svar = self.fraga("last lap time", sessionstyp=TT)
        rad = fran(svar, "svar_tempo") and svar[0]
        self.assertTrue(any(m.split("{")[-1].strip(" .}") in rad or "4.2" in rad
                            for m in BANK.mallar["svar_tempo_stort_tapp"]), svar)
        self.assertIn("4.2", svar[0])

    def test_utvarvet_ar_inget_tapp(self):
        self.tre_rena()
        self.varv(9, 120000, pit=1, sessionstyp=TT)
        self.s.kor(1, pit=0, sessionstyp=TT)
        svar = self.fraga("last lap time", sessionstyp=TT)
        self.assertNotIn("Did something happen", svar[0])
        self.assertNotIn("Everything okay", svar[0])


class Ovrigt(Hjalp):
    def test_losing_grip_ar_ett_klagomal(self):
        # Loggen: 'losing grip in corner' -> bana -> "Track temperature 38 degrees ..."
        self.assertNotEqual(tolka("losing grip in corner")[0], "bana")
        self.starta(sessionstyp=TT)
        svar = self.fraga("losing grip in corner", sessionstyp=TT)
        self.assertIn(svar[0], BANK.mallar["fraga_fram_bak"])   # version aj

    def test_ingen_snabbaste_varv_rad_i_time_trial(self):
        # Loggen: "Okay, you've set the fastest lap." precis fore "That's a PB!"
        self.starta(sessionstyp=TT)
        self.s.skicka(P.event("FTLP", self.s.st, self.s.frame, bytes([JAG, 0, 0, 0, 0]),
                              spelare=JAG))
        self.s.kor(4, sessionstyp=TT)
        self.assertFalse([x for x in self.s.radio.texter() if x in BANK.repliker["fastest_lap"]])


if __name__ == "__main__":
    unittest.main()
