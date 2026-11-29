# Version n: retire, avstand efter storlek, flaggor, spinn/aterhamtning, variation.
import unittest
import warnings

from tests.hjalp import BANK, JAG, MAPP, P, SystemTest
# Version ae: "long race"-varianterna ligger i stort_tapp_langt (bara med minst 10 varv kvar)
TAPP_MALLAR = BANK.mallar["stort_tapp"] + BANK.mallar.get("stort_tapp_langt", [])


def av(text, kod):
    return any(text.lower().startswith(m.split("{")[0].lower()[:14]) and m.split("{")[0]
               for m in BANK.mallar[kod]) or text in BANK.mallar[kod]


class Retire(SystemTest):
    def fraga(self, text):
        self.s.radio.spelat.clear(); self.s.sag(text); self.s.kor(5)
        return [x["text"] for x in self.s.radio.spelat if x["fran_forare"]]

    def test_retire_ar_inte_en_dackfraga(self):
        # Fran riktig korning: "I want to retire" gav ett svar om dacken
        # Version ag: forst bekraftelsefragan, sedan svaret
        for fras in ("i want to retire", "retire the car"):   # version an: inte "abort"
            self.setUp()
            self.starta()
            svar = self.fraga(fras)
            self.assertEqual(len(svar), 1)
            self.assertIn(svar[0], BANK.mallar["fraga_retire"], fras)
            svar = self.fraga("yes")
            self.assertIn(svar[0], BANK.mallar["svar_retire"], fras)
            self.tearDown()
        self.setUp()

    def test_ingen_dubbel_replik_nar_spelet_sedan_bryter(self):
        self.starta(varv=3, varv_totalt=5)
        self.fraga("i want to retire")
        self.fraga("yes")                  # version ag: bekraftelsen
        self.s.radio.spelat.clear()
        self.s.kor(4, resultat=7)
        self.assertFalse(any(x in BANK.mallar["utgang"] for x in self.s.radio.texter()))

    def test_dackfragor_fungerar_som_forut(self):
        self.starta()
        for fras in ("how are my tires", "tire wear", "check tires"):
            self.assertNotIn(self.fraga(fras)[0], BANK.mallar["svar_retire"])


class Avstand(SystemTest):
    def svar(self, **lage):
        self.starta(**lage)
        self.s.radio.spelat.clear(); self.s.sag("what's the gap ahead"); self.s.kor(5)
        return [x["text"] for x in self.s.radio.spelat if x["fran_forare"]][0]

    def test_nara(self):
        t = self.svar(fram_ms=800)
        self.assertTrue(any(t.lower().startswith(m.format(namn="Verstappen",
                                                          gap="eight tenths")[:12].lower())
                            or m.format(namn="Verstappen", gap="eight tenths") in t
                            for m in BANK.mallar["svar_fram_nara"]), t)

    def test_langt(self):
        t = self.svar(fram_ms=12400)
        self.assertTrue(any(m.format(namn="Verstappen", gap="12.4 seconds") in t
                            for m in BANK.mallar["svar_fram_langt"]), t)


class Flaggor(SystemTest):
    def kor_flagga(self, sekvens):
        for fia, sek in sekvens:
            self.s.kor(sek, fia=fia)

    def test_gul_en_gang_trots_blinkande_sedan_gron(self):
        self.starta()
        self.kor_flagga([(3, 1), (0, 0.5), (3, 1), (0, 0.5), (3, 4), (1, 6)])
        t = self.s.radio.texter()
        self.assertEqual(sum(x in BANK.mallar["gul_flagga"] for x in t), 1, t)
        self.assertEqual(sum(x in BANK.mallar["gron_flagga"] for x in t), 1, t)
        gul = [x for x in self.s.radio.spelat if x["text"] in BANK.mallar["gul_flagga"]][0]
        self.assertEqual(gul["prio"], 1)

    def test_bla(self):
        self.starta()
        self.kor_flagga([(2, 3), (0, 3)])
        self.assertTrue(any(x in BANK.mallar["bla_flagga"] for x in self.s.radio.texter()))

    def test_kort_gul_ger_ingen_gron(self):
        self.starta()
        self.s.kor(0.5, fia=3, prata=False)          # gul i en halv sekund
        self.s.kor(6, fia=0)
        self.assertFalse(any(x in BANK.mallar["gron_flagga"] for x in self.s.radio.texter()))


