# Version ag: loggarna 2026-11-07 (time trial 14:27 och racet 15:01) och nya funktioner.
# Felen bekraftades med de har testerna mot version af innan de rattades.
import json
import os
import tempfile
import unittest
import wave
from unittest import mock

import paketbyggare as P
from coach import STEG, Varv
from kurvor import Kurvor
from samtal import forstar, nyckelord, tolka
from tests.hjalp import BANK, JAG, MAPP
from tests.test_logg_1030 import fran
from tests.test_tavling import ar_nagon
from tests.test_version_z import Hjalp

TT = 18
LECLERC = 4                     # index i testernas deltagarlista
TT_LAGE = dict(sessionstyp=TT, slitage=(0, 0, 0, 0), tt=(70233, 70080),
               tt_sektorer=(23000, 26000, 21080))


class TimeTrialLoggen(Hjalp):
    def straff(self, typ, brott):
        self.s.skicka(P.straff(self.s.st, self.s.frame, typ, brott, JAG, spelare=JAG))

    def test_struket_bara_om_spelets_flagga_visar_ogiltigt(self):
        # 14:37:46: straffet kom 7 s efter mallinjen. Version ah: inget direkt, varvtiden
        # vid mallinjen sager det enligt spelets slutgiltiga besked (21:22:24: PB efter
        # "Lap deleted").
        from tests.hjalp import spelets_varv
        self.starta(varv=5, **TT_LAGE)
        self.straff(12, 26)
        texter = self.hort(4, ogiltig=1, **TT_LAGE)
        self.assertFalse(fran(texter, "varv_struket"), texter)
        self.s.st += 90
        self.s.kor(0.5, varv=6, sista_ms=71000, ogiltig=0, **TT_LAGE)
        spelets_varv(self.s, {5: (71000, True)})
        texter = self.hort(5, varv=6, **TT_LAGE)
        self.assertFalse([t for t in texter if "track limits" in t.lower()
                          or "deleted" in t.lower()], texter)

    def test_inget_delta_direkt_fran_garaget(self):
        # 14:44:12: "35.2 seconds up on your PB after sector 2", 5 s efter garaget
        self.starta(sektor=0, **TT_LAGE)
        self.s.kor(2, prata=False, forarstatus=0, **TT_LAGE)
        texter = self.hort(2, forarstatus=1, sektor=1, s1_ms=5000, **TT_LAGE)
        texter += self.hort(2, forarstatus=1, sektor=2, s1_ms=5000, s2_ms=7000, **TT_LAGE)
        self.assertFalse(fran(texter, "tt_delta_upp") + fran(texter, "tt_delta_ner"), texter)

    def test_orimligt_delta_sags_inte(self):
        self.starta(sektor=0, **TT_LAGE)
        texter = self.hort(2, sektor=1, s1_ms=9000, **TT_LAGE)
        self.assertFalse(fran(texter, "tt_delta_upp"), texter)

    def test_en_varvtid_per_varv(self):
        # 14:31:08 och 14:31:19: tva varvtider med 11 s mellanrum
        self.starta(varv=5, **TT_LAGE)
        self.s.st += 90
        self.s.kor(4, varv=6, sista_ms=70700, **TT_LAGE)
        texter = self.hort(4, varv=7, sista_ms=70300, **TT_LAGE)      # bara 4 s senare
        self.assertFalse([t for t in texter if "1 10.3" in t], texter)

    def test_pb_namns_bara_nar_det_andrats(self):
        # Loggen: "Your best is 1 10.233. Your personal best is 1 10.080." efter varje varv
        self.starta(varv=5, **TT_LAGE)
        texter = []
        from tests.hjalp import spelets_varv
        gjorda = {}
        for nr, ms in ((6, 71000), (7, 71200), (8, 71400)):
            self.s.st += 90
            gjorda[nr - 1] = (ms, True)
            texter += self.hort(0.5, varv=nr, sista_ms=ms, **TT_LAGE)
            spelets_varv(self.s, gjorda)
            texter += self.hort(5, varv=nr, sista_ms=ms, **TT_LAGE)
        # version aj: rutinradion sager inga tider alls (du fragar om du vill veta)
        self.assertFalse([t for t in texter if "1 10.080" in t or "1 10.233" in t], texter)

    def test_fragar_du_sags_bast_alltid(self):
        self.starta(varv=5, **TT_LAGE)
        for nr, ms in ((6, 71000), (7, 71200)):
            self.s.st += 90
            self.s.kor(4, varv=nr, sista_ms=ms, **TT_LAGE)
        svar = self.fraga("what was my last lap", **TT_LAGE)
        self.assertTrue(svar and "1 10.080" in svar[0], svar)


