# Fas 2 steg 1: tavlingshandelser - straff, track limits, varningar och kollisioner.
# Avkodning enligt EA:s spec v1.2 (2026 Season Pack): PENA byte 33-39, COLL 33-35,
# DTSV/SGSV 33, LapData m_penalties .. m_numUnservedStopGoPens (19-23), m_pitStopShouldServePen (30).
import re
import unittest

from samtal import FRASER, tolka
from tests.hjalp import BANK, JAG, P, SystemTest, bil_pa_plats
from telemetri import LAP, Telemetri

META = re.compile(r"\b(menu|flashback|rewind|game|button|hud|settings?|retry|udp|mfd|assists?)\b",
                  re.I)
NYA_KODER = ("straff_tid", "straff_tid_utan_orsak", "straff_tid_utan_sek", "straff_tid_okand",
             "straff_tid_totalt", "straff_dt", "straff_dt_utan_orsak", "straff_sg",
             "straff_sg_utan_orsak", "straff_paminnelse", "straff_paminnelse_nu",
             "straff_avtjanat", "straff_dsq", "varning_banan", "varning_banan_utan_antal",
             "varning", "varning_utan_orsak", "varning_dsq", "varv_struket",
             "varv_struket_nasta", "varv_struket_forra", "rival_straff_tid",
             "rival_straff_tid_utan_sek", "rival_straff_dt", "rival_straff_sg", "kontakt",
             "kontakt_utan_namn", "kontakt_hard", "kontakt_hard_utan_namn", "svar_straff_tid",
             "svar_straff_dt", "svar_straff_sg", "svar_varningar_banan", "svar_varningar",
             "svar_straff_inga")


def ar(text, kod, **v):
    """True om text innehaller nagon variant av mallen kod med vardena v."""
    return any(m.format(**v).rstrip(".?") in text for m in BANK.mallar[kod])


def ar_nagon(text, kod):
    """True om text innehaller borjan av nagon variant av mallen (oberoende av varden)."""
    return any(m.split("{")[0].strip() and m.split("{")[0].strip() in text
               for m in BANK.mallar[kod])


