# Version ak: loggen 2026-11-14 (race 10:48, time trial 11:07, race 11:41) och punkterna
# 1-16 i listan. Felen bekraftades med de har testerna mot version aj innan de rattades.
import os
import re
import shutil
import sys
import tempfile
import types
import unittest
import wave

import numpy as np

import paketbyggare as P
import radio_effekt
from radio import Radio
from replikbank import Replikbank
from tests.hjalp import BANK, JAG, MAPP, Klocka, bil_pa_plats, mock
from tests.test_logg_1030 import fran
from tests.test_logg_1101 import varv
from tests.test_version_z import Hjalp

TT = 18
TT_LAGE = dict(sessionstyp=TT, slitage=(0, 0, 0, 0), tt=(70233, 70080),
               tt_sektorer=(23000, 26000, 21080))
SETUP = {"framvinge": 50, "bakvinge": 27, "diff_pa": 95, "diff_av": 50, "fram_arb": 17,
         "bak_arb": 16, "fram_fjader": 38, "bak_fjader": 14, "bias": 56, "bromstryck": 100}
SIFFRA = re.compile(r"\d")
VINGE = "front right wing"


def tt(**kw):
    return dict(TT_LAGE, setup=dict(SETUP), **kw)


def skaderepliker(texter):
    # forsta meningen: effekten kan stoppas in fore en avslutande fraga
    return [t for t in texter
            if any(t.startswith(r.split(". ")[0][:30]) for r in BANK.repliker["damage"])]


# ---------- 1: "slow in the corners" + "I don't know" ----------
class VetInte(Hjalp):
    def test_vet_inte_ger_ett_varv_till_och_fragan_igen(self):
        # Oppna listan punkt 1: han slappte det ("No worries, tell me when you know.")
        self.starta(sektor=1)
        self.fraga("the car feels slow", sektor=1)
        self.fraga("in the corners", sektor=1)
        svar = self.fraga("i don't know", sektor=1)
        self.assertTrue(fran(svar, "svar_kann_efter"), svar)
        self.assertFalse(fran(svar, "svar_vet_inte"), svar)
        texter = self.hort(30, sektor=2)
        self.assertFalse(fran(texter, "fraga_fram_bak_igen"), texter)    # inte mitt i varvet
        texter = self.hort(40, varv=6, sektor=0)
        self.assertTrue(fran(texter, "fraga_fram_bak_igen"), texter)
        svar = self.fraga("the rear", varv=6, sektor=0)
        self.assertTrue(fran(svar, "fraga_in_ut"), svar)

    def test_fragan_igen_stryks_om_du_sjalv_sagt_nagot_om_bilen(self):
        self.starta(sektor=1)
        self.fraga("the car feels slow", sektor=1)
        self.fraga("in the corners", sektor=1)
        self.fraga("i don't know", sektor=1)
        self.fraga("understeer on entry", sektor=2)
        texter = self.hort(70, varv=6, sektor=0)
        self.assertFalse(fran(texter, "fraga_fram_bak_igen"), texter)

    def test_in_the_corner_ar_svar_pa_raka_eller_kurvor(self):
        # Kontrollen fran forra genomgangen (fanns inte i loggen): "in the corner" = kurvor
        for svar in ("in the corner", "in the corners", "it's in the corner"):
            self.starta()
            self.fraga("the car feels slow")
            s = self.fraga(svar)
            self.assertTrue(fran(s, "fraga_under_over"), (svar, s))


