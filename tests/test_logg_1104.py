# Version ae: fran raceloggen 2026-11-04 (version ad).
import unittest

from samtal import GISSNINGSBARA, normal
from tests.hjalp import BANK, mock
from tests.test_logg_1030 import fran
from tests.test_version_z import Hjalp

TT = 18


def bara_fran(texter, kod):
    """Texterna som kommer fran mallen kod."""
    return [t for t in texter if any(t.startswith(m.split("{")[0]) for m in BANK.mallar[kod])]


class GissningIRacet(Hjalp):
    """Loggen: 'how did out' -> \"Say again, was that how did the race go?\" mitt i racet."""

    def test_debrief_foreslas_inte_under_racet(self):
        self.starta()
        svar = self.fraga("how did out")
        self.assertFalse(any("race go" in s or "debrief" in s for s in svar), svar)

    def test_malvarv_foreslas_inte_i_racet(self):
        # Loggen: 'target' -> \"Did you mean target lap?\" i racet (malvarv finns bara i time trial)
        self.starta()
        svar = self.fraga("target")
        self.assertFalse(any("target" in s for s in svar), svar)

    def test_andra_forsoket_foreslar_inte_debrief_under_racet(self):
        self.starta()
        svar = self.gissat("how did the race go")
        self.assertFalse(any("race go" in s for s in svar), svar)
        self.assertTrue(fran(svar, "svar_otydlig"), svar)

    def test_malvarv_foreslas_i_time_trial(self):
        self.starta(sessionstyp=TT, varv_totalt=0)
        svar = self.fraga("target", sessionstyp=TT, varv_totalt=0)
        self.assertTrue(svar and "target lap" in svar[0], svar)

    def test_debrief_foreslas_efter_malgang(self):
        self.starta()
        self.s.kor(2, resultat=3)
        # Version ag: gissningar kraver 0,7 i likhet ("how did out" ar 0,6)
        svar = self.fraga("how did it go", resultat=3)
        self.assertTrue(svar and "how did the race go" in svar[0], svar)

    def test_andra_gissningar_fungerar_i_racet(self):
        self.starta()
        svar = self.gissat("check damage")
        self.assertTrue(fran(svar, "fraga_menade"), svar)

    def test_debrief_fortfarande_gissningsbar_i_listan(self):
        # Listan till taligenkanningen ar oforandrad. Lagets filter sitter i samtal.
        self.assertIn(normal("how did the race go"), GISSNINGSBARA)


class LangtRace(Hjalp):
    """Loggen: \"16 places gone, but it's a long race.\" pa varv 1 av 5."""

    def tapp(self, varv, totalt):
        self.starta(varv=varv, varv_totalt=totalt, pos=3)
        self.s.kor(30, varv=varv, varv_totalt=totalt, pos=3)
        self.s.radio.spelat.clear()
        self.s.kor(40, varv=varv, varv_totalt=totalt, pos=19)
        return self.s.radio.texter()

    def test_kort_race_inget_long_race(self):
        texter = self.tapp(1, 5)
        tapp = [t for t in texter if "16" in t or "places" in t or "lost" in t.lower()]
        self.assertTrue(tapp, texter)
        for t in texter:
            self.assertNotIn("long race", t.lower(), texter)
            self.assertNotIn("plenty of time", t.lower(), texter)
            self.assertNotIn("Long race", t, texter)

    def test_mallarna_for_langt_race_finns(self):
        self.assertTrue(BANK.mallar.get("stort_tapp_langt"))
        for m in BANK.mallar["stort_tapp"]:
            self.assertNotIn("long race", m.lower())
            self.assertNotIn("plenty of time", m.lower())


    def test_langt_race_far_long_race(self):
        with mock.patch("random.random", return_value=0.0):
            texter = self.tapp(1, 20)
        self.assertTrue(fran(texter, "stort_tapp_langt"), texter)

    def test_genomgang_kort_race_inget_long_race(self):
        self.starta(varv=1, varv_totalt=5, pos=15, grid=15)
        with mock.patch("random.random", return_value=0.0):
            text = self.s.rapp.forstart() or ""
        self.assertTrue(any(m in text for m in BANK.mallar["start_mal_bak"]), text)
        self.assertNotIn("Long race", text)

    def test_genomgang_langt_race_kan_saga_long_race(self):
        self.starta(varv=1, varv_totalt=20, pos=15, grid=15)
        with mock.patch("random.random", return_value=0.0):
            text = self.s.rapp.forstart() or ""
        self.assertTrue(any(m in text for m in BANK.mallar["start_mal_bak_langt"]), text)


