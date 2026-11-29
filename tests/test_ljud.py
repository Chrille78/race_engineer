# Radioeffekten: ingen klippning, mattlig distorsion, tydlig niva och fungerande cache.
import os
import unittest

import numpy as np

import radio_effekt as E
from tests.hjalp import MAPP

SR = 22050


def thd(y, f0=1000):
    Y = np.abs(np.fft.rfft(y * np.hanning(len(y))))
    f = np.fft.rfftfreq(len(y), 1 / SR)

    def topp(fr):
        return Y[(f > fr - 30) & (f < fr + 30)].max() ** 2
    return np.sqrt(sum(topp(k * f0) for k in range(2, 11)) / topp(f0)) * 100


def talliknande(sek=2.0, seed=3):
    """Brus format som tal: stavelser med varierande styrka."""
    rng = np.random.default_rng(seed)
    n = int(sek * SR)
    x = rng.standard_normal(n)
    t = np.arange(n) / SR
    kuvert = np.abs(np.sin(2 * np.pi * 3.5 * t)) ** 2 * (0.3 + 0.7 * rng.random())
    return x * kuvert * 0.3


class Effekt(unittest.TestCase):
    def setUp(self):
        np.random.seed(1)

    def test_aldrig_over_minus_1_dbfs(self):
        y = E.radio(talliknande(), SR) / 32767
        self.assertLessEqual(np.max(np.abs(y)), 0.891)

    def test_distorsion_mattlig(self):
        E_brus, E_sprak = E.BRUS, E.SPRAK
        E.BRUS, E.SPRAK = 0, False
        try:
            sinus = np.sin(2 * np.pi * 1000 * np.arange(SR) / SR)
            self.assertLess(thd(E.radio(sinus, SR) / 32767), 10.0)
        finally:
            E.BRUS, E.SPRAK = E_brus, E_sprak

    def test_niva_stark_nog(self):
        y = E.radio(talliknande(), SR) / 32767
        tal = y[np.abs(y) > 0.02]
        rms = 20 * np.log10(np.sqrt(np.mean(tal ** 2)))
        self.assertGreater(rms, -16.0)

    def test_cachenyckel_andras_med_installningar(self):
        a = E.cachenyckel()
        gammal = E.MATTNAD
        E.MATTNAD = gammal + 1
        try:
            self.assertNotEqual(a, E.cachenyckel())
        finally:
            E.MATTNAD = gammal
        self.assertIn(f"v{E.EFFEKT_VERSION}", a)


ROST = os.path.join(MAPP, "en_GB-northern_english_male-medium.onnx")
try:
    import piper  # noqa: F401
    HAR_PIPER = os.path.exists(ROST)
except ImportError:
    HAR_PIPER = False


@unittest.skipUnless(HAR_PIPER, "Piper eller rostfilen saknas")
class MedPiper(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import tempfile
        from radio import Radio
        cls.tmp = tempfile.mkdtemp()
        cls.r = Radio(MAPP, os.path.basename(ROST), 1.0, True, 2.0, 2,
                      os.path.join(cls.tmp, "cache"), starta=False)

    def test_riktig_rost_genom_effekten(self):
        fil, langd = self.r.ljudfil("Box this lap, box box.")
        self.assertGreater(langd, 0.8)
        import wave
        with wave.open(fil) as w:
            y = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16) / 32767
        self.assertLessEqual(np.max(np.abs(y)), 0.891)
        self.assertLess(np.mean(np.abs(y) > 0.88), 0.001)     # ingen klippning

    def test_cache_ateranvands(self):
        self.r.ljudfil("Copy, stay out.")
        n = len(self.r.tts_tider)
        self.r.ljudfil("Copy, stay out.")
        self.assertEqual(len(self.r.tts_tider), n)            # ingen ny syntes


if __name__ == "__main__":
    unittest.main()
