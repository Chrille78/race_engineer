# Version au: loggarna 2026-12-09 (race 17:44 i 58 varv, race 18:20 i 5 varv, time trial
# i Baku 18:51) och den oppna listan. Felen bekraftades med de har testerna mot version at
# innan de rattades.
import re
import time
import unittest

import paketbyggare as P
from tests.hjalp import BANK, JAG, bil_pa_plats
from tests.test_logg_1030 import fran
from tests.test_version_at import nagonstans
from tests.test_version_z import Hjalp


# ---------- 1: "Hulkenberg has pitted" sex ganger ----------
class DepaForbi(Hjalp):
    def test_utgangen_bil_i_garaget_namns_inte(self):
        # 17:46:54-17:50:30: en bil som brutit stod i garaget (pit-status hela tiden) och
        # fick aran for varje riktig omkorning pa banan
        self.starta(pos=9)
        ute = bil_pa_plats(22, 9)
        self.s.kor(4, prata=False, andras_pit={ute: 2}, andras_resultat={ute: 7})
        alla = []
        for pos in (8, 7, 6):
            framfor = bil_pa_plats(pos, pos + 1)
            self.s.skicka(P.event("OVTK", self.s.st, self.s.frame, bytes([JAG, framfor]), JAG))
            alla += self.hort(30, pos=pos)
        self.assertFalse(fran(alla, "depa_forbi"), alla)

    def test_samma_bil_namns_inte_igen_utan_nytt_stopp(self):
        # Hulkenberg x6: en bil som just stannat far aran en gang, inte for nasta byte ocksa
        self.starta(pos=6)
        self.s.kor(6, prata=False, pos=6)
        framfor = bil_pa_plats(5, 6)
        self.s.skicka(P.event("OVTK", self.s.st, self.s.frame, bytes([JAG, framfor]), JAG))
        texter = self.hort(8, pos=5, andras_pit={framfor: 1})
        self.assertEqual(len(fran(texter, "depa_forbi")), 1, texter)
        namn = self.s.rapp.namn(framfor, "fram")
        nasta = bil_pa_plats(4, 5)
        self.s.skicka(P.event("OVTK", self.s.st, self.s.frame, bytes([JAG, nasta]), JAG))
        texter = self.hort(10, pos=4, andras_pit={framfor: 1})
        self.assertFalse([t for t in texter if namn in t], texter)


# ---------- 2: upprepningskollen och mallar med andra siffror ----------
class UpprepadMall(unittest.TestCase):
    def test_samma_replik_med_ny_placering_syns(self):
        # 17:47:39-17:50:30: "Hulkenberg has pitted, you're up to P7" ... P2, sex ganger,
        # men slutraden sa "ingen replik sades 3 ganger eller fler"
        from unittest import mock
        from race_engineer import upprepningar
        radio = mock.Mock()
        radio.sagda = {f"Hulkenberg has pitted, you're up to P{p}.": 1 for p in range(2, 8)}
        radio.sagda.update({"Backmarker ahead in about 6 seconds, Alonso.": 1,
                            "Backmarker ahead in about 5 seconds, Doohan.": 1,
                            "Backmarker ahead in about 6 seconds, Lawson.": 1})
        rader = upprepningar(radio)
        self.assertTrue([r for r in rader if "Hulkenberg has pitted" in r], rader)
        self.assertFalse([r for r in rader if "Backmarker" in r], rader)   # olika namn


# ---------- 3: "yes i want to box" ----------
class JaBox(Hjalp):
    def test_yes_i_want_to_box_ar_ja(self):
        # 18:22:02: "yes i want to box" -> "You're breaking up. Say again?"
        for fras in ("yes i want to box", "yes want box", "i want to box", "yeah let's box"):
            with self.subTest(fras=fras):
                self.starta()
                self.s.samtal.vanta_svar("fraga_vinge", {"ja": lambda: "JA", "nej": lambda: "NEJ"})
                self.assertEqual(self.fraga(fras), ["JA"])

    def test_nej_ar_fortfarande_nej(self):
        self.starta()
        self.s.samtal.vanta_svar("fraga_vinge", {"ja": lambda: "JA", "nej": lambda: "NEJ"})
        self.assertEqual(self.fraga("no i don't want to box"), ["NEJ"])


