# Version at: loggarna 2026-12-05 (race 18:57 med manga flashbacks och race i Spielberg 19:32).
# Felen bekraftades med de har testerna mot version as innan de rattades.
import os
import re
import time
import unittest
from unittest import mock

import paketbyggare as P
from tests.hjalp import BANK, JAG, MAPP
from tests.test_logg_1030 import fran
from tests.test_version_z import Hjalp


def ett_av(texter, kod):
    return bool(fran(texter, kod))


def nagonstans(texter, kod):
    """Som fran(), men mallen far sta var som helst i texten."""
    monster = [re.compile(re.sub(r"\\\{[a-z_]+\\\}", ".+?", re.escape(m)), re.I)
               for m in BANK.mallar.get(kod, [])]
    return any(p.search(t or "") for t in texter for p in monster)


# ---------- 5: berattelsen och flashbacken ----------
class BerattelseFlashback(Hjalp):
    def test_tapp_efter_flashbackpunkten_glomms(self):
        # 19:04:38 "Lost 3 places", flashback till 19.1 s, berattelsen: "cost us 3 places"
        self.starta()
        b, s = self.s.plan.berattelse, self.s
        fore = s.t.sessionstid
        s.kor(10)
        b.kontakt("Hulkenberg")
        b.tapp(1, 3)
        s.skicka(P.flashback(s.st, s.frame, fore + 1.0, spelare=JAG))
        self.assertEqual(b.tappen, [])
        self.assertEqual(b.kontakter, [])

    def test_det_fore_flashbackpunkten_finns_kvar(self):
        self.starta()
        b, s = self.s.plan.berattelse, self.s
        b.tapp(1, 3)
        s.kor(10)
        s.skicka(P.flashback(s.st, s.frame, s.t.sessionstid - 2.0, spelare=JAG))
        self.assertEqual(len(b.tappen), 1)


# ---------- 10: kurvnamnen ----------
class Kurvnamn(unittest.TestCase):
    def test_spielberg_bromszoner_far_kurvor(self):
        # Loggen 19:33: "[gas+broms] varv 1: 0.4 s samtidigt (337 m ..., 1254 m, 2070 m)"
        from kurvor import Kurvor
        k = Kurvor(os.path.join(MAPP, "kurvor.json"))
        self.assertEqual(k.etikett(17, 337, 4318), "Turn 1")
        self.assertEqual(k.etikett(17, 1254, 4318), "Turn 3")
        self.assertEqual(k.etikett(17, 2070, 4318), "Turn 4")

    def test_mitt_pa_en_raka_ingen_kurva(self):
        from kurvor import Kurvor
        k = Kurvor(os.path.join(MAPP, "kurvor.json"))
        self.assertIsNone(k.etikett(17, 800, 4318))     # rakan mellan Turn 1 och Turn 3

    def test_fil_i_meter_fungerar_som_forut(self):
        from kurvor import Kurvor
        k = Kurvor(None)
        k.data = {99: {"langd": 5000, "kurvor": [[1000, "1", ""], [3000, "2", ""]]}}
        self.assertEqual(k.etikett(99, 1100, 5000), "Turn 1")
        self.assertIsNone(k.etikett(99, 1200, 5000))


# ---------- 13: "that knock" utan kontakt ----------
KONTAKT = re.compile(r"\bknock\b|\bcontact\b", re.I)


class SkadaUtanKontakt(Hjalp):
    def texter(self, kontakt_for):
        p = self.s.plan
        p.tavling.senaste_kontakt_tid = time.time() - kontakt_for
        ut = []
        with mock.patch.object(p.radio, "sag", return_value=True) as sag:
            for _ in range(40):
                p.senast_sit.pop("damage", None)
                p._skada_stor = {}
                self.s.t.ny_skada = ("front left wing", 30)
                p._sag_situation("damage")
            ut = [c.args[0] for c in sag.call_args_list]
        return ut

    def test_skada_49_s_efter_kontakten_namner_inte_knock(self):
        # 19:37:08 "Alright, that knock has done some damage" 49 s efter kontakten
        self.starta()
        ut = self.texter(49)
        self.assertTrue(ut)
        self.assertEqual([t for t in ut if KONTAKT.search(t)], [])

    def test_skada_direkt_efter_kontakt_far_namna_den(self):
        self.starta()
        ut = self.texter(2)
        self.assertTrue([t for t in ut if KONTAKT.search(t)], ut)




