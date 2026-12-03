# Version as: loggarna 2026-12-03 (race 18:42 och time trial i Baku 18:59).
# Felen bekraftades med de har testerna mot version ar innan de rattades.
import time
import unittest
from unittest import mock

import paketbyggare as P
from samtal import tolka
from tests.hjalp import JAG
from tests.test_logg_1030 import fran
from tests.test_version_aj import TT_LAGE, tt
from tests.test_version_z import Hjalp

VERSTAPPEN = 2        # index 2 heter VERSTAPPEN i testsystemets deltagarlista
HAMILTON = 5


def ett_av(texter, kod):
    return bool(fran(texter, kod))


# ---------- 1: "does Verstappen get a penalty?" ----------
class AndrasStraff(Hjalp):
    def test_tolkas_inte_som_balans(self):
        # 18:48:30 'does where snapping get a penalty' -> balans (0.98) -> "Turn-in or ...?"
        for fras in ("does where snapping get a penalty", "does verstappen get a penalty",
                     "will he get a penalty", "is he under investigation",
                     "did hamilton get a penalty", "why did he get a penalty"):
            self.assertEqual(tolka(fras)[0], "straff_annan", fras)
        for fras in ("did i get a penalty", "do we have a penalty", "any penalties",
                     "why did i get a penalty", "the rear is snapping"):
            self.assertNotEqual(tolka(fras)[0], "straff_annan", fras)

    def kontakt(self, bil, grad=2):
        self.s.skicka(P.kollision(self.s.st, self.s.frame, JAG, bil, grad, spelare=JAG))

    def test_med_domarna_efter_kontakt(self):
        self.starta(bak_ms=2500, fram_ms=2500)
        self.kontakt(VERSTAPPEN)
        self.hort(26)                                   # "we'll ask the stewards ..."
        svar = self.fraga("does where snapping get a penalty")
        self.assertTrue(ett_av(svar, "svar_annan_domare"), svar)
        self.assertIn("Verstappen", svar[0])
        self.assertFalse(ett_av(svar, "fraga_in_ut"), svar)

    def test_hans_straff_fran_spelet(self):
        self.starta(bak_ms=2500, fram_ms=2500)
        self.kontakt(VERSTAPPEN)
        self.s.kor(2)
        self.s.skicka(P.straff(self.s.st, self.s.frame, typ=4, brott=4, bil=VERSTAPPEN,
                               annan=JAG, tid=5, varv=5, platser=0, spelare=JAG))
        self.hort(10)
        svar = self.fraga("does verstappen get a penalty")
        self.assertTrue(ett_av(svar, "svar_annan_straff"), svar)
        self.assertIn("causing a collision", svar[0])

    def test_vi_fick_skulden(self):
        self.starta(bak_ms=2500, fram_ms=2500)
        self.kontakt(HAMILTON, 1)
        self.s.kor(1)
        self.s.skicka(P.straff(self.s.st, self.s.frame, typ=5, brott=4, bil=JAG,
                               annan=HAMILTON, tid=255, varv=5, platser=0, spelare=JAG))
        self.hort(8)
        svar = self.fraga("will he get a penalty")
        self.assertTrue(ett_av(svar, "svar_annan_vi"), svar)

    def test_ingen_kand_bil(self):
        self.starta()
        svar = self.fraga("will he get a penalty")
        self.assertTrue(ett_av(svar, "svar_annan_inget_utan_namn"), svar)


