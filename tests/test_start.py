# Genomgang fore starten, tystnad under startljusen och malgang efter placering.
import unittest

import simulator as SIM
from tests.hjalp import BANK, SystemTest


def fran(texter, kod):
    return [t for t in texter if any(t.lower().startswith(m.split("{")[0].lower()[:12])
                                     for m in BANK.mallar[kod])]


class Start(SystemTest):
    def kor_start(self, sek_efter=60, forstart=20, formationsvarv=False):
        s, lopp = self.s, SIM.Lopp(forstart=forstart, formationsvarv=formationsvarv)
        st, frame, self.handelser = 0.0, 0, {}
        while st < forstart + sek_efter:
            fore = self.k(); frame += 1
            for p in lopp.paket(st, frame):
                if p[6] == 3:
                    kod = p[29:33].decode()
                    if kod == "LGOT":
                        self.handelser[kod] = self.k()     # sista: formationsvarvet har ett eget
                    else:
                        self.handelser.setdefault(kod, self.k())
                s.motor.paket(p)
            s.motor.tick(self.k())
            if s.radio.steg() is None:
                self.k.fram(0.05)
            s.radio.kor_aterkopplingar()
            st += self.k() - fore
        return s.radio.spelat

    def test_genomgang_med_formationsvarv_fore_ljusen(self):
        spelat = self.kor_start(forstart=60, formationsvarv=True)
        lgot = self.handelser["LGOT"]
        fore = [x for x in spelat if x["start"] < lgot]
        self.assertEqual(len(fore), 1, [x["text"] for x in fore])
        g = fore[0]["text"]
        self.assertIn("P7", g); self.assertIn("20", g); self.assertIn("medium", g)
        self.assertTrue(any(m in g for m in BANK.mallar["start_mal_poang"]), g)
        self.assertLess(fore[0]["start"], self.handelser["STLG"])     # inte under ljusen

    def test_utan_formationsvarv_tyst_fore_lamporna(self):
        # Punkt 51 andrad 2026-10-30: griden ar ca 1 s i F1 25, sa raden hamnade alltid
        # samtidigt som startljusen. Nu ar han tyst till starten utan formationsvarv.
        spelat = self.kor_start()
        fore = [x for x in spelat if x["start"] < self.handelser["LGOT"]]
        self.assertEqual(fore, [], [x["text"] for x in fore])

    def test_radion_aktiv_pa_griden_trots_att_sessionstiden_star_still(self):
        # Fran riktig korning: radion blev aktiv forst vid "lamporna ute".
        lopp, st, aktiv = SIM.Lopp(forstart=20), 0.0, []
        while st < 14:                                      # fore startljusen
            for p in lopp.paket(st, 1):
                self.s.motor.paket(p)
            self.s.motor.tick(self.k())
            if st > 2:
                aktiv.append(self.s.motor.aktiv)
            self.k.fram(0.05); st += 0.05
        self.assertEqual(self.s.t.sessionstid, 0.0)          # som i spelet: tiden star still
        self.assertTrue(aktiv and all(aktiv))

    def test_tyst_under_ljusen_och_forsta_kurvorna(self):
        spelat = self.kor_start()
        stlg, lgot = self.handelser["STLG"], self.handelser["LGOT"]
        mitt = [x for x in spelat if stlg <= x["start"] < lgot + 20 and x["prio"] > 1]
        self.assertEqual(mitt, [])
        self.assertTrue([x for x in spelat if x["start"] >= lgot + 20], "ingen radio efter starten")

    def test_uppskjuten_regnvarning_sags_efter_starten(self):
        spelat = self.kor_start(sek_efter=90)
        lgot = self.handelser["LGOT"]
        # Version ad: med regn i prognosen sags ankomsten i minuter (regn_om) i stallet
        regnmallar = [m.split("{")[0] for k in ("regn_om", "regn_om_tungt", "regn_om_varv",
                                                "regn_om_tungt_varv") for m in BANK.mallar[k]]
        regn = [x for x in spelat if x["text"] in BANK.repliker["rain_coming"]
                or any(x["text"].startswith(m) for m in regnmallar)]
        self.assertEqual(len(regn), 1)
        self.assertGreaterEqual(regn[0]["start"], lgot + 20)

    def test_aktiv_i_ogonblicket_lamporna_slocknar(self):
        # Bilen har statt still pa griden i 30 s. Lamporna slocknar, farten ar fortfarande 0.
        from tests.hjalp import JAG, P
        t = self.s.t
        t.hantera(P.session(1.0, 1, JAG, varv_totalt=20, sessionstyp=15))
        for i in range(120):
            b = [None] * 24
            b[JAG] = P.bil(pos=7, varv=1, distans=-50, grid=7)
            t.hantera(P.lap(1.0 + i * 0.25, 1, b, JAG)); t.hantera(P.tele(1.0 + i * 0.25, 1, 0, JAG))
            self.k.fram(0.25)
        self.assertTrue(t.aktiv_korning(self.k()))          # pa griden
        t.hantera(P.event("STLG", 31.0, 1, bytes([5]), JAG))
        t.hantera(P.event("LGOT", 31.0, 1, b"", JAG))
        self.k.fram(0.2)
        t.hantera(P.lap(31.2, 1, b, JAG)); t.hantera(P.tele(31.2, 1, 0, JAG))
        self.assertTrue(t.aktiv_korning(self.k()))          # lamporna ute, inte rullat an

    def test_ingen_genomgang_om_man_kommer_in_mitt_i_loppet(self):
        self.starta(varv=3)
        self.s.kor(120)
        self.assertFalse(any("on the grid" in t or "Starting from" in t
                             for t in self.s.radio.texter()))
        self.assertTrue(self.s.radio.spelat)


