# Radiokon: prioritet, aktualitet, avbrott, PTT och svarsfordrojning.
import unittest

from tests.hjalp import Klocka, TestRadio, mock


class RadioTest(unittest.TestCase):
    def setUp(self):
        self.k = Klocka()
        self.tyst = mock.patch("builtins.print"); self.tyst.start()
        self.r = TestRadio(self.k)

    def tearDown(self):
        self.tyst.stop(); self.r.stada()

    def test_prioritet_forst(self):
        r = self.r
        r.sag("normal", 3); r.sag("strategi", 2); r.sag("kritiskt", 1)
        r.tom()
        r.k.fram(4.5)          # version ap: efter tva i rad en kort paus innan det tredje
        r.tom()
        self.assertEqual(r.texter(), ["kritiskt", "strategi", "normal"])

    def test_utgangen_under_syntes_spelas_inte(self):
        r = self.r
        r.syntes_tid = 10                    # rosten tar langre tid an livstiden (8 s)
        r.sag("gammal info", 3)
        r.tom()
        self.assertEqual(r.texter(), [])

    def test_villkor_kontrolleras_igen_fore_uppspelning(self):
        r = self.r
        lage = {"pos": 4}
        r.sag("you're P4", 3, villkor=lambda: lage["pos"] == 4)
        r.under_syntes.append(lambda: lage.update(pos=5))   # andras medan rosten skapas
        r.tom()
        self.assertEqual(r.texter(), [])

    def test_nyare_om_samma_amne_ersatter_aven_under_syntes(self):
        r = self.r
        r.sag("gap 1.2", 3, amne="fram")
        r.under_syntes.append(lambda: r.sag("gap 0.8", 3, amne="fram"))
        r.tom()
        self.assertEqual(r.texter(), ["gap 0.8"])

    def test_kritiskt_avbryter_mindre_viktigt(self):
        r = self.r
        utfall = []
        r.sag("long chat about the weather", 4, efter=utfall.append)
        r.under_uppspelning.append(lambda: r.sag("red flag", 1))
        r.tom()
        self.assertEqual(r.texter(), ["long chat about the weather", "red flag"])
        self.assertFalse(r.spelat[0]["hel"])
        self.assertTrue(r.spelat[1]["hel"])
        self.assertEqual(utfall, [False])    # avbrutet = inte hört

    def test_kritiskt_avbryter_inte_kritiskt(self):
        r = self.r
        r.sag("safety car", 1)
        r.under_uppspelning.append(lambda: r.sag("red flag", 1))
        r.tom()
        self.assertEqual([s["hel"] for s in r.spelat], [True, True])

    def test_ptt_tystar_och_rensar_utom_kritiskt(self):
        r = self.r
        r.sag("routine", 3); r.sag("critical", 1)
        r.ptt_tryck()
        self.assertIsNone(r.steg())          # inget spelas medan du pratar
        r.ptt_slapp()
        r.tom()
        self.assertEqual(r.texter(), ["critical"])

    def test_ptt_avbryter_pagaende_tal(self):
        r = self.r
        r.sag("gap ahead is two seconds", 3)
        r.under_uppspelning.append(r.ptt_tryck)
        r.tom()
        self.assertFalse(r.spelat[0]["hel"])

    def test_kritiskt_under_ptt_vantar_och_tappar_inte_tiden(self):
        r = self.r
        r.ptt_tryck()
        r.sag("safety car", 1)               # livstid 12 s
        self.k.fram(13)                      # du pratar i 13 s
        r.ptt_slapp()
        r.tom()
        self.assertEqual(r.texter(), ["safety car"])

    def test_svar_har_fordrojning_och_inget_hinner_fore(self):
        r = self.r
        r.ptt_tryck(); self.k.fram(1.5); r.ptt_slapp()
        r.sag("routine info", 3)             # kommer medan svaret raknas fram
        start = self.k()
        r.sag("Loud and clear.", 2, fran_forare=True, fordrojning=1.5)
        self.assertIsNone(r.steg())          # varken svaret (paus) eller rutin far borja
        self.k.fram(1.6)
        r.tom()
        self.assertEqual(r.texter()[0], "Loud and clear.")
        self.assertGreaterEqual(r.spelat[0]["start"] - start, 1.5)

    def test_svarsfonster_haller_rutin_efter_ptt(self):
        r = self.r
        r.ptt_tryck(); r.ptt_slapp()
        r.sag("routine", 3)
        self.assertIsNone(r.steg())
        self.k.fram(3.1)                     # inget svar kom (t.ex. inget hördes)
        r.tom()
        self.assertEqual(r.texter(), ["routine"])

    def test_blockerad_radio(self):
        r = self.r
        r.satt_blockerad(True)
        self.assertFalse(r.sag("routine", 3))
        self.assertTrue(r.sag("answer", 2, fran_forare=True))
        r.tom()
        self.assertEqual(r.texter(), ["answer"])

    def test_tyst_lage_slapper_bara_viktigt(self):
        r = self.r
        r.tyst_till = self.k() + 60
        self.assertFalse(r.sag("routine", 3))
        self.assertTrue(r.sag("box box", 2))

    def test_lag_prio_vantar_inte_i_ko(self):
        r = self.r
        r.sag("routine", 3)
        self.assertFalse(r.sag("joke", 4))

    def test_aterkoppling_bara_nar_det_spelats(self):
        r = self.r
        utfall = []
        r.sag("a", 3, efter=utfall.append, amne="x")
        r.sag("b", 3, efter=utfall.append, amne="x")     # ersatter a
        r.tom()
        self.assertEqual(utfall, [False, True])

    def test_aldrig_uppspelat_efter_giltighetstid(self):
        r = self.r
        for i in range(6):
            r.sag(f"message number {i} with some length to it", 3)
        r.tom()
        for s in r.spelat:
            self.assertLessEqual(s["start"], s["giltig_till"])
        self.assertLess(len(r.spelat), 6)    # resten hann bli gamla


if __name__ == "__main__":
    unittest.main()