class TalLoggen(Hjalp):
    def test_bilen_kanns_langsam(self):
        # 14:49:19: 'the car feels slow' -> "Did you mean the rear is loose?"
        self.starta()
        svar = self.fraga("the car feels slow")
        self.assertTrue(fran(svar, "fraga_raka_kurvor"), svar)
        svar = self.fraga("on the straights")
        self.assertTrue(svar and "drag" in svar[0].lower(), svar)

    def test_langsam_i_kurvorna_fragar_under_eller_over(self):
        self.starta()
        self.fraga("the car feels slow")
        svar = self.fraga("in the corners")
        self.assertTrue(fran(svar, "fraga_under_over"), svar)
        svar = self.fraga("understeer")
        self.assertTrue(fran(svar, "fraga_in_ut"), svar)

    def test_langsam_pa_raksträckorna_i_garaget_ger_vingrad(self):
        self.starta(setup={"framvinge": 45, "bakvinge": 30}, **TT_LAGE)
        svar = self.fraga("slow on the straights", setup={"framvinge": 45, "bakvinge": 30},
                          **TT_LAGE)
        self.assertTrue(svar and "rear wing" in svar[0], svar)   # version aj: pa banan
        fore = len(self.s.radio.spelat)
        self.s.kor(4, forarstatus=0, fart=0, setup={"framvinge": 45, "bakvinge": 30},
                   **TT_LAGE)                                     # siffrorna i garaget
        t = [x["text"] for x in self.s.radio.spelat[fore:]]
        self.assertTrue([x for x in t if "30" in x and "28" in x], t)

    def test_ingen_svag_gissning(self):
        # 14:13:37: 'where is no race' -> "Say again, was that the rear is loose?"
        self.starta()
        svar = self.fraga("it grip")          # 14:11:25 "Did you mean no front grip?" (0,60)
        self.assertFalse(fran(svar, "fraga_menade"), svar)

    def test_loose_in_the_rear(self):
        # 15:07:14: 'car feels the pit loose in the rear' -> okand
        self.starta()
        svar = self.fraga("car feels the pit loose in the rear")
        self.assertTrue(fran(svar, "fraga_in_ut"), svar)

    def test_where_is_norris(self):
        self.starta(pos=4)
        svar = self.fraga("where is norris")
        self.assertTrue(svar and svar[0].startswith("Norris") and "P1" in svar[0], svar)

    def test_gap_to_namn_gar_fore_gap_ahead(self):
        self.starta(pos=4)
        svar = self.fraga("gap to hamilton")
        self.assertTrue(svar and svar[0].startswith("Hamilton"), svar)

    def test_en_andring_i_taget(self):
        # Inspelningen 2026-11-04 19:19:27: "no I just want to change one setting at a time"
        lage = dict(setup={"framvinge": 45, "bakvinge": 30, "diff_pa": 60, "bias": 56},
                    **TT_LAGE)
        self.starta(**lage)
        self.fraga("understeer on entry", **lage)
        svar = self.fraga("i just want to change one setting at a time", **lage)
        self.assertTrue(fran(svar, "svar_en_andring"), svar)
        self.assertTrue(len(svar[0]) > 30, svar)

    def test_nyckelord(self):
        self.assertEqual(nyckelord("the back end is stepping out"), "oversteer")
        self.assertEqual(nyckelord("losing back end on corner exit"), "oversteer")
        self.assertEqual(nyckelord("the nose is washing wide"), "understeer")
        self.assertIsNone(nyckelord("box this lap"))

    def test_forstar(self):
        self.assertTrue(forstar("radio check"))
        self.assertTrue(forstar("yes"))
        self.assertFalse(forstar("where is no race"))


