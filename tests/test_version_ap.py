# Version ap: loggarna 2026-11-27 och listan med 15 punkter.
import os
import tempfile
import time
import unittest
from unittest import mock

import paketbyggare as P
import radio_effekt
from samtal import FRASER, tolka
from tests.hjalp import BANK, JAG, Klocka, TestRadio
from tests.test_logg_1030 import fran
from tests.test_version_z import Hjalp


class Straff(Hjalp):
    def test_mitt_i_racet_inte_all_clear(self):
        self.starta(varv=44)                        # loggen 19:56:25
        svar = self.fraga("do we have a penalty")
        self.assertTrue(fran(svar, "svar_straff_inga_sen"), svar)

    def test_fran_start_all_clear(self):
        self.starta(varv=1)
        svar = self.fraga("do we have a penalty")
        self.assertIn(svar[0], BANK.mallar["svar_straff_inga"])

    def test_varfor_tolkas(self):
        for fras in ("why do i have a penalty", "i have a ten second lt why",
                     "what was the penalty for"):
            self.assertEqual(tolka(fras)[0], "straff_varfor", fras)
        self.assertIn("why do i have a penalty", FRASER)

    def test_varfor_med_kand_orsak(self):
        self.starta()
        self.s.skicka(P.straff(self.s.st, self.s.frame, typ=4, brott=4, bil=JAG, annan=5,
                               tid=5, spelare=JAG))
        svar = self.fraga("why do i have a penalty")
        self.assertTrue(fran(svar, "svar_straff_varfor"), svar)
        self.assertIn("causing a collision", svar[0])

    def test_varfor_okand(self):
        self.starta(varv=44)
        svar = self.fraga("why do i have a penalty")
        self.assertTrue(fran(svar, "svar_straff_varfor_okand"), svar)


class HurArBilen(Hjalp):
    def fraga_bil(self, text):
        self.starta()
        self.s.samtal.vanta_svar("fraga_bil", {"bra": lambda: "BRA", "dalig": lambda: "DALIG"})
        return self.fraga(text)

    def test_is_okay_och_are_good(self):
        for text in ("is okay", "are good", "it's good"):
            with self.subTest(text=text):
                self.assertEqual(self.fraga_bil(text), ["BRA"])
                self.tearDown(); self.setUp()

    def test_will_bad(self):
        self.assertEqual(self.fraga_bil("will bad"), ["DALIG"])

    def test_fragan_upprepad_plus_svar(self):
        svar = self.fraga_bil("how's the car is rear bad")   # loggen 20:49:39
        self.assertFalse(fran(svar, "svar_skada_ingen") or fran(svar, "svar_skada"), svar)
        self.assertEqual(self.s.samtal.fraga["kod"], "fraga_in_ut")   # bakvagnen: in eller ut?


class VadHande(Hjalp):
    def test_regnet_ar_ett_svar(self):
        self.starta()
        self.s.samtal.vanta_svar("fraga_tapp", {}, text="What happened?")
        svar = self.fraga("is rain in")                       # loggen 19:53:59
        self.assertTrue(fran(svar, "svar_tapp_regn"), svar)
        self.assertIsNone(self.s.samtal.fraga)

    def test_rutinvarvet_staller_fragan(self):
        self.starta()
        self.s.rapp.tapp_fraga = True
        self.s.radio.tyst_till = 0
        plan = self.s.plan
        with mock.patch.object(plan, "_kandidater",
                               return_value=[(999, 3, "tempo", None, lambda: "What happened?")]), \
                mock.patch.object(plan, "duell", return_value=False):
            plan._prata(time.time())
        self.s.radio.tom()
        self.s.radio.kor_aterkopplingar()
        self.assertEqual(self.s.samtal.fraga["kod"], "fraga_tapp")


class Vader(Hjalp):
    def test_rutinen_tar_inte_upp_vadret_efter_din_fraga(self):
        self.starta(vader=3)
        self.fraga("what's the weather")
        self.assertFalse([t for t in self.rutin("vader") if "VADER" in t])

    def test_annat_amne_gar_bra(self):
        self.starta(vader=3)
        self.fraga("what's the weather")
        self.assertTrue([t for t in self.rutin("tempo") if "VADER" in t])   # ev. "Okay." fore

    def rutin(self, amne):
        plan = self.s.plan
        self.s.radio.tyst_till = 0
        self.s.radio.k.fram(10)
        with mock.patch.object(plan, "_kandidater",
                               return_value=[(999, 3, amne, None, lambda: "VADER")]), \
                mock.patch.object(plan, "duell", return_value=False):
            plan._prata(time.time())
        self.s.radio.tom()
        return self.s.radio.texter()

    def test_ingen_regnvarning_forsta_sekunderna(self):
        from telemetri import Telemetri
        t = Telemetri()
        prognos = ((0, 0, 0), (5, 3, 80), (10, 3, 80))
        t.hantera(P.session(10.0, 1, JAG, 1, 0, 30, 22, 20, 5000, 15, 1800, 0, prognos,
                            (0, 0, 0)))
        self.assertFalse([h for h in t.hamta_handelser() if h == ("situation", "rain_coming")])
        with mock.patch("time.time", return_value=time.time() + 5):
            t.hantera(P.session(15.0, 2, JAG, 1, 0, 30, 22, 20, 5000, 15, 1800, 0, prognos,
                                (0, 0, 0)))
        self.assertIn(("situation", "rain_coming"), t.hamta_handelser())


