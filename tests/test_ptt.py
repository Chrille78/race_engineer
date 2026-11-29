# Push-to-talk via UDP Action-knapp (BUTN-handelsen).
import unittest

from ptt import PTT
from tests.hjalp import mock


class Ptt(unittest.TestCase):
    def setUp(self):
        self.h = []
        self.tyst = mock.patch("builtins.print"); self.tyst.start()

    def tearDown(self):
        self.tyst.stop()

    def ny(self, lage="hall", knapp=1, max_sek=8):
        return PTT("", knapp, lage, max_sek, lambda: self.h.append("start"),
                   lambda sek: self.h.append("stopp"))

    def test_udp_action_bitar_enligt_spec(self):
        p = self.ny(knapp=3)
        p.udp_knappar(0x00100000)              # Action 1: inte var knapp
        self.assertEqual(self.h, [])
        p.udp_knappar(0x00400000 | 0x1)        # Action 3 + A-knappen
        p.udp_knappar(0x1)
        self.assertEqual(self.h, ["start", "stopp"])

    def test_tryck_lage_vaxlar_och_slutar_nar_du_tystnar(self):
        p = self.ny(lage="tryck")
        p.udp_knappar(0x00100000); p.udp_knappar(0)
        self.assertEqual(self.h, ["start"])
        p.slut_pa_tal()
        self.assertEqual(self.h, ["start", "stopp"])

    def test_max_tid(self):
        p = self.ny(max_sek=8)
        p.udp_knappar(0x00100000)
        p.tick()
        self.assertEqual(self.h, ["start"])    # inte for lange an
        p._start -= 9                          # som om knappen hallits i 9 s
        p.tick()
        self.assertEqual(self.h, ["start", "stopp"])


if __name__ == "__main__":
    unittest.main()