# ---------- 6: svar pa tryck runt en flashback ----------
class TryckRuntFlashback(Hjalp):
    def tryck(self, text, flashback=True, sakerhet=0.69):
        s = self.s
        fore = len(s.radio.spelat)
        s.radio.ptt_tryck()
        self.k.fram(0.5)
        if flashback:
            s.skicka(P.flashback(s.st, s.frame, max(s.t.sessionstid - 5, 0.5), spelare=JAG))
        self.k.fram(0.3)
        s.radio.ptt_slapp()
        s.motor.inkommande.put((text, sakerhet, 0.8, 0))
        s.motor.lyssna_av()
        s.kor(6)
        return [x["text"] for x in s.radio.spelat[fore:] if x["fran_forare"]]

    def test_okant_ord_far_inget_svar(self):
        # 19:11:43 'does' -> "Not sure what you're after. Try again?"
        self.starta()
        self.assertEqual(self.tryck("does"), [])

    def test_ingen_debrief_efter_flashback(self):
        # 19:15:36 'what's the debrief' -> "Not much to say yet."
        self.starta()
        self.assertEqual(self.tryck("what's the debrief", sakerhet=1.0), [])

    def test_vanligt_tryck_besvaras(self):
        self.starta()
        self.assertTrue(self.tryck("radio check", flashback=False, sakerhet=1.0))


# ---------- 7: upprepade meningar ----------
class UpprepadeMeningar(unittest.TestCase):
    def test_samma_mening_i_olika_repliker_syns(self):
        # 19:05:30, 19:11:47, 19:19:26: "That front wing is badly damaged." i tre repliker
        from race_engineer import upprepningar
        radio = mock.Mock()
        radio.sagda = {
            "We have damage showing. That front wing is badly damaged. Expect heavy understeer.": 1,
            "Alright, that knock has done some damage. That front wing is badly damaged. "
            "Expect heavy understeer.": 1,
            "Okay, damage on the car. That front wing is badly damaged. Expect heavy understeer.": 1,
            "Box, box.": 5,
        }
        rader = upprepningar(radio)
        self.assertTrue([r for r in rader if "That front wing is badly damaged." in r], rader)
        self.assertTrue([r for r in rader if "Box, box." in r], rader)    # hela repliker som forut
        self.assertFalse([r for r in rader if "Expect heavy understeer" in r], rader)  # for kort

    def test_stor_framvingeskada_har_manga_varianter(self):
        for kod in ("skada_effekt_framvinge_stor", "skada_effekt_framvinge",
                    "skada_effekt_golv_stor", "skada_effekt_golv"):
            self.assertGreaterEqual(len(set(BANK.mallar[kod])), 4, kod)
        for kod in ("skada_effekt_bakvinge", "skada_effekt_bakvinge_stor", "skada_effekt_diffusor",
                    "skada_effekt_diffusor_stor", "skada_effekt_sidokapa"):
            self.assertGreaterEqual(len(set(BANK.mallar[kod])), 3, kod)


