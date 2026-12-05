# Version ad: loggfil, minne per bana, korcoachning, time trial-delta och malvarv,
# adaptiv radio, trafik, virtuell placering, ikapp, tacka bilen bakom, regnets ankomst,
# push/spara och berattelsen efter racet.
import io
import os
import shutil
import tempfile
import unittest

import installningar as I
import loggfil
from coach import STEG, Varv
from minne import Minne
from samtal import tolka
from tests.hjalp import BANK, JAG, bil_pa_plats, mock
from tests.test_logg_1030 import fran
from tests.test_logg_1101 import varv
from tests.test_version_z import Hjalp

TT = 18


class Loggfil(unittest.TestCase):
    def test_sparar_och_rensar(self):
        d = tempfile.mkdtemp()
        try:
            for k in range(5):
                open(os.path.join(d, f"2026010{k}-000000.txt"), "w").close()
            loggfil.rensa(d, 3)
            self.assertEqual(sorted(os.listdir(d)), [f"2026010{k}-000000.txt" for k in (2, 3, 4)])
            konsol, fil = io.StringIO(), io.StringIO()
            tee = loggfil.Tee(konsol, fil)
            tee.write("hej\n")
            self.assertEqual((konsol.getvalue(), fil.getvalue()), ("hej\n", "hej\n"))
        finally:
            shutil.rmtree(d)


class MinnePerBana(Hjalp):
    def test_race_sparas_och_lases_av_ny_instans(self):
        m = Minne(I.MINNE)
        m.spara_race(11, [93.4, 93.2, 93.9], pos=4, grid=9, varv_totalt=20)
        ny = Minne(I.MINNE)
        self.assertEqual(ny.basta_racevarv(11), 93.2)
        self.assertEqual(ny.senaste_race(11)["pos"], 4)
        self.assertIsNone(ny.basta_racevarv(12))           # annan bana

    def test_svag_sektor_efter_tva_race(self):
        for _ in range(2):
            m = Minne(I.MINNE)
            for _ in range(4):
                m.race_sektorer((0.05, 0.4, 0.1))
            m.spara_race(11, [93.0, 93.1, 93.2], 5, 5, 20)
        self.assertEqual(Minne(I.MINNE).svag_sektor(11), 2)

    def test_forstart_namner_forra_gangen(self):
        Minne(I.MINNE).spara_race(11, [93.4, 93.2, 93.9], pos=4, grid=9, varv_totalt=20)
        self.starta()
        self.s.plan.minne._cache.clear()
        text = self.s.plan._minne_forstart()
        self.assertIn("P4 from P9", text)
        self.assertIn("1 33.2", text)

    def test_basta_racevarvet_nagonsin(self):
        Minne(I.MINNE).spara_race(11, [93.4, 93.2, 93.9], pos=4, grid=9, varv_totalt=20)
        self.starta()
        self.s.plan.minne._cache.clear()
        for nr, tid in ((2, 94.0), (3, 93.9)):
            self.s.h.lagg_till(varv(nr, tid))
        v = varv(4, 93.0)
        self.s.h.lagg_till(v)
        self.s.plan.varv_klart(v)
        texter = self.hort(6)
        self.assertTrue(fran(texter, "minne_basta_nagonsin_kort"), texter)   # version aj
        self.assertFalse(fran(texter, "nytt_basta_kort"), texter)

    def test_tt_setup_fran_pb(self):
        Minne(I.MINNE).tt_pb_setup(11, 71000, {"framvinge": 28, "bakvinge": 20, "bias": 55})
        texter = []
        self.starta(sessionstyp=TT, slitage=(0, 0, 0, 0), setup={"framvinge": 30, "bakvinge": 22})
        texter = self.hort(4, sessionstyp=TT, slitage=(0, 0, 0, 0))
        # version an: skillnaden mot PB-setupen i ord ("less front wing and less rear wing")
        rad = fran(texter, "minne_tt_setup_skillnad")
        self.assertEqual(len(rad), 1, texter)
        self.assertIn("less front wing", rad[0])