class SistaVarvet(Hjalp):
    def test_ledaren_inom_en_sekund_ga_for_det(self):
        self.starta(varv=19, pos=2, fram_ms=900, distans=4000.0)   # loggen 21:08:54
        texter = self.hort(4, varv=20, pos=2, fram_ms=900, distans=600.0)
        self.assertTrue(fran(texter, "sista_varvet_attack"), texter)
        self.assertFalse(fran(texter, "sista_varvet"), texter)

    def test_langt_efter_vanlig_rad(self):
        self.starta(varv=19, pos=2, fram_ms=4000, distans=4000.0)
        texter = self.hort(4, varv=20, pos=2, fram_ms=4000, distans=600.0)
        self.assertTrue(fran(texter, "sista_varvet"), texter)

    def test_pall_utan_last_lap_igen(self):
        self.starta(varv=19, pos=4, fram_ms=1000, distans=4000.0)
        texter = self.hort(4, varv=20, pos=4, fram_ms=1000, distans=600.0)
        self.assertTrue(fran(texter, "sista_varvet_pall_kort"), texter)
        self.assertEqual(sum(("last lap" in t.lower() or "final lap" in t.lower())
                             for t in texter), 1, texter)

    def test_ingen_stallorder_strax_efter_attack(self):
        self.starta()
        so = self.s.plan.stallorder
        self.s.plan.attack_tid = time.time()
        with mock.patch.object(self.s.plan, "sag_hort", return_value=True) as sh:
            jag, han = self.s.t.jag(), self.s.t.bilar[0]
            jag.varv, self.s.t.varv_totalt = 19, 20
            han.pos, jag.pos, han.delta_fram_ms = jag.pos + 1, jag.pos, 900
            so._ny_order(0, jag, han)
        self.assertFalse([c for c in sh.call_args_list if c.args and c.args[0] == "stall_hall"])

    def test_aldrig_harvest_pa_sista_varvet(self):
        from tests.hjalp import SystemTest  # noqa: F401
        e = self.s.plan.energi if hasattr(self.s.plan, "energi") else None
        if e is None:
            self.skipTest("ingen energi-modul i planen")
        self.starta(varv=20, varv_totalt=20)
        e.linjen = [(19, 0.2e6)]
        self.s.t.ers_max = 4.0e6
        with mock.patch.object(self.s.t, "bak", return_value=(5, 0.5)), \
                mock.patch.object(self.s.t, "fram", return_value=None), \
                mock.patch.object(self.s.plan, "mall", return_value=True) as m:
            e.nara_sagt = {"fram": -1e9, "bak": -1e9}
            e.lagt_sagt = -1e9
            e._nara(time.time())
        koder = [c.args[0] for c in m.call_args_list]
        self.assertIn("ers_forsvar_sista", koder)
        self.assertNotIn("ers_forsvar_lagt", koder)


class Malgang(Hjalp):
    def test_inte_nice_job_efter_tappade_platser(self):
        self.starta(varv=20, varv_totalt=20, pos=5, grid=2)
        self.s.kor(1, resultat=3)
        self.s.kor(6, resultat=3, fart=120)
        t = self.s.radio.texter()
        self.assertTrue(fran(t, "malgang_poang_tapp"), t)
        self.assertFalse([x for x in t if "Nice job" in x], t)


class Korstil(Hjalp):
    KS = dict(overlapp=0.0, overlapp_platser=[], uppv=[12000] * 20, rpm_max=13000,
              begr=2.8, motor=110, tryck=[(23, 23, 21, 21)])

    def koder(self, nr, antal_varv):
        f = self.s.plan.fokus
        f._korstil_varv = antal_varv
        with mock.patch.object(self.s.plan, "mall", return_value=True) as m:
            f._korstil_rad(None, dict(self.KS), {"nr": nr})
        return [c.args[0] for c in m.call_args_list]

    def test_inte_varv_1(self):
        self.starta()
        self.assertEqual(self.koder(1, 1), [])

    def test_inte_forsta_halva_varvet(self):
        self.starta()
        self.assertEqual(self.koder(44, 1), [])

    def test_begransaren_namns(self):
        self.starta()
        self.assertEqual(self.koder(5, 3), ["korstil_begransare"])