# ---------- 8: vingfragan och punkteringen ----------
class VingeOchPunktering(Hjalp):
    def punktering(self):
        p = self.s.plan
        p._fb_tid = time.time() - 60
        self.s.t.skador = {"front right wing": 60}
        with mock.patch.object(p.dack, "skada_larm",
                               return_value=("dack_punktering", {"hjul": "front right"})), \
                mock.patch.object(p.dack, "blasor_larm", return_value=None), \
                mock.patch.object(self.s.rapp, "_skador", return_value=self.s.t.skador):
            p._dack_koll(time.time())
        return self.hort(8)

    def test_hord_vingfraga_ersatts_av_ordern(self):
        # 19:15:15 "Do you want to box for a new front wing?", 19:15:17 "Puncture ... this lap."
        self.starta()
        sm = self.s.samtal
        sm.vanta_svar("fraga_vinge", {"ja": lambda: "JA", "nej": lambda: "NEJ"},
                      text="Do you want to box for a new front wing?")
        texter = self.punktering()
        self.assertIsNone(sm.fraga)
        rad = fran(texter, "dack_punktering")
        self.assertEqual(len(rad), 1, texter)
        self.assertTrue(nagonstans(texter, "punktering_vinge_ocksa"), texter)

    def test_koad_vingfraga_slangs(self):
        self.starta()
        sm = self.s.samtal
        self.s.t.skador = {"front right wing": 60}
        sm.stall_fraga("fraga_vinge", {"ja": lambda: "JA", "nej": lambda: "NEJ"}, prio=2)
        texter = self.punktering()
        self.assertFalse(ett_av(texter, "fraga_vinge"), texter)
        self.assertTrue(nagonstans(texter, "punktering_vinge_ocksa"), texter)

    def test_punktering_utan_vingskada_som_forut(self):
        self.starta()
        p = self.s.plan
        p._fb_tid = time.time() - 60
        self.s.t.skador = {}
        with mock.patch.object(p.dack, "skada_larm",
                               return_value=("dack_punktering", {"hjul": "front right"})), \
                mock.patch.object(p.dack, "blasor_larm", return_value=None):
            p._dack_koll(time.time())
        texter = self.hort(8)
        self.assertTrue(ett_av(texter, "dack_punktering"), texter)
        self.assertFalse(nagonstans(texter, "punktering_vinge_ocksa"), texter)


# ---------- 11: eko fran hogtalarna ----------
class Eko(Hjalp):
    def ingenjoren_sa(self, text):
        self.s.radio._spelade[text] = time.time()

    def test_hans_egna_ord_far_inget_svar(self):
        # 19:19:26 "Okay, damage on the car, keep an eye on it." -> 'keep an eye' (fri)
        self.starta()
        self.ingenjoren_sa("Okay, damage on the car, keep an eye on it.")
        fore = len(self.s.radio.spelat)
        self.s.radio.ptt_tryck()
        self.k.fram(1.0)
        self.s.radio.ptt_slapp()
        self.s.motor.inkommande.put(("", 0.0, 2.0, 0, "penalties", "keep an eye"))
        self.s.motor.lyssna_av()
        self.s.kor(6)
        svar = [x["text"] for x in self.s.radio.spelat[fore:] if x["fran_forare"]]
        self.assertEqual(svar, [])

    def test_okand_bit_av_fragan(self):
        # 19:06:13 "Shall we change the front wing?" -> 'the front' -> okand
        self.starta()
        self.ingenjoren_sa("Overtake is now enabled. Use it when you're in range.")
        self.k.fram(3)
        self.ingenjoren_sa("Shall we change the front wing? Box this lap if so.")
        self.assertEqual(self.fraga("the front", sakerhet=0.78), [])

    def test_riktig_fraga_besvaras_anda(self):
        self.starta()
        self.ingenjoren_sa("Gap to the car ahead is a second.")
        self.assertTrue(self.fraga("gap to the car ahead"))

    def test_gammal_replik_ar_inget_eko(self):
        self.starta()
        self.ingenjoren_sa("Okay, damage on the car, keep an eye on it.")
        self.k.fram(30)
        self.assertTrue(self.fraga("keep an eye", sakerhet=0.9))

    def test_svar_pa_hans_fraga_ar_inget_eko(self):
        self.starta()
        self.ingenjoren_sa("Straights or corners?")
        self.s.samtal.vanta_svar("fraga_raka_kurvor", {"bra": lambda: "OK", "dalig": lambda: "OK"},
                                 text="Straights or corners?")
        self.assertFalse(self.s.samtal._eko("both corners"))


