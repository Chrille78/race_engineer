# Version aq: uttalet (flag that, uttalskontrollen) och loggarna 2026-11-28.
import re
import time
import unittest
from unittest import mock

from dack import balans_typ
from tests.hjalp import BANK, JAG
from tests.test_logg_1030 import fran
from tests.test_tavling import Basis
from tests.test_version_z import Hjalp

ALLA = [t for d in (BANK.mallar, BANK.repliker) for v in d.values() for t in v]


class Uttal(unittest.TestCase):
    def test_borttagna_fraser(self):
        for fras in ("Don't take any risks", "Get in!", "up one", "Hmm.", "in sight",
                     "seeing high tyre wear", "Mind the tyres, though", "nd that's a position",
                     "Bad luck there", "nderst" + "eer or overst"):
            self.assertFalse([t for t in ALLA if fras.lower() in t.lower()], fras)

    def test_fragan_fram_eller_bak_forstas(self):
        from samtal import SVAR_MONSTER
        m = dict(SVAR_MONSTER)
        self.assertTrue(m["under"].search("the front"))
        self.assertTrue(m["over"].search("the rear"))
        self.assertIn("Is it the front or the rear?", BANK.mallar["fraga_under_over"])

    def test_hogst_ett_berom_forst(self):
        ord_ = r"(lovely|mega|brilliant|great|superb|excellent|nice|good|yes|wow|fantastic)"
        dubbla = [t for t in ALLA if re.match(rf"^{ord_}[,!]\s+{ord_}\b", t, re.I)]
        self.assertFalse(dubbla, dubbla[:5])


class Bilfragan(Hjalp):
    def test_inte_pa_utvarvet(self):
        self.starta()
        p, jag = self.s.plan, self.s.t.jag()
        jag.forarstatus = 3                                  # utvarv (loggen 19:13:19)
        p._bilfraga = {"tid": time.time() - 60, "sektor": 0, "passerat": True, "svar": {}}
        with mock.patch.object(self.s.samtal, "stall_fraga", return_value=True) as sf, \
                mock.patch.object(p, "duell_nara", return_value=False):
            p._bilfraga_koll(time.time())
            self.assertFalse(sf.called)
            jag.forarstatus = 4
            p._bilfraga_koll(time.time())
            self.assertTrue(sf.called)


class Bromsbalans(unittest.TestCase):
    def test_framdacken_lasar(self):
        self.assertEqual(balans_typ("front tires are locking one on braking"), "lock_fram")
        self.assertEqual(balans_typ("the rears are locking"), "lock_bak")
        self.assertEqual(balans_typ("locking up"), "lock")


class Berattelse(Hjalp):
    def test_inte_samma_placeringar_tva_ganger(self):
        self.starta(pos=22, grid=3)
        b = self.s.plan.berattelse
        from tests.test_logg_1101 import varv
        self.s.h.varv = [dict(varv(1, 90.0), pos=22), dict(varv(2, 90.0), pos=22)]
        text = b.text()
        self.assertEqual(len(re.findall(r"P3\b.*?P22|P22\b.*?P3\b", text)), 1, text)
        self.assertTrue([m for m in BANK.mallar["berattelse_mal_ingen_vag"] if m in text], text)

    def test_bortspolad_kontakt_glomms(self):
        self.starta()
        b, t = self.s.plan.berattelse, self.s.t
        t.sessionstid = 40.0
        b.kontakt("Leclerc")
        t.sessionstid = 0.8                                  # flashback (loggen 19:29:35)
        self.s.plan.flashback()
        self.assertEqual(b.kontakter, [])


class Straffordning(Basis):
    def test_varningen_fore_straffet(self):
        self.starta(cc_varningar=2, varningar=2)
        self.sant(5, 27)
        self.sant(4, 21, tid=2)
        self.s.kor(0.3)
        self.s.kor(6, cc_varningar=3, varningar=3, straff_sek=2)
        t = self.texter()
        self.assertTrue(re.search(r"warning.*(penalty|seconds)", t, re.I), t)


class Punktering(Hjalp):
    def test_hundra_procent_ar_punktering(self):
        self.starta()
        d = self.s.plan.dack
        self.s.t.dackskada = [0, 0, 0, 0]
        with mock.patch.object(self.s.rapp, "_skador", return_value={"floor": 0}):
            d.skada_larm()
            self.s.t.dackskada = [0, 0, 0, 100]
            larm = d.skada_larm()
        self.assertEqual(larm[0], "dack_punktering")
        self.assertTrue(BANK.mallar["dack_punktering"])

    def test_skada_direkt_efter_flashback_kontrolleras_igen(self):
        self.starta()
        p = self.s.plan
        p._fb_tid = time.time()
        self.s.t.ny_skada = ("front left wing", 100)
        with mock.patch.object(p.b, "replik", return_value="SKADA") as rep:
            p._sag_situation("damage")
            self.assertFalse(rep.called)                     # gammal data? vanta
            self.s.t.skador = {"front left wing": 0}         # den var gammal
            with mock.patch.object(self.s.rapp, "_skador", return_value=self.s.t.skador):
                p._fb_tid = time.time() - 5
                p._dack_koll(time.time())
            self.assertFalse(rep.called)

    def test_verklig_skada_efter_flashback_sags(self):
        self.starta()
        p = self.s.plan
        p._fb_tid = time.time()
        self.s.t.ny_skada = ("front left wing", 100)
        p._sag_situation("damage")
        skador = {"front left wing": 100}
        with mock.patch.object(p, "_sag_situation") as ss, \
                mock.patch.object(self.s.rapp, "_skador", return_value=skador):
            p._fb_tid = time.time() - 5
            p._dack_koll(time.time())
        ss.assert_called_once()


class FraganEfterPaus(Hjalp):
    def test_avbruten_fraga_raknas_som_stalld(self):
        self.starta()
        s = self.s.samtal
        hord = []
        with mock.patch.object(s.radio, "sag", return_value=True) as sag:
            s.stall_fraga("fraga_vinge", {"ja": lambda: "JA", "nej": lambda: "NEJ"}, prio=2,
                          vid_hord=lambda: hord.append(1))
        text, efter = sag.call_args.args[0], sag.call_args.kwargs["efter"]
        s.radio.senaste = [text]                            # borjade spelas ...
        efter(False)                                        # ... men pausen avbrot
        self.assertEqual(hord, [1])
        self.assertIn("fraga_vinge", s._fragat)


if __name__ == "__main__":
    unittest.main()
