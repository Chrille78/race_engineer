# Version an: loggarna 2026-11-16 (race 18:20, 18:44, 19:32) och listan.
import os
import time
import unittest

from samtal import tolka
from tests.hjalp import BANK, JAG, bil_pa_plats, mock
from tests.test_logg_1030 import fran
from tests.test_logg_1101 import varv
from tests.test_version_z import Hjalp

TT = dict(sessionstyp=18, slitage=(0, 0, 0, 0), tt=(90233, 90080),
          tt_sektorer=(30000, 31000, 29080))
SETUP = {"framvinge": 50, "bakvinge": 27, "diff_pa": 95, "diff_av": 50, "fram_arb": 17,
         "bak_arb": 16, "fram_fjader": 38, "bak_fjader": 14, "bias": 56, "bromstryck": 100}


class Retire(Hjalp):
    def test_abort_ar_inte_retire(self):
        # 18:58: "talking about Lawson" hordes som "abort" -> "Retire the car?"
        self.assertIsNone(tolka("my are you talking abort lawson")[0])

    def test_nekande_ar_nej(self):
        # 18:58:59: "well I don't want to retire" godkandes
        self.starta()
        self.fraga("i want to retire")
        svar = self.fraga("will i don't what's retire")
        self.assertTrue(fran(svar, "svar_retire_nej"), svar)
        self.assertFalse(fran(svar, "svar_retire"), svar)


class Nej(Hjalp):
    def test_no_box_pa_vingfragan(self):
        for fras in ("i'm no box", "out", "don't box it"):
            self.starta()
            self.s.samtal.vanta_svar("fraga_vinge", {"ja": lambda: "Box this lap.",
                                                     "nej": lambda: "Copy, stay out."})
            svar = self.fraga(fras)
            self.assertIn("Copy, stay out.", svar, (fras, svar))


class Fragor(unittest.TestCase):
    def test_nya_fragor(self):
        self.assertEqual(tolka("is this the last lap")[0], "varv_kvar")
        self.assertEqual(tolka("am i within a second to leclerc")[0], "fram")
        self.assertEqual(tolka("should i box or retire")[0], "box_fraga")
        self.assertEqual(tolka("did i box are retire")[0], "box_fraga")

    def test_fraga_ar_ingen_asikt(self):
        from samtal import Samtal
        self.assertIsNone(Samtal._synpunkt("what is okay"))


class Depa(Hjalp):
    def test_ratt_namn_nar_flera_ar_i_depan(self):
        # 18:23-18:26: "Norris has pitted" for varje placering
        self.starta(pos=5)
        pl = self.s.plan
        a, b = bil_pa_plats(3, 5), bil_pa_plats(4, 5)
        nu = time.time()
        pl._depa_sedd = {a: nu - 15, b: nu - 2}
        pl.stabil_pos = 5
        self.s.t.bilar[a].pos, self.s.t.bilar[b].pos = 6, 7
        self.s.t.jag().pos = 4
        pl.ny_pos, pl.ny_pos_tid = 4, nu - 10
        pl._position_koll(nu)
        self.s.radio.tom()
        rad = fran(self.s.radio.texter(), "depa_forbi")
        self.assertTrue(rad and self.s.rapp.namn(a, "fram") in rad[0], rad)

    def test_placering_borjar_om_efter_flashback(self):
        self.starta(pos=7)
        self.s.plan.stabil_pos = 7
        self.s.plan.flashback()
        self.assertIsNone(self.s.plan.stabil_pos)


class Daack(Hjalp):
    def test_kalla_dack_hogst_tva_ganger(self):
        self.starta(varv=5, dackalder=5)
        pl = self.s.plan
        with mock.patch.object(pl.dack, "temp_larm",
                               return_value=("dack_kall", {"axel": "fronts", "temp": 70,
                                                           "nyckel": ("kall", "fram")})):
            texter = []
            for _ in range(8):
                texter += self.hort(250)
        self.assertIn(len(fran(texter, "dack_kall")), (1, 2), texter)   # forut fyra ganger


class Skada(Hjalp):
    def test_ingen_fraga_om_kand_skada(self):
        self.starta(delar={"front left wing": 90})
        t = {"ogiltig": False, "incident": False, "ren": True, "tid": 100.0, "basta": 90.0,
             "diff": None}
        text = self.s.rapp._tempo_rutin(t)
        self.assertTrue(fran([text], "svar_tempo_stort_tapp_skada"), text)


class Setup(Hjalp):
    def test_alla_installningar_och_utvardering(self):
        from dack import ANDRING, STEG
        for lista in ANDRING.values():
            for falt, r in lista:
                self.assertIn(falt, STEG)
                kod = f"setup_{falt}_{'upp' if r > 0 else 'ner'}"
                self.assertTrue(BANK.mallar.get(kod) and BANK.mallar.get(kod + "_utan"), kod)
        self.starta(**TT, setup=dict(SETUP))
        d = self.s.plan.dack
        d.provas = ("over", "ut", "bak_fjader", -1, 14, 12)
        self.s.t.setup = dict(SETUP, bak_fjader=12)
        text = d.utvardera(90.5, 90.2)
        self.assertTrue(fran([text], "setup_hjalpte_inte"), text)
        self.assertIn("bak_fjader-1", d._daliga("over", "ut"))

    def test_skillnad_mot_pb_i_ord(self):
        self.starta(**TT, setup=dict(SETUP))
        lista = self.s.plan.dack.pb_skillnad(dict(SETUP, bakvinge=35, bak_fjader=8))
        self.assertIn("more rear wing", lista)
        self.assertEqual(len(lista), 2)


class Minne(Hjalp):
    def test_svit_och_pb_trend(self):
        self.starta()
        m = self.s.plan.minne
        for _ in range(2):
            m.sparat_race = False
            m.spara_race(11, [93.4, 93.2, 93.9], pos=1, grid=3, varv_totalt=20)
        self.assertEqual(m.svit(11), 2)
        d = m.hamta(3)
        d["tt"]["historik"] = [["2026-11-01", 90500], ["2026-11-10", 90100]]
        self.s.t.bana = 3
        self.assertEqual(self.s.plan._pb_trend()["n"], 2)


class Radiotiming(Hjalp):
    def test_vanlig_info_vantar_vid_hard_inbromsning(self):
        self.starta()
        self.s.t.broms = 0.9
        self.assertTrue(self.s.plan._forare_upptagen())
        self.s.t.broms = 0.0
        self.assertFalse(self.s.plan._forare_upptagen())


if __name__ == "__main__":
    unittest.main()
