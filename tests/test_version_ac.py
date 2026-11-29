# Version ac: stallkamraten, batteritrenden, spelets idealvarv, stallorder, varvtiden,
# "what do you mean" och lite saktare tal.
import unittest

import installningar as I
import paketbyggare as P
from samtal import tolka
from tests.hjalp import BANK, JAG, bil_pa_plats, mock
from tests.test_logg_1030 import fran
from tests.test_logg_1101 import varv
from tests.test_version_z import Hjalp

LAG = bil_pa_plats(5, 4)            # Leclerc: P5 nar du ar P4, P4 nar du ar P5
TEAM = {JAG: 7, LAG: 7}


class Stallkamrat(Hjalp):
    def test_kontakt_ingen_domare(self):
        # Du kor som Lando: kontakt med Piastri ska inte till domarna
        self.starta(team=TEAM)
        self.s.skicka(P.kollision(self.s.st, 1, JAG, LAG, 1, JAG))
        texter = self.hort(12, team=TEAM)
        self.assertTrue(fran(texter, "stallkamrat_kontakt"), texter)
        self.assertFalse(fran(texter, "kontakt_domare") or fran(texter, "kontakt"), texter)

    def test_hans_straff_ger_inte_not_your_fault(self):
        self.starta(team=TEAM)
        self.s.skicka(P.straff(self.s.st, 1, 5, 3, LAG, JAG, spelare=JAG))
        texter = self.hort(6, team=TEAM)
        self.assertFalse(fran(texter, "domare_mot_dig_varning"), texter)

    def test_andra_bilar_som_forut(self):
        self.starta()
        # version ah: bara harda kontakter (grad 2) till domarna, efter 20 s
        self.s.skicka(P.kollision(self.s.st, 1, JAG, LAG, 2, JAG))
        texter = self.hort(26)
        self.assertTrue(fran(texter, "kontakt_domare"), texter)


class Batteritrend(Hjalp):
    def linje(self, nr, energi):
        self.s.kor(0.5, ers=dict(ers=energi))
        v = varv(nr, 93.0)
        self.s.plan.energi.varv_klart(v)

    def test_trend_nedat_sags_en_gang(self):
        self.starta(ers=dict(ers=4.0e6))
        fore = len(self.s.radio.spelat)
        for nr, e in ((3, 2.6e6), (4, 2.2e6), (5, 1.8e6), (6, 1.4e6), (7, 1.0e6)):
            self.linje(nr, e)
        texter = self.hort(5, ers=dict(ers=1.0e6))
        alla = [x["text"] for x in self.s.radio.spelat[fore:]]
        rad = fran(alla, "ers_trend_ner")
        self.assertEqual(len(rad), 1, alla)
        self.assertIn("0.4", rad[0])

    def test_ogonblicksvarde_sags_inte(self):
        # Batteriet tomms pa varje raksträcka: lagt for stunden ar normalt
        self.starta(ers=dict(ers=4.0e6))
        texter = self.hort(60, ers=dict(ers=0.3e6))
        self.assertFalse(fran(texter, "ers_lagt") or fran(texter, "ers_trend_ner"), texter)

    def test_attack_med_friskt_batteri(self):
        self.starta(ers=dict(ers=4.0e6), fram_ms=2500)
        self.linje(4, 3.5e6)
        texter = self.hort(3, ers=dict(ers=3.5e6), fram_ms=800)
        rad = fran(texter, "ers_attack")
        self.assertEqual(len(rad), 1, texter)
        self.assertIn("Verstappen", rad[0])

    def test_forsvar_med_lagt_batteri(self):
        self.starta(ers=dict(ers=4.0e6), bak_ms=2500)
        self.linje(4, 0.8e6)
        texter = self.hort(3, ers=dict(ers=0.8e6), bak_ms=700)
        self.assertEqual(len(fran(texter, "ers_forsvar_lagt")), 1, texter)

    def test_fragan_sager_trenden(self):
        self.starta(ers=dict(ers=4.0e6))
        for nr, e in ((3, 2.6e6), (4, 2.3e6), (5, 2.0e6), (6, 1.7e6)):
            self.linje(nr, e)
        svar = self.fraga("how's the battery", ers=dict(ers=1.7e6))
        self.assertIn("dropping about 0.3", svar[0])


