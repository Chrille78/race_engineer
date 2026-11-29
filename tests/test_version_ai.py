# Version ai: loggarna 2026-11-09 (race 18:37, time trial 19:00, time trial 19:52, race 20:09).
# Felen bekraftades med de har testerna mot version ah innan de rattades.
import re
import unittest
from unittest import mock

import numpy as np

import paketbyggare as P
import radio_effekt
from tests.hjalp import BANK, JAG, Klocka, TestRadio, spelets_varv
from tests.test_logg_1030 import fran
from tests.test_version_z import Hjalp

TT = 18
TT_LAGE = dict(sessionstyp=TT, slitage=(0, 0, 0, 0), tt=(70233, 70080),
               tt_sektorer=(23000, 26000, 21080))
GRUS = (4, 4, 4, 4)
ASFALT = (0, 0, 0, 0)


def svar_text(svar):
    return " ".join(svar)


class TimeTrial(Hjalp):
    def test_varvtiden_upprepas_inte_av_rutinradion(self):
        # 19:21:43 "Best of the session, 1 10.127", sedan 19:22:38 "Last lap 1 10.1"
        # (rutinradion upprepade varvet). Samma 19:58:17/19:58:26 och 19:24:51.
        lage = dict(TT_LAGE, tt=(70500, 70080))
        self.starta(varv=5, **lage)
        lage["tt"] = (70127, 70080)          # spelet: nytt basta i sessionen
        self.s.st += 90
        texter = self.hort(0.5, varv=6, sista_ms=70127, **lage)
        spelets_varv(self.s, {5: (70127, True)})
        texter += self.hort(5, varv=6, sista_ms=70127, **lage)
        for _ in range(4):                   # rutinradion far prata flera ganger
            self.s.radio.senaste_kommunikation = self.k() - 120
            texter += self.hort(15, varv=6, sista_ms=70127, **lage)
        self.assertLessEqual(len([t for t in texter if "1 10.1" in t]), 1, texter)
        self.assertEqual(len(fran(texter, "tt_nytt_sessionsbasta_kort")), 1, texter)

    def test_struket_varv_sags_en_gang(self):
        lage = dict(TT_LAGE)
        self.starta(varv=5, **lage)
        self.s.kor(2, prata=False, varv=5, ogiltig=1, **lage)
        self.s.radio.senaste_kommunikation = self.k() - 120   # rutinradion vill prata
        self.s.st += 99
        texter = self.hort(0.5, varv=6, sista_ms=99600, ogiltig=0, **lage)
        spelets_varv(self.s, {5: (99600, False)})
        texter += self.hort(30, varv=6, sista_ms=99600, **lage)
        self.assertEqual(len(fran(texter, "svar_tempo_ogiltig_kort")), 1, texter)   # aj

    def test_omstart_nollstaller_ogiltigt_och_incident(self):
        # 19:12:18 straff pa varv 9, sedan omstart av varvet. 19:14:13 "spelet sager giltigt,
        # programmet hade ogiltigt" och "Looked like you had a moment on that lap".
        self.starta(varv=9, varvtid_ms=15000, forarstatus=1, **TT_LAGE)
        self.s.kor(2, prata=False, varv=9, varvtid_ms=17000, ogiltig=1, ytor=GRUS,
                   forarstatus=1, **TT_LAGE)
        self.s.kor(2, prata=False, varv=9, varvtid_ms=300, ogiltig=0, ytor=ASFALT,
                   forarstatus=1, **TT_LAGE)                       # omstart: tiden borjar om
        self.s.kor(2, prata=False, varv=9, varvtid_ms=2300, forarstatus=1, **TT_LAGE)
        self.s.st += 90
        self.s.kor(0.5, prata=False, varv=10, varvtid_ms=100, sista_ms=71883, forarstatus=1,
                   **TT_LAGE)
        v = self.s.h.varv[-1]
        self.assertEqual(v["nr"], 9)
        self.assertFalse(v["ogiltig"], v)
        self.assertFalse(v["incident"], v)

    def test_vanligt_varv_behaller_ogiltigt(self):
        self.starta(varv=9, varvtid_ms=15000, forarstatus=1, **TT_LAGE)
        self.s.kor(2, prata=False, varv=9, varvtid_ms=17000, ogiltig=1, forarstatus=1,
                   **TT_LAGE)
        self.s.kor(2, prata=False, varv=9, varvtid_ms=19000, ogiltig=1, forarstatus=1,
                   **TT_LAGE)
        self.s.st += 90
        self.s.kor(0.5, prata=False, varv=10, varvtid_ms=100, sista_ms=71883, ogiltig=0,
                   forarstatus=1, **TT_LAGE)
        self.assertTrue(self.s.h.varv[-1]["ogiltig"])

    def test_straffet_raknas_pa_handelsens_varv(self):
        self.starta(varv=6, **TT_LAGE)
        self.s.skicka(P.straff(self.s.st, self.s.frame, 12, 26, JAG, varv=5, spelare=JAG))
        self.s.kor(4, varv=6, **TT_LAGE)
        self.assertIn(5, self.s.plan.tavling.struket_varv)
        self.assertNotIn(6, self.s.plan.tavling.struket_varv)