class FriTolkning(Hjalp):
    def tom_med_fri(self, fri, grammatik=""):
        fore = len(self.s.radio.spelat)
        self.s.radio.ptt_tryck()
        self.k.fram(2)
        self.s.radio.ptt_slapp()
        self.s.motor.inkommande.put((grammatik, 0.9 if grammatik else 0.0, 2.0, 0, None, fri))
        self.s.motor.lyssna_av()
        self.s.kor(6)
        return [x["text"] for x in self.s.radio.spelat[fore:] if x["fran_forare"]]

    def test_fri_tolkning_ger_svar(self):
        self.starta()
        svar = self.tom_med_fri("i'm losing the back end on exit")
        self.assertTrue(svar and not fran(svar, "svar_otydlig"), svar)

    def test_fri_tolkning_ger_aldrig_kommandon(self):
        self.starta()
        self.tom_med_fri("box box")
        self.assertIsNone(self.s.samtal.box_varv)
        svar = self.tom_med_fri("retire the car")
        self.assertFalse(fran(svar, "fraga_retire") + fran(svar, "svar_retire"), svar)

    def test_felhorningar_sparas(self):
        d = tempfile.mkdtemp()
        fil = os.path.join(d, "felhorningar.txt")
        self.s.samtal.felhorningar = fil
        self.starta()
        self.fraga("where is no race")
        with open(fil, encoding="utf-8") as f:
            rad = f.read()
        self.assertIn("where is no race", rad)


class RaceLoggen(Hjalp):
    def test_bada_fick_varning_inte_your_fault(self):
        # 15:03:57: "Warning ... for causing a collision. ... Leclerc a warning ... Not your fault."
        self.starta()
        self.s.skicka(P.straff(self.s.st, self.s.frame, 5, 4, JAG, annan=LECLERC, spelare=JAG))
        self.s.skicka(P.straff(self.s.st, self.s.frame, 5, 4, LECLERC, annan=JAG, spelare=JAG))
        texter = " | ".join(self.hort(6))
        self.assertNotIn("not your fault", texter.lower())
        self.assertTrue("warned too" in texter or "as well" in texter, texter)

    def test_bara_han_fick_varning(self):
        self.starta()
        self.s.skicka(P.straff(self.s.st, self.s.frame, 5, 4, LECLERC, annan=JAG, spelare=JAG))
        texter = " | ".join(self.hort(6))
        self.assertIn("not your fault", texter.lower())

    def test_ingen_fraga_strax_efter_radioknappen(self):
        # 15:07:57: "Shall we change the front wing?" mitt i ditt retire
        self.starta()
        self.s.radio.ptt_tryck()
        self.k.fram(2)
        self.s.radio.ptt_slapp()
        self.assertFalse(self.s.samtal.stall_fraga("fraga_bil", {"bra": lambda: "ok"}))
        self.k.fram(9)
        self.assertTrue(self.s.samtal.stall_fraga("fraga_bil", {"bra": lambda: "ok"}))

    def test_koad_fraga_slangs_nar_du_pratar(self):
        self.starta()
        self.k.fram(10)
        self.assertTrue(self.s.samtal.stall_fraga("fraga_vinge", {"ja": lambda: "ja"}))
        svar = self.fraga("i want to retire")
        self.assertFalse(fran(self.s.radio.texter(), "fraga_vinge"), self.s.radio.texter())
        self.assertTrue(fran(svar, "fraga_retire"), svar)

    def test_inga_fragor_efter_retire(self):
        self.starta()
        self.fraga("i want to retire")
        self.fraga("yes")
        self.k.fram(20)
        self.assertFalse(self.s.samtal.stall_fraga("fraga_vinge", {"ja": lambda: "ja"}))

    def test_session_som_borjar_i_depan(self):
        # 14:08:45: "Clean stop. Out in P5." direkt nar sessionen borjade
        self.s.kor(2, prata=False, pit=2, fart=60)
        texter = self.hort(8, pit=0, fart=250)
        self.assertFalse(fran(texter, "depa_ut") + fran(texter, "depa_in"), texter)

    def test_ingen_dackprognos_sista_varven(self):
        # 14:17:24: "Our numbers say about 20 more laps on this set" pa sista varvet
        self.starta(varv=18, varv_totalt=20)
        with mock.patch.object(self.s.rapp, "dack_varv_kvar", return_value=20.0):
            svar = self.fraga("how are my tires", varv=18, varv_totalt=20)
        self.assertFalse(fran(svar, "svar_dack_kvar"), svar)
        self.assertFalse([t for t in svar if "more laps" in t or "laps left" in t], svar)

    def test_liten_skada_utan_dramatik(self):
        # 14:11:09: "Right, something's broken on the car" for 16 % vingskada
        self.starta()
        p = self.s.plan
        lista = BANK.repliker["damage"]
        BANK.repliker["damage"] = ["Something's broken on the car.", "We've got damage."]
        try:
            self.s.t.ny_skada = ("front right wing", 16)
            for _ in range(8):
                p.senast_sit.pop("damage", None)
                self.s.radio._ko.clear()
                p._sag_situation("damage")
                self.assertNotIn("broken", self.s.radio._ko[-1].text)
        finally:
            BANK.repliker["damage"] = lista