class Spinn(SystemTest):
    def test_spinn_ger_en_lugnande_replik_och_fragar_om_bilen(self):
        self.starta(varv=5, pos=6)
        self.s.kor(30, pos=6)
        self.s.radio.spelat.clear()
        for pos in (8, 10, 12, 13):                   # bilar kor forbi medan du snurrar
            self.s.skicka(P.event("OVTK", self.s.st, self.s.frame, bytes([2, JAG]), JAG))
            self.s.kor(1.5, pos=pos)
        self.s.kor(12, pos=13)
        t = self.s.radio.texter()
        tapp = [x for x in t if x in [m.format(n=7) for m in TAPP_MALLAR]]
        self.assertEqual(len(tapp), 1, t)
        self.assertFalse(any(x in BANK.repliker["position_lost"] for x in t), t)
        self.s.kor(30, pos=13, bak_ms=2500, sektor=1)      # version ah: fragan efter en stund
        self.assertEqual(self.s.samtal.fraga["kod"], "fraga_bil")

    def test_aterhamtning(self):
        self.starta(varv=5, pos=6)
        self.s.kor(30, pos=6)
        self.s.kor(10, pos=12)
        self.s.radio.spelat.clear()
        self.s.kor(60, pos=9)
        self.assertTrue(any(x in [m.format(n=3) for m in BANK.mallar["aterhamtning"]]
                            for x in self.s.radio.texter()), self.s.radio.texter())

    def test_spinn_direkt_efter_starten(self):
        self.starta(varv=1, pos=5, grid=5, fart=0)
        self.s.skicka(P.event("STLG", self.s.st, self.s.frame, bytes([5]), JAG))   # som i spelet
        self.s.skicka(P.event("LGOT", self.s.st, self.s.frame, b"", JAG))
        self.s.kor(6, pos=5, fart=200)
        self.s.kor(40, pos=11, fart=200)              # spinn i forsta kurvan
        t = self.s.radio.texter()
        sagt = [x for x in self.s.radio.spelat if x["text"] in
                [m.format(n=6) for m in TAPP_MALLAR]]
        self.assertEqual(len(sagt), 1, t)
        self.assertGreaterEqual(sagt[0]["start"], self.s.t.lampor_ute_tid + 20)

    def test_depastopp_ar_inget_tapp(self):
        self.starta(varv=8, pos=6)
        self.s.kor(30, pos=6)
        self.s.kor(20, pit=2, pos=11)
        self.s.kor(40, pit=0, pos=11)
        self.assertFalse(any(x in [m.format(n=5) for m in TAPP_MALLAR]
                             for x in self.s.radio.texter()))


class Variation(SystemTest):
    def test_inledningar_varierar_och_upprepas_inte_i_rad(self):
        self.starta()
        self.s.kor(3000)          # lang nog att slumpen inte ger noll inledningar (var 1200)
        rutin = [x["text"] for x in self.s.radio.spelat if x["prio"] == 3]
        inl = [next((m for m in BANK.mallar["inledning"] if t.startswith(m + " ")), None) for t in rutin]
        med = [i for i in inl if i]
        self.assertTrue(0 < len(med) < len(rutin), (len(med), len(rutin)))
        self.assertFalse(any(a and a == b for a, b in zip(inl, inl[1:])))

    def test_manga_varianter_for_det_han_sager_oftast(self):
        for kod in ("svar_fram", "svar_bak", "varv_kvar", "sista_varvet", "svar_dack", "svar_tempo",
                    "svar_position", "svar_okand", "svar_otydlig", "svar_radio_check", "box_paminnelse"):
            self.assertGreaterEqual(len(BANK.mallar[kod]), 5, kod)


class Replikbank(unittest.TestCase):
    def test_ingen_varning_vid_laddning(self):
        import os
        from replikbank import Replikbank as RB
        with warnings.catch_warnings():
            warnings.simplefilter("error")
            RB(os.path.join(MAPP, "replikbank.xlsx"))


if __name__ == "__main__":
    unittest.main()