class Idealvarv(Hjalp):
    def test_varvet_fore(self):
        self.starta(varv=5, distans=2000, pit_fonster=(6, 8, 9))
        texter = self.hort(3)
        self.assertEqual(len(fran(texter, "pit_ideal_nasta")), 1, texter)

    def test_fragar_pa_idealvarvet_och_ja_ger_box(self):
        self.starta(varv=6, distans=1000, pit_fonster=(6, 8, 9))
        texter = self.hort(3)
        self.assertTrue(fran(texter, "fraga_ideal_box"), texter)
        self.fraga("yes")
        self.assertEqual(self.s.samtal.box_varv, 6)

    def test_sista_varvet_i_fonstret(self):
        self.starta(varv=8, distans=1000, pit_fonster=(6, 8, 9))
        texter = self.hort(3)
        self.assertEqual(len(fran(texter, "pit_sista_fonster")), 1, texter)

    def test_inte_i_regn(self):
        self.starta(varv=6, distans=1000, pit_fonster=(6, 8, 9), vader=4)
        texter = self.hort(3)
        self.assertFalse(fran(texter, "fraga_ideal_box"), texter)

    def test_inte_nar_box_redan_bestamd(self):
        self.starta(varv=6, distans=1000, pit_fonster=(6, 8, 9))
        self.s.samtal.box_varv = 6
        texter = self.hort(3)
        self.assertFalse(fran(texter, "fraga_ideal_box"), texter)

    def test_aven_nar_dacken_racker(self):
        # Version ah: spelets fonster ar din plan, aven om slitaget racker (loggen 2026-11-07)
        self.starta(varv=6, distans=1000, pit_fonster=(6, 8, 9))
        with mock.patch.object(self.s.h, "slitage_takt", return_value=1.0):
            texter = self.hort(3)
        self.assertTrue(fran(texter, "fraga_ideal_box"), texter)


class Stallorder(Hjalp):
    FARSKA = {LAG: (17, 1)}

    def test_slapp_forbi_och_tack(self):
        lage = dict(team=TEAM, dackalder=14, andras_dack=self.FARSKA, bak_ms=700,
                    andras_fram_ms={bil_pa_plats(6, 4): 3000})
        self.starta(**lage)
        texter = self.hort(3, **lage)
        self.assertEqual(len(fran(texter, "stall_slapp_dack")), 1, texter)
        lage["andras_fram_ms"] = {bil_pa_plats(6, 5): 3000}
        texter = self.hort(3, pos=5, **lage)
        self.assertTrue(fran(texter, "stall_tack"), texter)

    def test_inte_om_nagon_hotar_bakom_honom(self):
        lage = dict(team=TEAM, dackalder=14, andras_dack=self.FARSKA, bak_ms=700)
        self.starta(**lage)                         # bilen bakom honom ligger 1,0 s efter
        texter = self.hort(3, **lage)
        self.assertFalse(fran(texter, "stall_slapp_dack"), texter)

    def test_andra_gangen(self):
        lage = dict(team=TEAM, dackalder=14, andras_dack=self.FARSKA, bak_ms=700,
                    andras_fram_ms={bil_pa_plats(6, 4): 3000})
        self.starta(**lage)
        self.hort(3, **lage)
        texter = self.hort(3, varv=7, **lage)
        self.assertEqual(len(fran(texter, "stall_slapp_igen")), 1, texter)

    def test_hall_placeringarna_och_bruten(self):
        lage = dict(team=TEAM, varv=17, pos=5, fram_ms=1000)
        self.starta(**lage)
        texter = self.hort(3, **lage)
        self.assertEqual(len(fran(texter, "stall_hall")), 1, texter)
        texter = self.hort(3, team=TEAM, varv=17, pos=4)
        self.assertEqual(len(fran(texter, "stall_hall_bruten")), 1, texter)

    def test_avstangt(self):
        lage = dict(team=TEAM, dackalder=14, andras_dack=self.FARSKA, bak_ms=700,
                    andras_fram_ms={bil_pa_plats(6, 4): 3000})
        self.starta(**lage)
        with mock.patch.object(I, "STALLORDER", False):
            texter = self.hort(3, **lage)
        self.assertFalse(fran(texter, "stall_slapp_dack"), texter)

    def test_du_ber_om_stallorder(self):
        self.assertEqual(tolka("tell him to let me through")[0], "stallorder")
        self.starta(team=TEAM)
        svar = self.fraga("tell him to let me through")
        self.assertTrue(fran(svar, "svar_stallorder_nej"), svar)


class Ovrigt(Hjalp):
    def test_varvtiden_fragan_sist(self):
        # Loggen 21:17: "You did a 1 38.8. That's 5.0 seconds off your best. Did something
        # happen? Your best lap is a 1 33.9." Fragan mitt i, en siffra efter.
        self.starta()
        for nr, tid in ((2, 94.0), (3, 93.9), (4, 94.1), (5, 98.8)):
            self.s.h.lagg_till(varv(nr, tid))
        text = self.s.rapp.tempo()
        self.assertTrue(text.rstrip().endswith("?"), text)
        self.assertIn("1 33.9", text)
        self.assertEqual(text.count("1 33.9"), 1, text)

    def test_what_do_you_mean_upprepar(self):
        # version ah: egen avsikt, upprepar nar ingen fraga pagar, stryker annars fragan
        self.assertEqual(tolka("are you mean i don't understand")[0], "forstar_inte")
        self.assertEqual(tolka("what do you mean")[0], "forstar_inte")

    def test_lite_saktare(self):
        # version am: rimligt varde, inte ditt val (talare 69 kor 1.75)
        self.assertTrue(0.5 <= I.TEMPO <= 3.0, I.TEMPO)


if __name__ == "__main__":
    unittest.main()
