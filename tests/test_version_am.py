# Version am: loggarna 2026-11-15 (race 15:27, race 15:58, time trial 16:30) och listan.
import io
import json
import math
import os
import shutil
import sys
import tempfile
import time
import unittest

import fokus as F
import loggfil
import samtal as S
from replikbank import Replikbank
from tests.hjalp import BANK, JAG, MAPP, bil_pa_plats, mock
from tests.test_logg_1030 import fran
from tests.test_logg_1101 import varv
from tests.test_version_z import Hjalp

TT_LAGE = dict(sessionstyp=18, slitage=(0, 0, 0, 0), tt=(90233, 90080),
               tt_sektorer=(30000, 31000, 29080))


class Loggfil(unittest.TestCase):
    def test_felmeddelanden_hamnar_i_filen(self):
        mapp = tempfile.mkdtemp()
        ut, fel = sys.stdout, sys.stderr
        try:
            sys.stdout, sys.stderr = io.StringIO(), io.StringIO()
            fil = loggfil.starta(mapp)
            sys.stderr.write("Traceback: nagot gick fel\n")
        finally:
            sys.stdout.fil.close()
            sys.stdout, sys.stderr = ut, fel
        self.assertIn("Traceback", open(fil, encoding="utf-8").read())
        shutil.rmtree(mapp, ignore_errors=True)


class Rivaler(Hjalp):
    def test_he_ll_fade_bara_om_han_tappar(self):
        fram = bil_pa_plats(3, 4)
        self.starta(pos=4, dackalder=4, andras_dack={fram: (17, 12)})
        rv = self.s.plan.rivaler
        for nr, tid in ((5, 93.0), (6, 93.1), (7, 93.0)):
            self.s.t.sektorer[fram] = {"varv": nr, "tid": tid, "s": (31, 31, 31), "nu": 0}
            rv._varvtider(fram)
        self.assertTrue(fran([rv.taktik_text(fram, "fram")], "rival_taktik_fram_aldre_haller"))
        self.s.t.sektorer[fram] = {"varv": 8, "tid": 93.5, "s": (31, 31, 31), "nu": 0}
        self.assertTrue(rv.tappar(fram))
        self.assertTrue(fran([rv.taktik_text(fram, "fram")], "rival_taktik_fram_aldre"))


class SetupMinne(Hjalp):
    def test_hela_setupen_sparas_med_pb(self):
        self.starta()
        setup = {"framvinge": 50, "bakvinge": 27, "bias": 56, "bak_fjader": 12, "diff_pa": 95}
        self.s.plan.minne.tt_pb_setup(3, 90000, setup)
        self.assertEqual(self.s.plan.minne.tt_setup(3), setup)


class HamtaKurvor(unittest.TestCase):
    def test_kurvor_i_ordning_fran_konturen(self):
        sys.path.insert(0, MAPP)
        from hamta_kurvor import kurvor_fran
        xs = [math.cos(2 * math.pi * i / 200) * 1000 for i in range(200)]
        ys = [math.sin(2 * math.pi * i / 200) * 500 for i in range(200)]
        hor = lambda n, i: {"number": n, "letter": "", "trackPosition": {"x": xs[i], "y": ys[i]}}
        k = kurvor_fran({"x": xs, "y": ys, "corners": [hor(1, 20), hor(2, 70), hor(3, 120)]})
        self.assertEqual([n for _, n, _ in k["kurvor"]], ["1", "2", "3"])
        self.assertIsNone(kurvor_fran({"x": xs, "y": ys,
                                       "corners": [hor(3, 20), hor(1, 70), hor(2, 120)]}))


class Korstil(Hjalp):
    def tele(self, gas, broms, vaxel, rpm, nu):
        f = [250, gas, 0.0, broms, 0, vaxel, rpm] + [0] * 15 + [105, 22.0, 22.0, 24.0, 24.0]
        self.s.t._korstil(f, nu)

    def test_matningar_per_varv_i_loggen(self):
        self.starta()
        self.s.t.fart = 250
        nu = 1000.0
        for i in range(40):
            nu += 0.05
            self.tele(1.0 if i < 20 else 0.5, 0.5 if 10 <= i < 30 else 0.0,
                      5 + (i >= 20), 11000 + i * 20, nu)
        ks = self.s.t.ta_korstil()
        self.assertAlmostEqual(ks["overlapp"], 1.0, delta=0.06)   # 20 prov x 0,05 s
        self.assertEqual(len(ks["uppv"]), 1)
        self.assertEqual(ks["motor"], 105)

    def test_flashback_stryker_varvets_matning(self):
        self.starta()
        f = self.s.plan.fokus
        self.s.t.fart = 250
        self.tele(1.0, 0.5, 5, 11000, 1.0)
        self.tele(1.0, 0.5, 5, 11000, 1.05)
        f.flashback()
        with mock.patch("builtins.print") as p:
            f.varv_klart(varv(3, 90.0))
        self.assertTrue(any("flashback" in str(c.args[0]) for c in p.call_args_list))
        self.assertEqual(f.styr_hist, [])


