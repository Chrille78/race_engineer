# Fas 2 steg 2: sektoranalys. Session History (paket 11) enligt spec v1.2:
# m_carIdx 29, m_numLaps 30, m_bestLapTimeLapNum 32, m_bestSector1-3LapNum 33-35,
# LapHistoryData[100] fran byte 36 (14 byte styck), totalt 1460 byte.
import struct
import unittest

from samtal import FRASER, tolka
from tests.hjalp import BANK, JAG, P, SystemTest, bil_pa_plats
from telemetri import HISTORIK, STORLEK, Telemetri

GILTIG = 0x0F


def varv(s1, s2, s3, flaggor=GILTIG):
    return (s1 + s2 + s3, (s1, s2, s3), flaggor)


def ar(text, kod, **v):
    return any(m.format(**v).rstrip(".").lower() in (text or "").lower() for m in BANK.mallar[kod])


class Avkodning(unittest.TestCase):
    def test_storlek_och_falt_enligt_specen(self):
        self.assertEqual(HISTORIK.size, 14)
        self.assertEqual(STORLEK[11], 1460)
        d = P.historik(1.0, 1, 5, [varv(30000, 35000, 26000), varv(29500, 34800, 61200)],
                       basta=(2, 2, 2, 1))
        self.assertEqual(len(d), 1460)
        self.assertEqual((d[29], d[30], d[32], d[33], d[34], d[35]), (5, 3, 2, 2, 2, 1))
        self.assertEqual(struct.unpack_from("<I", d, 36 + 14)[0], 125500)
        # sektor 3 pa varv 2: 61200 ms = 1 min + 1200 ms
        self.assertEqual(struct.unpack_from("<HB", d, 36 + 14 + 10), (1200, 1))

    def test_senaste_avslutade_varvet_och_basta_sektorer(self):
        t = Telemetri()
        t.hantera(P.historik(1.0, 1, 5, [varv(30000, 35000, 26000), varv(29500, 35200, 26100)],
                             basta=(2, 2, 1, 1), spelare=JAG))
        s = t.sektorer[5]
        self.assertEqual(s["varv"], 2)
        self.assertEqual(s["s"], (29.5, 35.2, 26.1))
        self.assertEqual(s["basta"], (29.5, 35.0, 26.0))
        self.assertTrue(s["giltig"])

    def test_ogiltigt_varv(self):
        t = Telemetri()
        t.hantera(P.historik(1.0, 1, 5, [varv(30000, 35000, 26000, flaggor=0x0E)],
                             basta=(0, 0, 0, 0), spelare=JAG))
        self.assertFalse(t.sektorer[5]["giltig"])

    def test_inget_avslutat_varv(self):
        t = Telemetri()
        t.hantera(P.historik(1.0, 1, 5, [], spelare=JAG))
        self.assertNotIn(5, t.sektorer)


class Basis(SystemTest):
    def historik(self, bil, varvlista, basta):
        self.s.skicka(P.historik(self.s.st, self.s.frame, bil, varvlista, basta, spelare=JAG))

    def mina(self, sista, varv_nu=4):
        """Tre rena varv, basta sektorer fran varv 2. sista = (s1, s2, s3) for varv 3."""
        self.starta(varv=varv_nu)
        self.historik(JAG, [varv(31000, 36000, 27000), varv(30000, 35000, 26000), varv(*sista)],
                      (2, 2, 2, 2))