class Radiokedja(unittest.TestCase):
    def setUp(self):
        self.k = Klocka()
        self._p = mock.patch("time.time", self.k)
        self._p.start()
        self._tyst = mock.patch("builtins.print")
        self._tyst.start()
        self.r = TestRadio(self.k)
        self.r.blockerad = False

    def tearDown(self):
        self._tyst.stop()
        self._p.stop()
        self.r.stada()

    def test_tredje_vantar_pa_tystnad(self):
        r = self.r
        r.sag("Ett.", 3); r.sag("Tva.", 3); r.sag("Fraga?", 3, vanta_svar=5)
        r.tom()
        self.assertEqual(r.texter(), ["Ett.", "Tva."])
        slut = r._senast_slut
        r.k.fram(4.5)
        r.tom()
        self.assertEqual(r.texter(), ["Ett.", "Tva.", "Fraga?"])
        self.assertGreaterEqual(r.spelat[2]["start"] - slut, 4.0)

    def test_kritiskt_vantar_inte(self):
        r = self.r
        r.sag("Ett.", 3); r.sag("Tva.", 3); r.sag("Box!", 1)
        r.tom()
        self.assertIn("Box!", r.texter())


class Ljud(unittest.TestCase):
    def test_filtret_i_cachenyckeln(self):
        with mock.patch.object(radio_effekt, "LAG_HZ", 123):
            self.assertIn("123", radio_effekt.cachenyckel())

    def test_forgenerera_anvander_samma_radio(self):
        from tests.hjalp import MAPP
        text = open(os.path.join(MAPP, "forgenerera.py"), encoding="utf-8").read()
        self.assertIn("skapa_radio", text)
        self.assertNotIn("Radio(MAPP", text)

    def test_rostfilen_i_nyckeln(self):
        from radio import rost_stampel
        with tempfile.TemporaryDirectory() as d:
            open(os.path.join(d, "r.onnx"), "wb").write(b"x" * 10)
            self.assertEqual(rost_stampel(d, "r.onnx"), "#10")
            self.assertEqual(rost_stampel(d, "saknas.onnx"), "")

    def test_uttalskontrollens_jamforelse(self):
        from uttal_kontroll import likhet
        self.assertEqual(likhet("Tyres are fine to the flag.", "tyres are fine to the flag"), 1.0)
        self.assertLess(likhet("The intermediates will easily make the finish.",
                               "the in tim it it's will he late"), 0.6)
        self.assertEqual(likhet("Antonelli is close.", "and only is close", {"antonelli"}),
                         likhet("is close", "and only is close"))


class Repliker(unittest.TestCase):
    def test_borttagna_formuleringar(self):
        alla = [t for v in BANK.mallar.values() for t in v]
        for fel in ("easily make the finish", "lighter in the high-speed", "Lost {n} there"):
            self.assertFalse([t for t in alla if fel in t], fel)

    def test_fler_varianter(self):
        for kod in ("ers_forsvar_lagt", "forsvar_sektor"):
            self.assertGreaterEqual(len(BANK.mallar[kod]), 7, kod)


class Markera(Hjalp):
    def test_kodordet(self):
        self.assertEqual(tolka("flag that")[0], "markera")
        self.assertIn("flag that", FRASER)

    def test_svar_copy_och_fragan_ligger_kvar(self):
        self.starta()
        self.s.radio.senaste = ["A.", "B.", "C."]
        self.s.samtal.vanta_svar("fraga_bil", {"bra": lambda: "BRA", "dalig": lambda: "DALIG"})
        with mock.patch("builtins.print") as p:
            svar = self.fraga("flag that")
        self.assertTrue(fran(svar, "svar_markerad"), svar)
        self.assertEqual(self.s.samtal.fraga["kod"], "fraga_bil")
        rader = [str(c.args[0]) for c in p.call_args_list if c.args]
        self.assertTrue([r for r in rader if "[markerad]" in r and "'B.'" in r and "'C.'" in r],
                        rader)

    def test_ljudfilerna_sparas(self):
        self.starta()
        with tempfile.TemporaryDirectory() as d:
            fil = os.path.join(d, "x.wav")
            open(fil, "wb").write(b"RIFF")
            self.s.radio.senaste_filer = [fil]
            self.s.samtal.markerade = os.path.join(d, "markerade")
            self.fraga("flag that")
            self.assertEqual(len(os.listdir(self.s.samtal.markerade)), 1)

    def test_gamla_rensas(self):
        from race_engineer import rensa_markerade
        with tempfile.TemporaryDirectory() as d:
            gammal, ny = os.path.join(d, "a.wav"), os.path.join(d, "b.wav")
            for f in (gammal, ny):
                open(f, "wb").write(b"x")
            os.utime(gammal, (time.time() - 40 * 86400,) * 2)
            self.assertEqual(rensa_markerade(d), 1)
            self.assertEqual(os.listdir(d), ["b.wav"])


if __name__ == "__main__":
    unittest.main()