# ---------- 2-4: flashback ----------
class Flashback(Hjalp):
    def flashback(self):
        self.s.skicka(P.flashback(self.s.st, self.s.frame, self.s.st - 10, spelare=JAG))

    def test_samma_skada_och_vingfraga_inte_igen_efter_flashback(self):
        # 10:54:15-10:58:42: \"front wing badly damaged\" 5 ganger, \"box for a new front
        # wing?\" 4 ganger pa 37 s (10:57:05-10:57:42), allt mellan flashbacks
        self.starta(delar={VINGE: 0})
        texter = self.hort(1, delar={VINGE: 51}) + self.hort(20)
        self.assertTrue(fran(texter, "fraga_vinge") and skaderepliker(texter), texter)
        for _ in range(2):
            self.flashback()
            texter += self.hort(2, delar={VINGE: 0})
            texter += self.hort(1, delar={VINGE: 51}) + self.hort(20)
        self.assertEqual(len(skaderepliker(texter)), 1, texter)
        self.assertLessEqual(len(fran(texter, "fraga_vinge")), 1, texter)

    def test_storre_skada_efter_flashback_sags(self):
        self.starta(delar={VINGE: 0})
        texter = self.hort(1, delar={VINGE: 25}) + self.hort(35)     # skadepausen 30 s
        self.flashback()
        texter += self.hort(2, delar={VINGE: 0})
        texter += self.hort(1, delar={VINGE: 60}) + self.hort(10)
        self.assertEqual(len(skaderepliker(texter)), 2, texter)

    def test_samma_varv_beroms_en_gang(self):
        # 10:58:35 \"that's the benchmark now\", flashback, 10:58:50 \"That's a personal best\"
        self.starta(varv=6)
        for nr, tid in ((2, 94.0), (3, 93.9), (4, 94.2)):
            self.s.h.lagg_till(varv(nr, tid))
        self.s.plan.situation("fastest_lap")
        texter = self.hort(6)
        self.flashback()
        self.s.kor(1)
        self.k.fram(20)
        v = varv(5, 93.2)
        self.s.h.lagg_till(v)
        self.s.plan.varv_klart(v)
        texter += self.hort(8)
        berom = [t for t in texter if t in BANK.repliker["fastest_lap"]
                 or fran([t], "nytt_basta_kort") or fran([t], "snabbast_igen")]
        self.assertEqual(len(berom), 1, texter)


# ---------- 5: vingfragan sent i racet ----------
class VingeSent(Hjalp):
    def test_ingen_vingfraga_med_tre_varv_kvar(self):
        # 10:57:05: \"Do you want to box for a new front wing?\" med 2-3 varv kvar
        self.starta(varv=18, delar={VINGE: 0})       # 20 varv: 3 kvar inklusive detta
        texter = self.hort(1, delar={VINGE: 51}) + self.hort(60, sektor=2)
        self.assertFalse(fran(texter, "fraga_vinge"), texter)

    def test_extrem_skada_fragar_anda(self):
        self.starta(varv=18, delar={VINGE: 0})
        texter = self.hort(1, delar={VINGE: 80}) + self.hort(30)
        self.assertTrue(fran(texter, "fraga_vinge"), texter)

    def test_fragar_med_manga_varv_kvar(self):
        self.starta(varv=5, delar={VINGE: 0})
        texter = self.hort(1, delar={VINGE: 51}) + self.hort(30)
        self.assertTrue(fran(texter, "fraga_vinge"), texter)

    def test_should_i_box_sent_med_vingskada(self):
        self.starta(varv=18, delar={VINGE: 40})
        svar = self.fraga("should i box", varv=18, delar={VINGE: 40})
        self.assertTrue(fran(svar, "svar_box_fraga_vinge_sent"), svar)


# ---------- 6: dubbelt PB i time trial ----------
class TtDubbel(Hjalp):
    def test_sessionsbasta_och_pb_samma_varv_ger_en_rad(self):
        # 11:35:56 \"Quickest this session, up by two tenths.\" och 11:35:59 \"That's a PB!\"
        self.starta(**TT_LAGE)
        self.s.plan.tt_basta("nytt_sessionsbasta", 71000, 70800)
        texter = self.hort(2, **TT_LAGE)
        self.s.plan.tt_basta("nytt_pb", 71000, 70800)
        texter += self.hort(10, **TT_LAGE)
        sb = (fran(texter, "tt_nytt_sessionsbasta_kort") + fran(texter, "tt_nytt_sessionsbasta_liten"))
        pb = fran(texter, "tt_nytt_pb_kort") + fran(texter, "tt_nytt_pb_liten")
        self.assertEqual((len(sb), len(pb)), (0, 1), texter)

    def test_bara_sessionsbasta_sags_anda(self):
        self.starta(**TT_LAGE)
        self.s.plan.tt_basta("nytt_sessionsbasta", 71000, 70800)
        texter = self.hort(10, **TT_LAGE)
        self.assertTrue(fran(texter, "tt_nytt_sessionsbasta_kort"), texter)


