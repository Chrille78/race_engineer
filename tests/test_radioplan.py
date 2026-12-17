# Radioplan: depapaminnelser, regelbunden radio, vader, handelser, flashback och sessionsbyte.
import unittest

from tests.hjalp import BANK, ar_malgang, JAG, P, SystemTest


def i_mall(text, kod):
    return text in BANK.mallar.get(kod, [])


class Depapaminnelse(SystemTest):
    def test_paminnelse_tappas_inte_nar_radion_ar_blockerad(self):
        self.starta(varv=5, distans=1000)
        s = self.s.samtal
        s.box_varv = 5
        self.s.radio.satt_blockerad(True)
        self.s.motor.aktiv = True               # tvinga en tick medan radion ar blockerad
        self.s.lage.update(distans=3200)
        self.s.plan._box_koll()
        self.assertFalse(s.box_paminnt)         # ingen paminnelse har hörts
        self.s.radio.satt_blockerad(False)
        self.s.kor(4, distans=3300)
        self.assertTrue(any(i_mall(t, "box_paminnelse") for t in self.s.radio.texter()))
        self.assertTrue(s.box_paminnt)

    def test_paminnelse_som_avbryts_av_ptt_kommer_igen(self):
        self.starta(varv=5, distans=1000)
        s = self.s.samtal
        s.box_varv = 5
        self.s.lage.update(distans=3200)
        self.s.plan._box_koll()                 # paminnelsen i kon
        self.s.radio.ptt_tryck(); self.s.radio.ptt_slapp()   # rensar kon
        self.s.radio.kor_aterkopplingar()
        self.assertFalse(s.box_paminnt)
        self.k.fram(3.5)
        self.s.kor(4, distans=3400)
        self.assertTrue(s.box_paminnt)

    def test_paminnelse_bara_en_gang(self):
        self.starta(varv=5, distans=1000)
        self.s.samtal.box_varv = 5
        self.s.kor(12, distans=3500)
        n = sum(i_mall(t, "box_paminnelse") for t in self.s.radio.texter())
        self.assertEqual(n, 1)

    def test_bekraftelse_sent_pa_varvet_racker_som_paminnelse(self):
        self.starta(varv=5, distans=3500, slitage=(60, 61, 59, 58))
        self.s.sag("box this lap")
        self.s.kor(6, distans=3550)
        texter = self.s.radio.texter()
        self.assertTrue(any(i_mall(t, "svar_box_ok") for t in texter))
        self.assertFalse(any(i_mall(t, "box_paminnelse") for t in texter))

    def test_missad_box(self):
        self.starta(varv=5, distans=4000)
        self.s.samtal.box_varv = 5
        self.s.samtal.box_paminnt = True
        self.s.kor(4, varv=6, distans=1200)
        self.assertIsNone(self.s.samtal.box_varv)
        self.assertTrue(any(i_mall(t, "box_missad") for t in self.s.radio.texter()))

    def test_bekraftelse_spelas_inte_om_boxen_redan_strukits(self):
        self.starta(varv=5, distans=1000, slitage=(60, 61, 59, 58))
        self.s.sag("box this lap")
        self.s.samtal.box_varv = None            # t.ex. missad/avbruten innan svaret hunnit
        self.s.kor(6)
        self.assertFalse(any(i_mall(t, "svar_box_ok") for t in self.s.radio.texter()))

    def test_depastopp_rensar_beslutet(self):
        self.starta(varv=5, distans=4000)
        self.s.samtal.box_varv = 5
        self.s.kor(1, pit=1)
        self.assertIsNone(self.s.samtal.box_varv)


