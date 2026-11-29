# Langre simulerade race med simulator.py:s scenario, genom hela systemet.
import unittest

import simulator as SIM
from tests.hjalp import BANK, ar_malgang, P, SystemTest


class Lopp(SystemTest):
    def kor_lopp(self, flashback=False, rodflagg=False, ny_session=False, fragor=()):
        """Kor hela scenariot. fragor: [(sessionstid, text)] som du 'sager'."""
        s = self.s
        lopp = SIM.Lopp(rodflagg=rodflagg)
        st, frame, fb_gjord = 0.0, 0, False
        fragor = sorted(fragor)
        self.aktiv_tid = []
        while True:
            fore = self.k()
            frame += 1
            if flashback and not fb_gjord and st >= 3.5 * SIM.VARV_SEK:
                fb_gjord = True
                st -= 20
                s.skicka(P.flashback(st, frame, st, SIM.JAG))
                self.flashback_tid = self.k()
            while fragor and st >= fragor[0][0]:
                s.sag(fragor.pop(0)[1])
            for p in lopp.paket(st, frame):
                s.motor.paket(p)
            s.motor.tick(self.k())
            if s.motor.aktiv:
                self.aktiv_tid.append(self.k())
            m = s.radio.steg()
            s.radio.kor_aterkopplingar()
            if m is None:
                self.k.fram(0.05)
            st += self.k() - fore
            if lopp.klar:
                if ny_session:
                    ny_session = False
                    self.session_byte = self.k()
                    lopp, st = SIM.Lopp(uid=987654321), 0.0
                    s.skicka(P.event("SSTA", 0.0, frame, b"", SIM.JAG, 987654321))
                    continue
                break
        return s.radio.spelat

    def kontrollera_grund(self, spelat):
        self.assertEqual(self.s.motor._fel_tid, {}, "undantag i programmet")
        for x in spelat:
            self.assertLessEqual(x["start"], x["giltig_till"], x["text"])
        # minst en gang per minut under aktiv korning (tyst lage anvands inte har)
        starter = [x["start"] for x in spelat]
        for a, b in zip(starter, starter[1:]):
            aktiv_mellan = [t for t in self.aktiv_tid if a < t < b]
            if aktiv_mellan and aktiv_mellan[-1] - aktiv_mellan[0] > 1:
                self.assertLessEqual(b - a, 61, f"tyst {b - a:.0f} s fore: {spelat[starter.index(b)]['text']}")

    def test_helt_race(self):
        spelat = self.kor_lopp(fragor=[(400, "how are my tires"), (500, "what's the gap ahead")])
        self.kontrollera_grund(spelat)
        t = [x["text"] for x in spelat]
        self.assertTrue(any(x in BANK.repliker["safety_car"] for x in t), "safety car")
        self.assertTrue(any(x in BANK.mallar["vsc"] for x in t), "vsc")
        self.assertTrue(any(x in BANK.mallar["gul_flagga"] for x in t), "gul flagga")
        self.assertTrue(any(x in BANK.mallar["bla_flagga"] for x in t), "bla flagga")
        self.assertTrue(any(x in BANK.mallar["sista_varvet"] for x in t), "sista varvet")
        self.assertTrue(any(ar_malgang(x, 4) for x in t), "malgang P4")
        self.assertTrue(any(x in BANK.mallar["fraga_regn_latt"] for x in t), "latt regn")
        svar = [x for x in spelat if x["fran_forare"]]
        self.assertGreaterEqual(len(svar), 2)
        # malgangen sags bara efter att vi sjalva gatt i mal (efter flaggan)
        flagga = next(i for i, x in enumerate(t) if x in BANK.mallar["sista_varvet"])
        mal = next(i for i, x in enumerate(t) if ar_malgang(x, 4))
        self.assertGreater(mal, flagga)
        n_sista = sum(x in BANK.mallar["sista_varvet"] for x in t)
        self.assertEqual(n_sista, 1, "sista varvet sades mer an en gang")

    def test_race_med_flashback(self):
        spelat = self.kor_lopp(flashback=True)
        self.kontrollera_grund(spelat)
        nr = [v["nr"] for v in self.s.h.varv]
        self.assertEqual(nr, sorted(set(nr)), "dubbla varv i historiken efter flashback")

    def test_race_med_rod_flagg(self):
        spelat = self.kor_lopp(rodflagg=True)
        self.kontrollera_grund(spelat)
        self.assertTrue(any(x["text"] in BANK.repliker["red_flag"] for x in spelat))

    def test_race_och_ny_session(self):
        spelat = self.kor_lopp(ny_session=True)
        self.kontrollera_grund(spelat)
        efter = [x for x in spelat if x["start"] > self.session_byte]
        self.assertTrue(efter, "ingen radio i nya sessionen")
        for x in efter:     # inget fran forra sessionens slut far dyka upp
            self.assertGreater(x["skapad"], self.session_byte - 0.01, x["text"])
        self.assertLessEqual(max(v["nr"] for v in self.s.h.varv), SIM.VARV)


if __name__ == "__main__":
    unittest.main()