# ---------- 7-8: upprepade avslut och snabbaste varv ----------
class Upprepning(Hjalp):
    def test_omkorning_slutar_inte_alltid_pa_great_pace(self):
        rader = BANK.repliker["position_gained"]
        self.assertFalse([r for r in rader if r.endswith("Great pace.")], rader)

    def test_snabbaste_varv_har_varierade_avslut(self):
        rader = BANK.repliker["fastest_lap"]
        tva = sum(r.endswith(("Great pace.", "Keep that rhythm.")) for r in rader)
        self.assertLessEqual(tva, len(rader) // 2, rader)

    def test_samma_avslut_inte_tva_ganger_i_rad(self):
        # 11:44:10 \"... Keep that rhythm.\" och 11:44:14 \"3 laps. Keep the rhythm.\"
        bank = Replikbank(os.path.join(MAPP, "replikbank.xlsx"))
        bank.repliker["a"] = ["One. Keep that rhythm.", "Two. Keep that rhythm.", "Three."]
        bank.repliker["b"] = ["Four. Keep the rhythm.", "Five. Stay sharp."]
        import random
        for frö in range(20):
            random.seed(frö)
            bank._slut_nyligen.clear()
            forsta = bank.replik("a")
            andra = bank.replik("b")
            if "rhythm" in forsta:
                self.assertNotIn("rhythm", andra, (forsta, andra))

    def test_snabbaste_varv_igen_kort_och_inte_varv_efter_varv(self):
        # Racet 11:41: \"fastest lap\" tre ganger pa fem varv
        self.starta(varv=3)
        self.s.plan.situation("fastest_lap")
        texter = self.hort(5)
        self.k.fram(100)
        self.s.kor(1, varv=4)
        self.s.plan.situation("fastest_lap")
        texter += self.hort(5, varv=4)
        self.assertEqual(len([t for t in texter if t in BANK.repliker["fastest_lap"]]), 1,
                         texter)
        self.assertFalse(fran(texter, "snabbast_igen"), texter)     # varvet efter: inget
        self.k.fram(100)
        self.s.kor(1, varv=6)
        self.s.plan.situation("fastest_lap")
        texter += self.hort(5, varv=6)
        self.assertEqual(len(fran(texter, "snabbast_igen")), 1, texter)
        self.assertEqual(len([t for t in texter if t in BANK.repliker["fastest_lap"]]), 1)


# ---------- 9: dackinfo medan du kor ----------
class DackRutin(Hjalp):
    def test_rutinradion_om_dacken_utan_siffror(self):
        # 11:46:13 \"Info. Tyres are at 11 percent, 3 laps on the softs. Wear rate is
        # around 2.8 percent a lap.\" med tva varv kvar
        self.starta(varv=19, slitage=(11, 10, 9, 9), dackalder=3)
        for nr, w in ((16, 3), (17, 6), (18, 8)):
            v = varv(nr, 93.0)
            v["slitage"] = w
            self.s.h.lagg_till(v)
        self.s.t.jag().stopp = 1         # version av: stoppet ar gjort (annars "stopp kvar")
        text = self.s.rapp.dack(rutin=True)
        self.assertTrue(text, text)
        self.assertFalse(SIFFRA.search(text), text)
        self.assertTrue(fran([text], "rutin_dack_racker"), text)

    def test_rutin_mitt_i_racet_hogst_en_siffra(self):
        self.starta(varv=5, slitage=(45, 40, 40, 40), dackalder=8)
        for nr, w in ((2, 30), (3, 35), (4, 40)):
            v = varv(nr, 93.0)
            v["slitage"] = w
            self.s.h.lagg_till(v)
        text = self.s.rapp.dack(rutin=True)
        self.assertLessEqual(len(re.findall(r"\d+", text)), 1, text)

    def test_fragar_du_far_du_siffrorna(self):
        self.starta(varv=5, slitage=(45, 40, 40, 40), dackalder=8)
        self.assertIn("45", self.s.rapp.dack())

    def test_info_ar_ingen_inledning(self):
        self.assertNotIn("Info.", BANK.mallar["inledning"])


# ---------- 10: "is he gaining?" ----------
class Trend(Hjalp):
    def lagg_varv(self, sida, gaps):
        jag_pos = self.s.t.jag().pos
        idx = bil_pa_plats(jag_pos + (1 if sida == "bak" else -1), jag_pos)
        for nr, g in enumerate(gaps, start=2):
            v = varv(nr, 93.0)
            v[sida] = (idx, g)
            self.s.h.lagg_till(v)

    def test_is_he_gaining_med_trend(self):
        # 11:44:30 'is again' och 11:44:55 'is the car behind going on me' -> bara avstandet
        self.starta(bak_ms=1800)
        self.lagg_varv("bak", (2.6, 2.2, 1.8))
        for fras in ("is he gaining", "is the car behind gaining on me",
                     "is the car behind going on me"):
            svar = self.fraga(fras)
            self.assertTrue(fran(svar, "svar_trend_bak_narmar"), (fras, svar))

    def test_pulling_away(self):
        self.starta(bak_ms=2600)
        self.lagg_varv("bak", (1.6, 2.1, 2.6))
        svar = self.fraga("is he gaining")
        self.assertTrue(fran(svar, "svar_trend_bak_tappar"), svar)

    def test_am_i_catching_him(self):
        self.starta(fram_ms=1200)
        self.lagg_varv("fram", (2.0, 1.6, 1.2))
        svar = self.fraga("am i catching him")
        self.assertTrue(fran(svar, "svar_trend_fram_narmar"), svar)

    def test_utan_varvdata_jamfor_med_mallinjen(self):
        self.starta(bak_ms=1200)
        self.lagg_varv("bak", (1.9,))
        svar = self.fraga("is he gaining")
        self.assertTrue(fran(svar, "svar_trend_bak_narmar_lite"), svar)


# ---------- 11: "Say again, was that say again?" ----------
class SayAgain(Hjalp):
    def test_say_again_gissas_inte(self):
        # 11:44:30 'is again' -> \"Say again, was that say again?\"
        self.starta()
        svar = self.fraga("is again")
        self.assertFalse([t for t in svar if "say again?" in t.lower() and "was that" in t.lower()],
                         svar)
        self.assertNotEqual(self.s.samtal._menade("is again"), "say again")


# ---------- 12: garageradet bara siffrorna ----------
class Garaget(Hjalp):
    def test_siffrorna_utan_hela_meningen_igen(self):
        # 11:09:15 och 11:09:49: \"Understood, oversteer on exit. Try this ...\" tva ganger
        lage = tt()
        self.starta(**lage)
        self.fraga("oversteer on exit", **lage)
        fore = len(self.s.radio.spelat)
        self.s.kor(4, forarstatus=0, fart=0, **lage)
        texter = [x["text"] for x in self.s.radio.spelat[fore:]]
        rad = [t for t in texter if "14 to 12" in t]
        self.assertTrue(rad, texter)
        self.assertFalse(fran(rad, "setup_intro"), rad)
        self.assertNotIn("Try this", rad[0])


# ---------- 13: Antonelli-raden ----------
class Overtake(unittest.TestCase):
    def test_ingen_oklar_overtake_rad(self):
        for t in BANK.mallar["forsvara_overtake"]:
            self.assertFalse(t.startswith("Overtake on the car behind"), t)


# ---------- 14: forsta radio check ----------
def falsk_vosk():
    vosk = types.ModuleType("vosk")
    vosk.byggda = []
    vosk.SetLogLevel = lambda n: None
    vosk.Model = lambda mapp: object()

    class Rek:
        def __init__(self, modell, hz, *a):
            vosk.byggda.append(a[0] if a else None)
            self.grammatik = a[0] if a else None

        def SetWords(self, b):
            pass

        def Reset(self):
            pass

        def AcceptWaveform(self, b):
            return False

        def Result(self):
            return "{}"

        def FinalResult(self):
            return '{"result": [{"word": "radio", "conf": 1.0}, {"word": "check", "conf": 1.0}]}'
    vosk.KaldiRecognizer = Rek
    sd = types.ModuleType("sounddevice")

    class Strom:
        def __init__(self, **kw):
            self.active = True

        def start(self):
            pass
    sd.RawInputStream = Strom
    sd.query_devices = lambda enhet=None, typ=None: (
        [{"name": "Mik", "max_input_channels": 1, "hostapi": 0, "default_samplerate": 16000.0}]
        if enhet is None and typ is None else
        {"name": "Mik", "max_input_channels": 1, "hostapi": 0, "default_samplerate": 16000.0})
    return sd, vosk


class ForstaRadioCheck(unittest.TestCase):
    def setUp(self):
        self.tyst = mock.patch("builtins.print"); self.tyst.start()
        self.trad = mock.patch("threading.Thread"); self.trad.start()

    def tearDown(self):
        self.trad.stop(); self.tyst.stop()

    def lyssnare(self):
        sd, vosk = falsk_vosk()
        self.resultat = []
        with mock.patch.dict(sys.modules, {"sounddevice": sd, "vosk": vosk}):
            from ptt import Lyssnare
            lyss = Lyssnare("modell", ["radio check"], None, True,
                            lambda *a: self.resultat.append(a), lambda: None)
        lyss.EFTERRULL = 0
        return lyss, vosk

    def tom_kon(self, lyss):
        while not lyss._ko.empty():
            lyss.behandla(lyss._ko.get())

    def test_igenkannaren_byggs_fore_forsta_trycket(self):
        lyss, vosk = self.lyssnare()
        self.tom_kon(lyss)
        self.assertEqual(len(vosk.byggda), 1)
        lyss.starta()
        self.tom_kon(lyss)
        self.assertEqual(len(vosk.byggda), 1)          # inget bygge nar du trycker

    def test_nya_namn_byggs_i_forvag_inte_vid_trycket(self):
        # Forsta radio check i varje race var langsam: namnen kom, igenkannaren byggdes
        # om forst vid nasta knapptryck
        lyss, vosk = self.lyssnare()
        self.tom_kon(lyss)
        lyss.lagg_till_namn(["NORRIS", "RUSSELL"])
        self.tom_kon(lyss)
        n = len(vosk.byggda)
        self.assertIn("gap to russell", vosk.byggda[-1])
        lyss.starta()
        self.tom_kon(lyss)
        self.assertEqual(len(vosk.byggda), n)

    def test_namn_mitt_i_ett_anrop_bryter_inte_anropet(self):
        lyss, vosk = self.lyssnare()
        self.tom_kon(lyss)
        lyss.starta()
        lyss.behandla(lyss._ko.get())
        lyss.lagg_till_namn(["NORRIS"])
        lyss._spelar_in = True
        lyss._ljud(b"\0\0" * 1600, 1600, None, None)
        lyss.stoppa(1.0)
        self.tom_kon(lyss)
        self.assertTrue(self.resultat and self.resultat[0][0] == "radio check", self.resultat)
        self.assertIn("gap to norris", vosk.byggda[-1])  # byggd efter anropet


class SvarstidILoggen(Hjalp):
    def test_loggen_visar_hur_lang_tid_svaret_tog(self):
        self.starta()
        self.fraga("radio check")
        import builtins
        rader = [str(c.args[0]) for c in builtins.print.call_args_list if c.args]
        self.assertTrue([r for r in rader if "[ptt] svaret borjade" in r], rader[-10:])


# ---------- 15-16: stamningar och jubel ----------
class FalskRost:
    """Som Piper: en bit ljud per mening, langden styrs av length_scale."""

    def __init__(self):
        self.konfig = []

    def synthesize(self, text, syn_config=None):
        self.konfig.append(syn_config)
        ls = getattr(syn_config, "length_scale", None) or 1.0
        sr = 22050
        n = int(sr * 0.05 * len(text) * ls)
        t = np.arange(n) / sr
        ljud = (0.6 * np.sin(2 * np.pi * 220 * t) * np.minimum(1, t * 20)).astype(np.float32)
        yield types.SimpleNamespace(sample_rate=sr, audio_float_array=ljud)


def las_wav(fil):
    with wave.open(fil, "rb") as w:
        sr = w.getframerate()
        x = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float64)
    return x / 32768, sr


