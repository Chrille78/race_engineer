# Version aw: loggarna 2026-12-22 20:22 (race 58 och 5 varv, time trial i Baku), 2026-12-23 19:10
# (race 5 varv) och 19:32 (hel sprinthelg: traning, sprintkval, sprint, kval, race).
# Felen bekraftades med de har testerna mot version av innan de rattades.
import re
import time
import unittest
from unittest import mock

import paketbyggare as P
from historik import Historik
from tests.hjalp import BANK, JAG, bil_pa_plats, spelets_varv
from tests.test_logg_1030 import fran
from tests.test_logg_1101 import varv
from tests.test_mikrofon import falska_moduler
from tests.test_version_at import nagonstans
from tests.test_version_z import Hjalp

TT = dict(sessionstyp=18, bana=20, varv=3, tt=(0, 0), distans=500.0)


def pos_text(texter, sit):
    return [t for t in texter if any(t.startswith(r) for r in BANK.repliker[sit])]


# ---------- 1: en krasch raknas en gang ----------
class EnKrasch(Hjalp):
    def antal(self):
        return len(self.s.plan.fokus.kamp)

    def test_stilla_lange_ar_en_krasch(self):
        # 2026-12-22 21:01:50-21:02:04: "Turn 2 has caught you twice now" efter en krasch
        self.starta(**TT)
        self.s.kor(13, prata=False, ytor=(4, 4, 4, 4), fart=0)
        self.assertEqual(self.antal(), 1)
        self.assertEqual(len(self.s.plan.fokus.krascher), 1)

    def test_omstart_efter_lang_vantan_ar_samma_krasch(self):
        self.starta(**TT)
        self.s.kor(1, prata=False, ytor=(4, 4, 4, 4), fart=150)
        self.s.kor(20, prata=False, fart=0)
        self.s.plan.fokus.omstart()
        self.assertEqual(self.antal(), 1)

    def test_ny_krasch_efter_fart_raknas(self):
        self.starta(**TT)
        for _ in range(2):
            self.s.kor(1, prata=False, ytor=(4, 4, 4, 4), fart=150)
            self.s.kor(6, prata=False, fart=0)
            self.s.kor(20, prata=False, ytor=(0, 0, 0, 0), fart=220)
        self.assertEqual(self.antal(), 2)


# ---------- 2: vadret ----------
class Vader(Hjalp):
    def amnen(self):
        return [k[2] for k in self.s.plan._kandidater()]

    def test_inte_i_time_trial(self):
        self.starta(**TT)
        self.assertNotIn("vader", self.amnen())

    def test_inte_sol_och_moln_i_race(self):
        self.starta(prognos=((0, 0, 0), (10, 1, 0), (20, 2, 5)))
        self.assertNotIn("vader", self.amnen())

    def test_regn_sags_fortfarande(self):
        self.starta(prognos=((0, 0, 0), (10, 3, 60), (20, 3, 80)))
        self.assertIn("vader", self.amnen())

    def test_du_kan_fraga(self):
        self.starta(prognos=((0, 0, 0), (10, 1, 0), (20, 2, 5)))
        svar = self.fraga("how's the weather")
        self.assertTrue(svar and "clear skies" in svar[0].lower(), svar)


# ---------- 3: upprepningar per amne ----------
class PerAmne(unittest.TestCase):
    def test_samma_amne_med_olika_ord(self):
        import race_engineer
        radio = mock.Mock()
        radio.sagda = {"Currently clear skies.": 3, "Clear skies at the moment.": 2,
                       "Okay. Clear skies at the moment.": 1, "Right now it's clear skies.": 1,
                       "Clear skies out there at the moment.": 1, "Final lap.": 1}
        rader = race_engineer.upprepade_amnen(radio, BANK)
        self.assertTrue([r for r in rader if "8x svar_vader_nu" in r], rader)
        self.assertFalse([r for r in rader if "sista_varvet" in r], rader)