# ---------------------------------------------------------------- Avkodning
class Avkodning(unittest.TestCase):
    def setUp(self):
        self.t = Telemetri()
        self.t.hantera(P.session(1.0, 1, JAG))

    def lap(self, st, **jag):
        bilar = [P.bil(pos=i + 1, varv=3, distans=100.0) for i in range(22)]
        bilar[JAG] = P.bil(pos=JAG + 1, varv=3, distans=100.0, **jag)
        self.t.hantera(P.lap(st, 1, bilar, JAG))

    def test_lapdata_straffalt_enligt_specen(self):
        # m_penalties .. m_numUnservedStopGoPens ar index 19-23, m_pitStopShouldServePen 30
        bilar = [None] * 24
        bilar[JAG] = P.bil(pos=4, straff_sek=10, varningar=3, cc_varningar=2, dt=1, sg=1, avtjana=1)
        d = P.lap(1.0, 1, bilar, JAG)
        f = LAP.unpack_from(d, 29 + JAG * LAP.size)
        self.assertEqual(f[19:24], (10, 3, 2, 1, 1))
        self.assertEqual(f[30], 1)
        self.t.hantera(d)
        b = self.t.jag()
        self.assertEqual((b.straff_sek, b.varningar, b.cc_varningar, b.dt, b.sg, b.avtjana),
                         (10, 3, 2, 1, 1, 1))

    def test_pena_avkodas_enligt_specen(self):
        d = P.straff(2.0, 2, typ=4, brott=7, bil=JAG, annan=5, tid=5, varv=3, platser=0,
                     spelare=JAG)
        self.assertEqual(d[29:33], b"PENA")
        self.assertEqual(list(d[33:40]), [4, 7, JAG, 5, 5, 3, 0])
        self.t.hantera(d)
        h = [x for x in self.t.hamta_handelser() if x[0] == "straff"]
        self.assertEqual(h, [("straff", {"typ": 4, "brott": 7, "bil": JAG, "annan": 5,
                                         "tid": 5, "varv": 3, "platser": 0,
                                         "distans": 0.0})])   # version ag: var pa varvet

    def test_pena_for_andra_bilar_skickas_ocksa(self):
        self.t.hantera(P.straff(2.0, 2, typ=0, brott=17, bil=9, spelare=JAG))
        h = [x for x in self.t.hamta_handelser() if x[0] == "straff"]
        self.assertEqual(h[0][1]["bil"], 9)

    def test_kollision_bara_nar_vi_ar_inblandade(self):
        self.t.hantera(P.kollision(2.0, 2, 5, JAG, 2, spelare=JAG))
        self.t.hantera(P.kollision(2.1, 3, 5, 6, 2, spelare=JAG))
        h = [x for x in self.t.hamta_handelser() if x[0] == "kollision"]
        self.assertEqual(h, [("kollision", {"annan": 5, "grad": 2})])

    def test_avtjanat_straff(self):
        self.t.hantera(P.event("DTSV", 2.0, 2, bytes([JAG]), JAG))
        self.t.hantera(P.event("SGSV", 2.0, 2, bytes([JAG]) + bytes(4), JAG))
        self.t.hantera(P.event("DTSV", 2.0, 2, bytes([7]), JAG))      # nagon annan
        h = [x for x in self.t.hamta_handelser() if x[0] == "straff_avtjanat"]
        self.assertEqual(h, [("straff_avtjanat", "dt"), ("straff_avtjanat", "sg")])

    def test_raknare_forsta_paketet_ger_ingen_handelse(self):
        self.lap(1.0, straff_sek=5, varningar=2)
        self.assertFalse([x for x in self.t.hamta_handelser() if x[0] == "straff_raknare"])

    def test_raknare_okning(self):
        self.lap(1.0)
        self.t.hamta_handelser()
        self.lap(1.1, straff_sek=5, cc_varningar=1, varningar=1)
        h = sorted((d["falt"], d["fran"], d["till"]) for typ, d in self.t.hamta_handelser()
                   if typ == "straff_raknare" and d["bil"] == JAG)
        self.assertEqual(h, [("cc_varningar", 0, 1), ("straff_sek", 0, 5), ("varningar", 0, 1)])

    def test_andra_bilars_straffsekunder(self):
        bilar = [P.bil(pos=i + 1, varv=3) for i in range(22)]
        self.t.hantera(P.lap(1.0, 1, bilar, JAG))
        self.t.hamta_handelser()
        bilar[9]["straff_sek"] = 5
        bilar[9]["varningar"] = 2                  # andras varningar foljs inte
        self.t.hantera(P.lap(1.1, 1, bilar, JAG))
        h = [d for typ, d in self.t.hamta_handelser() if typ == "straff_raknare"]
        self.assertEqual(h, [{"bil": 9, "falt": "straff_sek", "fran": 0, "till": 5}])

    def test_minskning_ger_ingen_handelse(self):
        self.lap(1.0, straff_sek=5)
        self.t.hamta_handelser()
        self.lap(1.1, straff_sek=0)
        self.assertFalse([x for x in self.t.hamta_handelser() if x[0] == "straff_raknare"])


# ---------------------------------------------------------------- Radion
class Basis(SystemTest):
    def sant(self, typ, brott, bil=JAG, **v):
        self.s.skicka(P.straff(self.s.st, self.s.frame, typ, brott, bil, spelare=JAG, **v))

    def texter(self):
        return " | ".join(self.s.radio.texter())