class SammaStalle(Hjalp):
    def test_track_limits_samma_stalle(self):
        self.starta(cc_varningar=1, varningar=1, distans=2400.0)
        self.s.skicka(P.straff(self.s.st, self.s.frame, 5, 26, JAG, spelare=JAG))
        self.s.kor(5, cc_varningar=2, varningar=2, distans=2410.0)
        self.s.kor(20, prata=False, distans=2600.0)
        self.s.kor(1, prata=False, distans=2450.0)
        fore = len(self.s.radio.spelat)
        self.s.skicka(P.straff(self.s.st, self.s.frame, 5, 26, JAG, spelare=JAG))
        self.s.kor(5, cc_varningar=3, varningar=3, distans=2450.0)
        texter = " | ".join(self.s.radio.texter()[fore:])
        self.assertTrue(ar_nagon(texter, "banan_samma_stalle"), texter)

    def test_annat_stalle_sags_inte(self):
        self.starta(cc_varningar=1, varningar=1, distans=2400.0)
        self.s.skicka(P.straff(self.s.st, self.s.frame, 5, 26, JAG, spelare=JAG))
        self.s.kor(5, cc_varningar=2, varningar=2, distans=2410.0)
        self.s.kor(20, prata=False, distans=3600.0)
        fore = len(self.s.radio.spelat)
        self.s.skicka(P.straff(self.s.st, self.s.frame, 5, 26, JAG, spelare=JAG))
        self.s.kor(5, cc_varningar=3, varningar=3, distans=3600.0)
        texter = " | ".join(self.s.radio.texter()[fore:])
        self.assertFalse(ar_nagon(texter, "banan_samma_stalle"), texter)