# ---------- 12: tva repliker om samma tapp ----------
class TappEfterSpinn(Hjalp):
    def test_inget_position_lost_medan_lagesrapporten_vantar(self):
        # 19:35:50 "Okay, he's ahead now ..." och 19:36:00 "Okay, you're P9 now ..."
        self.starta()
        p = self.s.plan
        p._incident = {"start": time.time() - 3, "pos": 8}
        with mock.patch.object(p.radio, "sag", return_value=True) as sag:
            p._sag_situation("position_lost")
        sag.assert_not_called()

    def test_utan_incident_som_forut(self):
        self.starta()
        p = self.s.plan
        p._incident = None
        with mock.patch.object(p.radio, "sag", return_value=True) as sag:
            p._sag_situation("position_lost")
        sag.assert_called_once()


# ---------- 1 och 9: red mist ----------
class RedMist(Hjalp):
    def setUp(self):
        super().setUp()
        self.starta()
        self.f = self.s.plan.fokus
        self.s.t.banlangd = 4318
        self.bas = mock.patch.object(self.s.plan.minne, "red_mist", return_value=30)
        self.bas.start()
        self.addCleanup(self.bas.stop)

    def varv(self, nr, n, **v):
        from tests.test_logg_1101 import varv
        with mock.patch.object(self.s.t, "ta_styr_vandningar", return_value=n), \
                mock.patch.object(self.s.t, "ta_korstil", return_value=None), \
                mock.patch.object(self.s.plan, "mall", return_value=True) as mall, \
                mock.patch("builtins.print"):
            self.f.varv_klart(dict(varv(nr, 90.0), **v))
        return [c.args[0] for c in mall.call_args_list]

    def test_kort_race_anvander_banans_minne(self):
        # 5-varvsrace: passets snitt hinner aldrig bli tre varv
        self.assertEqual(self.varv(2, 50), ["korstil_red_mist"])

    def test_vanligt_varv_sags_inte(self):
        self.assertEqual(self.varv(2, 36), [])

    def test_forsta_varvet_raknas_inte(self):
        self.assertEqual(self.varv(1, 60), [])

    def test_inte_varje_varv(self):
        self.assertEqual(self.varv(2, 50), ["korstil_red_mist"])
        self.assertEqual(self.varv(3, 50), [])
        self.assertEqual(self.varv(5, 55), ["korstil_red_mist"])

    def test_efter_flashback_raknas_resten_av_varvet(self):
        # Loggen 2026-12-05: "[red mist] varv N: flashback under varvet, raknas inte" varje varv
        self.f.flashback()
        self.f._fb_dist = 0.5 * 4318            # korningen igang igen mitt pa varvet
        self.assertEqual(self.varv(3, 25, incident=True), ["korstil_red_mist"])   # 25 -> 50
        self.assertEqual(self.f.styr_hist, [50])

    def test_kort_bit_efter_flashback_raknas_inte(self):
        self.f.flashback()
        self.f._fb_dist = 0.8 * 4318
        self.assertEqual(self.varv(3, 25), [])
        self.assertEqual(self.f.styr_hist, [])

    def test_ny_avakning_efter_flashbacken_raknas_inte(self):
        self.f.flashback()
        self.f._fb_dist = 0.5 * 4318
        self.s.t.incident_tid = time.time() + 1
        self.assertEqual(self.varv(3, 25), [])

    def test_under_varvet_vid_sektorgransen(self):
        jag = mock.Mock(varv=3, distans=0.4 * 4318)
        self.s.t.sektor = 1
        self.s.t.styr_vandningar = 25           # vanligt vore 12 hittills
        with mock.patch.object(self.s.plan, "mall", return_value=True) as mall, \
                mock.patch("builtins.print"):
            self.f._red_mist_under_varvet(jag)
            self.f._red_mist_under_varvet(jag)   # samma sektor: inte igen
        self.assertEqual([c.args[0] for c in mall.call_args_list], ["korstil_red_mist"])

    def test_under_varvet_lugnt(self):
        jag = mock.Mock(varv=3, distans=0.4 * 4318)
        self.s.t.sektor = 1
        self.s.t.styr_vandningar = 14
        with mock.patch.object(self.s.plan, "mall", return_value=True) as mall:
            self.f._red_mist_under_varvet(jag)
        mall.assert_not_called()

    def test_minnet_sparas_per_bana(self):
        self.bas.stop()
        m = self.s.plan.minne
        for n in (30, 32, 28):
            m.spara_red_mist(17, "race", n)
        self.assertEqual(m.red_mist(17, "race"), 30)
        self.assertIsNone(m.red_mist(17, "tt"))
        self.bas.start()