class Samtal(Hjalp):
    def in_ut(self, **kw):
        svar = self.fraga("understeer", **kw)
        self.assertTrue(fran(svar, "fraga_in_ut"), svar)
        return svar

    def test_out_ar_exit(self):
        # 19:26:42 'out are the corner' gav okand
        self.starta(**TT_LAGE)
        self.in_ut(**TT_LAGE)
        svar = self.fraga("out are the corner", **TT_LAGE)
        self.assertFalse(fran(svar, "svar_fraga_igen"), svar)
        self.assertIsNone(self.s.samtal.fraga)

    def test_nya_svar_pa_in_ut(self):
        for text, fas in (("on the throttle", "ut"), ("getting on the power", "ut"),
                          ("traction", "ut"), ("turn in", "in"), ("braking", "in"),
                          ("coming out", "ut"), ("going in", "in")):
            with self.subTest(text=text):
                self.setUp()
                self.starta(**TT_LAGE)
                self.in_ut(**TT_LAGE)
                with mock.patch.object(self.s.plan.dack, "balans",
                                       return_value="Advice.") as b:
                    self.fraga(text, **TT_LAGE)
                self.assertEqual(b.call_args[0][1], fas, text)
                self.tearDown()

    def test_i_dont_know_via_fri_tolkning(self):
        # 20:02:48 hordes 'i don't now', fritt 'i don't know' -> fragan staller om
        self.starta(**TT_LAGE)
        self.in_ut(**TT_LAGE)
        fore = len(self.s.radio.spelat)
        self.s.radio.ptt_tryck(); self.k.fram(1.7); self.s.radio.ptt_slapp()
        self.s.motor.inkommande.put(("i don't now", 0.94, 1.7, 0, None, "i don't know"))
        self.s.motor.lyssna_av()
        self.s.kor(6, **TT_LAGE)
        svar = [x["text"] for x in self.s.radio.spelat[fore:] if x["fran_forare"]]
        self.assertTrue(svar, svar)
        self.assertFalse(fran(svar, "svar_fraga_igen"), svar)
        self.assertIsNone(self.s.samtal.fraga)

    def test_i_dont_know_pa_annan_fraga_stryker_den(self):
        self.starta()
        self.s.samtal.vanta_svar("fraga_bil", {"bra": lambda: "Good.",
                                               "dalig": lambda: "Bad."}, text="How's the car?")
        svar = self.fraga("i don't know")
        self.assertFalse(fran(svar, "svar_fraga_igen"), svar)
        self.assertIsNone(self.s.samtal.fraga)

    def test_hogst_tva_omfragor(self):
        # 19:26:32-19:26:53: fyra omfragor i rad
        self.starta(**TT_LAGE)
        self.in_ut(**TT_LAGE)
        alla = []
        for _ in range(3):
            alla.append(self.fraga("purple", **TT_LAGE))   # version ao: "go" ar nu "both")
        self.assertTrue(fran(alla[0], "svar_fraga_igen"), alla)
        self.assertTrue(fran(alla[1], "svar_fraga_igen"), alla)
        self.assertFalse(fran(alla[2], "svar_fraga_igen"), alla)
        self.assertIsNone(self.s.samtal.fraga)

    def test_omfragan_byter_formulering(self):
        self.starta(**TT_LAGE)
        forsta = self.in_ut(**TT_LAGE)[0]
        igen = self.fraga("go", **TT_LAGE)[0]
        self.assertNotIn(forsta.split(". ")[-1], igen, (forsta, igen))

    def test_what_ar_say_again(self):
        # 19:54:39 'what' -> "Not sure what you mean"
        self.starta()
        self.s.radio.sag("Fronts are at 89 degrees.", 3)
        self.s.radio.tom()
        svar = self.fraga("what")
        self.assertTrue(svar and "89 degrees" in svar[0], svar)

    def test_again_ar_say_again(self):
        self.starta()
        self.s.radio.sag("Fronts are at 89 degrees.", 3)
        self.s.radio.tom()
        svar = self.fraga("again")
        self.assertTrue(svar and "89 degrees" in svar[0], svar)

    def test_yes_say_again_pa_did_you_mean(self):
        # 19:54:49 "Did you mean say again?" -> 'yes say again' -> "You're breaking up"
        self.starta()
        self.s.radio.sag("Fronts are at 89 degrees.", 3)
        self.s.radio.tom()
        self.gissat("say again")
        svar = self.fraga("yes say again")
        self.assertFalse(fran(svar, "svar_otydlig"), svar)
        self.assertTrue(svar and "89 degrees" in svar[0], svar)

    def test_balansord_vinner_under_bilfragan(self):
        # 20:02:23 'let's push gap bad is understeer in the corner' -> "understeer or oversteer?"
        self.starta(**TT_LAGE)
        self.s.samtal.vanta_svar("fraga_bil", {"bra": lambda: "Good.",
                                               "dalig": self.s.samtal.dalig_svar},
                                 text="How's the car?")
        svar = self.fraga("let's push gap bad is understeer in the corner", **TT_LAGE)
        self.assertFalse(fran(svar, "fraga_vad"), svar)
        self.assertTrue(fran(svar, "fraga_in_ut"), svar)
        self.assertNotEqual(self.s.plan.korlage, "push")

    def test_fraga_in_ut_har_fyra_varianter(self):
        self.assertGreaterEqual(len(BANK.mallar["fraga_in_ut"]), 4)
        self.assertFalse([m for m in BANK.mallar["fraga_in_ut"] if "coming out of" in m])


