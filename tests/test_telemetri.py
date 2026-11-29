# Avkodning mot EA:s specifikation (F1 25: 2026 Season Pack, v1.2).
import struct
import unittest

from tests.hjalp import JAG, P, Klocka, mock
from telemetri import (DAMAGE, DELTAGARE, HEADER, LAP, PROGNOS, STATUS, STORLEK, TELE,
                       TELE2, Telemetri)


class Storlekar(unittest.TestCase):
    """Storlekarna raknade fran specens struct-definitioner."""

    def test_struct_storlekar(self):
        self.assertEqual(HEADER.size, 29)
        self.assertEqual(LAP.size, 57)
        self.assertEqual(TELE.size, 59)       # m_engineTemperature ar uint8 i 2026
        self.assertEqual(STATUS.size, 59)     # inkl. m_ersHarvestedLimitPerLap
        self.assertEqual(DAMAGE.size, 46)
        self.assertEqual(TELE2.size, 10)
        self.assertEqual(DELTAGARE.size, 60)  # 16-bitars driver/network/team id
        self.assertEqual(PROGNOS.size, 8)

    def test_paketstorlekar_enligt_spec(self):
        self.assertEqual(29 + 24 * LAP.size + 2, STORLEK[2])       # 1399
        self.assertEqual(29 + 24 * TELE.size + 3, STORLEK[6])      # 1448
        self.assertEqual(29 + 24 * STATUS.size, STORLEK[7])        # 1445
        self.assertEqual(29 + 24 * DAMAGE.size, STORLEK[10])       # 1133
        self.assertEqual(29 + 24 * TELE2.size, STORLEK[16])        # 269
        self.assertEqual(29 + 1 + 24 * DELTAGARE.size, STORLEK[4])  # 1470

    def test_sessionspaketets_offset(self):
        # header 29, 5 B + H + B + b + B + H + H + 5 B + B (antal) = offset 48 for zonerna
        marshal = 48 + 21 * 5
        self.assertEqual(marshal, 153)                    # m_safetyCarStatus
        prognos = 153 + 3
        self.assertEqual(prognos, 156)                    # forsta prognosen
        efter = prognos + 64 * 8 + 1 + 1 + 3 * 4
        self.assertEqual(efter, 682)                      # m_pitStopWindowIdealLap
        # Resten av paketet enligt specen ska ge exakt 926 byte totalt
        rest = (3 + 11 + 4 + 5 + 28 + 12 + 2 * 4 + 1 + 1 + 8 * 8 + 1 + 8 * 8 + 1 + 4 * 8
                + 4 + 5)
        self.assertEqual(682 + rest, STORLEK[1])


