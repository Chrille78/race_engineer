# Fel och onskemal fran loggarna 2026-10-30 (tre race i F1 25).
import re
import unittest
from unittest import mock

import paketbyggare as P
import simulator as SIM
from telemetri import Telemetri
from tests.hjalp import BANK, JAG, SystemTest

GRUS = (4, 4, 4, 4)
ASFALT = (0, 0, 0, 0)


def fran(texter, kod):
    """Texter som borjar med nagon variant av mallen kod (variablerna far vara vad som helst)."""
    monster = [re.compile(re.sub(r"\\\{[a-z_]+\\\}", ".+?", re.escape(m)), re.I)
               for m in BANK.mallar.get(kod, [])]
    return [t for t in texter if any(p.match(t) for p in monster)]


class EgenGulFlagga(SystemTest):
    def test_ingen_gul_flagga_nar_det_ar_jag_som_ar_av(self):
        # Loggen: forst av banan, sedan "Yellow flag, yellow flag. Careful, no overtaking."
        self.starta()
        self.s.kor(2, ytor=GRUS, fart=60)                 # i gruset
        self.s.kor(8, ytor=GRUS, fart=20, fia=3)          # spelet visar gul (version av: 4 -> 8 s)
        t = self.s.radio.texter()
        self.assertFalse([x for x in t if x in BANK.mallar["gul_flagga"]], t)
        self.assertTrue([x for x in t if x in BANK.mallar["egen_incident"]], t)

    def test_ingen_gron_flagga_efter_min_egen_gula(self):
        # Loggen: "Green again. Go." efter att han sjalv orsakat den gula.
        self.starta()
        self.s.kor(2, fart=5)                             # snurrat, star nastan still
        self.s.kor(5, fart=5, fia=3)
        self.s.kor(8, fart=200, fia=0)
        t = self.s.radio.texter()
        self.assertFalse([x for x in t if x in BANK.mallar["gron_flagga"]], t)

    def test_andras_gula_flagga_sags_fortfarande(self):
        self.starta()
        self.s.kor(3, fart=250, ytor=ASFALT, fia=3)
        self.s.kor(6, fart=250, fia=0)
        t = self.s.radio.texter()
        self.assertEqual(len([x for x in t if x in BANK.mallar["gul_flagga"]]), 1, t)
        self.assertEqual(len([x for x in t if x in BANK.mallar["gron_flagga"]]), 1, t)

    def test_gammal_incident_raknas_inte(self):
        self.starta()
        self.s.kor(2, ytor=GRUS, fart=60)
        self.s.kor(15, ytor=ASFALT, fart=250)            # tillbaka i racet sedan lange
        self.s.kor(3, fart=250, fia=3)
        t = self.s.radio.texter()
        self.assertTrue([x for x in t if x in BANK.mallar["gul_flagga"]], t)

    def test_tva_hjul_i_graset_ar_ingen_incident(self):
        self.starta()
        self.s.kor(2, ytor=(7, 7, 0, 0), fart=230)
        self.s.kor(3, ytor=ASFALT, fart=250, fia=3)
        t = self.s.radio.texter()
        self.assertTrue([x for x in t if x in BANK.mallar["gul_flagga"]], t)

    def test_flashback_efter_egen_gul_ger_ingen_gron(self):
        self.starta()
        self.s.kor(2, ytor=GRUS, fart=30)
        self.s.kor(3, ytor=GRUS, fart=30, fia=3)
        self.s.skicka(P.flashback(self.s.st, self.s.frame, self.s.st - 5, JAG))
        self.s.kor(6, ytor=ASFALT, fart=250, fia=0)
        t = self.s.radio.texter()
        self.assertFalse([x for x in t if x in BANK.mallar["gron_flagga"]], t)


class SistaVarvet(SystemTest):
    def test_ingen_rutinradio_pa_slutet_av_sista_varvet(self):
        # Loggen: "Car ahead is Piastri, 5.0 seconds ..." tre sekunder fore malgangen.
        self.starta(varv=20, varv_totalt=20, distans=4300.0)
        self.s.kor(75, varv=20, distans=4300.0)
        rutin = [x for x in self.s.radio.spelat if x["prio"] >= 3]
        self.assertEqual(rutin, [], [x["text"] for x in rutin])

    def test_rutinradio_som_vanligt_tidigare_pa_sista_varvet(self):
        self.starta(varv=20, varv_totalt=20, distans=1000.0)
        self.s.kor(75, varv=20, distans=1000.0)
        self.assertTrue([x for x in self.s.radio.spelat if x["prio"] >= 3])


class Avslutning(unittest.TestCase):
    def test_avslutningen_berommer_inte(self):
        # Loggen: "Piastri is 1.7 seconds ahead. Good work."
        for a in BANK.mallar["avslutning"]:
            for ord_ in ("good work", "well done", "great", "brilliant", "lovely"):
                self.assertNotIn(ord_, a.lower(), a)


class StartUtanFormationsvarv(SystemTest):
    def test_tyst_pa_griden_utan_formationsvarv(self):
        # Loggen: "We're P5 on the grid. Have a good one." samtidigt som startljusen tands.
        s, lopp = self.s, SIM.Lopp(forstart=20)
        st, frame, lgot = 0.0, 0, None
        while st < 40:
            fore = self.k(); frame += 1
            for p in lopp.paket(st, frame):
                if p[6] == 3 and p[29:33] == b"LGOT":
                    lgot = self.k()
                s.motor.paket(p)
            s.motor.tick(self.k())
            if s.radio.steg() is None:
                self.k.fram(0.05)
            s.radio.kor_aterkopplingar()
            st += self.k() - fore
        self.assertIsNotNone(lgot)
        fore = [x["text"] for x in s.radio.spelat if x["start"] < lgot]
        self.assertEqual(fore, [])