# ---------- 4: tag av varvade bilar ----------
class TagAvVarvade(Hjalp):
    def lage(self, avst):
        return dict(fart=288, distans=1000.0, andras_varv={b: 4 for b in avst},
                    andras_distans={b: 1000.0 + m for b, m in avst.items()})

    def test_taget_en_gang_sedan_bara_nara(self):
        a, b, c = (bil_pa_plats(p, 4) for p in (19, 20, 21))
        self.starta(**self.lage({a: 400, b: 900, c: 1400}))
        texter = self.hort(12, **self.lage({a: 400, b: 900, c: 1400}))
        self.assertEqual(len(fran(texter, "trafik_tag")), 1, texter)
        texter = self.hort(12, **self.lage({a: 100, b: 450, c: 900}))
        self.assertTrue(fran(texter, "trafik_nara"), texter)
        texter += self.hort(14, **self.lage({a: 1000, b: 440, c: 470}))
        self.assertFalse(fran(texter, "trafik_en") + fran(texter, "trafik_tva")
                         + fran(texter, "trafik_tag"), texter)

    def test_en_ensam_bil_som_forut(self):
        a = bil_pa_plats(20, 4)
        self.starta(**self.lage({a: 400}))
        self.assertTrue(fran(self.hort(3, **self.lage({a: 400})), "trafik_en"))

    def test_nytt_tag_nar_det_forra_ar_borta(self):
        a, b, c = (bil_pa_plats(p, 4) for p in (19, 20, 21))
        tag = self.lage({a: 400, b: 900, c: 1400})
        self.starta(**tag)
        self.hort(5, **tag)
        self.hort(12, **self.lage({a: 3000, b: 3100, c: 3200}))
        self.assertTrue(fran(self.hort(5, **tag), "trafik_tag"))


# ---------- 5: bastavarvet nar programmet kom in mitt i racet ----------
class BastaVarvet(Hjalp):
    def fyll(self, *par):
        self.s.h.varv = [varv(nr, tid) for nr, tid in par]

    def test_okant_forsta_del_namns_inte(self):
        # 2026-12-22 20:34:48: "Best lap a 1 30.0 on lap 54", bara varv 54-57 sedda
        self.starta(varv=57, varv_totalt=58)
        self.fyll((54, 90.0), (55, 91.0), (56, 91.2))
        self.s.t._spelar_varv = None
        self.assertIsNone(self.s.plan.berattelse._basta_varv())

    def test_spelets_lista_anvands(self):
        self.starta(varv=5, varv_totalt=20)
        self.fyll((4, 92.0),)
        self.s.t._spelar_varv = {1: (95000, True), 2: (89500, True), 3: (88000, False),
                                 4: (92000, True)}
        self.assertEqual(self.s.rapp.basta_racevarv(), (89.5, 2))

    def test_hela_racet_som_forut(self):
        self.starta(varv=5, varv_totalt=20)
        self.fyll((1, 95.0), (2, 91.0), (3, 90.5))
        self.assertEqual(self.s.rapp.basta_racevarv(), (90.5, 3))


# ---------- 6: trenden och andras depastopp ----------
class Trend(unittest.TestCase):
    def rad(self, nr, gap, stopp, pit=0):
        v = varv(nr, 90.0)
        v.update(bak=(7, gap), bak_stopp=(stopp, pit))
        return v

    def test_hans_stopp_ar_ingen_trend(self):
        # 2026-12-22 20:33:44: "Gap behind is growing, 5.8 seconds a lap"
        h = Historik()
        h.varv = [self.rad(1, 9.0, 1), self.rad(2, 9.2, 1), self.rad(3, 26.4, 2)]
        self.assertIsNone(h.gap_trend("bak", 7))

    def test_efter_stoppet_raknas_igen(self):
        h = Historik()
        h.varv = [self.rad(1, 9.0, 1), self.rad(2, 26.0, 2), self.rad(3, 26.5, 2),
                  self.rad(4, 27.0, 2)]
        self.assertAlmostEqual(h.gap_trend("bak", 7), 0.5)