# ---------- 4: ingen bekraftelsefraga nar stoppet redan ar bestamt ----------
class BoxRedan(Hjalp):
    def test_ingen_confirm_nar_boxen_redan_ar_bestamd(self):
        # 18:22:29: "yes want box" -> "Confirm, box this lap?" fast stoppet var bestamt
        self.starta()
        self.s.samtal.box_varv = self.s.samtal._varv()
        svar = self.fraga("yes want box", sakerhet=0.76)
        self.assertFalse(fran(svar, "fraga_box_bekrafta"), svar)
        self.assertTrue(fran(svar, "svar_box_redan"), svar)
        self.assertIsNone(self.s.samtal.fraga)


# ---------- 5: vingfragan foljde med till nasta session ----------
VINGE = "front right wing"


class VingfragaNySession(Hjalp):
    def test_ingen_vingfraga_direkt_i_ny_session(self):
        # 18:22:51: "Shall we change the front wing?" i sekunden efter sessionsbytet
        # (omstart av racet, hel bil). Forsta skadepaketet i en session ar ingen ny skada.
        self.starta(varv=1, varv_totalt=5, delar={VINGE: 0})
        self.s.kor(1, prata=False, uid=555, varv=1, delar={VINGE: 59})
        texter = self.hort(8, uid=555, varv=1, delar={VINGE: 59})
        self.assertFalse(fran(texter, "fraga_vinge"), texter)

    def test_ny_skada_i_sessionen_ger_fortfarande_fragan(self):
        self.starta(varv=2, varv_totalt=20, delar={VINGE: 0})
        texter = self.hort(1, delar={VINGE: 51}) + self.hort(30)
        self.assertTrue(nagonstans(texter, "fraga_vinge"), texter)


# ---------- 7: sista varvet, ett besked i taget ----------
class SistaVarvet(Hjalp):
    def koder(self, anrop):
        return [c.args[0] for c in anrop.call_args_list]

    def test_andrat_besked_efter_nice_and_tidy(self):
        # 18:31:41 "This is the last lap. Nice and tidy." och 3 s senare "Russell is within
        # reach. Empty the battery, go for it." som om det forsta aldrig sagts
        from unittest import mock
        self.starta(varv=5, varv_totalt=5, pos=5)
        p = self.s.plan
        p._tidy_tid = time.time() - 3
        e = p.energi
        e.linjen = [(3, 2.0e6), (4, 3.5e6)]
        self.s.t.ers_max = 4.0e6
        with mock.patch.object(self.s.t, "fram", return_value=(bil_pa_plats(4, 5), 0.8)), \
                mock.patch.object(self.s.t, "bak", return_value=None), \
                mock.patch.object(self.s.t, "varv_kvar", return_value=1), \
                mock.patch.object(p, "mall", return_value="x") as m:
            e._nara(time.time())
        self.assertEqual(self.koder(m), ["ers_attack_sista_andrat"])

    def test_pallen_utan_andra_empty_the_battery(self):
        # 18:31:44 och 18:31:51: "empty the battery" tva ganger pa 7 s
        from unittest import mock
        self.starta(varv=5, varv_totalt=5, pos=4, distans=2000)
        p = self.s.plan
        p.sista_sagt, p.attack_tid = True, time.time() - 7
        with mock.patch.object(self.s.rapp, "fram_info",
                               return_value={"idx": bil_pa_plats(3, 4), "gap": 1.2}), \
                mock.patch.object(self.s.t, "varv_kvar", return_value=1), \
                mock.patch.object(p, "mall", return_value="x") as m:
            p.fokus.tick(time.time())
        self.assertIn("sista_varvet_pall_igen", self.koder(m))