class VaderRattVarde(unittest.TestCase):
    def test_loggen_visar_spelets_vader(self):
        # Loggen: "Right now it's a storm" pa inters. Visa spelets eget varde i konsolen.
        t = Telemetri()
        with mock.patch("builtins.print") as p:
            t.hantera(P.session(1.0, 1, vader=5))
            t.hantera(P.session(1.5, 2, vader=5))
            t.hantera(P.session(2.0, 3, vader=4))
        rader = [" ".join(str(a) for a in c.args) for c in p.call_args_list]
        vader = [r for r in rader if "[vader]" in r]
        self.assertEqual(len(vader), 2, rader)
        self.assertIn("5", vader[0]); self.assertIn("storm", vader[0])
        self.assertIn("4", vader[1]); self.assertIn("heavy rain", vader[1])


class Regn(SystemTest):
    def test_inters_i_storm_ger_en_fraga(self):
        self.starta(dacktyp=7, vader=5)
        self.s.kor(40, dacktyp=7, vader=5)
        t = self.s.radio.texter()
        self.assertTrue([x for x in t if x in BANK.mallar["fraga_inters_storm"]], t)

    def test_regnet_borjar_sags(self):
        self.starta(dacktyp=7, vader=2)
        self.s.kor(20, dacktyp=7, vader=2)
        self.s.kor(25, dacktyp=7, vader=3)
        t = self.s.radio.texter()
        self.assertTrue(fran(t, "vader_regn_borjar"), t)

    def test_regnet_okar_sags(self):
        self.starta(dacktyp=7, vader=3)
        self.s.kor(20, dacktyp=7, vader=3)
        self.s.kor(25, dacktyp=7, vader=4)
        t = self.s.radio.texter()
        self.assertTrue(fran(t, "vader_regn_okar"), t)

    def test_inget_vaderbyte_i_starten(self):
        self.starta(dacktyp=7, vader=4)
        self.s.kor(30, dacktyp=7, vader=4)
        t = self.s.radio.texter()
        for kod in ("vader_regn_borjar", "vader_regn_okar", "vader_regn_minskar",
                    "vader_regn_slutar"):
            self.assertFalse(fran(t, kod), t)


class Depastopp(SystemTest):
    def stopp(self, **extra):
        s = self.s
        self.starta(varv=8, pos=6, dacktyp=17, dackalder=12, delar={"front left wing": 45})
        s.kor(1, pit=1, fart=80)                                    # infarten
        self.infart = s.radio.texter()
        s.kor(4, pit=2, fart=80, depa_aktiv=1, depa_ms=4000)        # i depafilen
        s.kor(2, pit=2, fart=0, depa_aktiv=1, depa_ms=7000, stopp_ms=1500)
        s.kor(1, pit=2, fart=0, depa_aktiv=1, depa_ms=8000, stopp_ms=2800, dacktyp=16,
              dackalder=0, delar={})
        s.kor(4, pit=2, fart=60, depa_aktiv=1, depa_ms=12000, stopp_ms=2800, **extra)
        self.i_boxen = s.radio.texter()[len(self.infart):]

    def test_limiter_vid_infarten(self):
        self.stopp()
        t = self.infart
        self.assertTrue(fran(t, "depa_in") or fran(t, "depa_in_fart"), t)

    def test_vad_som_bytts_och_stopptid(self):
        self.stopp()
        t = self.i_boxen
        rad = fran(t, "depa_stopp_dack_vinge")
        self.assertTrue(rad, t)
        self.assertIn("2.8", rad[0]); self.assertIn("soft", rad[0])

    def test_kalla_dack_och_trafik_vid_utfarten(self):
        self.stopp()
        s = self.s
        fore = len(s.radio.texter())
        s.kor(8, pit=0, fart=150, distans=1000.0, andras_distans={0: 850.0})
        t = s.radio.texter()[fore:]
        self.assertTrue(fran(t, "depa_ut_trafik"), t)
        self.assertTrue([x for x in t if "Norris" in x], t)
        self.assertTrue([x for x in t if any(m in x for m in BANK.mallar["depa_ut_kalla"])], t)

    def test_regn_vid_utfarten(self):
        self.stopp(vader=3)
        s = self.s
        fore = len(s.radio.texter())
        s.kor(8, pit=0, fart=150, vader=3)
        t = s.radio.texter()[fore:]
        self.assertTrue([x for x in t if any(m in x for m in BANK.mallar["depa_ut_kalla_regn"])],
                        t)

    def test_ingen_rutin_i_depan(self):
        self.stopp()
        rutin = [x for x in self.s.radio.spelat if x["prio"] >= 3]
        self.assertEqual(rutin, [], [x["text"] for x in rutin])


if __name__ == "__main__":
    unittest.main()


class Uttalstest(unittest.TestCase):
    def test_samma_byte_som_radion(self):
        # uttal_test.py ska lata exakt som ingenjoren
        import uttal_test
        from tests.hjalp import Klocka, TestRadio
        r = TestRadio(Klocka())
        try:
            r.uttal = BANK.uttal
            for n in uttal_test.FORARE + list(BANK.uttal):
                text = uttal_test.MENING.format(namn=n)
                self.assertEqual(uttal_test.till_rosten(text, BANK.uttal), r._tal(text))
        finally:
            r.stada()