class TrendTelemetri(Hjalp):
    def test_telemetrin_sparar_stoppen(self):
        i = bil_pa_plats(5, 4)
        self.starta(pos=4, andras_stopp={i: 2}, andras_pit={i: 1})
        self.assertEqual(self.s.t._varv_data(self.s.t.jag())["bak_stopp"], (2, 1))


# ---------- 7: "that lap" sent pa nasta varv ----------
class SentVarv(Hjalp):
    def amnen(self, distans, varv_nr=5):
        self.starta(distans=distans, varv=varv_nr)
        v = varv(varv_nr - 1, 95.0)
        v["incident"] = True
        self.s.h.varv = [v]
        return [k[2] for k in self.s.plan._kandidater()]

    def test_tidigt_ar_ok(self):
        self.assertIn("tempo", self.amnen(700.0))

    def test_sent_sags_inte(self):
        self.assertNotIn("tempo", self.amnen(3500.0))

    def test_inte_pa_sista_varvet(self):
        self.assertNotIn("tempo", self.amnen(700.0, 20))


# ---------- 8: inget berom for omkorning under gult ----------
class GultBerom(Hjalp):
    def kor_om(self, **kw):
        self.starta(pos=5, fia=0)
        self.s.kor(6, prata=False, pos=5)
        if kw:
            self.s.kor(1, prata=False, **kw)
        self.s.skicka(P.event("OVTK", self.s.st, self.s.frame,
                              bytes([JAG, bil_pa_plats(4, 5)]), JAG))
        return pos_text(self.hort(9, pos=4), "position_gained")

    def test_gult(self):
        self.assertEqual(self.kor_om(fia=3), [])

    def test_gront(self):
        self.assertTrue(self.kor_om())


# ---------- 9: helt tyst mikrofon ----------
class TystMick(Hjalp):
    def test_svaret(self):
        # 2026-12-22 20:33: micken var avstangd, tre "say again"
        self.starta()
        fore = len(self.s.radio.spelat)
        self.s.radio.ptt_tryck()
        self.k.fram(2)
        self.s.radio.ptt_slapp()
        self.s.motor.inkommande.put(("", 0.0, 2.0, 0, None, None, True))
        self.s.motor.lyssna_av()
        self.s.kor(6)
        texter = self.s.radio.texter()[fore:]
        self.assertTrue(fran(texter, "svar_mick_tyst"), texter)
        self.assertFalse(fran(texter, "svar_otydlig"), texter)