class NyaFunktioner(Hjalp):
    def test_bromsar_for_varma(self):
        self.starta(bromstemp=(1080, 1080, 1100, 1100))
        texter = self.hort(16, bromstemp=(1080, 1080, 1100, 1100))
        self.assertTrue(fran(texter, "bromsar_varma"), texter)

    def test_bromsar_normala_inget(self):
        self.starta()
        texter = self.hort(16)
        self.assertFalse(fran(texter, "bromsar_varma"), texter)

    def test_kalla_dack_ut_ur_garaget(self):
        lage = dict(innertemp=(60, 60, 60, 60), **TT_LAGE)
        self.starta(**lage)
        self.s.kor(2, prata=False, forarstatus=0, **lage)
        texter = self.hort(6, forarstatus=1, **lage)
        self.assertTrue(fran(texter, "garage_kalla"), texter)

    def test_laget_efter_spinn(self):
        self.starta(pos=5, fram_ms=1800, bak_ms=1500)
        self.s.kor(6, prata=False, pos=5)
        self.s.plan.egen_sagd = self.k()           # "You okay?" har sagts
        self.s.kor(2, pos=7, fart=10)               # snurrar
        texter = self.hort(12, pos=7, fart=250)
        rad = fran(texter, "efter_incident_tapp")
        self.assertTrue(rad and "P7" in rad[0], texter)
        # version aj: bara den narmaste bilen, avrundat
        self.assertTrue(fran([t.split(". ", 1)[-1] for t in texter], "efter_incident_bak")
                        or fran([t.split(". ", 1)[-1] for t in texter], "efter_incident_fram"),
                        texter)
        self.assertTrue([t for t in texter if "about" in t or "tenths" in t], texter)

    def test_setupjamforelse(self):
        sj = self.s.plan.setupjamfor
        self.starta(setup={"framvinge": 45, "bakvinge": 25}, **TT_LAGE)
        sj.runs = [{"setup": {"framvinge": 45, "bakvinge": 25}, "basta": [23.2, 26.1, 21.3]},
                   {"setup": {"framvinge": 45, "bakvinge": 30}, "basta": [None, None, None]}]
        self.s.t.setup = {"framvinge": 45, "bakvinge": 30}
        sj._i_garaget = False
        self.s.t.sektorer[self.s.t.spelare] = {"varv": 9, "s": (23.25, 26.1, 21.05),
                                              "giltig": True}
        with mock.patch.object(self.s.plan.dack, "i_garaget", return_value=True):
            sj.tick()
        text = sj.rad[1]
        self.assertNotIn("rear wing 25 to 30", text)   # version aj: inga installningar
        self.assertIn("sector 3", text.lower())
        self.assertNotIn("sector 1", text.lower())  # 0,05 s ar for lite

    def test_ingen_setupjamforelse_utan_andring(self):
        sj = self.s.plan.setupjamfor
        self.starta(**TT_LAGE)
        sj.runs = [{"setup": {"bakvinge": 25}, "basta": [23.2, 26.1, 21.3]}]
        self.assertIsNone(sj.kandidat())