# ---------- 2: gas och broms med kurvans namn ----------
class GasBromsKurva(Hjalp):
    KS = {"overlapp": 0.8, "overlapp_platser": [[337.0, 0.6], [1254.0, 0.1]], "uppv": [],
          "begr": 0.0, "motor": 110, "tryck": [], "rpm_max": 13000}

    def setUp(self):
        super().setUp()
        self.starta()
        t = self.s.t
        t.bana, t.banlangd = 17, 4318
        from kurvor import Kurvor
        self.s.plan.coach.kurvor = Kurvor(os.path.join(MAPP, "kurvor.json"))

    def rad(self, nr, platser=None):
        f = self.s.plan.fokus
        ks = dict(self.KS, overlapp_platser=platser or self.KS["overlapp_platser"])
        with mock.patch.object(self.s.plan, "mall", return_value=True) as mall, \
                mock.patch("builtins.print"):
            f._korstil_rad(None, ks, {"nr": nr})
        return [(c.args[0], c.kwargs.get("kurva")) for c in mall.call_args_list]

    def test_kurvan_namns(self):
        self.assertEqual(self.rad(3), [("korstil_gas_broms_kurva", "Turn 1")])
        self.assertTrue(BANK.mallar["korstil_gas_broms_kurva"])

    def test_samma_kurva_inte_igen(self):
        self.rad(3)
        self.assertEqual(self.rad(7), [])

    def test_ny_kurva_senare(self):
        self.rad(3)
        self.assertEqual(self.rad(4, [[2070.0, 0.7]]), [])          # for tatt
        self.assertEqual(self.rad(7, [[2070.0, 0.7]]), [("korstil_gas_broms_kurva", "Turn 4")])

    def test_utan_kurva_som_forut(self):
        self.assertEqual(self.rad(3, [[800.0, 0.7]]), [("korstil_gas_broms", None)])


# ---------- 3: traningsprogram i time trial ----------
class Traningsprogram(Hjalp):
    def setUp(self):
        super().setUp()
        from tests.test_version_aj import TT_LAGE
        self.starta(forarstatus=1, **TT_LAGE)
        self.tr = self.s.plan.traning
        self.minne = mock.patch.object(self.s.plan.minne, "tt_basta_sektorer",
                                       return_value=(23.0, 26.0, 21.0))
        self.minne.start()
        self.addCleanup(self.minne.stop)
        self.nr = 1

    def kor_varv(self, s, ogiltig=False):
        from tests.test_logg_1101 import varv
        self.nr += 1
        v = dict(varv(self.nr, sum(s)), ogiltig=ogiltig)
        with mock.patch.object(self.s.rapp, "_sektor",
                               return_value={"varv": self.nr, "s": list(s)}):
            return self.tr.varv(v)

    def test_svagaste_sektorn_valjs(self):
        for _ in range(3):
            self.kor_varv((23.1, 26.6, 21.1))         # sektor 2 har mest kvar
        svar = self.fraga("give me a focus run")
        self.assertEqual(len(svar), 1, svar)
        self.assertTrue(ett_av(svar, "traning_start"), svar)
        self.assertIn("sector 2", svar[0].lower())
        self.assertTrue(nagonstans(svar, "traning_mal"), svar)
        self.assertIn("26.0", svar[0])

    def test_for_tidigt(self):
        svar = self.fraga("focus run")
        self.assertTrue(ett_av(svar, "traning_for_tidigt"), svar)

    def test_utvardering_battre(self):
        for _ in range(3):
            self.kor_varv((23.1, 26.6, 21.1))
        self.tr.starta()
        self.assertIsNone(self.kor_varv((23.2, 26.3, 21.1)))
        self.assertIsNone(self.kor_varv((23.2, 26.0, 21.1), ogiltig=True))   # raknas inte
        self.assertIsNone(self.kor_varv((23.2, 26.2, 21.1)))
        text = self.kor_varv((23.2, 26.4, 21.1))
        self.assertTrue(ett_av([text], "traning_klar_battre"), text)
        self.assertIn("four tenths", text)                 # 26.6 -> 26.2
        self.assertIsNone(self.tr.prog)

    def test_utvardering_malet_natt(self):
        for _ in range(3):
            self.kor_varv((23.1, 26.6, 21.1))
        self.tr.starta()
        for s2 in (26.3, 25.9, 26.2):
            text = self.kor_varv((23.2, s2, 21.1))
        self.assertTrue(nagonstans([text], "traning_klar_mal"), text)

    def test_ingen_forbattring(self):
        for _ in range(3):
            self.kor_varv((23.1, 26.6, 21.1))
        self.tr.starta()
        for _ in range(3):
            text = self.kor_varv((23.2, 26.7, 21.1))
        self.assertTrue(ett_av([text], "traning_klar_samma"), text)

    def test_garaget_avslutar(self):
        for _ in range(3):
            self.kor_varv((23.1, 26.6, 21.1))
        self.tr.starta()
        self.kor_varv((23.2, 26.3, 21.1))
        self.assertTrue(ett_av([self.tr.garage()], "traning_klar_battre"))
        self.assertIsNone(self.tr.garage())

    def test_erbjuds_en_gang(self):
        texter = [self.kor_varv((23.1, 26.6, 21.1)) for _ in range(8)]
        self.assertEqual(len([t for t in texter if t]), 1, texter)
        self.assertTrue(ett_av([t for t in texter if t], "traning_erbjud"))

    def test_inte_i_race(self):
        self.s.t.sessionstyp = 15
        self.assertTrue(ett_av([self.tr.starta()], "traning_bara_tt"))


