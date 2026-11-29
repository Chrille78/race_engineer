# Version ar: loggarna 2026-11-29 (race 11:07 och time trial 11:30).
import time
import unittest
from unittest import mock

from samtal import tolka
from tests.hjalp import BANK
from tests.test_logg_1030 import fran
from tests.test_version_z import Hjalp


def ar_fragan(texter, kod):
    return [t for t in texter if any(m in t for m in BANK.mallar[kod])]


class Vingfragan(Hjalp):
    def test_yeah_box_box_ar_ja(self):
        self.starta()
        svar = []
        self.s.samtal.vanta_svar("fraga_vinge", {"ja": lambda: svar.append("JA") or "JA",
                                                 "nej": lambda: "NEJ"})
        self.assertEqual(self.fraga("yeah box box box box box"), ["JA"])   # 11:08:06


class Flashback(Hjalp):
    def test_bilfragan_finns_kvar(self):
        self.starta()
        s = self.s.samtal
        s.vanta_svar("fraga_raka_kurvor", {"kurvor": lambda: "KURVOR"})   # 11:18:44
        s.flashback(139.5)
        self.assertEqual(s.fraga["kod"], "fraga_raka_kurvor")

    def test_andra_fragor_glomms_som_forut(self):
        self.starta()
        s = self.s.samtal
        s.vanta_svar("fraga_vinge", {"ja": lambda: "JA", "nej": lambda: "NEJ"})
        s.flashback(139.5)
        self.assertIsNone(s.fraga)


class Stallkamraten(Hjalp):
    def test_ingen_attack_efter_hold_positions(self):
        self.starta(varv=5, varv_totalt=5)
        p, e = self.s.plan, self.s.plan.energi
        p.stallorder.hall_sagt = True
        e.linjen = [(4, 3.5e6)]
        self.s.t.ers_max = 4.0e6
        with mock.patch.object(self.s.t, "fram", return_value=(7, 0.4)), \
                mock.patch.object(self.s.t, "bak", return_value=None), \
                mock.patch.object(self.s.t, "stallkamrat", side_effect=lambda i: i == 7), \
                mock.patch.object(p, "mall", return_value=True) as m:
            e.nara_sagt = {"fram": -1e9, "bak": -1e9}
            e._nara(time.time())
        self.assertFalse(m.called, m.call_args_list)          # 11:23:32

    def test_skyddad_bara_stallkamraten_efter_ordern(self):
        self.starta()
        so = self.s.plan.stallorder
        with mock.patch.object(self.s.t, "stallkamrat", side_effect=lambda i: i == 7):
            self.assertFalse(so.skyddad(7))
            so.hall_sagt = True
            self.assertTrue(so.skyddad(7))
            self.assertFalse(so.skyddad(3))


class Batteriet(Hjalp):
    def test_en_rad_at_gangen(self):
        self.starta()
        p, e = self.s.plan, self.s.plan.energi
        e.linjen = [(4, 3.5e6)]
        self.s.t.ers_max = 4.0e6
        with mock.patch.object(self.s.t, "fram", return_value=None), \
                mock.patch.object(self.s.t, "bak", return_value=(5, 0.4)), \
                mock.patch.object(p, "mall", return_value=True) as m:
            e.nara_sagt = {"fram": time.time() - 8, "bak": -1e9}   # 11:16:14 och 11:16:22
            e._nara(time.time())
        self.assertFalse(m.called)


class BakvagnenDalig(Hjalp):
    def test_rear_ger_skadan_bak(self):
        self.starta()
        skador = {"front right wing": 72, "front left wing": 0, "rear wing": 0, "floor": 60,
                  "diffuser": 0, "sidepod": 0}
        with mock.patch.object(self.s.rapp, "_skador", return_value=skador):
            text = self.s.plan.dack.dalig_orsak("bak")       # 11:24:27
        self.assertIn("floor", text.lower())
        self.assertNotIn("front", text.lower())


class Protest(Hjalp):
    def test_tolkas(self):
        for fras in ("i didn't do anything a rain to me", "not my fault", "he hit me",
                     "he ran into me"):
            self.assertEqual(tolka(fras)[0], "protest", fras)
        self.assertEqual(tolka("is it going to rain")[0], "vader")

    def test_svar(self):
        self.starta()
        svar = self.fraga("i didn't do anything he ran into me")     # 11:25:13
        self.assertTrue(fran(svar, "svar_protest"), svar)