# ---------- 2 och 5: "entry and exit", "all corner" ----------
class BadaInUt(Hjalp):
    def svar_pa_in_ut(self, text):
        self.starta()
        self.fraga("understeer")                          # -> "Entry or exit?"
        with mock.patch.object(self.s.plan.dack, "balans", return_value="Advice.") as b:
            svar = self.fraga(text)
        return svar, b

    def test_entry_and_exit(self):
        # 18:48:58-18:49:07: "entry end exit" gav samma fraga tre ganger
        for text in ("entry end exit", "on entry end exit box", "entry and exit"):
            with self.subTest(text=text):
                self.tearDown()
                self.setUp()
                svar, b = self.svar_pa_in_ut(text)
                self.assertFalse(ett_av(svar, "fraga_in_ut_igen"), svar)
                self.assertEqual(b.call_args[0][:2], ("under", "mitt"))

    def test_all_corner(self):
        # 18:46:15: "all corner" hordes som "our corner" -> fragan stalldes om
        for text in ("all corner", "our corner", "the whole corner"):
            with self.subTest(text=text):
                self.tearDown()
                self.setUp()
                svar, b = self.svar_pa_in_ut(text)
                self.assertTrue(b.called, svar)
                self.assertEqual(b.call_args[0][:2], ("under", "mitt"))

    def test_otydlig_blandning_fragar_fortfarande_igen(self):
        # version am ar kvar: "braking on exit" ar ingen tydlig "both"
        svar, b = self.svar_pa_in_ut("what do you mean braking on exit")
        self.assertFalse(b.called, svar)


# ---------- 3: egen varning for kontakt, och inga "stewards" efter den ----------
class EgenVarning(Hjalp):
    def test_varningen_kastas_inte_av_radioknappen(self):
        # 18:45:07 typ 5 brott 4: varningen lag i kon bakom skadeanropet och vingfragan.
        # Du tryckte pa radioknappen for att svara (18:45:19) och den kastades.
        self.starta()
        self.s.skicka(P.straff(self.s.st, self.s.frame, typ=5, brott=4, bil=JAG,
                               annan=HAMILTON, tid=255, varv=5, platser=0, spelare=JAG))
        self.s.kor(1, prata=False)                       # i kon, radion upptagen
        self.assertTrue([m for m in self.s.radio._ko if m.amne == "straff"])
        self.s.sag("radio check")
        texter = self.hort(20)
        self.assertTrue([t for t in texter if "causing a collision" in t], texter)

    def test_inga_domare_efter_egen_varning_med_samma_bil(self):
        # 18:45:07 varning for kontakt med Hamilton, 18:45:23 hard kontakt med Hamilton,
        # 18:45:45 "We'll ask the stewards to look at that one with Hamilton."
        self.starta(bak_ms=2500, fram_ms=2500)
        self.s.skicka(P.straff(self.s.st, self.s.frame, typ=5, brott=4, bil=JAG,
                               annan=HAMILTON, tid=255, varv=5, platser=0, spelare=JAG))
        self.hort(15)
        self.s.skicka(P.kollision(self.s.st, self.s.frame, JAG, HAMILTON, 2, spelare=JAG))
        texter = self.hort(30)
        self.assertFalse(ett_av(texter, "kontakt_domare"), texter)

    def test_domare_som_forut_med_annan_bil(self):
        self.starta(bak_ms=2500, fram_ms=2500)
        self.s.skicka(P.straff(self.s.st, self.s.frame, typ=5, brott=4, bil=JAG,
                               annan=HAMILTON, tid=255, varv=5, platser=0, spelare=JAG))
        self.hort(15)
        self.s.skicka(P.kollision(self.s.st, self.s.frame, JAG, VERSTAPPEN, 2, spelare=JAG))
        texter = self.hort(30)
        self.assertTrue(ett_av(texter, "kontakt_domare"), texter)


# ---------- 4: berattelsen efter racet ----------
class Berattelsen(Hjalp):
    def test_stora_tappet_och_den_harda_kontakten(self):
        # 18:50:34: "That contact with Hamilton on lap 1 cost us." Det stora var varv 5
        # (16 platser), och den harda kontakten med Hamilton var pa varv 2.
        self.starta(varv=5, varv_totalt=5, pos=18, grid=5)
        b = self.s.plan.berattelse
        b.kontakter = [(1, "Hamilton", 10.0, 1), (2, "Hamilton", 100.0, 2)]
        b.tapp(5, 16)
        self.s.h.varv = [dict(nr=n, pos=p, pit=False, tid=90.0, ogiltig=False)
                         for n, p in ((1, 2), (2, 3), (3, 2), (4, 3), (5, 18))]
        text = b.text()
        self.assertIn("lap 5", text.lower())
        self.assertIn("16", text)
        self.assertNotIn("lap 1", text.lower())

    def test_kontakten_valjs_efter_grad(self):
        self.starta(varv=5, varv_totalt=5, pos=4, grid=5)
        b = self.s.plan.berattelse
        b.kontakter = [(1, "Hamilton", 10.0, 1), (3, "Russell", 100.0, 2)]
        self.assertIn("Russell", b._kontakt())

    def test_tappet_registreras_fran_radioplanen(self):
        self.starta(varv=5, varv_totalt=8, pos=3)
        self.s.kor(6, pos=3)
        self.s.kor(8, pos=19)
        self.assertTrue(self.s.plan.berattelse.tappen, "tappet kom inte till berattelsen")