class Straff(Basis):
    def test_tidsstraff_med_sekunder_och_orsak(self):
        self.starta()
        self.sant(4, 4)                                   # small collision
        self.s.kor(0.5)
        self.s.kor(6, straff_sek=5)
        t = self.texter()
        self.assertTrue(ar(t, "straff_tid", sek=5, orsak="causing a collision"), t)

    def test_raknaren_fore_handelsen(self):
        self.starta()
        self.s.kor(0.5, straff_sek=5)
        self.sant(4, 17)                                  # pit lane speeding
        self.s.kor(6)
        t = self.texter()
        self.assertTrue(ar(t, "straff_tid", sek=5, orsak="speeding in the pit lane"), t)

    def test_totalt_nar_det_finns_tidigare_straff(self):
        self.starta(straff_sek=5)
        self.sant(4, 7)
        self.s.kor(0.5)
        self.s.kor(6, straff_sek=10)
        t = self.texter()
        self.assertTrue(ar(t, "straff_tid", sek=5, orsak="gaining an advantage off track"), t)
        self.assertTrue(ar(t, "straff_tid_totalt", totalt=10), t)

    def test_tidsstraff_utan_raknare_hittar_inte_pa_siffror(self):
        self.starta()
        self.sant(4, 4, tid=5)                            # specens 'time' anvands inte
        self.s.kor(6)
        t = self.texter()
        self.assertTrue(ar(t, "straff_tid_utan_sek", orsak="causing a collision"), t)
        self.assertFalse(re.search(r"\d", t), t)

    def test_okand_orsak(self):
        self.starta()
        self.sant(4, 200)
        self.s.kor(0.5)
        self.s.kor(6, straff_sek=3)
        t = self.texter()
        self.assertTrue(ar(t, "straff_tid_utan_orsak", sek=3), t)

    def test_drive_through_paminnelse_och_avtjanat(self):
        self.starta()
        self.sant(0, 11)                                  # ignoring blue flags
        self.s.kor(4, dt=1)
        self.assertTrue(ar(self.texter(), "straff_dt", orsak="ignoring blue flags"),
                        self.texter())
        self.s.radio.spelat.clear()
        self.s.kor(25)
        self.sant(3, 16)                                  # serve this lap
        self.s.kor(4)
        self.assertTrue(ar(self.texter(), "straff_paminnelse_nu", straff="drive-through"),
                        self.texter())
        self.s.radio.spelat.clear()
        self.s.kor(25)
        self.s.skicka(P.event("DTSV", self.s.st, self.s.frame, bytes([JAG]), JAG))
        self.s.kor(4, dt=0)
        self.assertTrue(any(m.format(straff="drive-through")[:1].upper()
                            + m.format(straff="drive-through")[1:] in self.texter()
                            for m in BANK.mallar["straff_avtjanat"]), self.texter())

    def test_paminnelse_inom_varv(self):
        self.starta(sg=1)
        self.sant(3, 15)
        self.s.kor(4)
        self.assertTrue(ar(self.texter(), "straff_paminnelse", straff="stop-go"), self.texter())

    def test_diskvalificerad(self):
        self.starta()
        self.sant(6, 20)
        self.s.kor(4)
        self.assertTrue(ar_nagon(self.texter(), "straff_dsq"), self.texter())

    def test_tva_straff_samtidigt_ger_ett_anrop(self):
        self.starta()
        self.sant(5, 11)
        self.sant(4, 4)
        self.s.kor(0.3)
        self.s.kor(6, straff_sek=5, varningar=1)
        stod = [x for x in self.s.radio.spelat if "collision" in x["text"]]
        self.assertEqual(len(stod), 1)
        self.assertIn("blue flags", stod[0]["text"])