class Radioordning(unittest.TestCase):
    def setUp(self):
        self.k = Klocka()
        self.r = TestRadio(self.k)

    def tearDown(self):
        self.r.stada()

    def test_svaret_forst_nar_tolkningen_tar_tid(self):
        # 18:41:31 'box box' -> 18:41:35 overtake-repliken -> 18:41:38 "Copy, box this lap"
        self.r.ptt_tryck()
        self.k.fram(1.2)
        self.r.ptt_slapp(tolkar=True)
        self.k.fram(3.5)                     # taligenkanningen arbetar fortfarande
        self.r.sag("You've got overtake. Go get Colapinto.", 2)
        self.assertIsNone(self.r.steg())
        self.r.tolkning_klar()
        self.r.sag("Copy, box this lap, box box.", 2, fran_forare=True, fordrojning=1.5)
        self.k.fram(2)
        self.r.tom()
        self.assertEqual(self.r.texter()[0], "Copy, box this lap, box box.")

    def test_fonstret_stangs_aven_utan_resultat(self):
        self.r.ptt_tryck(); self.k.fram(1); self.r.ptt_slapp(tolkar=True)
        self.k.fram(15)
        self.r.sag("Gap is 1.2.", 3)
        self.r.tom()
        self.assertEqual(self.r.texter(), ["Gap is 1.2."])

    def test_tystnad_efter_fragan_direkt(self):
        # 18:39:13 "Talk to me, how's the car?" och 18:39:15 "Mega! Fastest lap is yours."
        self.r.sag("Talk to me, how's the car?", 3, amne="fraga", vanta_svar=6)
        self.assertIsNotNone(self.r.steg())   # ingen aterkoppling kors emellan
        self.r.sag("Mega! Fastest lap is yours.", 2)
        self.assertIsNone(self.r.steg())

    def test_samma_rutinrad_inte_igen(self):
        self.r.sag("Looking tidy out there. Keep it up.", 4)
        self.r.tom()
        self.k.fram(60)
        self.r.sag("Looking tidy out there. Keep it up.", 4)
        self.r.tom()
        self.assertEqual(len(self.r.texter()), 1)

    def test_svar_till_dig_upprepas_alltid(self):
        self.r.sag("Brake bias is 56 percent front.", 2, fran_forare=True)
        self.r.tom()
        self.k.fram(30)
        self.r.sag("Brake bias is 56 percent front.", 2, fran_forare=True)
        self.r.tom()
        self.assertEqual(len(self.r.texter()), 2)