class KurvaForKurva(Hjalp):
    def varv(self, nr, broms=(), tapp_ms=0, tapp_fran=0, minfart=None):
        """5000 m, bromszoner vid 1000, 2500 och 4000 m (minsta farten 100 m efter)."""
        v = Varv(nr)
        v.sektorstart = {0: 0.0, 1: 1700.0, 2: 3400.0}
        for b in range(5000 // STEG):
            d = b * STEG
            ms = d / 80 * 1000 + (tapp_ms if d >= tapp_fran else 0)
            fart, br, gas = 280, 0.0, 1.0
            for z in (1000, 2500, 4000):
                if z <= d < z + 100:
                    br, gas, fart = 1.0, 0.0, 120
                elif z + 100 <= d < z + 150:
                    fart, gas = (minfart if minfart and z == 2500 else 90), 0.3
            if d in broms:
                br = 1.0
            v.prov[b] = (ms, fart, br, gas)
        return v

    def test_bromszon_utan_kurvtabell(self):
        self.starta()
        c = self.s.plan.coach
        c.kurvor = Kurvor(None)
        text = c.jamfor(self.varv(2, tapp_ms=250, tapp_fran=2500), self.varv(1))
        self.assertIn("braking zone 2", text)

    def test_riktigt_kurvnamn(self):
        self.starta(bana=7)
        d = tempfile.mkdtemp()
        fil = os.path.join(d, "kurvor.json")
        with open(fil, "w", encoding="utf-8") as f:     # Silverstone, skalad bana 5000 m
            json.dump({"7": {"langd": 5000, "kurvor": [[1120, "3", ""], [2620, "9", ""],
                                                       [4120, "15", ""]]}}, f)
        c = self.s.plan.coach
        c.kurvor = Kurvor(fil)
        text = c.jamfor(self.varv(2, tapp_ms=250, tapp_fran=2500), self.varv(1))
        self.assertIn("at Copse", text)
        text = c.jamfor(self.varv(2, tapp_ms=250, tapp_fran=1000), self.varv(1))
        self.assertIn("at Village", text)

    def test_bara_nummer_utan_namn(self):
        k = Kurvor(None)
        k.data = {30: {"langd": 5400, "kurvor": [[300, "1", ""], [1500, "11", ""]]}}
        self.assertEqual(k.etikett(30, 1400, 5000), "Turn 11")     # 1400 * 5400/5000 = 1512
        self.assertIsNone(k.etikett(30, 2500, 5000))               # ingen kurva nara

    def test_senare_gas(self):
        self.starta()
        c = self.s.plan.coach
        c.kurvor = Kurvor(None)
        ref, ny = self.varv(1), self.varv(2, tapp_ms=200, tapp_fran=2600)
        for b in range(2650 // STEG, 2700 // STEG):        # gasen kommer 50 m senare
            ms, fart, br, gas = ny.prov[b]
            ny.prov[b] = (ms, fart, br, 0.3)
        text = c.jamfor(ny, ref)
        self.assertTrue(fran([text.split(". ", 1)[-1]], "coach_gas_sent"), text)


class Inspelningar(unittest.TestCase):
    """Dina riktiga inspelningar fran 2026-11-04 och 2026-11-07 (kraver Vosk och modellen)."""
    MODELL = os.path.join(MAPP, "vosk-model-small-en-us-0.15")

    def setUp(self):
        try:
            import vosk
        except ImportError:
            self.skipTest("vosk saknas")
        if not os.path.isdir(os.path.join(self.MODELL, "am")):
            self.skipTest("taligenkanningsmodellen saknas")
        self.vosk = vosk
        vosk.SetLogLevel(-1)

    def lyssna(self, namn):
        import sys
        import ptt
        from samtal import FRASER, GISSNINGSBARA
        from tests.test_mikrofon import falska_moduler
        sd, _ = falska_moduler(set())
        ut = []
        with mock.patch.dict(sys.modules, {"sounddevice": sd, "vosk": self.vosk}), \
                mock.patch("threading.Thread"), mock.patch("builtins.print"):
            lyss = ptt.Lyssnare(self.MODELL, FRASER, None, True, lambda *a: ut.append(a),
                                lambda: None, gissningsbara=GISSNINGSBARA, forstar=forstar)
            with wave.open(os.path.join(MAPP, "tests", "ljud", namn), "rb") as w:
                hz, data = w.getframerate(), w.readframes(w.getnframes())
            lyss.hz = hz
            lyss.behandla(lyss.START)
            for i in range(0, len(data), hz // 10 * 2):
                lyss.behandla(data[i:i + hz // 10 * 2])
            lyss.behandla(lyss.STOPP)
        return ut[0]

    def test_where_is_norris(self):
        text = self.lyssna("20261107-141336_where_is_no_race.wav")[0]
        self.assertEqual(text, "where is norris")

    def test_loose_in_the_rear(self):
        text = self.lyssna("20261107-150712_car_feels_the_pit_loose_in_the_rear.wav")[0]
        self.assertEqual(nyckelord(text), "oversteer")

    def test_en_andring(self):
        text = self.lyssna("20261104-191927_no_one_say_wing_fine.wav")[0]
        self.assertEqual(tolka(text)[0], "en_andring")

    def test_car_feels_slow(self):
        text = self.lyssna("20261107-144916_the_car_feels_slow.wav")[0]
        self.assertEqual(tolka(text)[0], "langsam")


if __name__ == "__main__":
    unittest.main()
