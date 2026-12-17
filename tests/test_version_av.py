# Version av: loggarna 2026-12-17 (race i 71 varv 19:08, race i Brasilien 19:39 och 20:28)
# och den oppna listan. Felen bekraftades med de har testerna mot version au innan de
# rattades.
import collections
import re
import time
import unittest
from unittest import mock

import paketbyggare as P
from replikbank import Replikbank, slut
from tests.hjalp import BANK, JAG, MAPP, bil_pa_plats
from tests.test_logg_1030 import fran
from tests.test_logg_1101 import varv
from tests.test_version_at import nagonstans
from tests.test_version_z import Hjalp

FONSTER = dict(pit_fonster=(12, 15, 9))
VINGE = "front right wing"


# ---------- 1: "Box, box" som svar satte inget stopp ----------
class BoxSvaret(Hjalp):
    def test_ja_i_fonstret_satter_stoppet(self):
        # 19:55:37 "should i box this lap" -> "Yep, this lap. Box, box." men inget stopp:
        # stallorder 8 s senare och du fick saga box tva ganger till
        self.starta(varv=15, distans=1000, **FONSTER)
        svar = self.fraga("should i box this lap", varv=15, distans=1000, **FONSTER)
        self.assertTrue(fran(svar, "svar_box_ja_planen"), svar)
        self.assertEqual(self.s.samtal.box_varv, 15)

    def test_nej_satter_inget(self):
        self.starta(varv=6, slitage=(20, 21, 19, 18), **FONSTER)
        self.fraga("should i box", varv=6, slitage=(20, 21, 19, 18), **FONSTER)
        self.assertIsNone(self.s.samtal.box_varv)

    def test_strategiraden_loggas_en_gang(self):
        # 19:55:13-19:56:05: "[strategi] varv 11: in (...)" ca 80 ganger
        self.starta(varv=12, distans=1500, **FONSTER)
        with mock.patch.object(self.s.samtal, "stall_fraga", return_value=False), \
                mock.patch("builtins.print") as p:
            self.s.kor(6, varv=12, distans=1500, **FONSTER)
        rader = [c.args[0] for c in p.call_args_list if c.args and "[strategi]" in str(c.args[0])]
        self.assertLessEqual(len(rader), 1, rader)


# ---------- 2: stallorder nar du boxar samma varv ----------
LAG = bil_pa_plats(5, 4)
TEAM = {JAG: 7, LAG: 7}


class StallorderBox(Hjalp):
    LAGE = dict(team=TEAM, dackalder=14, andras_dack={LAG: (17, 1)}, bak_ms=700,
                andras_fram_ms={bil_pa_plats(6, 4): 3000})

    def test_ingen_slapp_order_nar_boxen_ar_bestamd(self):
        # 19:55:45: "Piastri is on much newer tyres. Let him through" 8 s efter "Box, box"
        self.starta(**self.LAGE)
        self.s.samtal.box_varv = self.s.t.jag().varv
        texter = self.hort(3, **self.LAGE)
        self.assertFalse(fran(texter, "stall_slapp_dack"), texter)

    def test_annars_som_forut(self):
        self.starta(**self.LAGE)
        texter = self.hort(3, **self.LAGE)
        self.assertTrue(fran(texter, "stall_slapp_dack"), texter)


# ---------- 3: depafonstret efter malgangen ----------
class FonstretKapas(Hjalp):
    def test_senaste_varvet_fore_malet(self):
        # 19:49:00 och 19:55:23: "latest lap 22" i ett race pa 18 varv
        self.starta(varv=10, varv_totalt=18, pit_fonster=(11, 22, 9))
        self.assertEqual(self.s.t.pit_senast, 17)
        svar = self.fraga("when should i pit", varv=10, varv_totalt=18, pit_fonster=(11, 22, 9))
        self.assertTrue(svar and "22" not in svar[0], svar)

    def test_vanligt_fonster_orort(self):
        self.starta(varv=10, varv_totalt=20, **FONSTER)
        self.assertEqual(self.s.t.pit_senast, 15)