class SistaVarvet(Hjalp):
    def test_ingen_bilfraga(self):
        self.starta(varv=5, varv_totalt=5)                        # 11:25:23
        self.assertTrue(self.s.plan._ingen_bilfraga())

    def test_annars_som_forut(self):
        self.starta(varv=3, varv_totalt=5)
        self.assertFalse(self.s.plan._ingen_bilfraga())


class Tidskorning(Hjalp):
    def test_inga_bilar_runt(self):
        self.starta(sessionstyp=18)
        for fras in ("who's behind me", "is he gaining"):
            svar = self.fraga(fras)                                  # 11:34:42, 11:40:49
            self.assertTrue(fran(svar, "svar_tt_ensam"), (fras, svar))

    def test_gaining_i_kurvorna_handlar_om_bilen(self):
        self.starta()
        svar = self.fraga("gaining my coming out of corners")
        self.assertTrue(ar_fragan(svar, "fraga_vad"), svar)          # fram eller bak?


class HelaBeskrivningen(Hjalp):
    def test_bak_och_utgang_direkt(self):
        self.starta(sessionstyp=18)
        svar = self.fraga("have a terrible grip in the rear when i'm coming out of corners")
        self.assertFalse(ar_fragan(svar, "fraga_vad"), svar)           # 11:35:16
        self.assertFalse(ar_fragan(svar, "fraga_in_ut"), svar)
        self.assertTrue([t for t in svar if "oversteer" in t.lower()], svar)


class BackOchRear(Hjalp):
    def test_whats_the_back(self):
        self.starta()
        s = self.s.samtal
        s.vanta_svar("fraga_vad", {"bra": lambda: "BRA"})
        svar = self.fraga("what's the back")                          # 11:35:34
        self.assertEqual(s.fraga and s.fraga["kod"], "fraga_in_ut", svar)

    def test_the_cars_rear(self):
        self.starta()
        s = self.s.samtal
        s.vanta_svar("fraga_bil", {"bra": lambda: "BRA", "dalig": lambda: "DALIG"})
        svar = self.fraga("the car's rear should")                    # 11:38:52
        self.assertEqual(s.fraga and s.fraga["kod"], "fraga_in_ut", svar)

    def test_rear_is_fine_ar_bra(self):
        self.starta()
        s = self.s.samtal
        s.vanta_svar("fraga_bil", {"bra": lambda: "BRA", "dalig": lambda: "DALIG"})
        self.assertEqual(self.fraga("the rear is fine"), ["BRA"])


class AvbrutenFoljdfraga(Hjalp):
    def test_svaret_galler_aven_om_fragan_avbrots(self):
        self.starta()
        s = self.s.samtal
        text = s.foljdfraga("fraga_in_ut", {"ut": lambda: "UT"})
        efter = s._efter_svar[-1]
        s.radio.senaste = [text]                     # borjade spelas, radioknappen avbrot
        efter(False)
        self.assertEqual(s.fraga["kod"], "fraga_in_ut")                # 11:56:30


class FragarInteIgen(Hjalp):
    def test_ingen_fram_eller_bak_efter_rear(self):
        self.starta()
        s = self.s.samtal
        s.vanta_svar("fraga_bil", {"bra": lambda: "BRA", "dalig": s.dalig_svar})
        self.fraga("it feels rear bad")
        svar = self.fraga("anything is bad")                          # 11:39:12
        self.assertFalse(ar_fragan(svar, "fraga_vad"), svar)


class Setupradet(Hjalp):
    def test_redan_gjord(self):
        self.starta()
        d = self.s.plan.dack
        d.garage_rad = (time.time(), "NUMBERS", "bak_arb", 9)
        self.s.t.setup = {"bak_arb": 9}
        with mock.patch.object(self.s.t, "farsk", return_value=True):
            text = d.ta_garage_rad()                                  # 11:47:51
        self.assertIn(text, BANK.mallar["setup_redan_gjord"])

    def test_inte_gjord(self):
        self.starta()
        d = self.s.plan.dack
        d.garage_rad = (time.time(), "NUMBERS", "bak_arb", 9)
        self.s.t.setup = {"bak_arb": 11}
        with mock.patch.object(self.s.t, "farsk", return_value=True):
            self.assertEqual(d.ta_garage_rad(), "NUMBERS")


if __name__ == "__main__":
    unittest.main()