# ---------- 8: dacksvaret med fa varv kvar ----------
class DackSvar(Hjalp):
    def svar(self, lopp_kvar, dack_kvar):
        from unittest import mock
        self.starta(varv=54, varv_totalt=58, slitage=(13, 11, 10, 9), dackalder=4)
        self.s.t.jag().stopp = 1         # version av: stoppet ar gjort (annars "stopp kvar")
        r = self.s.rapp
        with mock.patch.object(r.h, "slitage_takt", return_value=3.0), \
                mock.patch.object(r, "dack_varv_kvar", return_value=dack_kvar), \
                mock.patch.object(self.s.t, "varv_kvar", return_value=lopp_kvar):
            return r.dack()

    def test_racker_till_mal_sags_i_ord(self):
        # 17:51:53: fyra siffror, "By our numbers" tva ganger och "21 laps left" med 5 kvar
        text = self.svar(5, 21)
        self.assertNotIn("percent a lap", text)
        self.assertEqual(text.lower().count("by our numbers"), 0, text)
        self.assertFalse(re.search(r"\b21\b", text), text)
        self.assertTrue(nagonstans([text], "svar_dack_racet_ut"), text)

    def test_aldrig_by_our_numbers_tva_ganger(self):
        for _ in range(20):
            text = self.svar(30, 12)
            self.assertLessEqual(text.lower().count("by our numbers"), 1, text)


# ---------- 9: fragan om en viss del ----------
class SkadaDel(Hjalp):
    def lage(self, **delar):
        self.starta()
        self.s.kor(1, prata=False, delar=delar)

    def test_vingen_hel_trots_motorskada(self):
        # 17:57:01: "damage the wing" -> bara motor och vaxellada
        from unittest import mock
        self.lage()
        with mock.patch.object(self.s.rapp, "_skador",
                               return_value={"front left wing": 0, "front right wing": 0,
                                             "rear wing": 0, "floor": 0, "diffuser": 0,
                                             "sidepod": 0, "engine": 12, "gearbox": 6}):
            svar = self.fraga("damage the wing")
        self.assertTrue(svar and nagonstans(svar, "svar_skada_del_ok"), svar)
        self.assertNotIn("engine", svar[0].lower())

    def test_vingen_skadad(self):
        from unittest import mock
        self.lage()
        with mock.patch.object(self.s.rapp, "_skador",
                               return_value={"front left wing": 25, "front right wing": 0,
                                             "rear wing": 0, "floor": 30, "diffuser": 0,
                                             "sidepod": 0, "engine": 12, "gearbox": 6}):
            svar = self.fraga("is the front wing damaged")
        self.assertIn("front left wing", svar[0].lower())
        self.assertNotIn("floor", svar[0].lower())

    def test_allmant_som_forut(self):
        from unittest import mock
        self.lage()
        with mock.patch.object(self.s.rapp, "_skador",
                               return_value={"front left wing": 0, "front right wing": 0,
                                             "rear wing": 0, "floor": 0, "diffuser": 0,
                                             "sidepod": 0, "engine": 12, "gearbox": 6}):
            svar = self.fraga("check the car for damage")
        self.assertIn("engine", svar[0].lower())