class Mick(unittest.TestCase):
    ENHETER = [{"name": n, "max_input_channels": k, "hostapi": 0, "default_samplerate": 44100.0}
               for n, k in (("Mikrofon (3- Logitech G533 Gami", 1), ("Hogtalare (Realtek)", 0),
                            ("Stereo Mix (Realtek(R) Audio)", 2),
                            ("Mikrofon (Realtek(R) Audio)", 2))]

    def lyssnare(self, mikrofon, ut=None):
        sd, vosk = falska_moduler(set())

        def query(enhet=None, typ=None):
            if enhet is None and typ is None:
                return self.ENHETER
            return self.ENHETER[0 if enhet is None else enhet]
        sd.query_devices = query
        ut = [] if ut is None else ut
        with mock.patch.dict("sys.modules", {"sounddevice": sd, "vosk": vosk}), \
                mock.patch("threading.Thread"), mock.patch("builtins.print") as p:
            from ptt import Lyssnare
            lyss = Lyssnare("modell", ["box"], mikrofon, True, lambda *a: ut.append(a),
                            lambda: None)
        self.utskrift = " ".join(str(c.args[0]) for c in p.call_args_list if c.args)
        return lyss, sd

    # ---------- 14: mikrofonen med namn ----------
    def test_namnet_valjer_ratt_mikrofon(self):
        # 2026-12-23: Windows hade bytt till headsetet G533. Inte heller "Stereo Mix (Realtek)"
        lyss, sd = self.lyssnare("Realtek")
        self.assertEqual(sd.forsok[0][0], 3)
        self.assertIn("Mikrofon (Realtek", self.utskrift)

    def test_okant_namn_varnar_och_tar_standard(self):
        lyss, sd = self.lyssnare("Yeti")
        self.assertIsNone(sd.forsok[0][0])
        self.assertIn("VARNING", self.utskrift)
        self.assertTrue(lyss.oppen)

    def test_nummer_och_standard_som_forut(self):
        self.assertIsNone(self.lyssnare(None)[1].forsok[0][0])
        self.assertIn("Windows standard", self.utskrift)
        self.assertEqual(self.lyssnare(3)[1].forsok[0][0], 3)

    def klar(self, ljud, ganger=1):
        ut = []
        lyss, _ = self.lyssnare(None, ut)
        lyss._sek = 2.0
        lyss.forstar = None
        with mock.patch("ptt.andra_forsok", return_value=None), \
                mock.patch("builtins.print") as p:
            for _ in range(ganger):
                lyss._ljuddata = [ljud]
                lyss._klar([])
        return ut, " ".join(str(c.args[0]) for c in p.call_args_list if c.args)

    def test_tyst_ljud_markeras(self):
        ut, rader = self.klar(b"\x00\x00" * 32000)
        self.assertEqual(ut[0][6:], (True,))
        self.assertIn("helt tyst", rader)

    def test_ljud_utan_ord_ar_inte_tyst(self):
        ut, rader = self.klar(b"\x00\x20" * 32000, 3)
        self.assertEqual(len(ut[0]), 6)
        self.assertIn("ratt mikrofon", rader)


# ---------- 10: inget forsvar mot stallkamraten efter "hold positions" ----------
class StallkamratBakom(Hjalp):
    def test_ingen_forsvarsrad(self):
        # 2026-12-23 19:17:24 "Hold positions, no fighting with Piastri", 19:19:07
        # "Piastri is quicker in sector 1. Protect the inside there."
        self.starta(bak_ms=600)
        p = self.s.plan
        for skydd in (False, True):
            with mock.patch.object(p.stallorder, "skyddad", return_value=skydd), \
                    mock.patch.object(p, "_forsvar", return_value="FORSVAR"):
                amnen = [k[2] for k in p._kandidater()]
            self.assertEqual("forsvar" in amnen, not skydd)

    def test_bak_utan_defend(self):
        self.starta(bak_ms=600)
        b = self.s.rapp.bak_info()
        b["skyddad"] = True
        text = self.s.rapp.bak(b, rutin=True)
        self.assertFalse(re.search(r"defend|cover", text, re.I), text)

    def test_batteri_och_overtake(self):
        for skydd in (False, True):
            with self.subTest(skydd=skydd):
                self.starta(bak_ms=600)
                p, e = self.s.plan, self.s.plan.energi
                e.nara = {"fram": (None, False), "bak": (None, False)}
                e.nara_sagt = {"fram": -1e9, "bak": -1e9}
                e.lagt_sagt = -1e9
                i = self.s.t.bak()[0]
                with mock.patch.object(p.stallorder, "skyddad", return_value=skydd), \
                        mock.patch.object(e, "_linjen_andel", return_value=0.9), \
                        mock.patch.object(p, "mall", return_value=True) as m:
                    e._nara(time.time())
                koder = [c.args[0] for c in m.call_args_list]
                self.assertEqual("ers_forsvar" in koder, not skydd, koder)
                e.bak_forra, e.forsvar_tid = (i, 0), -1e9
                self.s.t.bilar[i].overtake_aktiv = 1
                with mock.patch.object(p.stallorder, "skyddad", return_value=skydd), \
                        mock.patch.object(self.s.t, "farsk", return_value=True), \
                        mock.patch.object(e.radio, "sag", return_value=True) as sag:
                    e._forsvar(time.time())
                self.assertEqual(sag.called, not skydd)