# ---------- 6: "what should I change?" ----------
class VadAndra(Hjalp):
    def test_tolkas(self):
        for fras in ("what should i change", "what do you suggest", "what would you change"):
            self.assertEqual(tolka(fras)[0], "setup_fraga", fras)

    def test_ger_radet_med_siffror_i_garaget(self):
        # 19:06:07 rad pa banan, 19:07:01 i garaget: "Not sure what you're after."
        lage = tt()
        self.starta(**lage)
        self.fraga("oversteer on exit", **lage)
        self.s.plan.dack.garage_rad = None             # garaget tog det, men det hordes inte
        self.s.kor(1, prata=False, forarstatus=0, fart=0, **lage)
        svar = self.fraga("what should i change", forarstatus=0, fart=0, **lage)
        self.assertTrue([t for t in svar if "14 to 12" in t], svar)

    def test_utan_rad_fragar_han_vad_bilen_gor(self):
        lage = tt()
        self.starta(**lage)
        svar = self.fraga("what should i change", **lage)
        self.assertTrue(ett_av(svar, "fraga_setup_vad"), svar)


# ---------- 7: vagg ar inte track limits ----------
class Vaggen(Hjalp):
    def struket(self, brott):
        tav = self.s.plan.tavling
        jag = self.s.t.jag()
        tav.handelse("straff", {"typ": 12, "brott": brott, "bil": self.s.t.spelare,
                                "annan": 255, "tid": 255, "varv": jag.varv, "platser": 0,
                                "distans": 2837.0})
        tav.tick(time.time())
        return tav.struket_tillagg(jag.varv)

    def test_vagg(self):
        # 20:27:23 och 20:31:02: brott 30 (wall riding) sades som "Track limits."
        self.starta(**TT_LAGE)
        text = self.struket(30)
        self.assertTrue(ett_av([text], "varv_struket_vagg"), text)
        self.assertNotIn("track limits", text.lower())

    def test_track_limits_som_forut(self):
        self.starta(**TT_LAGE)
        text = self.struket(26)
        self.assertTrue(ett_av([text], "varv_struket_banan"), text)

    def test_vaggen_raknas_inte_som_samma_kurva(self):
        self.starta(**TT_LAGE)
        self.struket(30)
        self.struket(30)
        text = self.struket(26)
        self.assertNotIn("same", text.lower())


# ---------- 8: "no grip coming out of corner" ----------
class GreppUt(Hjalp):
    def test_ingen_fraga_om_in_ut(self):
        # 20:30:11-20:30:28: exit sades redan, anda "Turn-in or getting on the power?"
        self.starta(**TT_LAGE)
        s = self.s.samtal
        s.vanta_svar("fraga_bil", {"bra": lambda: "BRA", "dalig": s.dalig_svar})
        svar = self.fraga("no grip coming out of corner", **TT_LAGE)
        self.assertTrue(ett_av(svar, "fraga_fram_bak"), svar)
        with mock.patch.object(self.s.plan.dack, "balans", return_value="Advice.") as b:
            svar = self.fraga("rear", **TT_LAGE)
        self.assertFalse(ett_av(svar, "fraga_in_ut"), svar)
        self.assertEqual(b.call_args[0][:2], ("over", "ut"))


