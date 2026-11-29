# Version ao: loggarna 2026-11-20 och listan med 19 punkter.
import time
import unittest

from samtal import tolka
from tests.hjalp import BANK, JAG, bil_pa_plats, mock
from tests.test_logg_1030 import fran
from tests.test_logg_1101 import varv
from tests.test_version_z import Hjalp

TT = dict(sessionstyp=18, slitage=(0, 0, 0, 0), tt=(90233, 90080),
          tt_sektorer=(30000, 31000, 29080))


class Fokus(Hjalp):
    def test_krasch_och_omstart_ar_en_handelse(self):
        self.starta(forarstatus=1, **TT)
        f = self.s.plan.fokus
        f._handelse(time.time(), "krasch")
        f._handelse(time.time() + 3, "omstart")
        self.assertEqual(len(f.krascher), 1)

    def test_pb_okant_ger_bara_tiden(self):
        self.starta(**TT)
        f = self.s.plan.fokus
        self.s.t.tt_pb = None
        f.run_varv = [dict(varv(2, 77.4), incident=False)]
        self.assertTrue(fran([f.garage(True)], "garage_run_utan_pb"))


class Samtal(Hjalp):
    def test_nya_fraser(self):
        self.assertEqual(tolka("need more speed on the straights")[0], "raka_fart")
        self.assertEqual(tolka("need to get faster")[0], "sektor")

    def test_go_ar_both_pa_in_ut(self):
        self.starta(**TT)
        self.fraga("lost the rear", **TT)
        svar = self.fraga("go", **TT)
        self.assertFalse(fran(svar, "svar_otydlig"), svar)
        self.assertIsNone(self.s.samtal.fraga)

    def test_rear_pa_hur_ar_bilen(self):
        self.starta(**TT)
        self.s.samtal.vanta_svar("fraga_bil", {"bra": lambda: "ok", "dalig": lambda: "bad"})
        self.fraga("rear", **TT)
        self.assertEqual(self.s.samtal.fraga["kod"], "fraga_in_ut")

    def test_axel_och_fas_fran_forsta_meningen(self):
        self.starta(**TT)
        svar = self.fraga("losing grip rear on exit on throttle", **TT)
        self.assertFalse(fran(svar, "fraga_fram_bak"), svar)


class Race(Hjalp):
    def test_skadad_del_kort_rad_vid_nasta_small(self):
        self.starta(delar={"front left wing": 0})
        texter = self.hort(1, delar={"front left wing": 60}) + self.hort(40)
        texter += self.hort(1, delar={"front left wing": 80}) + self.hort(10)
        self.assertTrue(fran(texter, "skada_igen"), texter)

    def test_inget_berom_efter_avakning(self):
        self.starta()
        self.s.t.incident_tid = time.time()
        self.assertTrue(self.s.plan._nyss_incident())

    def test_berattelse_trost_efter_daligt_race(self):
        self.assertGreaterEqual(len(BANK.mallar["berattelse_snabbast"]), 6)
        self.assertTrue(BANK.mallar["berattelse_snabbast_trost"])
        self.assertGreaterEqual(len(BANK.mallar["svar_tempo_incident"]), 10)


if __name__ == "__main__":
    unittest.main()
