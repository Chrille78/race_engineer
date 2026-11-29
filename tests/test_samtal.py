# Alla rostkommandon, svarsfunktioner och fragor till foraren.
import unittest

from samtal import FRASER, KVITTENS, MONSTER, SVAR_MONSTER, normal, tolka
from tests.hjalp import BANK, SystemTest

FORVANTAT = {   # fras -> avsikt (alla fraser i FRASER som ar fragor/kommandon)
    "how are my tires": "dack", "tire wear": "dack", "what's the gap ahead": "fram",
    "gap to the car in front": "fram", "who's in front": "fram", "who's behind me": "bak",
    "gap behind": "bak", "what's the gap behind": "bak", "what's my position": "position",
    "where am i": "position", "how's my pace": "tempo", "what was my last lap": "tempo",
    "how am i doing": "tempo", "what's the weather forecast": "vader", "is rain coming": "vader",
    "when should we pit": "pit_nar", "pit window": "pit_nar", "should we box this lap": "box_fraga",
    "should i box": "box_fraga", "can we make it to the end": "klara_slut",
    "will the tires last": "klara_slut", "how's the fuel": "bransle", "what's our strategy": "strategi",
    "what's the plan": "strategi", "let's switch to plan b": "plan_byt", "plan c": "plan_byt",
    "box this lap": "box", "box box": "box", "i want to pit now": "box", "box anyway": "box_anyway",
    "do it anyway": "box_anyway", "cancel the box": "box_avbryt", "stay out": "box_avbryt",
    "no box": "box_avbryt", "leave me alone": "tyst", "be quiet": "tyst", "talk to me": "prata",
    "you can talk again": "prata", "radio check": "radio_check", "can you hear me": "radio_check",
    "how's the track": "bana", "track conditions": "bana", "what's the track temperature": "bana",
    "is the track wet": "bana", "how's the grip": "bana", "how many laps left": "varv_kvar",
    "laps to go": "varv_kvar", "gap to the leader": "ledare", "how's the car": "skada",
    "any damage": "skada",
}
SVARSORD = {"yes", "yeah", "yes please", "no", "negative", "no thanks", "good", "fine", "okay",
            "all good", "feels good", "not bad", "bad", "terrible", "not good", "they're gone",
            "no grip", "understeer", "oversteer", "the car feels good", "the car feels bad"}


class Tolkning(SystemTest):
    def test_forvantade_avsikter(self):
        for fras, avsikt in FORVANTAT.items():
            self.assertEqual(tolka(fras)[0], avsikt, fras)

    def test_varje_fras_ar_ett_kommando_eller_svar(self):
        for fras in FRASER:
            avsikt = tolka(fras)[0]
            svar = any(m.search(fras) for _, m in SVAR_MONSTER)
            self.assertTrue(avsikt or svar or fras in SVARSORD or normal(fras) in KVITTENS,
                            f"'{fras}' leder ingenstans")

    def test_varje_avsikt_har_en_metod_och_en_fras(self):
        for namn, _ in MONSTER:
            self.assertTrue(hasattr(self.s.samtal, "_" + namn), namn)
            self.assertTrue(any(tolka(f)[0] == namn for f in FRASER), f"ingen fras for {namn}")