class Krasch(Hjalp):
    def test_avakning_utan_fartforlust_ar_ingen_krasch(self):
        self.starta(forarstatus=1, **TT_LAGE)
        f = self.s.plan.fokus
        self.s.t.incident_tid = time.time()
        self.hort(6, forarstatus=1, **TT_LAGE)
        self.assertEqual(f.krascher, [])

    def test_spinn_ar_en_krasch(self):
        self.starta(forarstatus=1, **TT_LAGE)
        f = self.s.plan.fokus
        self.s.t.incident_tid = time.time()
        texter = self.hort(6, forarstatus=1, fart=20, **TT_LAGE)
        self.assertEqual(len(f.krascher), 1)
        self.assertTrue(fran(texter, "tt_lugn"), texter)


class Garaget(Hjalp):
    def test_bara_rena_varv_och_inte_langt_fran_pb(self):
        self.starta(**TT_LAGE)
        f = self.s.plan.fokus
        self.s.t.tt_pb = 90080
        krasch = dict(varv(2, 89.0), incident=True)
        f.run_varv = [krasch, varv(3, 101.9)]
        text = f.garage(True)
        self.assertTrue(fran([text], "garage_run_utan_pb"), text)
        self.assertNotIn("89", text)


class Radio(Hjalp):
    def test_stallchefen_upprepar_inte_p1_och_namnet(self):
        for kod in ("stallchef_vinst", "stallchef_pall"):
            for t in BANK.mallar[kod]:
                self.assertNotIn("{pos}", t)
                self.assertNotIn("Chris", t)

    def test_manga_radio_check_svar(self):
        self.assertGreaterEqual(len(BANK.mallar["svar_radio_check"]), 25)
        self.assertGreaterEqual(len(BANK.mallar["svar_radio_check_pepp"]), 18)
        for kod in ("svar_radio_check_bana", "svar_radio_check_tt"):
            self.assertGreaterEqual(len(BANK.mallar[kod]), 5)
        borjan = [t.split()[0] for t in BANK.mallar["svar_radio_check"]]
        self.assertLess(borjan.count("Loud"), len(borjan) // 3)

    def test_minns_repliker_mellan_pass(self):
        mapp = tempfile.mkdtemp()
        fil = os.path.join(mapp, "senaste.json")
        a = Replikbank(os.path.join(MAPP, "replikbank.xlsx"))
        a.ladda_nyligen(fil)
        forsta = a.mall("svar_radio_check")
        a.spara_nyligen()
        b = Replikbank(os.path.join(MAPP, "replikbank.xlsx"))
        b.ladda_nyligen(fil)
        for _ in range(10):
            self.assertNotEqual(b.mall("svar_radio_check"), forsta)
        shutil.rmtree(mapp, ignore_errors=True)

    def test_ingen_dubbel_turn_one_i_genomgangen(self):
        for _ in range(20):
            self.starta(pos=7, grid=7)
            text = self.s.rapp.forstart()
            self.assertLessEqual(text.lower().count("turn one"), 1, text)

    def test_drar_ifran_utan_defend(self):
        self.starta(pos=4, bak_ms=600)
        bak = bil_pa_plats(5, 4)
        with mock.patch.object(self.s.rapp, "bak_info",
                               return_value={"idx": bak, "gap": 0.6, "trend": 0.1}):
            text = self.s.rapp.bak()
        self.assertTrue(fran([text], "svar_bak_nara_tappar"), text)
        self.assertNotIn("defend", text.lower())


class Samtal(Hjalp):
    def balans(self):
        self.starta(**TT_LAGE)
        self.fraga("lost the rear", **TT_LAGE)
        self.assertEqual(self.s.samtal.fraga["kod"], "fraga_in_ut")

    def test_bade_ingang_och_utgang_fragar_igen(self):
        # 16:42:21: "what do you mean braking on exit" -> "oversteer on entry"
        self.balans()
        svar = self.fraga("braking on exit", **TT_LAGE)
        self.assertTrue(fran(svar, "fraga_in_ut_igen"), svar)
        svar = self.fraga("exit", **TT_LAGE)
        self.assertTrue([t for t in svar if "exit" in t.lower()], svar)

    def test_never_mind_i_meningen(self):
        # 16:42:43: "the front wing now never mind" -> "No damage on our side."
        self.balans()
        svar = self.fraga("the front wing now never mind", **TT_LAGE)
        self.assertTrue(fran(svar, "svar_slapp"), svar)
        self.assertIsNone(self.s.samtal.fraga)

    def test_i_didnt_say_that(self):
        self.balans()
        self.fraga("exit", **TT_LAGE)
        svar = self.fraga("no i didn't say that", **TT_LAGE)
        self.assertTrue(fran(svar, "svar_angra"), svar)

    def test_problemord_ar_inte_good_to_hear(self):
        # 16:46:29: "i can fine the grip corner when i'm coming out limits" -> "good to hear"
        self.starta()
        svar = self.fraga("i can fine the grip corner when i'm coming out limits")
        self.assertFalse(fran(svar, "svar_noterat_bra"), svar)

    def test_braking_or_traction_ar_borta(self):
        self.assertNotIn("Is that braking or traction?", BANK.mallar["fraga_in_ut"])


if __name__ == "__main__":
    unittest.main()