# ---------- 10: overtake tva ganger ----------
class OvertakeDubbelt(Hjalp):
    def test_andra_raden_upprepar_inte_overtake(self):
        # 18:25:06 "Overtake mode is enabled." och 18:25:08 "Overtake available on Antonelli."
        from unittest import mock
        self.starta(varv=2, varv_totalt=5)
        e, p = self.s.plan.energi, self.s.plan
        with mock.patch.object(self.s.t, "start_gjord", return_value=True):
            e.handelse("overtake_lage", True)
        self.s.radio.tom()
        self.k.fram(2)
        self.s.t.overtake = "available"
        with mock.patch.object(self.s.t, "fram", return_value=(bil_pa_plats(1, 4), 0.8)), \
                mock.patch.object(p, "startfas", return_value=False), \
                mock.patch.object(p, "_sista_biten", return_value=False):
            e._tillganglig()
        self.s.radio.tom()
        texter = self.s.radio.texter()
        self.assertTrue(fran(texter, "overtake_pa"), texter)
        self.assertEqual(len(texter), 2, texter)
        self.assertNotIn("overtake", texter[1].lower(), texter)


# ---------- 11: knapptryck som spelet skickar i pausen ----------
class KnappIPausen(Hjalp):
    def test_udp_knappen_ignoreras_i_pausen_under_racet(self):
        # 18:29:37-18:31:22: fem tryck under paus/flashback som du inte gjort
        from unittest import mock
        self.starta()
        m = self.s.motor
        m.ptt = mock.Mock()
        m.aktiv = False
        m._handelse("knappar", 0x00100000)
        m.ptt.udp_knappar.assert_called_with(0)

    def test_under_korning_som_forut(self):
        from unittest import mock
        self.starta()
        m = self.s.motor
        m.ptt = mock.Mock()
        m._handelse("knappar", 0x00100000)
        m.ptt.udp_knappar.assert_called_with(0x00100000)

    def test_efter_malgang_galler_knappen(self):
        # debrief i menyn efter racet (version at)
        from unittest import mock
        self.starta(resultat=3)
        m = self.s.motor
        m.ptt = mock.Mock()
        m.aktiv = False
        m._handelse("knappar", 0x00100000)
        m.ptt.udp_knappar.assert_called_with(0x00100000)


# ---------- 12: "flag that" bara ensamt, "I have to pit", "I can't drive this" ----------
class FlaggaOchBox(Hjalp):
    def test_kodordet_bara_ensamt(self):
        from samtal import tolka
        for t in ("flag that", "okay flag that", "flag that please", "flag it", "flagged"):
            self.assertEqual(tolka(t)[0], "markera", t)
        # 18:21:46: "I have to pit. This is... I can't drive this" -> "can flag this"
        for t in ("i have to pit this is can flag this", "can flag this",
                  "i don't want to flag that up"):
            self.assertNotEqual(tolka(t)[0], "markera", t)

    def test_i_have_to_pit_ar_box(self):
        from samtal import tolka, KOMMANDO_FRASER, normal
        for t in ("i have to pit", "i need to pit", "we have to pit"):
            self.assertEqual(tolka(t)[0], "box", t)
            self.assertIn(normal(t), KOMMANDO_FRASER, t)

    def test_i_cant_drive_this_i_race_fragar_om_box(self):
        self.starta(varv=2, varv_totalt=20)
        svar = self.fraga("i can't drive this car")
        self.assertTrue(svar and nagonstans(svar, "fraga_kan_inte_kora_race"), svar)
        svar = self.fraga("yes")
        self.assertIsNotNone(self.s.samtal.box_varv, svar)

    def test_i_cant_drive_this_i_time_trial_fragar_vad_bilen_gor(self):
        # 19:10:51 (time trial): "are rear the can pit this car" blev box
        self.starta(sessionstyp=18, varv=3, tt=(0, 0))
        svar = self.fraga("i can't drive this car")
        self.assertTrue(svar and nagonstans(svar, "fraga_kan_inte_kora_tt"), svar)
        self.assertIsNone(self.s.samtal.box_varv)