class Retire(Hjalp):
    """Loggen: \"Okay, understood. Not our day, bring it home.\" efter 'retire the car'.
    \"Bring it home\" betyder att ta bilen i mal, alltsa motsatsen till att bryta."""

    def test_retire_sager_inte_bring_it_home(self):
        for m in BANK.mallar["svar_retire"]:
            self.assertNotIn("bring it home", m.lower())


if __name__ == "__main__":
    unittest.main()


# ---------- Loggen 2026-11-04 21:20 (version ad) ----------
from tests.test_version_ac import LAG, TEAM   # noqa: E402


class HallPlaceringar(Hjalp):
    """Loggen 21:21:10 \"Chris, we said hold positions.\" sex sekunder INNAN ordern
    \"Hold positions, no fighting with Piastri\" spelades, och det pa varv 1 av 5."""

    def test_ingen_tillrattavisning_innan_ordern_horts(self):
        lage = dict(team=TEAM, varv=17, pos=5, fram_ms=1000)
        self.starta(**lage)
        koade = []
        sag = self.s.radio.sag
        self.s.radio.sag = lambda text, *a, **k: koade.append(text) or sag(text, *a, **k)
        self.s.kor(0.5, prata=False, **lage)                  # ordern koas men hors inte an
        self.s.kor(2, prata=False, team=TEAM, varv=17, pos=4)  # du kor om honom
        texter = self.hort(15, team=TEAM, varv=17, pos=4)
        self.assertFalse(fran(koade, "stall_hall_bruten"), koade)
        self.assertFalse(fran(texter, "stall_hall_bruten"), texter)

    def test_tillrattavisning_efter_hord_order(self):
        lage = dict(team=TEAM, varv=17, pos=5, fram_ms=1000)
        self.starta(**lage)
        texter = self.hort(5, **lage)
        self.assertEqual(len(fran(texter, "stall_hall")), 1, texter)
        texter = self.hort(5, team=TEAM, varv=17, pos=4)
        self.assertEqual(len(fran(texter, "stall_hall_bruten")), 1, texter)

    def test_inte_forsta_halvan_av_racet(self):
        lage = dict(team=TEAM, varv=1, varv_totalt=5, pos=5, fram_ms=1000)
        self.starta(**lage)
        texter = self.hort(10, **lage)
        self.assertFalse(fran(texter, "stall_hall"), texter)

    def test_andra_halvan_av_ett_kort_race(self):
        lage = dict(team=TEAM, varv=3, varv_totalt=5, pos=5, fram_ms=1000)
        self.starta(**lage)
        texter = self.hort(10, **lage)
        self.assertEqual(len(fran(texter, "stall_hall")), 1, texter)


class BerattelseVidSessionsbyte(Hjalp):
    """Loggen 21:29:05: spelet bytte session vid mallinjen. Malgangsrepliken kom, men
    berattelsen uteblev: varven och handelserna nollstalldes fore malgangen."""

    def lopp(self):
        from tests.test_logg_1101 import varv
        self.starta(varv=5, varv_totalt=5, pos=3, grid=8, distans=4900)
        for nr, pos in {1: 5, 2: 5, 3: 4, 4: 3}.items():
            v = varv(nr, 93.0 + nr * 0.1)
            v["pos"] = pos
            self.s.h.lagg_till(v)
        self.s.plan.berattelse.kontakt("Hamilton")
        self.s.radio.spelat.clear()

    def test_berattelsen_kommer_trots_sessionsbyte(self):
        self.lopp()
        self.s.kor(1, uid=777, resultat=3, prata=False)       # nytt ID och "finished" samtidigt
        self.s.kor(40, uid=777, resultat=3, fart=100)
        texter = self.s.radio.texter()
        self.assertTrue(any(t.startswith(m) for t in texter
                            for m in BANK.mallar["berattelse_intro"]), texter)
        self.assertTrue(any("Hamilton" in t for t in texter), texter)

    def test_nollstalls_efter_malgangen(self):
        self.lopp()
        self.s.kor(1, uid=777, resultat=3, prata=False)
        self.s.kor(2, uid=777, resultat=3, fart=100, prata=False)
        self.assertEqual(self.s.h.varv, [])                  # nasta lopp borjar rent
        self.assertIn("Hamilton", self.s.samtal._berattelse(None))   # debrief i menyn

    def test_racet_sparas_i_minnet(self):
        from minne import Minne
        import installningar as I
        self.lopp()
        self.s.kor(1, uid=777, resultat=3, prata=False)
        self.s.kor(2, uid=777, resultat=3, fart=100, prata=False)
        self.assertEqual(Minne(I.MINNE).senaste_race(11)["pos"], 3)

    def test_sessionsbyte_mitt_i_loppet_nollstaller_direkt(self):
        self.lopp()
        self.s.kor(1, uid=777, varv=3, distans=2000, prata=False)
        self.assertEqual(self.s.h.varv, [])
