# Version z: andra forsoket i taligenkanningen ("Did you mean ...?"), ERS och overtake
# (fas 2 steg 7) och strategimotorn (fas 2 steg 6).
import unittest

import paketbyggare as P
from samtal import tolka
from tests.hjalp import BANK, JAG, SystemTest, mock
from tests.test_logg_1030 import fran
from tests.test_logg_1101 import varv


class Hjalp(SystemTest):
    def fraga(self, text, sek=6, sakerhet=0.95, **kw):
        fore = len(self.s.radio.spelat)
        self.s.sag(text, sakerhet=sakerhet)
        self.s.kor(sek, **kw)
        return [x["text"] for x in self.s.radio.spelat[fore:] if x["fran_forare"]]

    def hort(self, sek, **kw):
        fore = len(self.s.radio.spelat)
        self.s.kor(sek, **kw)
        return [x["text"] for x in self.s.radio.spelat[fore:]]

    def gissat(self, gissning, sek=1.6):
        """Som nar taligenkanningen inte horde nagot men andra forsoket hittade en fras."""
        fore = len(self.s.radio.spelat)
        self.s.radio.ptt_tryck()
        self.k.fram(sek)
        self.s.radio.ptt_slapp()
        self.s.motor.inkommande.put(("", 0.0, sek, 0, gissning))
        self.s.motor.lyssna_av()
        self.s.kor(6)
        return [x["text"] for x in self.s.radio.spelat[fore:] if x["fran_forare"]]


class AndraForsoket(Hjalp):
    def test_gissning_ger_did_you_mean(self):
        self.starta()
        svar = self.gissat("check damage")
        self.assertTrue(fran(svar, "fraga_menade"), svar)
        self.assertIn("check damage", svar[0])
        svar = self.fraga("yes")
        self.assertTrue(svar and not fran(svar, "svar_otydlig"), svar)

    def test_kommando_gissas_aldrig(self):
        self.starta()
        svar = self.gissat("box box")
        self.assertTrue(fran(svar, "svar_otydlig"), svar)
        self.assertIsNone(self.s.samtal.box_varv)

    def test_fyra_falt_fungerar_fortfarande(self):
        self.starta()
        self.assertTrue(self.fraga("gap ahead"))


class Ers(Hjalp):
    def test_batterisvaret_ar_spelets_varden(self):
        self.starta(ers=dict(ers=2.4e6, ers_lage=1, ers_mguk=1.0e6, ers_mguh=0.2e6,
                             ers_grans=2.0e6, ers_anvant=1.8e6))
        svar = self.fraga("how's the battery")
        self.assertEqual(len(svar), 1, svar)
        for del_ in ("2.4 megajoules", "Deploy mode medium.", "You've deployed 1.8 this lap.",
                     "Harvested 1.2 of 2.0 allowed this lap."):
            self.assertIn(del_, svar[0])

    def test_ers_fel_ar_kritiskt(self):
        self.starta(ers_fel=0)
        self.s.kor(2, ers_fel=1)
        spelat = [x for x in self.s.radio.spelat if fran([x["text"]], "ers_fel")]
        self.assertEqual(len(spelat), 1)
        self.assertEqual(spelat[0]["prio"], 1)

    # "Lagt batteri" for stunden ar ersatt av trenden vid linjen (version ac, test_version_ac)


