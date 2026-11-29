# Version al: listan med 20 punkter (rosterna, time trial utan tilt, avgorande lagen i racet,
# personlig radio check, interna skamt). Nya funktioner: testerna visar beteendet.
import os
import re
import shutil
import sys
import tempfile
import time
import types
import unittest

import fokus as F
import radio
from radio import STAMNINGAR, STAMNING_KOD
from tests.hjalp import BANK, JAG, bil_pa_plats, mock
from tests.test_logg_1030 import fran
from tests.test_logg_1101 import varv
from tests.test_version_z import Hjalp

TT = 18
TT_LAGE = dict(sessionstyp=TT, slitage=(0, 0, 0, 0), tt=(70233, 70080),
               tt_sektorer=(23000, 26000, 21080))
SIFFRA = re.compile(r"\d")


def tt_varv(nr, tid=71.0, ogiltig=False):
    v = varv(nr, tid, ogiltig=ogiltig)
    v["incident"] = False
    return v


# ---------- 1: bara den milda glada rosten ----------
class MildGlad(unittest.TestCase):
    def test_bara_glad_utan_ton(self):
        self.assertEqual(set(STAMNINGAR), {"glad"})
        self.assertEqual(STAMNINGAR["glad"].get("ton", 0), 0)
        self.assertNotIn("variation", STAMNINGAR["glad"])
        self.assertEqual({n for n, _ in STAMNING_KOD}, {"glad"})


# ---------- 2-3: ny ingenjorsrost och stallchefen ----------
class FalskPiper:
    def __init__(self, talare):
        self.config = types.SimpleNamespace(num_speakers=talare)


class Roster(unittest.TestCase):
    def setUp(self):
        self.mapp = tempfile.mkdtemp()
        self.tyst = mock.patch("builtins.print"); self.tyst.start()
        piper = types.ModuleType("piper")
        piper.SynthesisConfig = lambda **kw: types.SimpleNamespace(**kw)
        self.moduler = mock.patch.dict(sys.modules, {"piper": piper})
        self.moduler.start()

    def tearDown(self):
        self.moduler.stop(); self.tyst.stop()
        shutil.rmtree(self.mapp, ignore_errors=True)

    def radio(self, talare_i_rosten, **kw):
        with mock.patch.object(radio, "ladda_rost", return_value=FalskPiper(talare_i_rosten)):
            return radio.Radio(self.mapp, "en_GB-vctk-medium.onnx", 1.75, True, 2.0, 1, "cache",
                               starta=False, **kw)

    def test_talare_och_stallchef_i_samma_modell(self):
        r = self.radio(109, talare=69, chef_talare=76, chef_tempo=1.1)
        self.assertEqual(r.syntes.speaker_id, 69)
        self.assertEqual(r.syntes.length_scale, 1.75)
        self.assertTrue(r.har_stallchef)
        self.assertEqual((r.chef_syntes.speaker_id, r.chef_syntes.length_scale), (76, 1.1))

    def test_ny_talare_ger_egen_cache(self):
        a = self.radio(109, talare=69)
        b = self.radio(109, talare=70)
        self.assertNotEqual(a._nyckel(None), b._nyckel(None))

    def test_gamla_rosten_har_ingen_stallchef(self):
        r = self.radio(1, talare=69, chef_talare=76)
        self.assertIsNone(r.syntes.speaker_id)
        self.assertFalse(r.har_stallchef)


class Stallchef(Hjalp):
    def test_vinst_och_pall(self):
        for pos, kod in ((1, "stallchef_vinst"), (3, "stallchef_pall")):
            self.setUp()
            self.starta(pos=pos, grid=pos)
            self.s.plan.malgang()
            spelat = [x for x in self.s.radio.spelat] + []
            self.s.radio.tom()
            chef = [x for x in self.s.radio.spelat if x["roll"] == "stallchef"]
            self.assertEqual(len(chef), 1, self.s.radio.texter())
            self.assertTrue(fran([chef[0]["text"]], kod), chef)
            self.tearDown()
        self.setUp()

    def test_ingen_stallchef_utanfor_pallen(self):
        self.starta(pos=5, grid=5)
        self.s.plan.malgang()
        self.s.radio.tom()
        self.assertFalse([x for x in self.s.radio.spelat if x["roll"] == "stallchef"])

    def test_en_skarp_order_per_pass(self):
        self.starta()
        self.assertTrue(self.s.plan.stallchef("stallchef_banan", order=True))
        self.assertFalse(self.s.plan.stallchef("stallchef_lugnt_varv", order=True))