class Depastopp(SystemTest):
    def test_tyst_i_depan_men_svarar_pa_fragor(self):
        self.starta(varv=8, pos=6)
        self.s.radio.sag("Gap to Russell is 1.2 seconds.", 3, amne="rutin")
        self.s.kor(0.5, pit=1)                         # in i depan: kon rensas
        self.s.kor(60, pit=2)                          # en lang stund i depan
        limiter = BANK.mallar["depa_in"] + [m.format(fart=80) for m in BANK.mallar["depa_in_fart"]]
        t = [x for x in self.s.radio.spelat if not x["fran_forare"] and x["text"] not in limiter]
        self.assertEqual(t, [], [x["text"] for x in t])    # bara limitern vid infarten
        self.s.sag("what's my position"); self.s.kor(5, pit=2)
        self.assertTrue([x for x in self.s.radio.spelat if x["fran_forare"]])

    def test_placering_efter_depastoppet(self):
        self.starta(varv=8, pos=6)
        self.s.kor(20, pit=2, pos=11)
        self.s.radio.spelat.clear()
        self.s.kor(8, pit=0, pos=11, bak_ms=900)
        t = self.s.radio.texter()
        self.assertTrue(any(x.startswith(m.format(pos=11)[:15]) for x in t
                            for m in BANK.mallar["depa_ut"]), t)
        self.assertTrue(any("behind" in x for x in t), t)       # nagon 0.9 s bakom

    def test_kritiskt_hors_aven_i_depan(self):
        self.starta(varv=8)
        self.s.kor(1, pit=2)
        self.ev("SCAR", bytes([1, 0])); self.s.kor(6, pit=2)
        self.assertTrue(any(x in BANK.repliker["safety_car"] for x in self.s.radio.texter()))

    def ev(self, kod, det=b""):
        self.s.skicka(P.event(kod, self.s.st, self.s.frame, det, JAG))


class RegelbundenRadio(SystemTest):
    def test_minst_en_gang_per_minut(self):
        self.starta()
        self.s.kor(300)
        starter = [x["start"] for x in self.s.radio.spelat]
        self.assertGreater(len(starter), 4)
        luckor = [b - a for a, b in zip(starter, starter[1:])]
        self.assertLessEqual(max(luckor), 60)

    def test_tyst_lage_respekteras(self):
        self.starta()
        self.s.sag("leave me alone")
        self.s.kor(5)
        self.s.radio.spelat.clear()
        self.s.kor(120)
        self.assertEqual([x for x in self.s.radio.spelat if x["prio"] >= 3], [])

    def test_ingen_radio_i_paus(self):
        self.starta()
        st = self.s.st
        self.s.radio.spelat.clear()
        for _ in range(400):                    # sessionstiden star still = paus
            self.s.st = st
            self.s.paketomgang()
            self.s.motor.tick(self.k())
            self.s.radio.steg()
            self.k.fram(0.25)
        self.assertFalse(self.s.motor.aktiv)
        self.assertEqual(self.s.radio.spelat, [])


