# Version ah: racet 2026-11-07 20:24, felhorningarna och time trial 21:07.
# Felen bekraftades med de har testerna mot version ag innan de rattades.
import unittest
from unittest import mock

import paketbyggare as P
from tests.hjalp import BANK, JAG, bil_pa_plats
from tests.test_logg_1030 import fran
from tests.test_version_z import Hjalp

TT = 18


class Strategi(Hjalp):
    FONSTER = dict(pit_fonster=(12, 15, 9))

    def test_ingen_plan_utan_stopp_nar_fonster_finns(self):
        # 20:32:09: "By our numbers we can make it on these" (fonster lap 12-15)
        self.starta(varv=8, **self.FONSTER)
        for nr in (5, 6, 7):
            self.s.h.lagg_till({"nr": nr, "tid": 92.0, "ogiltig": False, "pit": False,
                                "sc": False, "pos": 4, "slitage": 10 + nr, "dacktyp": 16,
                                "dackalder": nr, "bransle": 1.0, "fram": None, "bak": None,
                                "stopp": 0, "sessionstid": 0})
        with mock.patch.object(self.s.h, "slitage_takt", return_value=1.0):
            k = self.s.plan.strategi.kandidat(False)
        self.assertTrue(k and fran([k[2]], "strategi_fonster"), k)

    def test_should_i_box_i_fonstret_ar_ja(self):
        # 20:44:14: "No strong reason either way, tyres at 36 percent"
        self.starta(varv=13, slitage=(36, 35, 34, 33), **self.FONSTER)
        svar = self.fraga("should i box", varv=13, slitage=(36, 35, 34, 33), **self.FONSTER)
        self.assertTrue(fran(svar, "svar_box_ja_planen") + fran(svar, "strategi_ett_varv_till")
                        + fran(svar, "strategi_ett_varv_till_tempo"), svar)

    def test_box_i_fonstret_avrads_inte(self):
        # 20:41:36: "I'd advise against that. Tyres are only at 31 percent."
        self.starta(varv=12, slitage=(31, 30, 29, 28), **self.FONSTER)
        svar = self.fraga("box this lap", varv=12, slitage=(31, 30, 29, 28), **self.FONSTER)
        self.assertFalse(fran(svar, "svar_box_avrad"), svar)
        self.assertIsNotNone(self.s.samtal.box_varv)

    def test_fore_fonstret_sager_nar(self):
        self.starta(varv=6, slitage=(20, 21, 19, 18), **self.FONSTER)
        svar = self.fraga("should i box", varv=6, slitage=(20, 21, 19, 18), **self.FONSTER)
        self.assertTrue(fran(svar, "svar_box_fonster_snart"), svar)
        self.assertIn("12", svar[0])

    def test_utan_fonster_som_forut(self):
        # Sprint eller kort race: inget stopp kravs
        self.starta(slitage=(20, 21, 19, 18), pit_fonster=(0, 0, 0))
        svar = self.fraga("box this lap", slitage=(20, 21, 19, 18), pit_fonster=(0, 0, 0))
        self.assertTrue(fran(svar, "svar_box_avrad"), svar)

    def test_undercut_tacka(self):
        self.starta(varv=12, pos=4, distans=1500, **self.FONSTER)
        st = self.s.plan.strategi
        bak = bil_pa_plats(5, 4)
        st._stopp[bak] = 0
        self.s.kor(1, varv=12, distans=1500, andras_stopp={bak: 1}, **self.FONSTER)
        b = st.beslut()
        self.assertEqual(b[1], "strategi_box_tacka", b)

    def test_ett_varv_till_for_trafik(self):
        self.starta(varv=12, pos=4, **self.FONSTER)
        st = self.s.plan.strategi
        with mock.patch.object(st, "_forlust", return_value=20.0), \
                mock.patch.object(st, "_bakom", return_value=[(5, 3.0), (6, 19.8)]):
            b = st.beslut()
        self.assertEqual(b[1], "strategi_ett_varv_till", b)

    def test_sista_varvet_i_fonstret_in(self):
        self.starta(varv=15, **self.FONSTER)
        self.assertEqual(self.s.plan.strategi.beslut()[0], "in")

    def test_spelets_ateranslut_kontrolleras(self):
        # 20:41:36: "We'd rejoin around P16", du kom ut P4
        self.starta(varv=5, pos=3, slitage=(20, 21, 19, 18), pit_fonster=(0, 0, 16))
        st = self.s.plan.strategi
        with mock.patch.object(st, "_forlust", return_value=20.0), \
                mock.patch.object(st, "_bakom", return_value=[(5, 5.0), (6, 30.0)]):
            text = self.s.rapp.box_invandning()
        self.assertIn("P4", text)
        self.assertNotIn("P16", text)