class Svar(SystemTest):
    def fraga(self, text, **kw):
        self.s.radio.spelat.clear()
        self.s.sag(text, **kw)
        self.s.kor(6)
        return [x["text"] for x in self.s.radio.spelat if x["fran_forare"]]

    def test_alla_fraser_ger_exakt_ett_svar_utan_fel(self):
        self.starta()
        fel = []
        for fras in FRASER:
            self.s.samtal.nollstall()
            svar = self.fraga(fras)
            vantat = 0 if normal(fras) in KVITTENS else 1
            if len(svar) != vantat:
                fel.append((fras, svar))
        self.assertEqual(fel, [])

    def test_svaret_kommer_efter_en_naturlig_paus(self):
        self.starta()
        self.s.radio.spelat.clear()
        self.s.sag("radio check")
        slapp = self.k()
        self.s.kor(5)
        svar = [x for x in self.s.radio.spelat if x["fran_forare"]][0]
        paus = svar["start"] - slapp
        # version am: kortare paus (0,5-1 s), radio check tog 2,7 s
        self.assertGreaterEqual(paus, 0.5 + self.s.radio.syntes_tid - 0.01)
        self.assertLessEqual(paus, 1.0 + self.s.radio.syntes_tid + 0.3)

    def test_bana_med_riktiga_varden(self):
        self.starta(bantemp=34, lufttemp=21, vader=1)
        svar = self.fraga("what's the track temperature")[0]
        self.assertIn("34", svar); self.assertIn("21", svar)
        self.assertIn("light cloud", svar.lower())

    def test_dack_utan_kand_alder_sager_inte_noll_varv(self):
        self.starta()
        self.s.t.dackalder = None
        svar = self.fraga("how are my tires")[0]
        self.assertNotIn("laps old", svar)
        self.assertNotIn(" 0 ", svar)

    def test_dack_ny_uppsattning_ar_noll_varv(self):
        self.starta(dackalder=0)
        svar = self.fraga("how are my tires")[0]
        self.assertTrue(any(svar.startswith(m.format(dack="medium", slitage=21)[:10])
                            for m in BANK.mallar["svar_dack_nya"]), svar)

    def test_gammal_data_ger_inget_pahittat(self):
        self.starta()
        self.k.fram(15)                       # inga paket pa 15 s
        svar = self.fraga("how are my tires")[0]
        self.assertIn(svar, BANK.mallar["svar_ingen_data"])

    def test_okant_avstand_ar_inte_ett_matt_avstand(self):
        self.starta(fram_ms=0)
        svar = self.fraga("what's the gap ahead")[0]
        self.assertIn(svar, BANK.mallar["svar_ingen_data"])

    def test_osaker_igenkanning_ber_om_upprepning(self):
        self.starta()
        svar = self.fraga("box this lap", sakerhet=0.4)[0]
        self.assertIn(svar, BANK.mallar["svar_otydlig"])

    def test_box_kraver_sakert_kommando(self):
        self.starta()
        svar = self.fraga("box this lap", sakerhet=0.62)[0]       # ok for fragor, inte for box
        self.assertIn(svar, BANK.mallar["svar_otydlig"])
        self.assertIsNone(self.s.samtal.box_varv)
        svar = self.fraga("box this lap", okanda=2)[0]             # okanda ord i meningen
        self.assertIsNone(self.s.samtal.box_varv)
        svar = self.fraga("box anyway")[0]
        self.assertIsNotNone(self.s.samtal.box_varv)

    def test_brottstycke_med_box_boxar_inte(self):
        # Fran riktig korning: "time to box" kandes igen som "me to box" (0.79)
        self.starta()
        svar = self.fraga("me to box", sakerhet=0.79)[0]
        # version aj: en bekraftelsefraga i stallet for "say again", aldrig ett stopp direkt
        self.assertIn(svar, BANK.mallar["fraga_box_bekrafta"])
        self.assertIsNone(self.s.samtal.box_varv)
        self.s.samtal.fraga = None
        self.fraga("box lap")
        self.assertIsNone(self.s.samtal.box_varv)

    def test_brottstycke_ar_inte_ett_ja(self):
        self.starta()
        s = self.s.samtal
        s.vanta_svar("fraga_box", {"ja": s.planera_box, "nej": lambda: "x"})
        self.fraga("me to box")
        self.assertIsNone(s.box_varv)
        self.fraga("yes")
        self.assertEqual(s.box_varv, 5)

    def test_kvittens_utan_fraga_far_inget_svar(self):
        self.starta()
        self.assertEqual(self.fraga("okay"), [])
        self.assertEqual(self.fraga("copy that"), [])

    def test_fraser_fran_riktig_korning(self):
        for fras, avsikt in [("time to box", "box_fraga"), ("do you want me to box", "box_fraga"),
                             ("how's my window", "pit_nar"), ("check tires", "dack"),
                             ("check for damage", "skada")]:
            self.assertEqual(tolka(fras)[0], avsikt, fras)

    def test_box_fraga_med_skadad_framvinge(self):
        self.starta(slitage=(5, 5, 5, 5), delar={"front left wing": 30})
        svar = self.fraga("should i box")[0]
        self.assertIn(svar, [t.format(procent=30) for t in BANK.mallar["svar_box_fraga_vinge"]])

    def test_box_fraga_med_golvskada_sager_att_stopp_inte_hjalper(self):
        self.starta(slitage=(6, 6, 6, 6), delar={"floor": 25})
        svar = self.fraga("should i box for the for damage")[0]
        self.assertIn(svar.lower(), [t.format(**{"del": "floor", "procent": 25}).lower()
                                     for t in BANK.mallar["svar_box_fraga_ej_fixbar"]])

    def test_skada_namner_de_tva_varsta(self):
        self.starta(delar={"floor": 25, "front right wing": 12, "sidepod": 3})
        svar = self.fraga("check damage")[0]
        self.assertIn("25", svar); self.assertIn("12", svar); self.assertNotIn(" 3 ", svar)

    def test_synpunkt_utan_fraga_kvitteras(self):
        self.starta()
        svar = self.fraga("feels lap bad")[0]   # sedan 2026-11-01: fragar vad bilen gor
        self.assertIn(svar, BANK.mallar["fraga_vad"])

    def test_box_avrads_med_farska_dack_och_kan_tvingas(self):
        self.starta(slitage=(20, 21, 19, 18), pit_fonster=(0, 0, 0))   # utan fonster
        svar = self.fraga("box this lap")[0]
        self.assertIn("21", svar)                                  # avradan med riktigt varde
        self.assertIsNone(self.s.samtal.box_varv)
        self.fraga("box anyway")
        self.assertEqual(self.s.samtal.box_varv, 5)
        self.fraga("cancel the box")
        self.assertIsNone(self.s.samtal.box_varv)

    def test_plan_utan_val_paststar_inget(self):
        self.starta()
        svar = self.fraga("what's the plan")[0]
        self.assertNotRegex(svar, r"plan [ABC]")
        self.fraga("plan a")
        self.assertIn("plan A", self.fraga("what's the plan")[0])

    def test_fraga_blir_inte_svar(self):
        self.starta()
        s = self.s.samtal
        s.vanta_svar("fraga_dack", {"bra": lambda: "BRA", "dalig": lambda: "DALIG"})
        svar = self.fraga("are the tires okay")
        self.assertNotIn("BRA", svar)
        self.assertIsNotNone(s.fraga)                              # fragan star kvar
        self.assertEqual(self.fraga("not bad"), ["BRA"])