class Vader(SystemTest):
    def test_latt_regn_fragar_om_grepp_inte_om_inters(self):
        self.starta(vader=3, dacktyp=17)
        self.s.kor(60)
        texter = self.s.radio.texter()
        self.assertTrue(any(i_mall(t, "fraga_regn_latt") for t in texter), texter)
        self.assertFalse(any(i_mall(t, "fraga_regn") for t in texter))
        self.s.sag("feels good")
        self.s.kor(5)
        self.assertIsNone(self.s.samtal.box_varv)

    def test_latt_regn_daligt_grepp_leder_till_inters(self):
        self.starta(vader=3, dacktyp=17)
        self.s.kor(60)
        self.s.sag("no grip"); self.s.kor(6)
        self.assertEqual(self.s.samtal.fraga["kod"], "fraga_regn")
        self.s.sag("yes"); self.s.kor(6)
        self.assertEqual(self.s.samtal.box_varv, 5)
        self.assertTrue(any(i_mall(t, "svar_box_inters") for t in self.s.radio.texter()))

    def test_kraftigt_regn_foreslar_inters(self):
        self.starta(vader=4, dacktyp=17)
        self.s.kor(20)
        self.assertTrue(any(i_mall(t, "fraga_regn") for t in self.s.radio.texter()))

    def test_storm_foreslar_wets(self):
        self.starta(vader=5, dacktyp=18)
        self.s.kor(20)
        self.assertTrue(any(i_mall(t, "fraga_storm") for t in self.s.radio.texter()))

    def test_upptorkning_bara_om_prognosen_ar_torr(self):
        self.starta(vader=1, dacktyp=7, prognos=((0, 1, 0), (5, 3, 60)))
        self.s.kor(120)
        self.assertFalse(any(i_mall(t, "fraga_torkar") for t in self.s.radio.texter()))
        self.s.kor(120, prognos=((0, 1, 0), (10, 1, 5), (20, 0, 0)))
        self.assertTrue(any(i_mall(t, "fraga_torkar") for t in self.s.radio.texter()))

    def test_vaderfraga_som_slangdes_stalls_igen(self):
        self.starta(vader=4, dacktyp=17)
        self.s.kor(9, prata=False)                  # fragan koas men hors inte
        self.s.radio.ptt_tryck(); self.s.radio.ptt_slapp()
        self.s.radio.kor_aterkopplingar()
        self.k.fram(3.5)
        self.s.kor(10)
        self.assertTrue(any(i_mall(t, "fraga_regn") for t in self.s.radio.texter()))

    def test_box_fraga_i_latt_regn_sager_att_det_beror_pa_greppet(self):
        self.starta(vader=3, dacktyp=17)
        self.s.sag("should we box"); self.s.kor(5)
        self.assertTrue(any(i_mall(t, "svar_box_fraga_lattregn") for t in self.s.radio.texter()))