# ---------- 5-10: time trial ----------
class TimeTrial(Hjalp):
    def test_tre_ogiltiga_i_rad(self):
        self.starta(**TT_LAGE)
        f = self.s.plan.fokus
        f.tt_varv(tt_varv(2, ogiltig=True))
        f.tt_varv(tt_varv(3, ogiltig=True))
        self.assertFalse(fran(self.hort(2, **TT_LAGE), "tt_ogiltiga_i_rad"))
        f.tt_varv(tt_varv(4, ogiltig=True))
        texter = self.hort(4, **TT_LAGE)
        self.assertTrue(fran(texter, "tt_ogiltiga_i_rad"), texter)
        f.tt_varv(tt_varv(5, ogiltig=True))
        self.assertFalse(fran(self.hort(4, **TT_LAGE), "tt_ogiltiga_i_rad"))   # bara en gang

    def test_omstart_ger_lugn_paminnelse_efter_en_stund(self):
        self.starta(forarstatus=1, **TT_LAGE)
        self.s.plan.fokus.omstart()
        self.assertFalse(fran(self.hort(2, forarstatus=1, **TT_LAGE), "tt_lugn"))
        texter = self.hort(5, forarstatus=1, **TT_LAGE)
        self.assertTrue(fran(texter, "tt_lugn"), texter)
        self.s.plan.fokus.omstart()                       # inte varje gang
        self.assertFalse(fran(self.hort(8, forarstatus=1, **TT_LAGE), "tt_lugn"))

    def test_omstart_i_garaget_raknas_inte(self):
        self.starta(forarstatus=1, **TT_LAGE)
        self.s.kor(1, prata=False, forarstatus=0, **TT_LAGE)
        self.s.plan.fokus.omstart()
        self.assertFalse(fran(self.hort(8, forarstatus=0, **TT_LAGE), "tt_lugn"))

    def test_manga_krascher_ger_stallchefen(self):
        self.starta(forarstatus=1, **TT_LAGE)
        texter = []
        for _ in range(3):
            self.s.plan.fokus.omstart()
            texter += self.hort(20, forarstatus=1, **TT_LAGE)
        chef = [x for x in self.s.radio.spelat if x["roll"] == "stallchef"]
        self.assertEqual(len(chef), 1, texter)
        self.assertTrue(fran([chef[0]["text"]], "stallchef_lugnt_varv"))

    def test_ojamn_sektor(self):
        self.starta(**TT_LAGE)
        f = self.s.plan.fokus
        tider = [(23.0, 26.0, 21.0), (23.1, 26.6, 21.0), (23.0, 25.7, 21.1),
                 (23.0, 26.9, 21.0), (23.1, 26.1, 21.0)]
        for nr, s in enumerate(tider, start=2):
            self.s.t.sektorer[JAG] = {"varv": nr, "s": s, "giltig": True, "nu": time.time(),
                                      "basta": None}
            f.tt_varv(tt_varv(nr))
        texter = self.hort(4, **TT_LAGE)
        rad = fran(texter, "tt_jamnhet")
        self.assertTrue(rad, texter)
        self.assertIn("2", rad[0])

    def test_sammanfattning_i_garaget(self):
        self.starta(**TT_LAGE)
        f = self.s.plan.fokus
        self.s.t.tt_pb = 70080
        f.run_varv = [tt_varv(2, 71.0), tt_varv(3, 70.3), tt_varv(4, 69.0, ogiltig=True)]
        text = f.garage(True)
        self.assertTrue(fran([text], "garage_run"), text)
        self.assertIn("1 10.3", text)
        self.assertIn("two tenths", text)
        f.run_varv = [tt_varv(5, 70.0)]
        self.assertTrue(fran([f.garage(True)], "garage_run_pb"))
        f.run_varv = [tt_varv(6, 69.0, ogiltig=True)]
        self.assertTrue(fran([f.garage(True)], "garage_inga_rena"))


# ---------- 11-15: race ----------
class Race(Hjalp):
    def test_track_limits_order_pa_slutet(self):
        self.starta(varv=19, cc_varningar=1)
        self.assertFalse([x for x in self.hort(3, varv=19, cc_varningar=1) if "lines" in x])
        self.hort(3, varv=19, cc_varningar=2)
        chef = [x for x in self.s.radio.spelat if x["roll"] == "stallchef"]
        self.assertTrue(chef and fran([chef[0]["text"]], "stallchef_banan"), chef)

    def test_inte_order_tidigt_i_racet(self):
        self.starta(varv=10, cc_varningar=2)
        self.hort(5, varv=10, cc_varningar=2)
        self.assertFalse([x for x in self.s.radio.spelat if x["roll"] == "stallchef"])

    def test_sista_varvet_pallen_inom_rackhall(self):
        self.starta(varv=19, pos=4, fram_ms=1000, distans=4000.0)
        texter = self.hort(4, varv=20, pos=4, fram_ms=1000, distans=600.0)
        # version ap: utan "Last lap" nar sista varvet redan sagts
        self.assertTrue(fran(texter, "sista_varvet_pall") or fran(texter, "sista_varvet_pall_kort"),
                        texter)

    def test_inte_pallrad_langt_efter(self):
        self.starta(varv=19, pos=4, fram_ms=4000, distans=4000.0)
        texter = self.hort(4, varv=20, pos=4, fram_ms=4000, distans=600.0)
        self.assertFalse(fran(texter, "sista_varvet_pall"), texter)

    def test_start_varv1_och_mal_fran_minnet(self):
        self.starta(pos=6, grid=6)
        self.s.plan.minne.spara_race(11, [93.4, 93.2, 93.9], pos=4, grid=9, varv_totalt=20)
        text = self.s.rapp.forstart(minne=self.s.plan._minne_forstart())
        self.assertTrue([m for m in BANK.mallar["start_varv1"] if m in text], text)
        self.assertTrue([m for m in BANK.mallar["minne_mal_battre"]
                         if m.format(pos=4) in text], text)

    def test_forsvar_med_sektorn(self):
        self.starta(pos=4, bak_ms=700)
        bak = bil_pa_plats(5, 4)
        nu = time.time()
        self.s.t.sektorer[JAG] = {"varv": 4, "s": (30.0, 31.0, 29.0), "giltig": True, "nu": nu}
        self.s.t.sektorer[bak] = {"varv": 4, "s": (30.1, 30.6, 29.0), "giltig": True, "nu": nu}
        text = self.s.plan._forsvar(bak)
        self.assertTrue(fran([text], "forsvar_sektor") or fran([text], "forsvar_kurva"), text)
        self.assertIn("sector 2", text)

    def test_daktaktik_utan_siffror(self):
        fram = bil_pa_plats(3, 4)
        self.starta(pos=4, dackalder=4, andras_dack={fram: (17, 12)})
        rv = self.s.plan.rivaler
        with mock.patch.object(rv, "tappar", return_value=True):   # version am: han tappar
            text = rv.taktik_text(fram, "fram")
        self.assertTrue(fran([text], "rival_taktik_fram_aldre"), text)
        self.assertFalse(SIFFRA.search(text), text)


