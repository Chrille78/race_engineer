# Fel fran loggen 2026-11-02 (version z i F1 25).
import time

import simulator as SIM
from samtal import tolka
from tests.hjalp import BANK, JAG, P, SystemTest, mock
from tests.test_logg_1030 import fran
from tests.test_version_z import Hjalp


class GenomgangAvbruten(SystemTest):
    def test_genomgangen_kommer_igen_efter_radio_check(self):
        # Loggen: "[start] genomgangen koas", du sa "radio check" (PTT) och sedan
        # "[start] hann inte sagas". Genomgangen kom aldrig.
        s, lopp = self.s, SIM.Lopp(forstart=60, formationsvarv=True)
        st, frame, krok, slappt, lgot = 0.0, 0, False, False, []
        while st < 90:
            fore = self.k(); frame += 1
            for p in lopp.paket(st, frame):
                if p[6] == 3 and p[29:33] == b"LGOT":
                    lgot.append(self.k())
                s.motor.paket(p)
            s.motor.tick(self.k())
            if s.plan._start_koad and not krok:
                krok = True
                s.radio.under_syntes.append(s.radio.ptt_tryck)   # du trycker PTT
            if s.radio.steg() is None:
                self.k.fram(0.05)
            s.radio.kor_aterkopplingar()
            if krok and not slappt and not s.plan._start_koad:
                slappt = True
                self.k.fram(1.3)
                s.radio.ptt_slapp()
                s.motor.inkommande.put(("radio check", 1.0, 1.3, 0))
            st += self.k() - fore
        self.assertTrue(slappt, "genomgangen blev aldrig avbruten i testet")
        start = lgot[1]
        fore = [x["text"] for x in s.radio.spelat if x["start"] < start and x["hel"]]
        self.assertTrue(s.plan.start_sagt, fore)
        self.assertTrue(any(any(m in t for m in BANK.mallar["start_mal_poang"]) for t in fore),
                        fore)


class Batteri(Hjalp):
    def test_deploy_mode_none_sags_inte(self):
        # Loggen: "4.0 megajoules in the battery. Deploy mode none. ..."
        self.starta(ers=dict(ers=4.0e6, ers_lage=0))
        svar = self.fraga("how's the battery")
        self.assertNotIn("none", svar[0].lower())
        self.assertIn("4.0", svar[0])


class OvertakeAvstangt(Hjalp):
    def test_spelets_overtake_galler_fore_gammal_ovdi(self):
        # Loggen: OVDI kom under en paus (21:19:02), sedan "You've got overtake" 21:20:34
        # utan ny OVEN. Svaret pa fragan hade da sagt "disabled by race control".
        self.starta(overtake=(0, 0, 0, {}))
        self.s.skicka(P.event("OVDI", self.s.st, 1, spelare=JAG))
        self.s.kor(2, overtake=(1, 0, 0, {}))
        svar = self.fraga("is overtake available")
        self.assertTrue(fran(svar, "svar_overtake_tillganglig"), svar)


class SnabbastOchPb(Hjalp):
    def test_inte_bade_fastest_lap_och_personbasta(self):
        # Loggen: "Fastest lap is yours." och 4 s senare "Personal best, 1 33.2."
        from tests.test_logg_1101 import varv
        self.starta()
        for nr, tid in ((2, 94.0), (3, 93.9), (4, 94.2)):
            self.s.h.lagg_till(varv(nr, tid))
        self.s.plan.situation("fastest_lap")
        v = varv(5, 93.2)
        self.s.h.lagg_till(v)
        self.s.plan.varv_klart(v)
        texter = self.hort(8)
        self.assertEqual(len([t for t in texter if t in BANK.repliker.get("fastest_lap", [])
                              or fran([t], "nytt_basta")]), 1, texter)


class TrackLimits(Hjalp):
    def test_tva_varningar_samtidigt_en_rad(self):
        # Loggen: tva PENA (typ 5, brott 27) i samma sekund ->
        # "Careful with the track limits, warning number 1. Track limits. That's warning number 2."
        self.starta()
        for n in (1, 2):
            self.s.skicka(P.straff(self.s.st, n, 5, 27, JAG, spelare=JAG))
        texter = self.hort(0.25, cc_varningar=1) + self.hort(5, cc_varningar=2)
        tl = [t for t in texter if "warning" in t.lower()]
        self.assertEqual(len(tl), 1, texter)
        self.assertIn("2", tl[0])
        self.assertNotIn("1", tl[0].replace("2", ""))


class Vingskada(Hjalp):
    def test_hundra_procent_ar_inte_some_understeer(self):
        # Loggen: "Front left wing at 100 percent. You'll probably feel some understeer."
        from dack import skada_effekt
        stor = skada_effekt(BANK, "front left wing", 100)
        self.assertIn(stor, BANK.mallar["skada_effekt_framvinge_stor"])
        self.assertIn(skada_effekt(BANK, "front left wing", 25), BANK.mallar["skada_effekt_framvinge"])


class Fraser(Hjalp):
    def test_bilen_ok_hittills_ar_bra(self):
        # 19:07:38: "cars ok so far" horde small som "tires are the car" (fraserna saknades)
        from samtal import FRASER, SVAR_MONSTER
        for f in ("the car's okay so far", "car's okay so far", "so far so good", "the car is fine"):
            self.assertIn(f, FRASER)
        self.starta()
        self.s.samtal.vanta_svar("fraga_bil", {"bra": lambda: "BRA", "dalig": lambda: "DALIG"})
        svar = self.fraga("the car's okay so far")
        self.assertEqual(svar, ["BRA"])

    def test_car_seems_fine_ar_svaret_bra(self):
        # 21:08:03 "Talk to me, how's the car?" -> du: "car seems fine right now"
        self.starta()
        self.s.samtal.vanta_svar("fraga_bil", {"bra": lambda: "BRA", "dalig": lambda: "DALIG"})
        self.assertEqual(self.fraga("car seems fine right now"), ["BRA"])

    def test_jag_tappade_ingen_placering(self):
        # 19:12:21: "i didn't lose a place" -> han svarar med placeringen enligt spelet
        self.assertEqual(tolka("i didn't lose a place")[0], "position")
        self.starta()
        svar = self.fraga("i didn't lose a place")
        self.assertTrue(svar and "4" in svar[0], svar)


class Modell(Hjalp):
    def test_lgraph_valjs_inte_automatiskt(self):
        # igenkanning_test.py 2026-11-02: lgraph horde "the" for "check damage"
        from ptt import MODELLER
        self.assertNotIn("vosk-model-en-us-0.22-lgraph", MODELLER)