# ---------- 4: samma varvade bil om och om igen ----------
class Varvade(Hjalp):
    def lage(self, avst, varv_nr=5):
        return dict(fart=288, distans=1000.0, varv=varv_nr,
                    andras_varv={b: varv_nr - 1 for b in avst},
                    andras_distans={b: 1000.0 + m for b, m in avst.items()})

    def test_en_gang_per_bil_aven_over_flera_varv(self):
        # 19:16-19:21: Hulkenberg 5 ganger, Bortoleto 4 ganger, avstandet stod still pa 6 s
        a = bil_pa_plats(20, 4)
        self.starta(**self.lage({a: 400}))
        texter = []
        for nr in (5, 6, 7, 8):
            texter += self.hort(12, **self.lage({a: 400}, nr))
        self.assertEqual(len(fran(texter, "trafik_en")), 1, texter)

    def test_nara_far_en_egen_varning(self):
        a = bil_pa_plats(20, 4)
        self.starta(**self.lage({a: 400}))
        texter = self.hort(12, **self.lage({a: 400}))
        texter += self.hort(12, **self.lage({a: 100}))
        texter += self.hort(12, **self.lage({a: 100}, 6))
        self.assertEqual(len(fran(texter, "trafik_en")), 1, texter)
        self.assertEqual(len(fran(texter, "trafik_nara")), 1, texter)

    def test_ny_varning_efter_att_du_kort_forbi(self):
        a = bil_pa_plats(20, 4)
        self.starta(**self.lage({a: 400}))
        self.hort(12, **self.lage({a: 400}))
        self.hort(12, prata=False, **self.lage({a: 3000}))    # langt bort (forbi / borta)
        texter = self.hort(12, **self.lage({a: 400}, 6))
        self.assertEqual(len(fran(texter, "trafik_en")), 1, texter)


# ---------- 5: samma avslut ("Don't let him back.") tre ganger ----------
class Avslut(unittest.TestCase):
    def test_situationens_avslut_upprepas_inte(self):
        # 19:44:10, 19:57:51, 20:06:56: "... Don't let him back." tre ganger
        import os
        import random
        for seed in range(1, 9):
            with self.subTest(seed=seed):
                random.seed(seed)
                b = Replikbank(os.path.join(MAPP, "replikbank.xlsx"))
                valda = []
                andra = [s for s in b.repliker if s != "position_gained"]
                for _ in range(14):
                    valda.append(b.replik("position_gained"))
                    for s in random.sample(andra, 8):      # annat emellan, som i ett race
                        b.replik(s)
                c = collections.Counter(slut(r) for r in valda
                                        if len(re.split(r"(?<=[.!?])\s+", r.strip())) > 1)
                self.assertLessEqual(max(c.values()), 2, c)


# ---------- 6: skadan och "you okay" innan du hinner spola tillbaka ----------
def ar_skada(t):
    """Skaderepliken (effekten kan vara inskjuten fore en avslutande mening)."""
    return any(re.split(r"(?<=[.!?])\s+", r)[0] in t for r in BANK.repliker["damage"])


class VantaInnanSkada(Hjalp):
    def test_skadan_sags_inte_direkt(self):
        # Alla 8 skaderapporter (2026-12-17) foljdes av en flashback inom 2-4 s
        self.starta(varv=3, delar={VINGE: 0})
        texter = self.hort(2.5, delar={VINGE: 55})
        self.assertFalse([t for t in texter if ar_skada(t)], texter)
        texter = self.hort(8, delar={VINGE: 55})
        self.assertTrue([t for t in texter if ar_skada(t)],
                        texter)

    def test_paus_stryker_skadan_och_nasta_krasch_sags(self):
        self.starta(varv=3, delar={VINGE: 0})
        self.hort(1.5, delar={VINGE: 55})
        self.s.radio.satt_blockerad(True)              # paus -> flashback
        self.k.fram(3)
        self.s.t.sessionstid -= 20
        self.s.plan.flashback()
        self.s.radio.satt_blockerad(False)
        self.hort(12, delar={VINGE: 0})                # efter flashbacken: hel bil
        texter = self.hort(10, delar={VINGE: 55})      # samma krasch igen
        self.assertTrue([t for t in texter if ar_skada(t)],
                        texter)

    def test_egen_incident_vantar(self):
        p = self.s.plan
        self.starta()
        with mock.patch.object(self.s.radio, "sag", wraps=self.s.radio.sag) as sag, \
                mock.patch.object(self.s.t, "egen_incident", return_value=True):
            p._gul_beslut = time.time() - 1
            self.s.t.fia_flagga = 3
            p.egen_sagd = p.skada_tid = -1e9
            p.tavling.kontakt_sagd = -1e9
            p._gul_koll(time.time())
        anrop = [c for c in sag.call_args_list if fran([c.args[0]], "egen_incident")]
        self.assertTrue(anrop, sag.call_args_list)
        self.assertGreaterEqual(anrop[0].kwargs.get("fordrojning", 0), 2.5)


