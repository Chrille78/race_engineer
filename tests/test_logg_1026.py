# Fel fran loggen 2026-10-26 (formationsvarv, "no grip", fragor som drunknar m.m.).
import simulator as SIM
from samtal import tolka
from tests.hjalp import BANK, JAG, P, SystemTest


class Formationsvarv(SystemTest):
    def kor(self, sek, forstart=60):
        s, lopp = self.s, SIM.Lopp(forstart=forstart, formationsvarv=True)
        st, frame, self.h = 0.0, 0, {}
        while st < sek:
            fore = self.k(); frame += 1
            for p in lopp.paket(st, frame):
                if p[6] == 3:
                    self.h.setdefault(p[29:33].decode(), []).append(self.k())
                s.motor.paket(p)
            s.motor.tick(self.k())
            if s.radio.steg() is None:
                self.k.fram(0.05)
            s.radio.kor_aterkopplingar()
            st += self.k() - fore
        return s.radio.spelat

    def test_lgot_vid_formationsvarvet_ar_inte_starten(self):
        # Loggen: "[start] lamporna ute" nar formationsvarvet borjade, sedan rutinradio.
        self.kor(20)
        self.assertEqual(len(self.h["LGOT"]), 1)
        self.assertFalse(self.s.t.start_gjord())
        self.assertFalse(self.s.t.lampor_ute)

    def test_genomgang_och_ingen_gul_flagga_pa_formationsvarvet(self):
        spelat = self.kor(90)
        start = self.h["LGOT"][1]
        fore = [x for x in spelat if x["start"] < start]
        self.assertEqual(len(fore), 1, [x["text"] for x in fore])
        self.assertTrue(any(m in fore[0]["text"] for m in BANK.mallar["start_mal_poang"]),
                        fore[0]["text"])
        self.assertTrue(self.s.plan.start_sagt)
        self.assertFalse([x for x in spelat if x["prio"] > 1 and start <= x["start"] < start + 20])

    def test_paus_under_formationsvarvet_upptacks(self):
        self.kor(20)
        self.assertTrue(self.s.motor.aktiv)
        for _ in range(12):                              # tiden star still: paus
            self.s.motor.tick(self.k()); self.k.fram(0.25)
        self.assertFalse(self.s.motor.aktiv)


class Synpunkter(SystemTest):
    def test_no_grip_ar_en_synpunkt(self):
        # Loggen: 'no grip' -> bana -> "Track is at 34 degrees ..."
        self.assertNotEqual(tolka("no grip")[0], "bana")
        self.assertEqual(tolka("how's the grip")[0], "bana")
        self.starta()
        self.s.sag("no grip")
        self.s.kor(4)
        svar = [x["text"] for x in self.s.radio.spelat if x["fran_forare"]]
        # sedan 2026-11-01: utan forklaring i data fragar han vad bilen gor
        # (version aj: "front or rear?" for grepp)
        self.assertTrue(svar and svar[0] in BANK.mallar["fraga_fram_bak"], svar)


class FraganDrunknar(SystemTest):
    def test_inget_annat_medan_han_vantar_pa_svar(self):
        # Loggen: "how's the car?" och tva sekunder senare "he had the momentum" + VSC.
        self.starta()
        self.s.samtal.stall_fraga("fraga_bil", {"bra": lambda: "x", "dalig": lambda: "y"})
        self.s.radio.tom()
        self.s.radio.kor_aterkopplingar()
        self.assertIsNotNone(self.s.samtal.fraga)
        fragan = self.k()
        self.s.radio.sag("Lost the place, shake it off.", 3)
        self.s.radio.sag("Virtual safety car.", 1)
        for _ in range(40):
            if self.s.radio.steg() is None:
                self.k.fram(0.25)
        t = {x["text"]: x["start"] - fragan for x in self.s.radio.spelat}
        self.assertLess(t["Virtual safety car."], 1)              # kritiskt gar igenom
        self.assertGreaterEqual(t["Lost the place, shake it off."], 5)


class Ovrigt(SystemTest):
    def test_personbasta_ar_inte_purple(self):
        # Purple = snabbast av alla. Personbasta far inte kallas det.
        self.assertFalse([m for m in BANK.mallar["nytt_basta"] if "urple" in m])

    def test_strategin_namner_inte_programmet(self):
        self.starta()
        svar = self.s.samtal._strategi(None) or ""
        self.assertNotIn("model", svar.lower())

    def test_bara_varningar_sager_inga_straff(self):
        # Loggen: "penalty" -> "Warnings in total: 1." (oklart om det fanns straff)
        self.starta(varningar=1)
        svar = self.s.rapp.straff()
        self.assertTrue(any(svar.startswith(m) for m in BANK.mallar["svar_straff_inga_straff"]),
                        svar)