class Varningar(Basis):
    def test_track_limits_med_antal(self):
        self.starta(cc_varningar=1, varningar=1)
        self.sant(5, 7)
        self.s.kor(0.3)
        self.s.kor(5, cc_varningar=2, varningar=2)
        self.assertTrue(ar(self.texter(), "varning_banan", n=2), self.texter())

    def test_track_limits_utan_antal(self):
        self.starta()
        self.sant(5, 27)
        self.s.kor(5)
        t = self.texter()
        self.assertTrue(ar_nagon(t, "varning_banan_utan_antal"), t)
        self.assertFalse(re.search(r"\d", t), t)

    def test_annan_varning_med_orsak(self):
        self.starta()
        self.sant(5, 12)
        self.s.kor(5, varningar=1)
        self.assertTrue(ar(self.texter(), "varning", orsak="ignoring yellow flags"), self.texter())

    def test_nara_diskvalificering(self):
        self.starta()
        self.sant(5, 22)
        self.s.kor(5)
        self.assertTrue(ar_nagon(self.texter(), "varning_dsq"), self.texter())

    def test_struket_varv_tyst_i_race(self):
        self.starta()
        for typ in (10, 11, 14):
            self.sant(typ, 26)
        self.s.kor(5)
        self.assertEqual(self.s.radio.spelat, [])

    def test_struket_varv_i_kval(self):
        # Version ah: sags med varvtiden vid mallinjen enligt spelets besked
        from tests.hjalp import spelets_varv
        self.starta(sessionstyp=8, varv_totalt=0, varv=5)
        self.sant(10, 26)
        self.s.kor(4)
        self.assertFalse(ar_nagon(self.texter(), "varv_struket"), self.texter())
        self.s.st += 90
        self.s.kor(1, varv=6, sista_ms=90500)
        spelets_varv(self.s, {5: (90500, False)})
        self.s.kor(6)
        self.assertIn("track limits", self.texter().lower())

    def test_spelmekanik_namns_aldrig(self):
        # Flashback, aterstallning till banan och "retry" ar spelets mekanik, inte racet.
        for sessionstyp in (15, 8):
            self.setUp()
            self.starta(sessionstyp=sessionstyp)
            for typ, brott in ((10, 31), (10, 32), (11, 31), (12, 0), (13, 0), (15, 0), (4, 51),
                               (2, 50), (5, 54)):
                self.sant(typ, brott)
            self.s.kor(5)
            self.assertEqual(self.s.radio.spelat, [], sessionstyp)
            self.tearDown()

    def test_inga_metaord_i_replikerna(self):
        for kod, texter in list(BANK.mallar.items()) + list(BANK.repliker.items()):
            for t in texter:
                self.assertIsNone(META.search(t), f"{kod}: {t}")

    def test_alla_nya_mallar_finns(self):
        for kod in NYA_KODER:
            self.assertTrue(BANK.mallar.get(kod), kod)


class Uppskjutet(Basis):
    def test_straff_under_starten_sags_efter_20_sekunder(self):
        self.starta()
        t = self.s.t
        t.lampor_ute, t.lampor_ute_tid = True, self.k()
        self.sant(4, 34)                                  # jump start
        self.s.kor(10, straff_sek=5)
        self.assertFalse(ar_nagon(self.texter(), "straff_tid"), self.texter())
        self.s.kor(20)
        st = [x for x in self.s.radio.spelat if "jump start" in x["text"]]
        self.assertEqual(len(st), 1, self.texter())
        self.assertIn("5 second", st[0]["text"])
        self.assertGreaterEqual(st[0]["start"], t.lampor_ute_tid + 20)

    def test_straff_i_depan_sags_efter_utfarten(self):
        self.starta()
        self.s.kor(1, pit=2)
        self.sant(4, 17)
        self.s.kor(8, pit=2, straff_sek=5)
        # i depan far bara depaanropen höras (limitern vid infarten, punkt 2026-10-30)
        andra = [x for x in self.s.radio.texter()
                 if not (ar_nagon(x, "depa_in") or ar_nagon(x, "depa_in_fart"))]
        self.assertFalse(andra, andra)
        self.s.kor(15, pit=0)
        texter = self.s.radio.texter()
        i_stopp = [i for i, x in enumerate(texter) if ar_nagon(x, "depa_ut")]
        i_straff = [i for i, x in enumerate(texter) if "pit lane" in x]
        self.assertTrue(i_stopp and i_straff, texter)
        self.assertLess(i_stopp[0], i_straff[0])

    def test_flashback_glommer_vantande(self):
        self.starta()
        self.sant(4, 4)
        self.s.kor(0.3)
        self.s.skicka(P.flashback(self.s.st, self.s.frame, self.s.st - 20, JAG))
        self.s.kor(6, straff_sek=5)
        self.assertFalse("collision" in self.texter(), self.texter())

    def test_ny_session_glommer_vantande(self):
        self.starta()
        self.sant(5, 12)
        self.s.kor(0.2, prata=False, uid=555)
        self.s.kor(6)
        self.assertFalse("yellow" in self.texter(), self.texter())