# ---------- 11: tidiga uppvaxlingar ----------
class TidigVaxling(Hjalp):
    def koder(self, uppv):
        self.starta()
        f = self.s.plan.fokus
        f._korstil_varv = 3
        ks = dict(overlapp=0.0, overlapp_platser=[], uppv=uppv, rpm_max=13204, begr=0.0,
                  motor=110, tryck=[(23, 23, 21, 21)])
        with mock.patch.object(self.s.plan, "mall", return_value=True) as m:
            f._korstil_rad(None, ks, {"nr": 5})
        return [c.args[0] for c in m.call_args_list]

    def test_en_enda_racker_inte(self):
        # 2026-12-23 19:15:53: lagsta 3983 rpm, snittet 11688
        self.assertEqual(self.koder([12100] * 17 + [3983]), [])

    def test_manga_sags(self):
        self.assertEqual(self.koder([12100] * 10 + [9500] * 8), ["korstil_tidig"])


# ---------- 12: latt skada pa sista varvet ----------
class SkadaSistaVarvet(Hjalp):
    def skada(self, varv_nr, procent):
        self.starta(varv=varv_nr, varv_totalt=20)
        p = self.s.plan
        p._fb_tid = time.time() - 60
        self.s.t.ny_skada = ("front right wing", procent)
        with mock.patch.object(p.radio, "sag", return_value=True) as sag:
            p._sag_situation("damage")
        return sag.called

    def test_latt_skada(self):
        self.assertFalse(self.skada(20, 12))

    def test_stor_skada(self):
        self.assertTrue(self.skada(20, 60))

    def test_tidigare_varv(self):
        self.assertTrue(self.skada(18, 12))


# ---------- 13: ett berom at gangen ----------
class EttBerom(Hjalp):
    def test_rekordet_raknas(self):
        # 2026-12-23 19:21:18 "best ever race lap", 19:21:24 "Brilliant, that's the way to do it"
        from minne import Minne
        from tests.hjalp import I
        Minne(I.MINNE).spara_race(11, [93.4, 93.2, 93.9], pos=4, grid=9, varv_totalt=20)
        self.starta()
        p = self.s.plan
        p.minne._cache.clear()
        for nr, tid in ((2, 94.0), (3, 93.9), (4, 93.0)):
            self.s.h.lagg_till(varv(nr, tid))
        p.varv_klart(self.s.h.varv[-1])
        with mock.patch.object(p.radio, "sag", return_value=True) as sag:
            p._sag_situation("position_gained")
        self.assertFalse(sag.called)


# ---------- 15: slutet pa traning och kval ----------
class PassSlut(Hjalp):
    def slut(self, typ, pos, andra=3):
        self.starta(sessionstyp=typ, pos=pos, forarstatus=1)
        return self.hort(12, resultat=3, andras_resultat={i: andra for i in range(22)})

    def test_traning_ar_ingen_vinst(self):
        # 2026-12-23 19:57:58 "You've won it, Chris! P1! Get in there!" efter en traning
        texter = self.slut(1, 1)
        self.assertTrue(fran(texter, "traning_slut"), texter)
        for kod in ("malgang_vinst", "stallchef_vinst", "stallchef_pall"):
            self.assertFalse(fran(texter, kod), texter)

    def test_pole(self):
        texter = self.slut(9, 1)
        self.assertTrue(fran(texter, "kval_pole"), texter)
        self.assertFalse(fran(texter, "stallchef_vinst"), texter)

    def test_andra_kor_fortfarande(self):
        texter = self.slut(8, 1, andra=2)
        self.assertTrue(fran(texter, "kval_preliminart"), texter)
        self.assertFalse(fran(texter, "kval_pole"), texter)

    def test_q1(self):
        self.assertTrue(fran(self.slut(5, 1), "kval_del_slut"))

    def test_p11(self):
        self.assertTrue(fran(self.slut(14, 11), "kval_bak"))

    def test_flaggan_i_kval_ar_inte_malgang(self):
        self.starta(sessionstyp=8, pos=1, forarstatus=1)
        self.s.skicka(P.event("CHQF", self.s.st, self.s.frame, spelare=JAG))
        self.assertFalse(self.hort(6))

    def test_race_som_forut(self):
        texter = self.slut(15, 1)
        self.assertTrue(nagonstans(texter, "malgang_vinst"), texter)
        self.assertTrue(fran(texter, "stallchef_vinst"), texter)