class Avkodning(unittest.TestCase):
    def setUp(self):
        self.k = Klocka()
        self.p = mock.patch("time.time", self.k)
        self.p.start()
        self.t = Telemetri()

    def tearDown(self):
        self.p.stop()

    def test_varden_fran_alla_paket(self):
        t = self.t
        bilar = [None] * 24
        bilar[JAG] = P.bil(pos=4, varv=7, distans=1234.5, sista_ms=91234, fram_ms=61500,
                           ledare_ms=5000, pit=0, stopp=1, ogiltig=1, forarstatus=4)
        bilar[5] = P.bil(pos=5, varv=7, fram_ms=800)
        bilar[2] = P.bil(pos=3, varv=7)
        t.hantera(P.lap(10.0, 1, bilar, JAG))
        j = t.jag()
        self.assertEqual((j.pos, j.varv, j.stopp, j.ogiltig, j.forarstatus, j.resultat),
                         (4, 7, 1, 1, 4, 2))
        self.assertEqual(j.delta_fram_ms, 61500)          # minutdelen raknas med
        self.assertAlmostEqual(j.distans, 1234.5, places=3)
        t.hantera(P.status(10.0, 1, JAG, bransle_varv=-0.7, dacktyp=18, dackalder=9))
        self.assertAlmostEqual(t.bransle_varv, -0.7, places=5)
        self.assertEqual((t.dacktyp, t.dackalder), (18, 9))
        t.hantera(P.skada(10.0, 1, (10, 20, 30, 40), {"front left wing": 11, "rear wing": 22,
                          "floor": 33, "diffuser": 44, "sidepod": 55, "front right wing": 66},
                          vaxellada=7, motor=8, spelare=JAG))
        self.assertEqual(t.slitage, [10, 20, 30, 40])
        self.assertEqual(t.skador, {"front left wing": 11, "front right wing": 66,
                                    "rear wing": 22, "floor": 33, "diffuser": 44,
                                    "sidepod": 55, "gearbox": 7, "engine": 8})
        t.hantera(P.session(10.0, 1, JAG, vader=4, bantemp=-3, lufttemp=18, sc=2,
                            prognos=[(5, 3, 60)], pit=(11, 14, 6)))
        self.assertEqual((t.vader, t.bantemp, t.lufttemp, t.sc_status), (4, -3, 18, 2))
        self.assertEqual(t.prognos, [(5, 3, 60)])
        self.assertEqual((t.pit_ideal, t.pit_senast, t.pit_ateranslut), (11, 14, 6))
        t.hantera(P.tele2(10.0, 1, JAG, overtake_tillganglig=1))
        self.assertEqual(t.overtake, "available")
        t.hantera(P.deltagare(10.0, 1, ["NORRIS", "Max Verstappen", "x", "Player"], JAG))
        self.assertEqual(t.namn[:4], ["Norris", "Verstappen", "x", None])

    def test_handelser(self):
        t = self.t
        kod = lambda k, det=b"": t.hantera(P.event(k, 1.0, 1, det, JAG))
        kod("SCAR", bytes([1, 0])); kod("SCAR", bytes([1, 1]))
        kod("SCAR", bytes([2, 0])); kod("SCAR", bytes([2, 1])); kod("SCAR", bytes([3, 0]))
        kod("OVTK", bytes([JAG, 2])); kod("OVTK", bytes([2, JAG])); kod("OVTK", bytes([1, 2]))
        kod("RDFL"); kod("CHQF"); kod("FTLP", bytes([JAG])); kod("FTLP", bytes([1]))
        t.hantera(P.knappar(1.0, 1, 0x00100000 | 0x1))
        t.hantera(P.flashback(1.0, 1, 77.5))
        h = t.hamta_handelser()
        self.assertEqual(h, [
            ("situation", "safety_car"), ("mall", "sc_in"), ("mall", "vsc"), ("mall", "vsc_slut"),
            ("situation", "position_gained"), ("situation", "position_lost"),
            ("situation", "red_flag"), ("flagga", None), ("situation", "fastest_lap"),
            ("knappar", 0x00100001), ("flashback", 77.5)])

    def test_varvbyte_flashback_och_malgang(self):
        t = self.t

        def lap(varv, resultat=2, pit=0):
            b = [None] * 24
            b[JAG] = P.bil(pos=3, varv=varv, sista_ms=90000, resultat=resultat, pit=pit)
            t.hantera(P.lap(1.0, 1, b, JAG))
        lap(3); lap(4); lap(4, pit=1); lap(3); lap(4); lap(4, resultat=3)
        typer = [h[0] for h in t.hamta_handelser()]
        self.assertEqual(typer, ["varv_klart", "depa_in", "depa_ut", "tillbaka", "varv_klart",
                                 "malgang"])

    def malgang_fall(self, steg, pos=3, total=5, flagga_fore=None):
        t = self.t
        t.hantera(P.session(1.0, 1, JAG, varv_totalt=total, banlangd=5000))
        for i, (varv, dist) in enumerate(steg):
            if flagga_fore == i:
                t.hantera(P.event("CHQF", 1.0, 1, b"", JAG))
            b = [None] * 24
            b[JAG] = P.bil(pos=pos, varv=varv, distans=dist, sista_ms=90000)
            t.hantera(P.lap(1.0, 1, b, JAG))
        return [h[0] for h in t.hamta_handelser()].count("malgang")

    def test_malgang_nar_varvraknaren_passerar_sista_varvet(self):
        self.assertEqual(self.malgang_fall([(5, 4900), (6, 10), (6, 50)]), 1)

    def test_malgang_forsta_passagen_efter_flaggan(self):
        # spelet raknar inte upp varvet, men distansen borjar om efter flaggan
        self.assertEqual(self.malgang_fall([(5, 4000), (5, 4950), (5, 20), (5, 60)],
                                           flagga_fore=1), 1)

    def test_ingen_malgang_utan_flagga_vid_vanligt_varvbyte(self):
        self.assertEqual(self.malgang_fall([(3, 4950), (4, 20)]), 0)

    def test_ledaren_gar_i_mal_vid_flaggan(self):
        self.assertEqual(self.malgang_fall([(5, 4990), (5, 4995)], pos=1, flagga_fore=1), 1)

    def test_malgang_nar_spelet_byter_session_vid_mallinjen(self):
        # Fran riktig korning: "Ny session." och sedan "resultatstatus 0 -> 3"
        t = self.t
        t.hantera(P.session(1.0, 1, JAG, varv_totalt=5, banlangd=5000, uid=1))
        b = [None] * 24
        b[JAG] = P.bil(pos=4, varv=5, distans=4950, grid=6)
        t.hantera(P.lap(1.0, 1, b, JAG, uid=1))
        t.hamta_handelser()
        b[JAG] = P.bil(pos=4, varv=5, distans=5, resultat=3, grid=6)
        t.hantera(P.lap(2.0, 2, b, JAG, uid=2))              # nytt sessions-ID
        # version af: "session_klar" efter malgangen, sa att racets data nollstalls forst da
        self.assertEqual([h[0] for h in t.hamta_handelser()],
                         ["ny_session", "malgang", "session_klar"])
        self.assertEqual(t.jag().pos, 4)

    def test_ingen_malgang_vid_sessionsbyte_mitt_i_loppet(self):
        t = self.t
        t.hantera(P.session(1.0, 1, JAG, varv_totalt=5, uid=1))
        b = [None] * 24
        b[JAG] = P.bil(pos=4, varv=3, distans=2000)
        t.hantera(P.lap(1.0, 1, b, JAG, uid=1))
        b[JAG] = P.bil(pos=4, varv=3, resultat=3)
        t.hantera(P.lap(2.0, 2, b, JAG, uid=2))
        self.assertNotIn("malgang", [h[0] for h in t.hamta_handelser()])

    def test_nytt_sessions_id_nollstaller(self):
        t = self.t
        t.hantera(P.status(1.0, 1, JAG, uid=1, dacktyp=16))
        self.assertEqual(t.dacktyp, 16)
        t.hantera(P.tele(1.0, 2, 100, JAG, uid=2))
        self.assertIsNone(t.dacktyp)
        self.assertIn(("ny_session", None), t.hamta_handelser())

    def test_fel_format_och_kort_paket(self):
        t = self.t
        gammalt = bytearray(P.status(1.0, 1, JAG)); struct.pack_into("<H", gammalt, 0, 2025)
        t.hantera(bytes(gammalt))
        self.assertEqual(t.fel_format, 2025)
        t.hantera(P.status(1.0, 1, JAG)[:500])          # trunkerat: tolkas inte
        self.assertIsNone(t.dacktyp)

    def test_gammal_data_raknas_som_saknad(self):
        t = self.t
        t.hantera(P.skada(1.0, 1, (30, 30, 30, 30), spelare=JAG))
        self.assertTrue(t.farsk(10))
        self.k.fram(11)
        self.assertFalse(t.farsk(10))


if __name__ == "__main__":
    unittest.main()