# ---------- 9: ingen "how's the car" direkt efter en avakning ----------
class BilfraganEfterAvakning(Hjalp):
    def test_inte_direkt_efter_incident(self):
        # 19:08:21, 20:21:18 och 20:30:00: "How's the car?" sekunder efter spinn/vagg
        self.starta(**TT_LAGE)
        p = self.s.plan
        self.s.t.incident_tid = time.time() - 5
        self.assertTrue(p._ingen_bilfraga())
        self.s.t.incident_tid = time.time() - 60
        self.assertFalse(p._ingen_bilfraga())

    def test_inte_direkt_efter_struket_varv_for_vagg(self):
        self.starta(**TT_LAGE)
        p = self.s.plan
        p.tavling.handelse("straff", {"typ": 12, "brott": 30, "bil": self.s.t.spelare,
                                      "annan": 255, "tid": 255, "varv": 5, "platser": 0,
                                      "distans": 100.0})
        self.assertTrue(p._ingen_bilfraga())


# ---------- 10: inga forarnamn som gissning i time trial ----------
class TidskorningGissning(Hjalp):
    def test_ingen_where_is_perez(self):
        # 20:36:54 "Did you mean where's perez?" i time trial
        self.starta(**TT_LAGE)
        self.assertFalse(self.s.samtal._passar("forare_fraga"))
        self.assertIsNone(self.s.samtal._menade("where's are"))

    def test_i_race_som_forut(self):
        self.starta()
        self.assertTrue(self.s.samtal._passar("forare_fraga"))


# ---------- 12: tre ogiltiga i rad efter "lap deleted", i samma meddelande ----------
class OgiltigaIRad(Hjalp):
    def test_en_rad_i_ratt_ordning(self):
        # 20:30:56 "Three gone in a row ..." och 6 s senare "That lap's deleted ..."
        self.starta(**TT_LAGE)
        f = self.s.plan.fokus
        f.ogiltiga = 2
        v = dict(nr=4, tid=103.0, ogiltig=True, pit=False, pos=1)
        text = f.tt_varv(v, sag=False)
        self.assertTrue(ett_av([text], "tt_ogiltiga_i_rad"), text)
        self.assertFalse(ett_av(self.hort(3, **TT_LAGE), "tt_ogiltiga_i_rad"))

    def test_tillsammans_med_varvtiden(self):
        self.starta(**TT_LAGE)
        p = self.s.plan
        p.fokus.ogiltiga = 2
        self.s.h.varv = [dict(nr=4, tid=103.0, ogiltig=True, pit=False, pos=1)]
        p._varvtid = (time.time() - 1, 4)
        self.s.t._spelar_varv = {4: True}
        with mock.patch.object(p.r, "tempo", return_value="That lap's deleted."), \
                mock.patch.object(p.tavling, "struket_tillagg", return_value="That was the wall."):
            p._varvtid_koll(time.time())
        texter = self.hort(1, **TT_LAGE)
        rad = [t for t in texter if "deleted" in t]
        self.assertEqual(len(rad), 1, texter)
        self.assertTrue(rad[0].startswith("That lap's deleted. That was the wall."), rad)
        self.assertTrue(ett_av([rad[0][len("That lap's deleted. That was the wall. "):]],
                               "tt_ogiltiga_i_rad"), rad)


# ---------- 13: resursraden i pausen ----------
class ResursIPausen(unittest.TestCase):
    def test_sallan_i_pausen(self):
        from resurs import Resurs, PAUS_INTERVALL
        r = Resurs(60)
        t0 = r._t0
        radio = mock.Mock(tts_tider=[])
        with mock.patch("builtins.print") as p:
            for s in range(1, 1201):
                r.tick(t0 + s, radio, aktiv=False)       # 20 minuter paus
        self.assertEqual(p.call_count, 1200 // PAUS_INTERVALL)

    def test_varje_minut_nar_du_kor(self):
        from resurs import Resurs
        r = Resurs(60)
        t0 = r._t0
        radio = mock.Mock(tts_tider=[])
        with mock.patch("builtins.print") as p:
            for s in range(1, 301):
                r.tick(t0 + s, radio, aktiv=True)
        self.assertEqual(p.call_count, 5)


if __name__ == "__main__":
    unittest.main()