# ---------- 16: omkorningar bara i race ----------
class OmkorningKval(Hjalp):
    def test_ingen_rad(self):
        # 2026-12-23 19:37:58 "He got you there" i traningen
        for typ in (1, 9):
            with self.subTest(typ=typ):
                self.starta(sessionstyp=typ, pos=5, forarstatus=1)
                self.s.kor(6, prata=False, pos=5)
                self.s.skicka(P.event("OVTK", self.s.st, self.s.frame,
                                      bytes([bil_pa_plats(6, 5), JAG]), JAG))
                texter = self.hort(9, pos=6)
                self.assertFalse(pos_text(texter, "position_lost"), texter)


# ---------- 17: utvarvet ar inte red mist ----------
class Utvarv(Hjalp):
    def fokus(self):
        self.starta(sessionstyp=1, varv=6, forarstatus=3, distans=1000.0)
        f = self.s.plan.fokus
        f.styr_hist = [20, 21, 20, 22]
        return f

    def test_vingla_pa_utvarvet(self):
        # 2026-12-23 19:47:12: "You're forcing it. Calm inputs, mate." pa utvarvet
        f = self.fokus()
        with mock.patch.object(f, "_red_mist_sag") as sag:
            self.s.t.styr_vandningar, self.s.t._styr_prov = 60, 500
            self.s.kor(1, prata=False, distans=4000.0, sektor=2)
            self.assertFalse(sag.called)

    def test_snabbvarvet_med_samma_nummer_borjar_om(self):
        f = self.fokus()
        self.s.kor(1, prata=False, distans=4000.0, sektor=2)
        self.s.t.styr_vandningar, self.s.t._styr_prov = 60, 500
        self.s.kor(1, prata=False, distans=50.0, sektor=0, forarstatus=1)
        self.assertLess(self.s.t.styr_vandningar, 5)
        with mock.patch.object(f, "_red_mist_sag") as sag:
            self.s.t.styr_vandningar = 60
            self.s.kor(1, prata=False, distans=4000.0, sektor=2, forarstatus=1)
            self.assertTrue(sag.called)         # pa snabbvarvet sags det som forut

    def test_utvarvet_ar_inte_med_i_snittet(self):
        f = self.fokus()
        self.s.kor(1, prata=False)
        self.s.t.styr_vandningar, self.s.t._styr_prov = 60, 500
        f.varv_klart({"nr": 6, "pit": False, "incident": False})
        self.assertEqual(f.styr_hist, [20, 21, 20, 22])


# ---------- 18: slickfragan pa slutet ----------
class SlicksSent(Hjalp):
    def fragat(self, varv_nr, vader=3):
        self.starta(varv=varv_nr, varv_totalt=20, vader=vader)
        with mock.patch.object(self.s.plan, "_vader_fraga") as f:
            self.s.kor(60, prata=False)
        return [c.args[0] for c in f.call_args_list]

    def test_tva_varv_kvar(self):
        # 2026-12-23 20:14:30: "How are the slicks feeling?" med drygt ett varv kvar
        self.assertEqual(self.fragat(19), [])

    def test_fler_varv_kvar(self):
        self.assertIn("slicks_lattregn", self.fragat(10))

    def test_kraftigt_regn_fragar_anda(self):
        self.assertIn("slicks_tungt", self.fragat(19, 4))


# ---------- 19: gul flagga ----------
class GulaVarianter(unittest.TestCase):
    def test_manga_varianter(self):
        gula = BANK.mallar["gul_flagga"]
        self.assertGreaterEqual(len(set(gula)), 10)
        self.assertTrue(all("yellow" in g.lower() for g in gula))


if __name__ == "__main__":
    unittest.main()