class RaceLoggen(Hjalp):
    def test_depa_ger_inte_berom(self):
        # 20:40:07: "Yes! Well done, up one" nar Russell gick i depan
        self.starta(pos=5)
        self.s.kor(6, prata=False, pos=5)
        framfor = bil_pa_plats(4, 5)
        self.s.skicka(P.event("OVTK", self.s.st, self.s.frame, bytes([JAG, framfor]), JAG))
        texter = self.hort(8, pos=4, andras_pit={framfor: 1})
        self.assertFalse([t for t in texter if t in BANK.repliker["position_gained"]], texter)
        self.assertTrue(fran(texter, "depa_forbi"), texter)

    def test_domarna_bara_hard_kontakt_en_gang(self):
        # 20:31:15 och 20:34:59: tva ganger "we'll ask the stewards" for sma kontakter
        self.starta(bak_ms=2500)
        self.s.skicka(P.kollision(self.s.st, self.s.frame, JAG, 0, 1, spelare=JAG))
        texter = self.hort(26)
        self.assertFalse(fran(texter, "kontakt_domare"), texter)
        for _ in range(2):
            self.s.skicka(P.kollision(self.s.st, self.s.frame, JAG, 0, 2, spelare=JAG))
            texter += self.hort(30)
        self.assertEqual(len(fran(texter, "kontakt_domare")), 1, texter)

    def test_krock_med_tappad_placering_ger_lagesrapport(self):
        self.starta(pos=5, bak_ms=2500, fram_ms=2500)
        self.s.kor(6, prata=False, pos=5)
        self.s.skicka(P.kollision(self.s.st, self.s.frame, JAG, 0, 2, spelare=JAG))
        texter = self.hort(1, pos=5)
        texter += self.hort(14, pos=6)
        self.assertTrue(fran(texter, "efter_incident_tapp"), texter)
        self.assertFalse([t for t in texter if t in BANK.repliker["position_lost"]], texter)

    def test_okay_stay_out_godtas(self):
        # 20:41:54: 'okay stay out' -> "Missed that, say again please."
        self.starta()
        self.s.samtal.planera_box()
        svar = self.fraga("okay stay out")
        self.assertFalse(fran(svar, "svar_otydlig"), svar)
        self.assertIsNone(self.s.samtal.box_varv)

    def test_ett_berom_at_gangen(self):
        # 20:29:33 och 20:29:35: "mega lap" och "Lovely, mega, great job"
        self.starta()
        p = self.s.plan
        p._sag_situation("fastest_lap")
        p._sag_situation("position_gained")
        koade = [m.text for m in self.s.radio._ko]
        self.assertEqual(len([t for t in koade if t in BANK.repliker["position_gained"]]), 0)

    def test_varv_kvar_inte_igen_efter_flashback(self):
        # 20:37:18 "10 laps left" och 20:37:44 "10 to go"
        self.starta(varv=7, varv_totalt=17)
        p = self.s.plan
        v = {"nr": 7, "tid": 92.0, "ogiltig": False, "pit": False, "sc": False, "pos": 4,
             "slitage": 10, "dacktyp": 16, "dackalder": 3, "bransle": 1.0, "fram": None,
             "bak": None, "stopp": 0, "sessionstid": 100}
        with mock.patch.object(p, "_kandidater",
                               return_value=[(90, 3, "varv_kvar", 10, lambda: "10 laps left.")]):
            p._prata(self.k())                     # rutinradion: "10 laps left in this one"
        p.flashback()
        p.senast_sit.clear()
        p.varv_klart(dict(v, sessionstid=200))
        koade = [m.text for m in self.s.radio._ko] + self.s.radio.texter()
        self.assertFalse(fran(koade, "varv_kvar"), koade)

    def test_ingen_bilfraga_i_duell(self):
        self.starta(bak_ms=600)
        self.s.plan.planera_bilfraga({"bra": lambda: "ok"})
        self.s.kor(35, sektor=1)
        self.assertIsNone(self.s.samtal.fraga)

    def test_ingen_bilfraga_om_du_redan_sagt_nagot(self):
        self.starta(bak_ms=2500)
        self.s.plan.planera_bilfraga({"bra": lambda: "ok"})
        self.fraga("understeer on exit")
        self.s.kor(35, sektor=1)
        self.assertIsNone(self.s.samtal.fraga)