# ---------- 13: trafikvarningen ----------
class Trafik(Hjalp):
    def lage(self, avst):
        """avst: bil -> meter framfor dig (varvad). 80 m/s."""
        return dict(fart=288, distans=1000.0, andras_varv={b: 4 for b in avst},
                    andras_distans={b: 1000.0 + m for b, m in avst.items()})

    def test_ny_varvad_bil_strax_efter_en_varning(self):
        # 17:55:11 "Backmarker ahead, Alonso" och 17:55:29 "you didn't warn me about Hadjar":
        # den gemensamma pausen (45 s) stoppade varningen for nasta bil
        a, b = bil_pa_plats(20, 4), bil_pa_plats(21, 4)
        self.starta(**self.lage({a: 400}))
        texter = self.hort(2, **self.lage({a: 400}))
        self.assertTrue(fran(texter, "trafik_en"), texter)
        self.hort(15, prata=False, **self.lage({a: 2000}))
        texter = self.hort(3, **self.lage({a: 2000, b: 320}))
        namn = self.s.rapp.namn(b, "fram")
        self.assertTrue([t for t in texter if namn in t], texter)

    def test_varvad_bil_nara_utan_varning(self):
        a = bil_pa_plats(20, 4)
        self.starta(**self.lage({a: 100}))          # 1,25 s: under det gamla fonstret
        texter = self.hort(2, **self.lage({a: 100}))
        self.assertTrue(fran(texter, "trafik_nara"), texter)

    def test_klagomal_far_en_ursakt(self):
        self.starta()
        svar = self.fraga("you didn't warn me about hadjar")
        self.assertTrue(svar and nagonstans(svar, "svar_ursakt_varning"), svar)


# ---------- 14: "doesn't feel good" ar inte bra ----------
class Negation(Hjalp):
    def test_negation_fore_bra_ordet(self):
        # 19:11:02-19:11:14: tre ganger "Copy, good to hear"
        from samtal import Samtal
        for t in ("the car doesn't feels good", "mode doesn't good",
                  "no the car doesn't feels good", "the car is not good",
                  "it doesn't feel very good", "the car isn't okay"):
            self.assertEqual(Samtal._synpunkt(t), "dalig", t)
        for t in ("the car feels good", "it's okay", "not bad", "not too bad"):
            self.assertEqual(Samtal._synpunkt(t), "bra", t)

    def test_svar_pa_bilfragan(self):
        self.starta()
        svar = []
        self.s.samtal.vanta_svar("fraga_bil", {"bra": lambda: "BRA", "dalig": lambda: "DALIG"})
        self.assertEqual(self.fraga("it doesn't feel good"), ["DALIG"])

    def test_svaret_ar_inte_good_to_hear(self):
        self.starta(sessionstyp=18, varv=3, tt=(0, 0))
        svar = self.fraga("the car doesn't feels good")
        self.assertFalse(fran(svar, "svar_noterat_bra"), svar)


# ---------- 15: hjalp nar det gar trogt (time trial) ----------
BAKU = 20


def baku_m(verklig):
    """Banans riktiga meter (kurvor.json, ca 5993 m) -> testets bana pa 5000 m."""
    return verklig * 5000 / 5993