# ---------- 18: personlig radio check ----------
class RadioCheck(Hjalp):
    def test_time_trial_med_banan(self):
        self.starta(bana=11, **TT_LAGE)
        with mock.patch("samtal.RADIO_CHECK_PERSONLIG", 1.0):
            svar = self.fraga("radio check", bana=11, **TT_LAGE)
        self.assertTrue(fran(svar, "svar_radio_check_tt"), svar)
        self.assertIn("Monza", svar[0])

    def test_griden_med_forra_resultatet(self):
        self.starta(varv=1, fart=0, bana=11)
        self.s.t.lampor_ute = False
        self.s.plan.minne.spara_race(11, [93.4, 93.2, 93.9], pos=4, grid=9, varv_totalt=20)
        with mock.patch("samtal.RADIO_CHECK_PERSONLIG", 1.0):
            text = self.s.samtal._radio_check(None)
        self.assertTrue(fran([text], "svar_radio_check_bana_minne"), text)
        self.assertIn("P4", text)


# ---------- 7: en kurva i taget ----------
class EnKurva(Hjalp):
    def test_samma_kurva_tva_varv_ger_fokus(self):
        self.starta(**TT_LAGE)
        c = self.s.plan.coach
        from coach import Varv

        def jamfor(v, ref):
            c._jamfor_plats = "at Turn 4"
            return "You lost two tenths at Turn 4."
        c.basta = (Varv(1), 70.0)
        rader = []
        with mock.patch.object(c, "jamfor", side_effect=jamfor):
            for nr in (2, 3, 4):
                c.nu_varv = Varv(nr)
                c.nu_varv.prov = {b: (0, 200, 0, 1) for b in range(0, 600)}
                c.varv_klart(dict(tt_varv(nr, 70.5), tid=70.5))
                rader.append(c.rad[1])
        self.assertFalse(fran([rader[0]], "coach_fokus"))
        self.assertTrue([m for m in BANK.mallar["coach_fokus"] if m in rader[1]], rader)
        self.assertFalse([m for m in BANK.mallar["coach_fokus"] if m in rader[2]], rader)


# ---------- 19: interna skamt ----------
class Skamt(Hjalp):
    def test_kurva_med_manga_track_limits_alla_pass(self):
        self.starta(bana=11)
        tv = self.s.plan.tavling
        with mock.patch.object(self.s.plan.coach.kurvor, "etikett", return_value="Turn 4"):
            texter = [tv._kurv_skamt(500.0) for _ in range(5)]
        self.assertEqual(texter[:3], [None, None, None])
        self.assertTrue(fran([texter[3]], "skamt_kurva"), texter)
        self.assertIsNone(texter[4])                       # ett per pass
        self.assertIn("Turn 4", texter[3])


# ---------- 17: red mist (bara loggen) ----------
class RedMist(unittest.TestCase):
    def test_rattkorrigeringar_raknas_per_varv(self):
        from telemetri import Telemetri
        t = Telemetri()
        t.fart = 200
        for s in [0.0, 0.1, 0.0, 0.1, 0.0, 0.1, 0.12, 0.13]:
            t._styr(s)
        self.assertEqual(t.ta_styr_vandningar(), 4)
        self.assertIsNone(t.ta_styr_vandningar())
        t.fart = 50                                        # langsamt: raknas inte
        for s in [0.0, 0.3, 0.0, 0.3]:
            t._styr(s)
        self.assertIsNone(t.ta_styr_vandningar())


if __name__ == "__main__":
    unittest.main()