class Felhorningar(Hjalp):
    def test_i_didnt_say_anything(self):
        self.starta()
        self.assertEqual(self.fraga("i didn't say anything"), [])

    def test_not_now_fragar_igen_senare(self):
        self.starta(bak_ms=2500)
        s = self.s.samtal
        self.k.fram(10)
        s.stall_fraga("fraga_bil", {"bra": lambda: "ok"})
        self.s.kor(4)
        svar = self.fraga("not now")
        self.assertTrue(fran(svar, "svar_senare"), svar)
        self.assertIsNone(s.fraga)
        self.s.kor(70)
        self.assertTrue(s.fraga and s.fraga["kod"] == "fraga_bil", self.s.radio.texter())

    def test_tomt_tryck_under_paus(self):
        # 20:39:38: tryck under flashback -> "Didn't catch that. Say again?"
        self.starta()
        self.s.motor.paus_tid = self.k()
        fore = len(self.s.radio.spelat)
        self.s.motor.inkommande.put(("", 0.0, 1.7, 0))
        self.s.motor.lyssna_av()
        self.s.kor(4)
        self.assertEqual([x for x in self.s.radio.spelat[fore:] if x["fran_forare"]], [])


class TimeTrialLoggen(Hjalp):
    LAGE = dict(sessionstyp=TT, slitage=(0, 0, 0, 0), tt=(70233, 70080))

    def test_bara_entry_eller_exit(self):
        self.starta(**self.LAGE)
        svar = self.fraga("understeer", **self.LAGE)
        self.assertTrue(fran(svar, "fraga_in_ut"), svar)
        self.assertNotIn("mid", svar[0].lower())

    def test_is_the_rear_ar_ett_svar(self):
        # 21:25:13 "front or rear?" -> 'is the rear' -> "Did you mean lost the rear?"
        self.starta(**self.LAGE)
        self.fraga("the car feels slow", **self.LAGE)
        self.fraga("corners", **self.LAGE)
        svar = self.fraga("is the rear", **self.LAGE)
        self.assertTrue(fran(svar, "fraga_in_ut"), svar)

    def test_fragan_staller_om_i_stallet_for_did_you_mean(self):
        self.starta(**self.LAGE)
        self.fraga("the car feels slow", **self.LAGE)
        svar = self.fraga("the rear me", **self.LAGE)
        self.assertFalse(fran(svar, "fraga_menade"), svar)
        self.assertTrue(svar and svar[0].startswith(tuple(BANK.mallar["svar_fraga_igen"])), svar)

    def test_retire_inte_i_time_trial(self):
        # 21:19:51: "Retire the car, are you sure?" i time trial
        self.starta(**self.LAGE)
        svar = self.fraga("retire the car", **self.LAGE)
        self.assertFalse(fran(svar, "fraga_retire"), svar)

    def test_lang_mening_inget_kommando(self):
        self.starta()
        svar = self.fraga("make me when should again abort mid corner where's just is i the "
                          "entry or exit on the corner a corners have that long doesn't")
        self.assertFalse(fran(svar, "fraga_retire"), svar)

    def test_i_dont_understand_stryker_fragan(self):
        self.starta()
        self.fraga("i want to retire")
        svar = self.fraga("i don't understand")
        self.assertTrue(fran(svar, "svar_glom_fragan"), svar)
        self.assertIsNone(self.s.samtal.fraga)

    def test_both_med_skada(self):
        self.starta(delar={"floor": 15})
        self.fraga("the car feels slow", delar={"floor": 15})
        svar = self.fraga("both", delar={"floor": 15})
        self.assertTrue(fran(svar, "svar_langsam_skada"), svar)

    def test_both_utan_fynd_ger_coachraden(self):
        self.starta(**self.LAGE)
        self.s.plan.coach.rad = (4, "Most of the time went at Turn 4.")
        self.fraga("the car feels slow", **self.LAGE)
        svar = self.fraga("everywhere", **self.LAGE)
        self.assertTrue(svar and "Turn 4" in svar[0], svar)

    def test_both_via_fri_tolkning(self):
        self.starta(**self.LAGE)
        self.fraga("the car feels slow", **self.LAGE)
        fore = len(self.s.radio.spelat)
        self.s.radio.ptt_tryck(); self.k.fram(1); self.s.radio.ptt_slapp()
        self.s.motor.inkommande.put(("", 0.0, 1.0, 0, None, "both"))
        self.s.motor.lyssna_av()
        self.s.kor(6, **self.LAGE)
        svar = [x["text"] for x in self.s.radio.spelat[fore:] if x["fran_forare"]]
        self.assertTrue(svar and not fran(svar, "svar_otydlig"), svar)


if __name__ == "__main__":
    unittest.main()