class Coachning(Hjalp):
    def varv(self, nr, broms_fran=None, minfart=None, tapp_ms=0):
        """Syntetiskt varv: 5000 m, 80 m/s. Biten 2000-2200 m kan ha tidigare broms,
        lagre minimifart och tidstapp."""
        v = Varv(nr)
        v.sektorstart = {0: 0.0, 1: 1700.0, 2: 3400.0}
        for b in range(5000 // STEG):
            d = b * STEG
            ms = d / 80 * 1000 + (tapp_ms if d >= 2200 else 0)
            fart, broms = 280, 0.0
            if 2000 <= d < 2200:
                fart = minfart if minfart and 2100 <= d < 2150 else 150
                if broms_fran is not None and d >= broms_fran:
                    broms = 1.0
            v.prov[b] = (ms, fart, broms)
        return v

    def test_tidigare_inbromsning(self):
        self.starta()
        c = self.s.plan.coach
        ref = self.varv(1, broms_fran=2100)
        ny = self.varv(2, broms_fran=2060, tapp_ms=250)
        text = c.jamfor(ny, ref)
        # Version at: kurvan hittas nu (forut sektorn, gransen var ca 15 m i kurvor.json)
        self.assertIn("at Lesmo 1", text)
        self.assertIn("40 metres earlier", text)

    def test_lagre_minimifart(self):
        self.starta()
        c = self.s.plan.coach
        text = c.jamfor(self.varv(2, minfart=130, tapp_ms=200), self.varv(1, minfart=145))
        # version am: i ord pa banan, siffran i loggen
        self.assertTrue(any(m in text for m in BANK.mallar["coach_minfart_ord"]), text)

    def test_litet_tapp_sags_inte(self):
        self.starta()
        c = self.s.plan.coach
        self.assertIsNone(c.jamfor(self.varv(2, tapp_ms=50), self.varv(1)))

    def test_fragan_where_am_i_losing_time(self):
        self.starta()
        self.s.plan.coach.rad = (4, "You lost two tenths early in sector 1 compared to your best lap.")
        svar = self.fraga("where am i losing time")
        self.assertTrue(svar[0].startswith("You lost two tenths"), svar)


class TimeTrial(Hjalp):
    LAGE = dict(sessionstyp=TT, slitage=(0, 0, 0, 0), tt=(72000, 71000),
                tt_sektorer=(23000, 26000, 22000))

    def test_delta_efter_sektor_1(self):
        self.starta(sektor=0, **self.LAGE)
        texter = self.hort(2, sektor=1, s1_ms=22800, **self.LAGE)
        rad = fran(texter, "tt_delta_upp")
        self.assertEqual(len(rad), 1, texter)
        self.assertIn("two tenths", rad[0].lower())

    def test_delta_efter_sektor_2_bakom(self):
        self.starta(sektor=1, s1_ms=23100, **self.LAGE)
        texter = self.hort(2, sektor=2, s1_ms=23100, s2_ms=26300, **self.LAGE)
        rad = fran(texter, "tt_delta_ner")
        self.assertEqual(len(rad), 1, texter)
        self.assertIn("four tenths", rad[0].lower())

    def test_malvarv(self):
        self.starta(**self.LAGE)
        text = self.s.plan.coach.malvarv_text((22.8, 25.9, 21.9), fraga=True)   # du fragade
        self.assertIn("1 10.600", text)       # 22.8 + 25.9 + 21.9
        self.assertIn("0.400", text)          # under PB 1 11.000
        text = self.s.plan.coach.malvarv_text((22.8, 25.9, 21.9))   # version aj: i ord
        self.assertIn("four tenths", text)

    def test_ingen_delta_utanfor_tt(self):
        self.starta(sektor=0, tt_sektorer=(23000, 26000, 22000))
        texter = self.hort(2, sektor=1, s1_ms=22800)
        self.assertFalse(fran(texter, "tt_delta_upp"), texter)


class AdaptivRadio(Hjalp):
    def test_duell_bara_det_viktiga(self):
        self.starta(fram_ms=700)
        self.assertTrue(self.s.plan.duell())
        with mock.patch.object(self.s.plan, "_kandidater",
                               return_value=[(90, 4, "skamt", None, lambda: "SKAMT"),
                                             (10, 3, "fram", None, lambda: "FRAM")]):
            self.s.plan._prata(self.k())
        self.assertTrue(self.s.radio._ko[-1].text.endswith("FRAM"))

    def test_lugn_strakka_kortare_tystnad(self):
        self.starta(fram_ms=5000, bak_ms=5000)
        p = self.s.plan
        self.assertLess(p._tystnad_nu(), p.tystnad)

    def test_quiet_tva_ganger_langre_tystnad(self):
        self.starta(fram_ms=2000, bak_ms=2000)
        p = self.s.plan
        fore = p._tystnad_nu()
        p.tyst_begard(); p.tyst_begard()
        self.assertGreaterEqual(p._tystnad_nu(), min(fore * 1.3, I.TYSTNAD_MAX) - 1e-9)

    def test_aldrig_over_en_minut(self):
        self.starta(varv=19, fram_ms=700)
        self.assertLessEqual(self.s.plan._tystnad_nu(), I.TYSTNAD_MAX)


class Taktik(Hjalp):
    def test_trafik_framfor(self):
        varvad = bil_pa_plats(20, 4)
        lage = dict(fart=288, distans=1000.0, andras_varv={varvad: 4},
                    andras_distans={varvad: 1300.0})     # 300 m framfor, 80 m/s = 3,75 s
        self.starta(**lage)
        texter = self.hort(2, **lage)
        rad = fran(texter, "trafik_en")
        self.assertEqual(len(rad), 1, texter)

    def test_virtuell_placering(self):
        self.starta(pos=6)
        t, tk = self.s.t, self.s.plan.taktik
        tk.forlust = 20.0
        t.jag().stopp, t.jag().delta_ledare_ms = 1, 30000
        fram = t.bil_pa_position(5)
        t.bilar[fram].stopp, t.bilar[fram].delta_ledare_ms = 0, 15000   # 15 s fore, ej stannat
        self.assertEqual(tk.virtuell(), 5)
        self.assertIn("P5", tk.svar_virtuell())

    def test_ikapp(self):
        self.starta(varv=10)
        tk = self.s.plan.taktik
        with mock.patch.object(self.s.rapp, "fram_info",
                               return_value={"idx": 2, "gap": 2.0, "trend": -0.5}):
            info = tk.ikapp()
            self.assertEqual(info["varv_kvar_da"], 6)       # 11 - 0.2 - 4 = 6.8 -> 6
            self.assertIn("6 laps to go", tk.ikapp_text(info))
        with mock.patch.object(self.s.rapp, "fram_info",
                               return_value={"idx": 2, "gap": 9.0, "trend": -0.5}):
            self.assertTrue(fran([tk.ikapp_text()], "ikapp_inte"))

    def test_tacka_bilen_bakom(self):
        bak = bil_pa_plats(5, 4)
        self.starta(bak_ms=1500, andras_pit={bak: 0})
        texter = self.hort(8, bak_ms=1500, andras_pit={bak: 1})
        self.assertTrue(fran(texter, "rival_in_bak"), texter)
        self.assertTrue(fran(texter, "fraga_tacka"), texter)
        self.fraga("yes", bak_ms=1500, andras_pit={bak: 1})
        self.assertIsNotNone(self.s.samtal.box_varv)


class Regn(Hjalp):
    def test_regnets_ankomst(self):
        self.starta(prognos=[(10, 3, 80)])
        texter = self.hort(3, prognos=[(10, 3, 80)])
        self.assertTrue(fran(texter, "regn_om") or fran(texter, "regn_om_varv"), texter)
        texter = self.hort(3, prognos=[(5, 4, 90)])
        self.assertTrue(fran(texter, "regn_om_tungt") or fran(texter, "regn_om_tungt_varv"),
                        texter)


class Lagen(Hjalp):
    def test_push_och_spara(self):
        self.assertEqual(tolka("push mode")[0], "lage_push")
        self.assertEqual(tolka("save the tyres")[0], "lage_spara")
        self.starta()
        self.assertTrue(fran(self.fraga("push mode"), "svar_lage_push"))
        self.assertEqual(self.s.plan.korlage, "push")
        self.fraga("back to normal")
        self.assertEqual(self.s.plan.korlage, "normal")


class Berattelse(Hjalp):
    def lopp(self):
        self.starta(varv=20, pos=3, grid=8)
        poser = {1: 5, 2: 5, 3: 5, 4: 4, 5: 6, 6: 4, 7: 3}
        for nr, pos in poser.items():
            v = varv(nr, 93.0 + nr * 0.1)
            v["pos"], v["pit"] = pos, nr == 5
            self.s.h.lagg_till(v)
        self.s.plan.berattelse.kontakt("Hamilton")

    def test_berattelsen(self):
        self.lopp()
        text = self.s.plan.berattelse.text()
        self.assertTrue(fran([text], "berattelse_start_bra") or ("P5" in text and "P8" in text),
                        text)                               # bra start (version ao: varianter)
        self.assertIn("lap 5", text)                       # stoppet
        self.assertIn("Hamilton", text)
        self.assertIn("5 places", text)                    # P3 fran P8

    def test_efter_malgangsrepliken_och_i_menyn(self):
        self.lopp()
        self.s.plan.malgang()
        k = [m for m in self.s.radio._ko if m.amne == "berattelse"]
        self.assertEqual(len(k), 1)
        self.assertTrue(k[0].behall)
        self.assertGreater(k[0].klar_fran, self.k())
        self.s.plan.nollstall()                            # ny session (menyn)
        self.assertIn("Hamilton", self.s.samtal._berattelse(None))


if __name__ == "__main__":
    unittest.main()