# ---------- 7: falsk versionsvarning ----------
class Versioner(unittest.TestCase):
    def test_bantips_raknas(self):
        # Varje start: "VARNING, gamla filer: bantips.py" (filen laddas forst vid behov)
        import sys
        import race_engineer
        sys.modules.pop("bantips", None)
        with mock.patch("builtins.print") as p:
            race_engineer.visa_versioner()
        text = " ".join(str(c.args[0]) for c in p.call_args_list)
        self.assertNotIn("bantips", text)


# ---------- 8: slitaget per varv mot dackens alder ----------
class SlitageTakt(Hjalp):
    def stint(self, fran_nr, till_nr, borjan, takt):
        for nr in range(fran_nr, till_nr + 1):
            self.s.h.lagg_till(dict(varv(nr, 68.0), slitage=borjan + takt * (nr - fran_nr),
                                    dackalder=nr))

    def test_kort_matning_som_inte_stammer_sags_inte(self):
        # 19:19:09: "Mediums, 44 laps old, 24 percent worn ... 2.6 percent wear per lap"
        self.starta(varv=70, varv_totalt=71, dackalder=44, slitage=(24, 20, 19, 18))
        self.stint(66, 69, 16.2, 2.6)
        svar = self.fraga("the tires", varv=70, varv_totalt=71, dackalder=44,
                          slitage=(24, 20, 19, 18))
        self.assertTrue(svar, svar)
        self.assertFalse(nagonstans(svar, "svar_dack_takt"), svar)

    def test_hel_stint_sags_som_forut(self):
        self.starta(varv=7, varv_totalt=30, dackalder=6, slitage=(12, 10, 9, 9))
        self.stint(1, 6, 0.0, 2.0)
        with mock.patch.object(self.s.rapp, "dack_varv_kvar", return_value=None):
            svar = self.fraga("the tires", varv=7, varv_totalt=30, dackalder=6,
                              slitage=(12, 10, 9, 9))
        self.assertTrue(nagonstans(svar, "svar_dack_takt"), svar)


# ---------- 9: "hold position" och sedan "attack" mot stallkamraten ----------
class HallOchAttack(Hjalp):
    def test_attack_i_kon_spelas_inte_efter_hall(self):
        # 20:58:58 "Hold position with Lindblad", 20:59:02 "You can attack Lindblad"
        fram = bil_pa_plats(4, 5)
        lage = dict(team={JAG: 7, fram: 7}, pos=5, fram_ms=800, varv=15, varv_totalt=18)
        self.starta(**lage)
        e, so = self.s.plan.energi, self.s.plan.stallorder
        with mock.patch.object(e, "_linjen_andel", return_value=0.9):
            e.nara = {"fram": (None, False), "bak": (None, False)}
            e._nara(time.time())
        self.assertTrue(any(fran([m.text], "ers_attack") for m in self.s.radio._ko),
                        [m.text for m in self.s.radio._ko])
        so.hall_sagt = True                          # ordern kom och spelades forst
        self.s.radio.tom()
        self.assertFalse(fran(self.s.radio.texter(), "ers_attack"), self.s.radio.texter())

    def test_dacktaktiken_attackerar_inte_stallkamraten(self):
        # 21:00:17: "Lindblad is on the hards, harder than ours. Use the grip now, attack early."
        fram = bil_pa_plats(4, 5)
        lage = dict(team={JAG: 7, fram: 7}, pos=5, fram_ms=800, dacktyp=17, dackalder=3,
                    andras_dack={fram: (18, 3)})
        self.starta(**lage)
        rv = self.s.plan.rivaler
        k = rv.kandidat()
        self.assertTrue(k and fran([k[2]], "rival_taktik_fram_hardare"), k)
        self.s.plan.stallorder.hall_sagt = True
        k = rv.kandidat()
        self.assertFalse(k and "rival_taktik_fram" in str(k[1]), k)


