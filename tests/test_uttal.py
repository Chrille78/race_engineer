# Uttal av namn: rosten far en stavning som later ratt, loggen visar namnet som i spelet.
import os
import unittest

from tests.hjalp import BANK, MAPP, Klocka, TestRadio

try:
    from piper import PiperVoice
except ImportError:
    PiperVoice = None


class Uttal(unittest.TestCase):
    def setUp(self):
        self.r = TestRadio(Klocka())
        self.r.uttal = BANK.uttal
        self.syntes = []

        def syntes(text, fil):
            self.syntes.append(text)
            open(fil, "wb").close()
            return 1.0
        self.r._syntes = syntes

    def tearDown(self):
        self.r.stada()

    def test_excel_har_leclerc_och_sainz(self):
        self.assertIn("Leclerc", BANK.uttal)
        self.assertIn("Sainz", BANK.uttal)

    def test_rosten_far_stavningen(self):
        self.r.ljudfil("Touch with Sainz there.")
        self.r.ljudfil("Right on Leclerc's gearbox, 1.2 seconds.")
        self.assertEqual(self.syntes[0], f"Touch with {BANK.uttal['Sainz']} there.")
        self.assertIn(f"{BANK.uttal['Leclerc']}'s gearbox", self.syntes[1])

    def test_bara_hela_ord(self):
        self.r.uttal = {"Ocon": "Oh-con"}
        self.r.ljudfil("Oconnor and Ocon.")
        self.assertEqual(self.syntes[0], "Oconnor and Oh-con.")

    def test_loggen_visar_namnet_som_i_spelet(self):
        self.r.sag("Contact with Leclerc there.", 2)
        self.r.steg()
        self.assertEqual(self.r.spelat[-1]["text"], "Contact with Leclerc there.")

    def test_ny_stavning_ger_ny_ljudfil(self):
        f1, _ = self.r.ljudfil("Bit of contact with Sainz.")
        self.r.uttal = {"Sainz": "Signs"}
        f2, _ = self.r.ljudfil("Bit of contact with Sainz.")
        self.assertNotEqual(f1, f2)


@unittest.skipUnless(PiperVoice and os.path.exists(os.path.join(
    MAPP, "en_GB-northern_english_male-medium.onnx")), "Piper saknas")
class RiktigRost(unittest.TestCase):
    """Kontrollerat mot rostens egna fonem (espeak via Piper)."""

    @classmethod
    def setUpClass(cls):
        cls.v = PiperVoice.load(os.path.join(MAPP, "en_GB-northern_english_male-medium.onnx"))

    def fonem(self, text):
        r = TestRadio(Klocka())
        r.uttal = BANK.uttal
        try:
            return "".join(self.v.phonemize(r._tal(text))[0])
        finally:
            r.stada()

    def test_leclerc_luh_klair(self):
        self.assertIn("klˈeə", self.fonem("Leclerc"))      # inte 'lˈɛklɜːk'

    def test_sainz_sajnz(self):
        self.assertIn("aɪnz", self.fonem("Sainz"))          # inte 'seɪnts'

    def test_piastri_pi_ast_ri(self):
        # Christer 2026-10-30: "Peeastree" lat fel, ska vara Pea-astri (betoning pa AST)
        self.assertIn("iːʲˈæst", self.fonem("Piastri"))      # inte 'pˈiːʲɐstɹˌiː'


if __name__ == "__main__":
    unittest.main()