class Rivaler(Basis):
    def test_bilen_framfor_far_tidsstraff(self):
        self.starta()
        fram = bil_pa_plats(3, 4)
        self.sant(4, 7, bil=fram)
        self.s.kor(0.4)
        self.s.kor(6, andras_straff={fram: 5})
        self.assertTrue(ar(self.texter(), "rival_straff_tid", namn="Verstappen", sek=5),
                        self.texter())

    def test_bilen_bakom_far_drive_through(self):
        self.starta()
        self.sant(0, 17, bil=bil_pa_plats(5, 4))
        self.s.kor(4)
        self.assertTrue(ar(self.texter(), "rival_straff_dt", namn="Leclerc"), self.texter())

    def test_bil_langt_bort_namns_inte(self):
        self.starta()
        langt = bil_pa_plats(12, 4)
        self.sant(4, 7, bil=langt)
        self.s.kor(6, andras_straff={langt: 5})
        self.assertEqual(self.s.radio.spelat, [])

    def test_rivalers_varningar_namns_inte(self):
        self.starta()
        self.sant(5, 7, bil=bil_pa_plats(3, 4))
        self.s.kor(5)
        self.assertEqual(self.s.radio.spelat, [])


class Kollision(Basis):
    def kollidera(self, grad, annan=None):
        annan = bil_pa_plats(3, 4) if annan is None else annan
        self.s.skicka(P.kollision(self.s.st, self.s.frame, JAG, annan, grad, spelare=JAG))

    def test_hard_kontakt_fragar_om_bilen(self):
        # Version ah: ingen fraga direkt, den kommer nar du hunnit kanna pa bilen
        self.starta(bak_ms=2500)
        self.kollidera(2)
        self.s.kor(5)
        t = self.texter()
        self.assertTrue(ar(t, "kontakt_stor", namn="Verstappen"), t)
        self.assertIsNone(self.s.samtal.fraga)
        self.s.kor(30, sektor=1)
        self.assertIsNotNone(self.s.samtal.fraga, self.texter())
        self.s.radio.spelat.clear()
        self.s.sag("bad")
        self.s.kor(4)
        self.assertTrue(any(x in BANK.mallar["svar_skada_dalig"] for x in self.s.radio.texter()),
                        self.texter())

    def test_medel_kontakt_konstaterar(self):
        self.starta()
        self.kollidera(1)
        self.s.kor(5)
        self.assertTrue(ar(self.texter(), "kontakt", namn="Verstappen"), self.texter())

    def test_latt_kontakt_ar_tyst(self):
        self.starta()
        self.kollidera(0)
        self.s.kor(5)
        self.assertEqual(self.s.radio.spelat, [])

    def test_utan_namn(self):
        self.starta()
        self.kollidera(2, annan=23)                       # inget namn for bil 23
        self.s.kor(5)
        self.assertTrue(ar_nagon(self.texter(), "kontakt_stor_utan_namn"), self.texter())

    def test_kontakt_med_skada_ger_bara_skadeanropet(self):
        self.starta(delar={"front left wing": 0})
        self.s.kor(0.5)
        self.kollidera(2)
        self.s.kor(6, delar={"front left wing": 15})
        t = self.s.radio.texter()
        # sedan 2026-11-01 far skaderepliken vilken del och vad den gor efter sig
        self.assertTrue(any(any(x.startswith(r.split(".")[0]) for r in BANK.repliker["damage"])
                            for x in t), t)
        self.assertFalse(any(ar_nagon(x, "kontakt_hard") or ar_nagon(x, "kontakt") for x in t), t)

    def test_kontakt_under_starten_slangs(self):
        self.starta()
        t = self.s.t
        t.lampor_ute, t.lampor_ute_tid = True, self.k()
        self.kollidera(2)
        self.s.kor(30)
        self.assertFalse(ar_nagon(self.texter(), "kontakt_hard"), self.texter())

    def test_en_kontaktreplik_at_gangen(self):
        self.starta()
        for _ in range(3):
            self.kollidera(1)
            self.s.kor(2)
        n = sum(ar_nagon(x, "kontakt") for x in self.s.radio.texter())
        self.assertEqual(n, 1, self.texter())


