# Mikrofonen: provar flera satt att oppna den och oppnar igen om den slutar fungera.
import sys
import types
import unittest

from tests.hjalp import mock

ENHETER = [
    {"name": "Mikrofon (USB Audio Device)", "max_input_channels": 1, "hostapi": 0,
     "default_samplerate": 44100.0},                       # MME
    {"name": "Hogtalare", "max_input_channels": 0, "hostapi": 0, "default_samplerate": 48000.0},
    {"name": "Mikrofon (USB Audio Device)", "max_input_channels": 1, "hostapi": 2,
     "default_samplerate": 48000.0},                       # WASAPI
]


def falska_moduler(vagra):
    """vagra: mangd med (enhet, hz) som ska ge PortAudio-fel."""
    sd = types.ModuleType("sounddevice")
    sd.forsok, sd.strommar = [], []

    def query_devices(enhet=None, typ=None):
        if enhet is None and typ is None:
            return ENHETER
        return ENHETER[0 if enhet is None else enhet]

    class RawInputStream:
        def __init__(self, samplerate, blocksize, dtype, channels, device, callback):
            sd.forsok.append((device, samplerate))
            if (device, samplerate) in vagra:
                raise RuntimeError("Unanticipated host error [PaErrorCode -9999] [MME error 1]")
            self.active = False
            sd.strommar.append(self)

        def start(self):
            self.active = True

        def close(self):
            self.active = False
    sd.query_devices, sd.RawInputStream = query_devices, RawInputStream

    vosk = types.ModuleType("vosk")
    vosk.hz = []
    vosk.SetLogLevel = lambda n: None
    vosk.Model = lambda mapp: object()

    class Rek:
        def __init__(self, modell, hz, *a):
            vosk.hz.append(hz)

        def SetWords(self, b):
            pass

        def Reset(self):
            pass
    vosk.KaldiRecognizer = Rek
    return sd, vosk


class Mikrofon(unittest.TestCase):
    def setUp(self):
        self.tyst = mock.patch("builtins.print"); self.tyst.start()
        self.trad = mock.patch("threading.Thread"); self.trad.start()   # inga bakgrundstradar

    def tearDown(self):
        self.trad.stop(); self.tyst.stop()

    def lyssnare(self, vagra):
        sd, vosk = falska_moduler(vagra)
        with mock.patch.dict(sys.modules, {"sounddevice": sd, "vosk": vosk}):
            from ptt import Lyssnare
            lyss = Lyssnare("modell", ["box"], None, True, lambda *a: None, lambda: None)
        return lyss, sd, vosk

    def test_vanligt_fall_16000(self):
        lyss, sd, _ = self.lyssnare(set())
        self.assertTrue(lyss.oppen)
        self.assertEqual(sd.forsok, [(None, 16000)])

    def test_mme_vagrar_16000_da_anvands_enhetens_egen_hastighet(self):
        lyss, sd, vosk = self.lyssnare({(None, 16000)})
        self.assertTrue(lyss.oppen)
        self.assertEqual(lyss.hz, 44100)
        lyss._ny_igenkannare()
        self.assertEqual(vosk.hz, [44100])          # Vosk far ratt hastighet

    def test_mme_vagrar_helt_da_provas_wasapi(self):
        lyss, sd, _ = self.lyssnare({(None, 16000), (None, 44100)})
        self.assertTrue(lyss.oppen)
        self.assertEqual(sd.forsok[-1][0], 2)       # samma mikrofon via annat ljudlager

    def test_inget_fungerar_programmet_fortsatter(self):
        alla = {(None, 16000), (None, 44100), (2, 16000), (2, 48000)}
        lyss, sd, _ = self.lyssnare(alla)
        self.assertFalse(lyss.oppen)
        lyss.EFTERRULL = 0
        lyss.starta(); lyss.stoppa(1.0)              # PTT utan mikrofon kraschar inte

    def test_vakten_oppnar_igen(self):
        lyss, sd, _ = self.lyssnare(set())
        lyss.stream.active = False                   # t.ex. mikrofonen drogs ur
        with mock.patch("time.sleep", side_effect=[None, SystemExit]):
            with self.assertRaises(SystemExit):
                lyss._vakt()
        self.assertTrue(lyss.stream.active)
        self.assertEqual(len(sd.strommar), 2)


if __name__ == "__main__":
    unittest.main()
