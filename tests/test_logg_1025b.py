# Fel fran loggen 2026-10-25, lopp 2.
from tests.hjalp import JAG, P, SystemTest


class LamporUte(SystemTest):
    def test_ingen_falsk_paus_nar_lamporna_slocknar(self):
        # Loggen: "lamporna ute" och "Paus/meny" i samma sekund. F1 25 haller sessionstiden
        # pa 0 pa griden, sa vid LGOT ar senaste tidsandringen flera sekunder gammal.
        t, motor = self.s.t, self.s.motor
        t.hantera(P.session(0.0, 1, JAG, varv_totalt=5, sessionstyp=15))
        b = [None] * 24
        b[JAG] = P.bil(pos=2, varv=1, distans=-30, grid=2)
        for i in range(24):                              # 6 s pa griden, tiden star still
            t.hantera(P.lap(0.0, 1, b, JAG)); t.hantera(P.tele(0.0, 1, 0, JAG))
            motor.tick(self.k()); self.k.fram(0.25)
        self.assertTrue(motor.aktiv)
        motor.paket(P.event("STLG", 0.0, 1, bytes([5]), JAG))
        motor.paket(P.event("LGOT", 0.0, 1, b"", JAG))
        for _ in range(4):                               # forsta kvartssekunderna efter LGOT
            motor.tick(self.k())
            self.assertTrue(motor.aktiv)
            self.k.fram(0.1)