class Overtake(Hjalp):
    def test_race_control_slar_pa_och_av(self):
        self.starta()
        self.s.skicka(P.event("OVEN", self.s.st, 1, spelare=JAG))
        texter = self.hort(3)
        self.assertTrue(fran(texter, "overtake_pa"), texter)
        self.s.skicka(P.event("OVDI", self.s.st, 2, spelare=JAG))
        texter = self.hort(3)
        self.assertTrue(fran(texter, "overtake_av"), texter)
        svar = self.fraga("is overtake available")
        self.assertTrue(fran(svar, "svar_overtake_avstangt"), svar)

    def test_tillganglig_nar_bilen_framfor_ar_nara(self):
        self.starta(fram_ms=800, overtake=(0, 0, 0, {}))
        texter = self.hort(3, overtake=(1, 0, 0, {}))
        rad = fran(texter, "overtake_tillganglig")
        self.assertEqual(len(rad), 1, texter)
        self.assertIn("Verstappen", rad[0])        # bilen framfor P4 ar P3 = Verstappen

    def test_inte_nar_bilen_framfor_ar_langt_bort(self):
        self.starta(fram_ms=3000, overtake=(0, 0, 0, {}))
        texter = self.hort(3, overtake=(1, 0, 0, {}))
        self.assertEqual(fran(texter, "overtake_tillganglig"), [])

    def test_bara_en_gang_per_varv(self):
        self.starta(fram_ms=800, overtake=(0, 0, 0, {}))
        self.hort(3, overtake=(1, 0, 0, {}))
        self.hort(2, overtake=(0, 0, 0, {}))
        texter = self.hort(3, overtake=(1, 0, 0, {}))
        self.assertEqual(fran(texter, "overtake_tillganglig"), [])

    def test_forsvara_nar_bilen_bakom_slar_pa(self):
        from tests.hjalp import bil_pa_plats
        bak = bil_pa_plats(5, 4)
        self.starta(bak_ms=700, overtake=(0, 0, 0, {bak: 0}))
        texter = self.hort(3, overtake=(0, 0, 0, {bak: 1}))
        rad = fran(texter, "forsvara_overtake")
        self.assertEqual(len(rad), 1, texter)

    def test_fragan_overtake(self):
        self.starta(overtake=(1, 0, 0, {}))
        svar = self.fraga("is overtake available", overtake=(1, 0, 0, {}))
        self.assertTrue(fran(svar, "svar_overtake_tillganglig"), svar)
        self.s.kor(1, overtake=(0, 0, 350, {}))
        svar = self.fraga("overtake")
        self.assertEqual(fran(svar, "svar_overtake_avstand"), ["Overtake available in 350 metres."])


class Strategimotor(Hjalp):
    def plan(self, takt, **lage):
        self.starta(**lage)
        with mock.patch.object(self.s.h, "slitage_takt", return_value=takt):
            return self.s.plan.strategi.berakna()

    def test_ett_stopp(self):
        # varv 5 av 20, 20 % in pa varvet, 21 % slitage, 5 %/varv: slut efter 10,8 varv
        p = self.plan(5.0)
        self.assertEqual(p, {"stopp": 1, "varv": 16, "slut": None})

    def test_inga_stopp(self):
        self.assertEqual(self.plan(2.0), {"stopp": 0, "varv": None, "slut": 53})

    def test_tva_stopp(self):
        self.assertEqual(self.plan(10.0), {"stopp": 2, "varv": 10, "slut": None})

    def test_regn_ingen_plan(self):
        self.assertIsNone(self.plan(5.0, vader=4))

    def test_utan_takt_ingen_plan(self):
        self.assertIsNone(self.plan(None))

    def test_fragan(self):
        self.starta(pit_fonster=(0, 0, 0))       # version ah: utan spelets fonster
        with mock.patch.object(self.s.h, "slitage_takt", return_value=5.0):
            svar = self.fraga("how many stops")
        self.assertTrue(fran(svar, "strategi_ett_stopp"), svar)
        self.assertIn("16", svar[0])

    def test_fragan_utan_data(self):
        self.starta()
        svar = self.fraga("how many stops")             # spelets fonster = planen (version ah)
        self.assertEqual(len(svar), 1, svar)
        self.assertTrue(fran(svar, "strategi_fonster"), svar)
        self.s.kor(1, pit_fonster=(0, 0, 0))
        svar = self.fraga("how many stops")
        self.assertTrue(fran(svar, "svar_strategi_for_tidigt"), svar)

    def test_rutinradion_sager_planen(self):
        self.starta(pit_fonster=(0, 0, 0))       # version ah: utan spelets fonster
        for nr in (2, 3, 4):
            v = varv(nr, 92.0)
            v.update(slitage=10 + nr * 3, pos=4)
            self.s.h.lagg_till(v)
        with mock.patch.object(self.s.h, "slitage_takt", return_value=5.0):
            k = self.s.plan.strategi.kandidat(False)
            self.assertEqual(k[0:2], (50, (1, 16)))
            self.assertIsNone(self.s.plan.strategi.kandidat(True))   # box redan bestamd

    def test_tolkning(self):
        for t in ("how many stops", "how many more stops", "do we need to pit",
                  "one stop or two"):
            self.assertEqual(tolka(t)[0], "stopp_antal", t)
        self.assertEqual(tolka("i need to box")[0], "box")
        self.assertEqual(tolka("how's the battery")[0], "batteri")
        self.assertEqual(tolka("can i use overtake")[0], "overtake_fraga")


if __name__ == "__main__":
    unittest.main()