class RadioCheck(SystemTest):
    def svar(self):
        self.s.radio.spelat.clear()
        self.s.sag("radio check")
        self.s.kor(5, prata=True) if self.s.motor.aktiv else self._spela_utan_korning()
        return [x["text"] for x in self.s.radio.spelat if x["fran_forare"]][0]

    def _spela_utan_korning(self):
        for _ in range(30):
            self.s.motor.tick(self.k()); self.s.radio.steg()
            self.s.radio.kor_aterkopplingar(); self.k.fram(0.25)

    def test_i_menyn_fore_racet_pepp(self):
        from tests.test_logg_1030 import fran       # version al: ibland personlig
        t = self.svar()
        self.assertTrue(t in BANK.mallar["svar_radio_check_pepp"]
                        or fran([t], "svar_radio_check_bana") or fran([t], "svar_radio_check_regn")
                        or fran([t], "svar_radio_check_bana_minne"), t)   # ingen data alls

    def test_pa_griden_pepp(self):
        self.starta(varv=1, fart=0)
        self.s.t.lampor_ute = False
        self.s.lage.update(fart=0)
        from tests.test_logg_1030 import fran       # version al: ibland personlig
        t = self.svar()
        self.assertTrue(t in BANK.mallar["svar_radio_check_pepp"]
                        or fran([t], "svar_radio_check_bana") or fran([t], "svar_radio_check_regn")
                        or fran([t], "svar_radio_check_bana_minne"), t)

    def test_mitt_i_racet_lagesrapport(self):
        self.starta(varv=7, pos=5, fram_ms=1200)
        t = self.svar()
        self.assertTrue(any(t.startswith(m) for m in BANK.mallar["svar_radio_check"]), t)
        self.assertIn("P5", t); self.assertIn("7", t); self.assertIn("1.2", t)

    def test_i_traning_bara_bekraftelse(self):
        self.starta(sessionstyp=1)
        self.assertIn(self.svar(), BANK.mallar["svar_radio_check"])


class FragorTillForaren(SystemTest):
    def test_fragan_registreras_forst_nar_den_hörts(self):
        self.starta()
        s = self.s.samtal
        self.assertTrue(s.stall_fraga("fraga_box", {"ja": s.planera_box}))
        self.assertIsNone(s.fraga)                                 # bara i kon
        self.assertEqual(s.fraga_koad, "fraga_box")
        self.s.kor(6)
        self.assertIsNotNone(s.fraga)

    def test_fragan_som_aldrig_hördes_galler_inte(self):
        self.starta()
        s = self.s.samtal
        s.stall_fraga("fraga_box", {"ja": s.planera_box})
        self.s.radio.ptt_tryck()                                   # du borjar prata direkt
        self.s.radio.ptt_slapp()
        self.s.radio.kor_aterkopplingar()
        self.assertIsNone(s.fraga)
        self.assertIsNone(s.fraga_koad)
        self.s.motor.inkommande.put(("yes", 0.95, 1.0, 0))
        self.s.kor(5)
        self.assertIsNone(s.box_varv)                              # "yes" boxade inte

    def test_foljdfraga_galler_forst_nar_svaret_hörts(self):
        self.starta()
        s = self.s.samtal
        s.vanta_svar("fraga_dack", {"dalig": lambda: s.foljdfraga("fraga_box", {"ja": s.planera_box})})
        self.s.sag("they're gone")
        self.assertIsNone(s.fraga)
        self.s.kor(6)
        self.assertEqual(s.fraga["kod"], "fraga_box")
        self.s.sag("yes")
        self.assertEqual(s.box_varv, 5)

    def test_obesvarad_fraga_glöms_och_blockerar_inte_nya(self):
        self.starta()
        s = self.s.samtal
        s.vanta_svar("fraga_bil", {"bra": lambda: "x"})
        self.assertFalse(s.stall_fraga("fraga_box", {"ja": s.planera_box}))
        self.k.fram(31)
        self.assertTrue(s.stall_fraga("fraga_box", {"ja": s.planera_box}))

    def test_osakert_ja_boxar_inte(self):
        self.starta()
        s = self.s.samtal
        s.vanta_svar("fraga_box", {"ja": s.planera_box})
        self.s.sag("yes", sakerhet=0.6)
        self.assertIsNone(s.box_varv)
        self.assertIsNotNone(s.fraga)


if __name__ == "__main__":
    unittest.main()