class Race(Hjalp):
    def test_batteriet_lagt_bara_en_gang(self):
        # 20:14:19 "Lawson is close and the battery's low" och 20:14:24 "Battery's low."
        self.starta()
        e = self.s.plan.energi
        e.nara = {"fram": (None, False), "bak": (None, False)}
        sagda = []
        with mock.patch.object(e, "_linjen_andel", return_value=0.1), \
                mock.patch.object(self.s.t, "fram", return_value=(5, 0.5)), \
                mock.patch.object(self.s.t, "bak", return_value=(6, 0.5)), \
                mock.patch.object(self.s.plan, "mall",
                                  side_effect=lambda kod, **kw: sagda.append(kod) or True):
            e._nara(self.k())
        self.assertEqual(len([k for k in sagda if k.endswith("_lagt")]), 1, sagda)

    def test_framvingen_bada_sidor_i_en_mening(self):
        # 18:44:14 "Front right wing is at 100 percent damage. 100 percent damage to the
        # front left wing."
        delar = {"front left wing": 100, "front right wing": 100}
        self.starta(delar=delar)
        svar = self.fraga("damage", delar=delar)
        self.assertTrue(svar, svar)
        self.assertNotIn("front left", svar[0].lower(), svar)
        self.assertNotIn("front right", svar[0].lower(), svar)

    def test_ingen_clean_start_med_kontakt_pa_varv_1(self):
        # 18:45:00 "Clean start from P2. Shame about the touch with Hadjar on lap 1."
        self.starta(grid=2, pos=2)
        b = self.s.plan.berattelse
        b.kontakter = [(1, "Hadjar")]
        self.s.h.varv = [dict(nr=1, tid=90, ogiltig=False, pit=False, sc=False, pos=2),
                         dict(nr=2, tid=90, ogiltig=False, pit=False, sc=False, pos=2)]
        text = b.text()
        self.assertNotIn("Clean start", text)

    def test_lagesbeskedet_slangs_om_tappet_redan_sagts(self):
        # 18:41:17 "Lost 3 there" och 18:41:21 "Okay, you're P5 now, 4 down."
        self.starta(pos=5)
        p = self.s.plan
        p.radio.sag("Lost 3 there. Shake it off.", 2, amne="position")
        p._incident = {"start": self.k() - 12, "pos": 1}
        p.egen_sagd = self.k()
        self.s.t.incident_tid = self.k() - 12
        with mock.patch.object(p.r, "fram_info", return_value=None), \
                mock.patch.object(p.r, "bak_info", return_value=None):
            p._incident_koll(self.k())
        p.tapp = {"fran": 1, "botten": 5, "tid": self.k(), "upp": 0}
        p._tapp_sagd_tid = self.k()          # "Lost 3" koades efter lagesbeskedet
        self.s.radio.tom()
        self.assertFalse(fran(self.s.radio.texter(), "efter_incident_tapp"),
                         self.s.radio.texter())

    def test_lagesbeskedet_raknar_fran_fore_krocken(self):
        # 18:43:58 "Still P20, nothing lost": placeringarna rann ivag fore avakningen
        self.starta(pos=10)
        p = self.s.plan
        nu = self.k()
        p._pos_logg = [(nu - 40, 10), (nu - 20, 14), (nu - 8, 20)]
        p.stabil_pos = 20
        p._incident = None
        self.s.t.incident_tid = nu
        with mock.patch.object(self.s.t, "egen_incident", return_value=True):
            p._incident_koll(nu)
        self.assertEqual(p._incident["pos"], 10)


