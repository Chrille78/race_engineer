# Fel fran loggen 2026-10-25 (riktigt lopp i F1 25, 5 varv).
import unittest

import simulator as SIM
from samtal import FRASER, JA_FRASER, tolka
from tests.hjalp import BANK, JAG, Klocka, SystemTest, TestRadio


class KortRadPaGriden(unittest.TestCase):
    def test_startljusen_avbryter_inte_kort_rad(self):
        # Loggen: "We're P6 on the grid..." och sedan "[start] hann inte sagas".
        # Startljusen tystar radion, men en rad som far ga klart (behall) ska inte brytas.
        k = Klocka()
        r = TestRadio(k)
        try:
            r.sag("We're P6 on the grid. Have a good one.", 2, behall=True)
            r.under_uppspelning.append(r.tysta)
            r.steg()
            self.assertTrue(r.spelat[-1]["hel"])
        finally:
            r.stada()

    def test_tysta_avbryter_fortfarande_vanlig_radio(self):
        k = Klocka()
        r = TestRadio(k)
        try:
            r.sag("Gap ahead is 1.2 seconds.", 3)
            r.under_uppspelning.append(r.tysta)
            r.steg()
            self.assertFalse(r.spelat[-1]["hel"])
        finally:
            r.stada()


class Start(SystemTest):
    def test_ingen_rad_pa_griden_i_simulerad_start(self):
        s, lopp = self.s, SIM.Lopp(forstart=6)
        st, frame = 0.0, 0
        while st < 30:
            fore = self.k(); frame += 1
            for p in lopp.paket(st, frame):
                s.motor.paket(p)
            s.motor.tick(self.k())
            if s.radio.steg() is None:
                self.k.fram(0.05)
            s.radio.kor_aterkopplingar()
            st += self.k() - fore
        # Andrat 2026-10-30: utan formationsvarv ingen rad alls (den hamnade under ljusen)
        grid = [x for x in s.radio.spelat if "on the grid" in x["text"] or "Starting from" in x["text"]]
        self.assertEqual(grid, [])
        self.assertFalse(s.plan.start_sagt)


class JaBox(SystemTest):
    def test_yes_box_som_svar_pa_vingfragan(self):
        # Loggen: "yes box" -> "osakert ja" tva ganger.
        self.starta(delar={"front left wing": 40})
        self.assertIn("yes box", FRASER)
        self.assertIn("yes box", JA_FRASER)
        self.s.samtal.vanta_svar("fraga_vinge", {"ja": self.s.samtal.planera_box,
                                                 "nej": lambda: "x"})
        self.s.sag("yes box")
        self.s.kor(4)
        self.assertIsNotNone(self.s.samtal.box_varv)

    def test_osakert_yes_box_ger_fortfarande_upprepning(self):
        self.starta()
        self.s.samtal.vanta_svar("fraga_vinge", {"ja": self.s.samtal.planera_box,
                                                 "nej": lambda: "x"})
        self.s.sag("yes box", sakerhet=0.6)
        self.s.kor(4)
        self.assertIsNone(self.s.samtal.box_varv)


class DaligBilMedBoxPlanerad(SystemTest):
    def test_inte_bring_it_home_nar_vi_ska_boxa(self):
        # Loggen: box planerad for ny vinge, sedan "car bad" -> "Bring it home as best you can."
        self.starta(delar={"front left wing": 40, "front right wing": 100})
        self.s.samtal.planera_box()
        self.s.plan._fraga_skada(True)
        self.s.radio.spelat.clear()
        self.s.sag("bad")
        self.s.kor(4)
        svar = [x["text"] for x in self.s.radio.spelat if x["fran_forare"]]
        self.assertEqual(len(svar), 1)
        self.assertNotIn(svar[0], BANK.mallar["svar_skada_dalig"])
        self.assertIn(svar[0], BANK.mallar["svar_skada_dalig_box"])


class VarvIDepan(SystemTest):
    def test_varv_kvar_sags_inte_i_depan(self):
        # Loggen: "Okay, 3 laps remaining." direkt efter infarten.
        self.starta(varv=2, varv_totalt=5, distans=4900)
        self.s.kor(1, pit=1, distans=4950)
        self.s.radio.spelat.clear()
        self.s.kor(4, pit=2, varv=3, distans=50)
        self.assertFalse([x for x in self.s.radio.texter() if "lap" in x.lower()],
                         self.s.radio.texter())

    def test_varv_kvar_sags_pa_banan(self):
        self.starta(varv=2, varv_totalt=5, distans=4900)
        self.s.kor(4, varv=3, distans=50)
        self.assertTrue(any(m.format(kvar=3)[:6] in " ".join(self.s.radio.texter())
                            for m in BANK.mallar["varv_kvar"]), self.s.radio.texter())


class VilketVarv(SystemTest):
    def test_fraserna(self):
        # Loggen: "what lap is it" och "lap" gav "didn't understand" tre ganger.
        for fras in ("what lap is it", "what lap are we on", "which lap is it", "lap",
                     "current lap"):
            self.assertEqual(tolka(fras)[0], "vilket_varv", fras)
            self.assertIn(fras, FRASER)
        for fras in ("what was my last lap", "lap time", "how many laps left"):
            self.assertNotEqual(tolka(fras)[0], "vilket_varv", fras)

    def test_svaret(self):
        self.starta(varv=4, varv_totalt=5)
        self.s.sag("what lap is it")
        self.s.kor(4)
        svar = [x["text"] for x in self.s.radio.spelat if x["fran_forare"]]
        self.assertEqual(svar, ["Lap 4 of 5."])


if __name__ == "__main__":
    unittest.main()