class Handelser(SystemTest):
    def ev(self, kod, det=b""):
        self.s.skicka(P.event(kod, self.s.st, self.s.frame, det, JAG))

    def test_safety_car_vsc_rod_flagg(self):
        self.starta()
        self.ev("SCAR", bytes([1, 0])); self.s.kor(8)
        self.ev("SCAR", bytes([1, 1])); self.s.kor(8)
        self.ev("SCAR", bytes([2, 0])); self.s.kor(8)
        self.ev("SCAR", bytes([2, 1])); self.s.kor(8)
        self.ev("RDFL"); self.s.kor(8)
        t = self.s.radio.texter()
        self.assertTrue(any(x in BANK.repliker["safety_car"] for x in t))
        self.assertTrue(any(i_mall(x, "sc_in") for x in t))
        self.assertTrue(any(i_mall(x, "vsc") for x in t))
        self.assertTrue(any(i_mall(x, "vsc_slut") for x in t))
        self.assertTrue(any(x in BANK.repliker["red_flag"] for x in t))

    def test_flera_handelser_samtidigt_kritiskt_forst(self):
        self.starta()
        self.s.samtal.box_varv = None
        self.s.radio.sag("Routine update about the gap.", 3, amne="rutin")
        self.ev("OVTK", bytes([JAG, 2]))
        self.ev("FTLP", bytes([JAG]))
        self.ev("SCAR", bytes([1, 0]))
        self.ev("RDFL")
        self.s.kor(20)
        prior = [x["prio"] for x in self.s.radio.spelat]
        self.assertEqual(prior[:2], [1, 1])            # safety car OCH rod flagg forst
        t = self.s.radio.texter()
        self.assertTrue(any(x in BANK.repliker["red_flag"] for x in t[:2]))
        self.assertTrue(any(x in BANK.repliker["safety_car"] for x in t[:2]))

    def test_skada_fragar_och_vinge_leder_till_box(self):
        # Version ah: "how's the car" forst efter 30 s och en sektorgrans
        self.starta(bak_ms=2500)
        self.s.kor(1, delar={"front left wing": 0})
        self.s.kor(1, delar={"front left wing": 25})
        self.s.kor(12)
        self.assertIsNone(self.s.samtal.fraga, self.s.radio.texter())
        self.s.kor(32, sektor=1)      # version av: skadan sags 3,5 s senare (24 -> 32 s)
        s = self.s.samtal
        self.assertIsNotNone(s.fraga, self.s.radio.texter())
        self.assertEqual(s.fraga["kod"], "fraga_bil")
        self.s.sag("bad"); self.s.kor(6)
        self.assertEqual(s.fraga["kod"], "fraga_vinge")
        self.s.sag("yes please"); self.s.kor(6)
        self.assertEqual(s.box_varv, 5)

    def test_stor_vingskada_ger_en_fraga_om_vingen(self):
        self.starta()
        self.s.kor(1, delar={"front right wing": 0})
        self.s.kor(1, delar={"front right wing": 51})
        self.s.kor(18)      # version av: skaderepliken vantar 3,5 s (12 -> 18 s)
        s = self.s.samtal
        if s.fraga["kod"] == "fraga_bil":          # repliken fragade redan hur bilen kanns
            self.s.sag("bad"); self.s.kor(6)
        self.assertEqual(s.fraga["kod"], "fraga_vinge")
        fragor = [t for t in self.s.radio.texter()
                  if t in BANK.mallar["fraga_vinge"] or t in BANK.mallar["fraga_bil"]]
        self.assertLessEqual(len(fragor), 1)       # aldrig tva fragor i rad
        self.s.sag("yes"); self.s.kor(6)
        self.assertEqual(s.box_varv, 5)
        self.s.samtal.box_varv = None
        self.s.kor(120)                           # fragar inte igen for samma skada
        self.assertLessEqual(sum(t in BANK.mallar["fraga_vinge"]
                                 for t in self.s.radio.texter()), 1)

    def test_vingskada_utan_skadeanrop_fragar_anda(self):
        self.starta(delar={"front left wing": 40})  # skadan fanns redan (t.ex. efter flashback)
        self.s.kor(25)      # version au: inte de forsta 20 s av en session (omstart med gammal skada)
        self.assertEqual(self.s.samtal.fraga["kod"], "fraga_vinge")

    def test_box_fraga_sista_varvet(self):
        self.starta(varv=20, delar={"front left wing": 50})
        self.s.sag("should i box"); self.s.kor(5)
        self.assertTrue(any(i_mall(t, "svar_box_avrad_sista") for t in self.s.radio.texter()))

    def test_duell_ger_inte_en_replik_per_placeringsbyte(self):
        # Fran riktig korning: 8 placeringsrepliker i ett kort lopp
        self.starta(pos=10)
        for i, pos in enumerate([9, 10, 9, 10, 9]):
            self.ev("OVTK", bytes([JAG, 2]) if pos == 9 else bytes([2, JAG]))
            self.s.kor(6, pos=pos)
        t = self.s.radio.texter()
        n = sum(x in BANK.repliker["position_gained"] or x in BANK.repliker["position_lost"]
                for x in t)
        self.assertLessEqual(n, 2, t)

    def test_skadesvar_anvander_skadan_nar_du_svarar(self):
        # Repliken kom vid 10 % vingskada, vingen var 60 % nar du svarade "wing gone"
        self.starta()
        s = self.s.samtal
        self.s.lage.update(delar={"front left wing": 10})
        self.s.paketomgang()
        self.s.plan._fraga_skada(redan_fragat=True)
        self.s.kor(1, delar={"front left wing": 60})
        self.s.sag("wing gone"); self.s.kor(16)   # version av: skaderepliken vantar 3,5 s (6 -> 16 s)
        self.assertEqual(s.fraga["kod"], "fraga_vinge")

    def test_flaggan_ger_sista_varvet_och_malgangen_position(self):
        self.starta(varv=20, pos=4)
        self.ev("CHQF"); self.s.kor(6)
        self.assertTrue(any(i_mall(t, "sista_varvet") for t in self.s.radio.texter()))
        self.assertFalse(any(i_mall(t, "malgang") for t in self.s.radio.texter()))
        self.s.kor(6, resultat=3, fart=0)
        mal = [t for t in self.s.radio.texter() if ar_malgang(t, 4)]
        self.assertTrue(mal, self.s.radio.texter())