# ---------- 10: "Tyres will make the end" fore stoppet ----------
class DackenRackerMenStopp(Hjalp):
    def test_inte_fore_det_planerade_stoppet(self):
        # 20:50:04: "Tyres will make the end, no worries." ett varv efter "box next lap"
        lage = dict(varv=12, varv_totalt=18, pit_fonster=(11, 17, 9), slitage=(20, 19, 18, 18))
        self.starta(**lage)
        with mock.patch.object(self.s.rapp, "dack_varv_kvar", return_value=30):
            text = self.s.rapp.dack_rutin()
        self.assertFalse(fran([text or ""], "rutin_dack_racker"), text)

    def test_efter_stoppet_som_forut(self):
        lage = dict(varv=14, varv_totalt=18, pit_fonster=(11, 17, 9), slitage=(20, 19, 18, 18))
        self.starta(**lage)
        self.s.t.jag().stopp = 1
        with mock.patch.object(self.s.rapp, "dack_varv_kvar", return_value=30):
            text = self.s.rapp.dack_rutin()
        self.assertTrue(fran([text or ""], "rutin_dack_racker"), text)


# ---------- 11: malgangen och berattelsen i samma ton ----------
class Ton(Hjalp):
    def test_tva_platser_ner_ar_inte_good_points(self):
        # 21:05:58 "P8 at the flag, Chris. Good points today." och 7 s senare "Not our day."
        self.starta(pos=8, grid=6)
        text = self.s.rapp.malgang()
        self.assertFalse(fran([text], "malgang_poang"), text)
        self.assertTrue(fran([text], "malgang_poang_tapp"), text)

    def test_en_plats_ner_ar_lugnt_i_bada(self):
        self.starta(pos=8, grid=7)
        text = self.s.rapp.malgang()
        self.assertTrue(fran([text], "malgang_poang"), text)
        mal = self.s.plan.berattelse._mal(8, 7)
        self.assertFalse(fran([mal], "berattelse_mal_ner"), mal)
        self.assertTrue(fran([mal], "berattelse_mal_ner_lite"), mal)


# ---------- 12: hojdpunkten var andras depastopp ----------
class Hojdpunkt(Hjalp):
    def test_depavinster_ar_ingen_hojdpunkt(self):
        # 21:06:05: "The big gains came on lap 10, 3 places" (Verstappen, Hadjar, Colapinto
        # gick i depan)
        self.starta()
        b = self.s.plan.berattelse
        self.s.h.varv = [dict(varv(9, 70.0), pos=4), dict(varv(10, 70.0), pos=1)]
        self.s.t.sessionstid = 700.0
        b.depa_vinst(10, 3)
        self.assertIsNone(b._varv_vinst())

    def test_omkorningar_raknas_som_forut(self):
        self.starta()
        b = self.s.plan.berattelse
        self.s.h.varv = [dict(varv(9, 70.0), pos=6), dict(varv(10, 70.0), pos=3)]
        b.depa_vinst(10, 1)                            # en av tre var depa
        self.assertTrue(fran([b._varv_vinst() or ""], "berattelse_varv"))

    def test_radioplanen_raknar_depavinsten(self):
        self.starta(pos=5)
        self.s.kor(6, prata=False, pos=5)
        framfor = bil_pa_plats(4, 5)
        self.hort(8, pos=4, andras_pit={framfor: 1})
        jag = self.s.t.jag()
        self.assertEqual(sum(n for v, n, _ in self.s.plan.berattelse.depa_vinster
                             if v == jag.varv), 1)

    def test_flashback_stryker_depavinsten(self):
        self.starta()
        b, t = self.s.plan.berattelse, self.s.t
        t.sessionstid = 500.0
        b.depa_vinst(10, 2)
        t.sessionstid = 400.0
        self.s.plan.flashback()
        self.assertEqual(b.depa_vinster, [])


if __name__ == "__main__":
    unittest.main()