class Malgang(SystemTest):
    def mal(self, pos, grid=None):
        self.starta(varv=20, varv_totalt=20, pos=pos, grid=grid or pos)
        self.s.kor(1, resultat=3)
        self.s.kor(6, resultat=3, fart=120)
        return [t for t in self.s.radio.texter()]

    def test_vinst(self):
        t = self.mal(1)
        self.assertTrue(any(m.format(pos=1) in t for m in BANK.mallar["malgang_vinst"]), t)

    def test_podium(self):
        for pos in (2, 3):
            self.setUp()
            t = self.mal(pos)
            self.assertTrue(any(x.startswith(m.format(pos=pos)) for x in t
                                for m in BANK.mallar["malgang_podium"]), t)
            self.tearDown()

    def test_poang(self):
        t = self.mal(7)
        self.assertTrue(any(x.startswith(m.format(pos=7)) for x in t
                            for m in BANK.mallar["malgang_poang"]), t)

    def test_utanfor_poangen(self):
        t = self.mal(15)
        self.assertTrue(any(x.startswith(m.format(pos=15)) for x in t
                            for m in BANK.mallar["malgang_utanfor"]), t)

    def test_malgang_hors_trots_sessionsbyte(self):
        self.starta(varv=20, varv_totalt=20, pos=2, grid=5)
        self.s.radio.spelat.clear()
        self.s.kor(1, uid=777, resultat=3, prata=False)     # nytt ID och "finished" samtidigt
        self.s.kor(8, uid=777, resultat=3, fart=100)
        t = self.s.radio.texter()
        self.assertTrue(any(x.startswith(m.format(pos=2)) for x in t
                            for m in BANK.mallar["malgang_podium"]), t)

    def test_placeringar_vunna_fran_griden(self):
        t = self.mal(3, grid=9)
        self.assertTrue(any(m.format(n=6) in x for x in t for m in BANK.mallar["malgang_upp"]), t)

    def test_tappade_placeringar_namns_inte(self):
        t = self.mal(8, grid=4)
        self.assertFalse(any("places" in x for x in t), t)


if __name__ == "__main__":
    unittest.main()