class Ljud(unittest.TestCase):
    def tal(self, sr=22050):
        rng = np.random.default_rng(1)
        t = np.arange(int(sr * 2)) / sr
        hold = (np.sin(2 * np.pi * 3 * t) > 0).astype(float) * (0.3 + 0.7 * np.abs(np.sin(9 * t)))
        return rng.standard_normal(len(t)) * hold * 0.3

    def rms_db(self, x):
        x = x.astype(np.float64) / 32767
        return 20 * np.log10(np.sqrt(np.mean(x ** 2)))

    def test_niva_hojer_talet_utan_att_klippa(self):
        import os
        import wave
        from tests.hjalp import MAPP
        fil = os.path.join(MAPP, "uttal_test.wav")
        if not os.path.exists(fil):
            self.skipTest("uttal_test.wav saknas (skapas av uttal_test.py)")   # version ap
        with wave.open(fil) as w:   # riktig rost
            sr = w.getframerate()
            x = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16) / 32767
        with mock.patch.object(radio_effekt, "NIVA_DB", 0.0), \
                mock.patch.object(radio_effekt, "BRUS", 0.0), \
                mock.patch.object(radio_effekt, "SPRAK", False):
            fore = radio_effekt.radio(x, sr)
        with mock.patch.object(radio_effekt, "NIVA_DB", 3.0), \
                mock.patch.object(radio_effekt, "BRUS", 0.0), \
                mock.patch.object(radio_effekt, "SPRAK", False):
            efter = radio_effekt.radio(x, sr)
        self.assertGreaterEqual(self.rms_db(efter) - self.rms_db(fore), 1.8)
        self.assertLessEqual(np.max(np.abs(efter)), int(0.89 * 32767) + 1)

    def test_paus_mellan_meningar(self):
        class Bit:
            def __init__(self, n):
                self.sample_rate = 1000
                self.audio_float_array = np.full(n, 0.1, dtype=np.float32)

        class Rost:
            def synthesize(self, text, syn_config=None):
                return [Bit(1000), Bit(1000)]

        import os
        import tempfile
        fil = os.path.join(tempfile.mkdtemp(), "x.wav")
        utan = radio_effekt.skapa_wav(Rost(), "A. B.", None, fil, False, paus=0.0)
        med = radio_effekt.skapa_wav(Rost(), "A. B.", None, fil, False, paus=0.3)
        self.assertAlmostEqual(med - utan, 0.3, places=2)

    def test_installningarna_finns_hogst_upp(self):
        import installningar as I
        # version am: bara att de finns, inte vilka varden du valt
        self.assertTrue(0.5 <= I.TEMPO <= 3.0)
        self.assertGreaterEqual(I.PAUS_MENING, 0)
        self.assertIsInstance(I.NIVA_DB, (int, float))
        rader = open(I.__file__, encoding="utf-8").read().splitlines()[:12]
        self.assertTrue(any(r.startswith("TEMPO") for r in rader))
        self.assertTrue(any(r.startswith("NIVA_DB") for r in rader))


if __name__ == "__main__":
    unittest.main()
