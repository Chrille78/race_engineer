# Taligenkanning mot dina riktiga inspelningar (tests/ljud). Riktig Vosk och riktig
# grammatik, bara mikrofonen ar simulerad. Hoppas over om Vosk eller modellen saknas.
import os
import sys
import unittest
import wave

from tests.hjalp import MAPP, mock
from tests.test_mikrofon import falska_moduler

LJUD = os.path.join(MAPP, "tests", "ljud")
SMALL = os.path.join(MAPP, "vosk-model-small-en-us-0.15")


def las(fil):
    with wave.open(os.path.join(LJUD, fil)) as w:
        return w.getframerate(), w.readframes(w.getnframes())


class Inspelningar(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            import vosk
        except ImportError:
            raise unittest.SkipTest("vosk saknas")
        if not os.path.isdir(SMALL):
            raise unittest.SkipTest("modellen saknas")
        vosk.SetLogLevel(-1)
        cls.vosk = vosk

    def lyssna(self, fil, andra=True):
        """Som i spelet: START, ljud i block om 0,1 s, STOPP. Returnerar det samtal far."""
        import ptt
        from samtal import FRASER, GISSNINGSBARA
        sd, _ = falska_moduler(set())
        ut = []
        with mock.patch.dict(sys.modules, {"sounddevice": sd, "vosk": self.vosk}), \
                mock.patch("threading.Thread"), mock.patch("builtins.print"), \
                mock.patch.object(ptt, "ANDRA_PAUS", ptt.ANDRA_PAUS if andra else ()):
            lyss = ptt.Lyssnare(SMALL, FRASER, None, True, lambda *a: ut.append(a),
                                lambda: None, gissningsbara=GISSNINGSBARA)
            hz, data = las(fil)
            lyss.hz = hz
            lyss.behandla(lyss.START)
            for i in range(0, len(data), hz // 10 * 2):
                lyss.behandla(data[i:i + hz // 10 * 2])
            lyss.behandla(lyss.STOPP)
        self.assertEqual(len(ut), 1)
        text, sakerhet, sek, okanda, gissning = ut[0][:5]   # version ag: + fri tolkning
        return text, gissning

    def test_radio_check(self):
        self.assertEqual(self.lyssna("20261102-184019_radio_check.wav")[0], "radio check")

    def test_check_damage(self):
        self.assertEqual(self.lyssna("20261102-184130_check_damage.wav")[0], "check damage")

    def test_car_seems_fine_right_now(self):
        # 21:08:20: du sa "car seems fine right now", han horde "car brake now" (frasen saknades)
        self.assertEqual(self.lyssna("20261102-210820_car_brake_now.wav")[0],
                         "car seems fine right now")

    def test_what_do_you_mean(self):
        # 21:17:43: du sa "what do you mean, I don't understand", han horde
        # "are you me alone for damage" och svarade om skador
        from samtal import tolka
        text = self.lyssna("20261102-211743_are_you_me_alone_for_damage.wav")[0]
        self.assertIn("i don't understand", text)
        self.assertEqual(tolka(text)[0], "forstar_inte")      # version ah

    def test_felet_forsta_forsoket_hor_inget(self):
        # Inspelningen 18:41:23 ('inget'). Sju sekunder senare horde han "check damage".
        text, gissning = self.lyssna("20261102-184123_inget.wav", andra=False)
        self.assertEqual((text, gissning), ("", None))

    def test_andra_forsoket_fragar_om_check_damage(self):
        text, gissning = self.lyssna("20261102-184123_inget.wav")
        self.assertEqual((text, gissning), ("", "check damage"))

    def test_andra_forsoket_kors_inte_nar_forsta_horde(self):
        import ptt
        with mock.patch.object(ptt, "andra_forsok") as af:
            self.lyssna("20261102-184019_radio_check.wav")
        af.assert_not_called()


class Gissning(unittest.TestCase):
    def test_fras_i_tar_langsta(self):
        from ptt import fras_i
        self.assertEqual(fras_i("go check damage", {"damage", "check damage"}), "check damage")
        self.assertIsNone(fras_i("go out", {"damage"}))

    def test_kommandon_gissas_aldrig(self):
        from samtal import GISSNINGSBARA
        for f in ("box box", "box this lap", "stay out", "retire", "plan b", "be quiet"):
            self.assertNotIn(f, GISSNINGSBARA)
        self.assertIn("check damage", GISSNINGSBARA)

    def test_valj_modell(self):
        import tempfile, shutil
        from ptt import valj_modell
        d = tempfile.mkdtemp()
        try:
            os.mkdir(os.path.join(d, "vosk-model-small-en-us-0.15"))
            self.assertTrue(valj_modell(d, "auto").endswith("small-en-us-0.15"))
            os.mkdir(os.path.join(d, "vosk-model-en-us-0.22-lgraph"))     # valjs inte langre
            self.assertTrue(valj_modell(d, "auto").endswith("small-en-us-0.15"))
            self.assertTrue(valj_modell(d, "egen").endswith("egen"))
        finally:
            shutil.rmtree(d)

    def test_topp(self):
        from array import array
        from ptt import topp
        self.assertEqual(topp(array("h", [0, -32000, 100]).tobytes()), 32000)
        self.assertEqual(topp(b""), 0)


if __name__ == "__main__":
    unittest.main()