# ---------- 4: utveckling per bana ----------
class Utveckling(Hjalp):
    def setUp(self):
        super().setUp()
        from tests.test_version_aj import TT_LAGE
        self.starta(forarstatus=1, **TT_LAGE)
        self.m, self.tr = self.s.plan.minne, self.s.plan.traning
        self.s.t.bana = 17

    def pass_(self, *tider, lage="tt"):
        self.m.nollstall()
        for tid in tider:
            self.m.spara_pass(17, lage, tid)

    def varv(self, tid):
        from tests.test_logg_1101 import varv
        return self.tr.spara_varv(dict(varv(5, tid)), "tt")

    def test_passets_basta_sparas_en_rad_per_pass(self):
        self.pass_(70.5, 70.2, 70.9)
        self.pass_(69.9)
        self.assertEqual(self.m.pass_jamfor(17, "tt"), (69.9, [70.2]))

    def test_fragan_snabbare(self):
        self.pass_(71.0)
        self.pass_(70.8)
        self.pass_(70.6)
        self.pass_(70.5)
        self.m.nollstall()
        self.varv(70.4)
        svar = self.fraga("am i getting quicker")
        self.assertTrue(ett_av(svar, "utveckling_snabbare"), svar)
        self.assertIn("four tenths", svar[0])          # mot 70.8, tre pass sedan
        self.assertIn("3 sessions", svar[0])

    def test_fragan_utan_historik(self):
        self.pass_(70.5)
        svar = self.fraga("how am i progressing")
        self.assertTrue(ett_av(svar, "utveckling_inget"), svar)

    def test_race_raknas_for_sig(self):
        self.pass_(80.0, lage="race")
        self.pass_(79.5, lage="race")
        self.pass_(79.0, lage="race")
        self.s.t.sessionstyp = 15
        svar = self.fraga("am i improving")
        self.assertTrue(ett_av(svar, "utveckling_snabbare"), svar)
        self.assertIn("races", svar[0])

    def test_sags_sjalv_en_gang_i_time_trial(self):
        self.pass_(71.0)
        self.pass_(70.8)
        self.m.nollstall()
        self.assertTrue(ett_av([self.varv(70.5)], "utveckling_tt_auto"))
        self.assertIsNone(self.varv(70.3))


if __name__ == "__main__":
    unittest.main()