class Egen(Basis):
    def test_tappar_i_sektor_2(self):
        self.mina((30050, 35400, 26000))
        t = self.s.rapp.sektor_text(self.s.rapp.sektor_info())
        self.assertTrue(ar(t, "sektor_tapp", n=2, tid="four tenths"), t)

    def test_litet_tapp_sags_inte(self):
        self.mina((30100, 35100, 26050))
        self.assertIsNone(self.s.rapp.sektor_text(self.s.rapp.sektor_info()))

    def test_personbasta_i_en_sektor(self):
        self.starta(varv=4)
        self.historik(JAG, [varv(31000, 36000, 27000), varv(30000, 35000, 26000),
                            varv(29800, 35100, 26150)], (2, 3, 2, 2))
        t = self.s.rapp.sektor_text(self.s.rapp.sektor_info())
        self.assertTrue(ar(t, "sektor_basta", n=1), t)

    def test_ogiltigt_varv_ger_inget(self):
        self.starta(varv=4)
        self.historik(JAG, [varv(30000, 35000, 26000), varv(30000, 35000, 26000),
                            varv(30000, 36000, 26000, flaggor=0x0B)], (2, 2, 2, 2))
        self.assertIsNone(self.s.rapp.sektor_info())

    def test_gammalt_varv_ger_inget(self):
        self.mina((30050, 35400, 26000), varv_nu=6)      # vi har kort tva varv till
        self.assertIsNone(self.s.rapp.sektor_info())

    def test_gammal_data_ger_inget(self):
        self.mina((30050, 35400, 26000))
        self.k.fram(12)
        self.assertIsNone(self.s.rapp.sektor_info())

    def test_depavarv_raknas_inte(self):
        self.mina((30050, 38400, 26000))
        self.s.h.varv.append({"nr": 3, "tid": 94.4, "ogiltig": False, "pit": True, "sc": False})
        self.assertIsNone(self.s.rapp.sektor_info())


class Rival(Basis):
    def test_jamfor_med_bilen_framfor(self):
        self.mina((30200, 35000, 26300))
        fram = bil_pa_plats(3, 4)
        self.historik(fram, [varv(30500, 35000, 26000), varv(30400, 35050, 26000),
                             varv(30400, 35000, 26000)], (2, 3, 3, 1))
        t = self.s.rapp.sektor_rival(fram, "fram")
        self.assertTrue(ar(t, "sektor_rival_snabbare", namn="Verstappen", n=3,
                           tid="three tenths"), t)
        self.assertTrue(ar(t, "sektor_rival_vi", n=1, tid="two tenths"), t)

    def test_rival_utan_data(self):
        self.mina((30200, 35000, 26300))
        self.assertIsNone(self.s.rapp.sektor_rival(bil_pa_plats(3, 4), "fram"))


class Radio(Basis):
    def test_fraserna(self):
        for fras in ("where am i losing time", "sector times", "sectors", "which sector",
                     "how are my sectors", "where am i slow"):
            self.assertEqual(tolka(fras)[0], "sektor", fras)
            self.assertIn(fras, FRASER)
        self.assertEqual(tolka("where am i")[0], "position")

    def svar(self):
        self.s.radio.spelat.clear()
        self.s.sag("where am i losing time")
        self.s.kor(4)
        return [x["text"] for x in self.s.radio.spelat if x["fran_forare"]]

    def test_fragan_med_tapp_och_bilen_framfor(self):
        self.mina((30050, 35400, 26000))
        fram = bil_pa_plats(3, 4)
        self.historik(fram, [varv(30000, 35000, 26000)] * 3, (2, 2, 2, 2))
        svar = self.svar()
        self.assertEqual(len(svar), 1)
        self.assertTrue(ar(svar[0], "sektor_tapp", n=2, tid="four tenths"), svar)
        self.assertTrue(ar(svar[0], "sektor_rival_snabbare", namn="Verstappen", n=2,
                           tid="four tenths"), svar)

    def test_fragan_utan_tapp(self):
        self.mina((30100, 35100, 26050))
        svar = self.svar()
        self.assertTrue(svar and svar[0] in BANK.mallar["svar_sektor_jamnt"], svar)

    def test_fragan_utan_data(self):
        self.starta()
        svar = self.svar()
        self.assertTrue(svar and svar[0] in BANK.mallar["svar_ingen_data"], svar)

    def test_sags_i_rutinradion_en_gang_per_varv(self):
        self.mina((30050, 35600, 26000))
        self.s.kor(0.5, bak_ms=2500)          # ingen duell (version ad: dar ar det tystare)
        k = [x for x in self.s.plan._kandidater() if x[2] == "sektor"]
        self.assertEqual(len(k), 1)
        self.assertGreaterEqual(k[0][0], 65)
        for _ in range(60):                               # spelet skickar historiken hela tiden
            self.historik(JAG, [varv(31000, 36000, 27000), varv(30000, 35000, 26000),
                                varv(30050, 35600, 26000)], (2, 2, 2, 2))
            self.s.kor(3)
        n = sum(ar(x, "sektor_tapp", n=2, tid="six tenths") for x in self.s.radio.texter())
        self.assertEqual(n, 1, self.s.radio.texter())


if __name__ == "__main__":
    unittest.main()