class Malgang(SystemTest):
    def test_malgangen_sags_aven_om_sessionen_slutar_direkt(self):
        self.starta(varv=5, varv_totalt=5, pos=4, distans=4900)
        self.s.skicka(P.event("CHQF", self.s.st, self.s.frame, b"", JAG))
        self.s.radio.tom(); self.s.radio.spelat.clear()
        self.s.kor(0.25, prata=False, distans=30)             # over mallinjen
        self.s.kor(0.25, prata=False, uid=999, varv=1, distans=0)   # ny session direkt
        for _ in range(8):                                    # paus/meny, radion blockerad
            self.s.motor.tick(self.k()); self.s.radio.steg(); self.k.fram(0.25)
        self.assertTrue(any(ar_malgang(t, 4) for t in self.s.radio.texter()),
                        self.s.radio.texter())


class FlashbackOchSession(SystemTest):
    def test_flashback_rensar_ko_fragor_och_senare_beslut(self):
        self.starta(varv=5, slitage=(60, 60, 60, 60))
        s = self.s.samtal
        fore = self.s.st
        self.s.kor(2)
        self.s.sag("box anyway")
        s.vanta_svar("fraga_dack", {"bra": lambda: "x"})
        self.s.radio.sag("Old routine message.", 3)
        self.assertIsNotNone(s.box_varv)
        self.s.skicka(P.flashback(self.s.st, self.s.frame, fore - 1, JAG))
        self.s.radio.kor_aterkopplingar()
        self.assertIsNone(s.box_varv)
        self.assertIsNone(s.fraga)
        self.assertEqual(self.s.radio._ko, [])
        self.assertTrue(all(b[3] <= fore - 1 for b in s.beslut))

    def test_flashback_behaller_beslut_fran_fore(self):
        self.starta(varv=5, slitage=(60, 60, 60, 60))
        self.s.sag("box anyway"); self.s.kor(4)
        self.s.skicka(P.flashback(self.s.st, self.s.frame, self.s.st - 0.5, JAG))
        self.assertEqual(self.s.samtal.box_varv, 5)

    def test_flashback_over_mallinjen_tar_bort_varv(self):
        self.starta(varv=5)
        for v in (6, 7):
            self.s.kor(1, varv=v)
        self.assertEqual([x["nr"] for x in self.s.h.varv], [5, 6])
        self.s.kor(1, varv=6)
        self.assertEqual([x["nr"] for x in self.s.h.varv], [5])

    def test_sen_aterkoppling_efter_flashback_registrerar_ingen_gammal_fraga(self):
        self.starta()
        s = self.s.samtal
        s.stall_fraga("fraga_box", {"ja": s.planera_box})
        s.flashback(self.s.st)                 # fragan ligger kvar i radions ko
        self.s.kor(6)
        self.assertIsNone(s.fraga)

    def test_sessionsbyte_nollstaller_allt(self):
        self.starta(varv=5)
        self.s.kor(2, varv=6)
        self.s.samtal.box_varv = 6
        self.s.radio.sag("Old session info.", 3)
        self.s.kor(0.5, prata=False, uid=999, varv=1)
        self.assertEqual(self.s.h.varv, [])
        self.assertIsNone(self.s.samtal.box_varv)
        self.assertNotIn("Old session info.", self.s.radio.texter())

    def test_ssta_utan_nytt_id(self):
        self.starta(varv=5)
        self.s.kor(1, varv=6)
        self.s.skicka(P.event("SSTA", self.s.st, self.s.frame, b"", JAG))
        self.assertEqual(self.s.h.varv, [])
        self.s.kor(1, varv=1)
        self.assertEqual(self.s.t.hamta_handelser(), [])   # ingen falsk "tillbaka"


if __name__ == "__main__":
    unittest.main()