class Fragor(Basis):
    def fraga(self, text):
        self.s.radio.spelat.clear()
        self.s.sag(text)
        self.s.kor(4)
        return [x["text"] for x in self.s.radio.spelat if x["fran_forare"]]

    def test_fraserna_tolkas(self):
        for fras in ("any penalties", "do we have a penalty", "how many warnings",
                     "track limits", "any warnings", "penalties"):
            self.assertEqual(tolka(fras)[0], "straff", fras)
            self.assertIn(fras, FRASER)

    def test_inga_straff(self):
        self.starta(varv=1)    # version ap: fran start (mitt i racet: "nothing on our screens")
        svar = self.fraga("any penalties")
        self.assertEqual(len(svar), 1)
        self.assertIn(svar[0], BANK.mallar["svar_straff_inga"])

    def test_straff_och_varningar(self):
        self.starta(straff_sek=5, dt=1, cc_varningar=2, varningar=3)
        svar = self.fraga("any penalties")
        self.assertEqual(len(svar), 1)
        s = svar[0]
        self.assertTrue(ar(s, "svar_straff_tid", sek=5), s)
        self.assertTrue(ar_nagon(s, "svar_straff_dt"), s)
        self.assertTrue(ar(s, "svar_varningar_banan", n=2), s)
        self.assertTrue(ar(s, "svar_varningar", n=3), s)

    def test_gammal_data_ger_inget_svar(self):
        self.starta(straff_sek=5)
        self.k.fram(15)
        self.s.radio.spelat.clear()
        self.s.sag("any penalties")
        self.k.fram(3)                                    # svaret har en naturlig paus
        self.s.radio.tom()
        svar = [x["text"] for x in self.s.radio.spelat if x["fran_forare"]]
        self.assertTrue(svar and svar[0] in BANK.mallar["svar_ingen_data"], svar)


if __name__ == "__main__":
    unittest.main()


class StraffOchDepa(Basis):
    def test_drive_through_i_depan_ar_inget_bra_stopp(self):
        self.starta(dt=1)
        self.s.kor(1, pit=2)
        self.s.skicka(P.event("DTSV", self.s.st, self.s.frame, bytes([JAG]), JAG))
        self.s.kor(3, pit=2, dt=0)
        self.s.kor(10, pit=0)
        t = self.texter()
        self.assertFalse(any(m.format(pos=4) in t for m in BANK.mallar["depa_ut"]), t)
        self.assertTrue(ar(t, "straff_avtjanat_ut", straff="Drive-through", pos=4)
                        or ar(t, "straff_avtjanat_ut", straff="drive-through", pos=4), t)
        self.assertEqual(sum("drive-through" in x.lower() for x in self.s.radio.texter()), 1, t)

    def test_avrader_inte_box_med_obetalt_straff(self):
        self.starta(dt=1, slitage=(10, 10, 10, 10))
        self.s.radio.spelat.clear()
        self.s.sag("box this lap")
        self.s.kor(4)
        svar = [x["text"] for x in self.s.radio.spelat if x["fran_forare"]]
        self.assertTrue(svar and svar[0] in BANK.mallar["svar_box_ok"], svar)

    def test_should_we_box_med_obetalt_straff(self):
        self.starta(sg=1, slitage=(10, 10, 10, 10))
        self.s.radio.spelat.clear()
        self.s.sag("should we box")
        self.s.kor(4)
        svar = [x["text"] for x in self.s.radio.spelat if x["fran_forare"]]
        self.assertTrue(svar and ar(svar[0], "svar_box_fraga_straff", straff="stop-go"), svar)