def grundton(x, sr):
    x = x[len(x) // 4: len(x) // 2]
    f = np.abs(np.fft.rfft(x * np.hanning(len(x))))
    return np.fft.rfftfreq(len(x), 1 / sr)[np.argmax(f)]


class Stamningar(unittest.TestCase):
    def setUp(self):
        self.tyst = mock.patch("builtins.print"); self.tyst.start()
        self.mapp = tempfile.mkdtemp()

    def tearDown(self):
        self.tyst.stop()
        shutil.rmtree(self.mapp, ignore_errors=True)

    def test_stamning_fran_replikens_kod(self):
        from radio import stamning_av
        bank = Replikbank(os.path.join(MAPP, "replikbank.xlsx"))
        vinst = bank.mall("malgang_vinst", pos=1)
        self.assertEqual(stamning_av(bank.koder_i(vinst)), ("glad", 1.0))
        podium = bank.mall("malgang_podium", pos=3)
        st, jubel = stamning_av(bank.koder_i(podium))
        self.assertEqual(st, "glad")
        self.assertTrue(0 < jubel < 1)
        self.assertEqual(stamning_av(bank.koder_i(bank.replik("position_gained")))[0], "glad")
        # version al: bara glad finns kvar, skada ar den vanliga rosten
        self.assertEqual(stamning_av(bank.koder_i(bank.replik("damage")))[0], "lugn")
        self.assertEqual(stamning_av(bank.koder_i(bank.mall("uppmuntran")))[0], "lugn")
        inl = f"{bank.mall('inledning')} {bank.mall('tt_nytt_pb_kort', diff='a tenth')}"
        self.assertEqual(stamning_av(bank.koder_i(inl))[0], "glad")


class Ljud(unittest.TestCase):
    """radio_effekt.skapa_wav med en falsk rost (Piper finns inte i testmiljon)."""

    def setUp(self):
        self.mapp = tempfile.mkdtemp()
        self.rost = FalskRost()

    def tearDown(self):
        shutil.rmtree(self.mapp, ignore_errors=True)

    def fil(self, namn):
        return os.path.join(self.mapp, namn)

    def test_hogre_ton_samma_langd(self):
        syn = types.SimpleNamespace(length_scale=1.0)
        lugn = radio_effekt.skapa_wav(self.rost, "Get in there", syn, self.fil("a.wav"), False)
        glad_syn = types.SimpleNamespace(length_scale=2 ** (2 / 12))
        glad = radio_effekt.skapa_wav(self.rost, "Get in there", glad_syn, self.fil("b.wav"),
                                      False, ton=2.0)
        self.assertAlmostEqual(lugn, glad, delta=0.03)
        f1 = grundton(*las_wav(self.fil("a.wav")))
        f2 = grundton(*las_wav(self.fil("b.wav")))
        self.assertAlmostEqual(f2 / f1, 2 ** (2 / 12), delta=0.03)

    def jubel(self, sek=6.0, sr=44100):
        t = np.arange(int(sek * sr)) / sr
        return np.random.RandomState(1).randn(len(t)) * 0.3, sr

    def test_jubel_mixas_svagt_och_hors_efter_rosten(self):
        syn = types.SimpleNamespace(length_scale=1.0)
        utan = radio_effekt.skapa_wav(self.rost, "You've won it", syn, self.fil("u.wav"), True)
        med = radio_effekt.skapa_wav(self.rost, "You've won it", syn, self.fil("m.wav"), True,
                                     jubel=(self.jubel(), 1.0))
        self.assertGreater(med, utan + 0.5)               # jubel en stund efter rosten
        x, sr = las_wav(self.fil("m.wav"))
        rost = x[int(0.3 * sr):int((utan - 0.3) * sr)]
        efter = x[int((utan + 0.1) * sr):int((utan + 0.5) * sr)]
        rms = lambda y: np.sqrt(np.mean(y ** 2))
        self.assertGreater(rms(efter), 0.005)              # jubel hors
        self.assertLess(20 * np.log10(rms(efter) / rms(rost)), -6)   # men lagre an rosten
        self.assertLessEqual(np.max(np.abs(x)), 0.9)

    def test_lugn_ger_samma_cache_som_forut(self):
        r = Radio(self.mapp, None, 1.2, True, 2.0, 1, "cache", starta=False)
        self.assertEqual(r._nyckel(None), r._nyckel("lugn"))
        self.assertNotEqual(r._nyckel(None), r._nyckel("glad"))

    def test_jubelljud_laddas_i_olika_format(self):
        ljud = os.path.join(self.mapp, "ljud")
        os.makedirs(ljud)
        for namn, kanaler, bredd, sr in (("jubel1.wav", 1, 2, 22050), ("jubel2.wav", 2, 2, 48000),
                                         ("jubel3.wav", 1, 3, 44100)):
            with wave.open(os.path.join(ljud, namn), "wb") as w:
                w.setnchannels(kanaler)
                w.setsampwidth(bredd)
                w.setframerate(sr)
                w.writeframes(np.random.RandomState(2).randint(0, 120, bredd * kanaler * sr,
                                                               dtype=np.uint8).tobytes())
        with open(os.path.join(ljud, "jubel4.flac"), "wb") as f:
            f.write(b"fLaC")
        with mock.patch("builtins.print"):
            r = Radio(self.mapp, None, 1.2, True, 2.0, 1, "cache", starta=False)
        self.assertEqual(len(r.jubelljud), 3)
        for data, sr in r.jubelljud:
            self.assertEqual(data.ndim, 1)

    def test_forvarmning_raknas_inte_som_replik(self):
        r = Radio(self.mapp, None, 1.2, True, 2.0, 1, "cache", starta=False)
        r.rost, r.syntes = self.rost, types.SimpleNamespace(length_scale=1.2)
        r.forvarm(["Loud and clear."], trad=False)
        self.assertEqual(r.tts_tider, [])
        self.assertTrue(os.listdir(os.path.join(self.mapp, "cache")))


if __name__ == "__main__":
    unittest.main()