class Hjalplage(Hjalp):
    def tt(self, **kw):
        lage = dict(sessionstyp=18, bana=BAKU, varv=3, tt=(0, 0), distans=500.0)
        lage.update(kw)
        self.starta(**lage)
        self.f = self.s.plan.fokus

    def krasch(self, verklig_m, vad="krasch/spinn", kor=40):
        self.s.lage["distans"] = baku_m(verklig_m)
        self.s.kor(0.5, prata=False)
        self.f._handelse(time.time(), vad)
        return self.hort(kor)

    def test_samma_stalle_ger_tips_inte_skamt(self):
        # 18:54-19:15: krascher i slottet (T10-T12) sju ganger. Han sa "breathe" sex ganger,
        # skamtade och berommade, men sa aldrig var det gick fel.
        self.tt()
        alla = []
        for m in (2790, 2770, 2800):
            alla += self.krasch(m)
        self.assertTrue(self.f.kampar())
        self.assertTrue(nagonstans(alla, "kamp_samma_stalle"), alla)
        self.assertTrue(nagonstans(alla, "bantips_baku_slottet"), alla)
        self.assertLessEqual(len(fran(alla, "tt_lugn")), 1, alla)

    def test_inga_skamt_eller_berom_i_hjalplaget(self):
        self.tt()
        for m in (2790, 2770, 2800):
            self.krasch(m, kor=12)
        amnen = [k[2] for k in self.s.plan._kandidater()]
        self.assertNotIn("skamt", amnen)
        self.assertNotIn("uppmuntran", amnen)

    def test_lugn_hogst_en_gang_i_hjalplaget(self):
        self.tt()
        alla = []
        for m in (300, 1500, 2100, 4200, 3700, 360):
            alla += self.krasch(m, kor=60)
        self.assertLessEqual(len(fran(alla, "tt_lugn")), 1, alla)

    def test_rent_varv_avslutar_hjalplaget(self):
        self.tt()
        for m in (2790, 2770, 2800):
            self.krasch(m, kor=12)
        self.assertTrue(self.f.kampar())
        self.f.tt_varv({"nr": 3, "tid": 102.0, "ogiltig": False, "incident": False})
        self.assertFalse(self.f.kampar())

    def test_kurva_utan_tips_far_ett_allmant_rad(self):
        self.tt()
        alla = []
        for m in (360, 1500, 356):
            alla += self.krasch(m)
        self.assertTrue(nagonstans(alla, "kamp_tips_allman"), alla)

    def test_struket_varv_raknas_med_platsen(self):
        # brott 26 (track limits) vid slottets utgang -> tipset om vita linjen
        self.tt()
        alla = []
        for m in (2975, 2985, 2970):
            self.s.lage["distans"] = baku_m(m)
            self.s.kor(0.5, prata=False)
            self.f.struket(baku_m(m), 26)
            alla += self.hort(40)
        self.assertTrue(nagonstans(alla, "bantips_baku_vita_linjen"), alla)


# ---------- 16: fragan om vingen for grepp ----------
class VingFraga(Hjalp):
    def test_vinge_och_grepp_ar_en_setupfraga(self):
        # 19:03:37: "should i ... the wing ... setting ... grip" -> "No damage on our side."
        from samtal import tolka
        for t in ("should i is the wing is to get setting at a grip",
                  "should i add more wing", "more front wing for grip", "wing setting"):
            self.assertEqual(tolka(t)[0], "vinge_fraga", t)
        for t in ("damage the wing", "is the front wing damaged", "check the wing for damage"):
            self.assertEqual(tolka(t)[0], "skada", t)

    def test_svaret_ar_avvagningen(self):
        self.starta(sessionstyp=18, varv=3, tt=(0, 0), bana=BAKU)
        svar = self.fraga("should i add more wing")
        self.assertTrue(svar and nagonstans(svar, "svar_vinge_fraga"), svar)


# ---------- 17: time trial far inga racesvar ----------
class TidskorningSvar(Hjalp):
    def test_box_i_time_trial_ar_inget_kommando(self):
        # 19:10:51: "are rear the can pit this car" -> box (0.63) -> "Missed that, say again"
        self.starta(sessionstyp=18, varv=3, tt=(0, 0))
        svar = self.fraga("are rear the can pit this car", sakerhet=0.63)
        self.assertFalse(fran(svar, "svar_otydlig"), svar)
        self.assertIsNone(self.s.samtal.box_varv)

    def test_inga_racefragor_som_gissning(self):
        # 18:55:41: "Did you mean what's he on?" i time trial
        self.starta(sessionstyp=18, varv=3, tt=(0, 0))
        s = self.s.samtal
        for avsikt in ("rival_dack", "box_fraga", "pit_nar", "strategi", "ledare", "position"):
            self.assertFalse(s._passar(avsikt), avsikt)
        self.assertTrue(s._passar("dack"))


if __name__ == "__main__":
    unittest.main()
