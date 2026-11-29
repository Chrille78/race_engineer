# Korcoachning och time trial-delta.
#
# Korcoachning: under varje varv sparas, var 10:e meter (m_lapDistance), tiden pa varvet
# (m_currentLapTimeInMS), farten (m_speed), bromsen (m_brake) och gasen (m_throttle).
# Efter ett rent varv jamfors det mot ditt basta rena varv i passet, kurva for kurva
# (version ag): bromszonerna pa ditt basta varv delar in varvet. Den kurva dar du tappade
# mest beskrivs med namn eller nummer (kurvor.json, se hamta_kurvor.py), annars som
# numrerad bromszon, och vad som skiljer: tidigare inbromsning, lagre minimifart, senare
# gas eller lagre fart ut. Finns farre an tre bromszoner jamfors det i bitar om 200 m.
#
# Time trial: delta mot ditt PB efter sektor 1 och 2 (spelets sektortider mot spelets
# PB-sektorer) och malvarvet (summan av dina basta sektorer nagonsin, beraknat).

import os
import time

from kurvor import Kurvor
from rapporter import tiondelar, varvtid_exakt

VERSION = "2026-11-15 am"   # visas vid start, sa att man ser om filen ar bytt

STEG = 10            # meter mellan proverna
BIT = 200            # meter per jamforelsebit
TACKNING = 0.9       # andel av varvet som maste ha prover for att varvet ska jamforas
COACH_TAPP = 0.12    # sek: minsta tapp i en bit for att den ska namnas
BROMS = 0.5          # m_brake over detta = inbromsning
BROMS_SKILLNAD = 15  # meter: tidigare inbromsning som ar vard att namna
FART_SKILLNAD = 5    # km/h
MALVARV_UNDER = 0.1  # sek: malvarvet namns om det ar minst sa mycket under ditt PB
MALVARV_PAUS = 180   # sek mellan malvarvsanropen
DELTA_LIKA = 0.05    # sek: "matching your PB"
DEL = {0: "early in", 1: "in the middle of", 2: "late in"}
ZON_MIN = 3          # minst sa manga bromszoner for jamforelse kurva for kurva
ZON_FORE = 150       # meter fore inbromsningen dar en kurvbit borjar
ZON_GLAPP = 100      # meter utan broms innan en ny bromszon raknas
GAS = 0.9            # m_throttle over detta = full gas
GAS_SKILLNAD = 15    # meter: senare gas som ar vard att namna
DELTA_RIMLIG = (0.8, 1.25)   # time trial: din sektortid mot PB-sektorn, annars fel data


class Varv:
    """Proverna for ett varv: bin -> (ms pa varvet, km/h, broms)."""
    def __init__(self, nr):
        self.nr, self.prov, self.giltig, self.sektorstart = nr, {}, True, {}

    def tackning(self, banlangd):
        return len(self.prov) * STEG / banlangd if banlangd else 0

    def tid(self):
        return max((p[0] for p in self.prov.values()), default=0)


class Coach:
    def __init__(self, plan, inst):
        self.p, self.t, self.h, self.b, self.radio = plan, plan.t, plan.h, plan.b, plan.radio
        self.inst = inst
        fil = getattr(inst, "KURVOR", "kurvor.json")
        if fil and not os.path.isabs(fil):
            fil = os.path.join(os.path.dirname(os.path.abspath(__file__)), fil)
        self.kurvor = Kurvor(fil)
        self.nollstall()

    def nollstall(self):
        self.nu_varv = None        # Varv som spelas in
        self.basta = None          # basta rena varvet (Varv) i passet
        self.senaste = None        # senaste rena jamforda varvet: (Varv, tid)
        self.rad = None            # (varvnr, text) senaste coachraden
        self._forra_dist = None
        self._forra_sektor = None
        self.delta_sagt = set()    # (varv, sektor)
        self.malvarv_sagt = (None, 0.0)   # (ms, tid)
        self.fran_garaget = False  # varvet borjade i garaget (inget delta, loggen 2026-11-07)
        self._jamfor_plats = None  # version al: kurvan i senaste jamforelsen
        self._fokus_plats = None   # kurvan i forra jamforda varvet
        self._fokus_sagd = None

    def garage(self, inne):
        """In i garaget: nasta varv borjar inte vid mallinjen (inget delta, ingen jamforelse)."""
        if inne:
            self.nu_varv, self._forra_dist, self._forra_sektor = None, None, None
            self.fran_garaget = True

    def flashback(self):
        if self.nu_varv:
            self.nu_varv.giltig = False
        self._forra_dist = None

    # ---------- Inspelning (varje tick) ----------
    def prov(self, nu):
        t, jag = self.t, self.t.jag()
        if not jag or not t.banlangd or not t.farsk(2) or jag.resultat != 2:
            return
        if self.nu_varv is None or self.nu_varv.nr != jag.varv:
            if self.nu_varv is not None and jag.distans < 300:
                self.fran_garaget = False      # ett nytt varv fran mallinjen
            self.nu_varv = Varv(jag.varv)
            self._forra_dist = None
        v, d = self.nu_varv, jag.distans
        if d < 0:
            return
        if self._forra_dist is not None and d < self._forra_dist - 50:
            v.giltig = False                   # hopp bakat mitt i varvet (flashback)
        self._forra_dist = d
        if jag.pit or jag.ogiltig:
            v.giltig = False
        b = int(d // STEG)
        if b not in v.prov:
            v.prov[b] = (t.varvtid_ms, t.fart, t.broms, t.gas)
        if t.sektor not in v.sektorstart:
            v.sektorstart[t.sektor] = d
        self._delta(jag)

    # ---------- Varvet klart ----------
    def varv_klart(self, v_hist):
        """Historikens varv (spelets tid och giltighet). Returnerar inget, sparar coachraden."""
        v = self.nu_varv
        if not v or v.nr != v_hist["nr"]:
            return
        self.nu_varv = None
        ren = (self.h.ren(v_hist) if not self.t.ar_tidskorning()
               else not (v_hist["ogiltig"] or v_hist["pit"]))
        if not ren or not v.giltig or v.tackning(self.t.banlangd) < TACKNING:
            return
        tid = v_hist["tid"]
        if self.basta is not None and self.basta[1] < tid:
            self._jamfor_plats = None
            text = self.jamfor(v, self.basta[0])
            plats = self._jamfor_plats if text else None
            if plats and plats == self._fokus_plats and plats != self._fokus_sagd:
                # Version al: samma kurva tva varv i rad: bara den, glom resten av varvet
                text = f"{text} {self.b.mall('coach_fokus')}"
                self._fokus_sagd = plats
            self._fokus_plats = plats
            self.rad = (v.nr, text)
        if self.basta is None or tid < self.basta[1]:
            self.basta = (v, tid)
            self.rad = (v.nr, None)

    # ---------- Kurva for kurva (version ag) ----------
    def zoner(self, ref):
        """Bromszonernas startpunkter (m) pa referensvarvet, i ordning (beraknat)."""
        ut, forra = [], None
        for b in sorted(ref.prov):
            if ref.prov[b][2] >= BROMS:
                d = b * STEG
                if forra is None or d - forra > ZON_GLAPP:
                    if not ut or d - ut[-1] > ZON_GLAPP:
                        ut.append(d)
                forra = d
        return ut

    def _tid_vid(self, v, d):
        """ms pa varvet vid forsta provet fran d meter (eller varvets slut)."""
        fran = int(d // STEG)
        for b in range(fran, fran + 20):
            if b in v.prov:
                return v.prov[b][0]
        return None

    def kurvbitar(self, ref):
        """[(start, slut, zonnummer)] runt varje bromszon, eller None (for fa zoner)."""
        z = self.zoner(ref)
        if len(z) < ZON_MIN:
            return None
        lang = self.t.banlangd
        grans = [max(0, d - ZON_FORE) for d in z]
        bitar = [(grans[i], grans[i + 1] if i + 1 < len(grans) else lang, i + 1)
                 for i in range(len(grans))]
        return [(a, b, n) for a, b, n in bitar if b - a >= 4 * STEG]

    def _bit_tid_m(self, v, start, slut):
        a = self._tid_vid(v, start)
        b = self._tid_vid(v, slut) if slut < self.t.banlangd - STEG else v.tid()
        if a is None or b is None or b < a:
            return None
        return b - a

    def _kurvplats(self, ref, start, slut, zon):
        """'at Copse' / 'at Turn 4' / 'in braking zone 3' for kurvbiten."""
        prov = [(b, ref.prov[b]) for b in range(int(start // STEG), int(slut // STEG))
                if b in ref.prov]
        if prov:
            minsta = min(prov, key=lambda x: x[1][1])[0] * STEG     # lagsta farten = kurvan
            namn = self.kurvor.etikett(self.t.bana, minsta, self.t.banlangd)
            if namn:
                return f"at {namn}"
        return f"in braking zone {zon}"

    def jamfor(self, v, ref):
        """Kurvan (eller biten) dar mest tid gick forlorad mot ref, i ord. None om inget
        ar vart att saga."""
        bitar = self.kurvbitar(ref)
        if bitar:
            basta = None
            for start, slut, zon in bitar:
                a, b = self._bit_tid_m(v, start, slut), self._bit_tid_m(ref, start, slut)
                if a is None or b is None:
                    continue
                tapp = (a - b) / 1000
                if tapp >= COACH_TAPP and (basta is None or tapp > basta[1]):
                    basta = ((start, slut, zon), tapp)
            if not basta:
                return None
            (start, slut, zon), tapp = basta
            self._jamfor_plats = self._kurvplats(ref, start, slut, zon)
            delar = [self.b.mall("coach_tapp", tid=tiondelar(tapp), plats=self._jamfor_plats)]
            orsak = self._orsak_omrade(v, ref, range(int(start // STEG), int(slut // STEG)))
            if orsak:
                delar.append(orsak)
            return " ".join(d for d in delar if d)
        return self._jamfor_bitar(v, ref)

    def _jamfor_bitar(self, v, ref):
        """Fa bromszoner: bit for bit (200 m), som i version ad."""
        n = int(self.t.banlangd // BIT)
        basta = None
        for k in range(n):
            a, b = self._bit_tid(v, k), self._bit_tid(ref, k)
            if a is None or b is None:
                continue
            tapp = (a - b) / 1000
            if tapp >= COACH_TAPP and (basta is None or tapp > basta[1]):
                basta = (k, tapp)
        if not basta:
            return None
        k, tapp = basta
        namn = self.kurvor.etikett(self.t.bana, (k + 0.5) * BIT, self.t.banlangd)
        plats = f"at {namn}" if namn else self._plats(ref, k)
        if not plats:
            return None
        self._jamfor_plats = plats
        delar = [self.b.mall("coach_tapp", tid=tiondelar(tapp), plats=plats)]
        orsak = self._orsak(v, ref, k)
        if orsak:
            delar.append(orsak)
        return " ".join(d for d in delar if d)

    def _bit_tid(self, v, k):
        """ms for biten k (forsta provet i biten till forsta i nasta)."""
        start = self._forsta(v, k * BIT // STEG, (k + 1) * BIT // STEG)
        slut = self._forsta(v, (k + 1) * BIT // STEG, (k + 2) * BIT // STEG)
        if start is None or slut is None:
            return None
        return v.prov[slut][0] - v.prov[start][0]

    @staticmethod
    def _forsta(v, fran, till):
        for b in range(fran, till):
            if b in v.prov:
                return b
        return None

    def _plats(self, ref, k):
        mitt = (k + 0.5) * BIT
        starter = sorted((d, s) for s, d in ref.sektorstart.items())
        if len(starter) < 3:
            return None
        gr = [d for d, _ in starter] + [self.t.banlangd]
        for i in range(3):
            if gr[i] <= mitt < gr[i + 1]:
                andel = (mitt - gr[i]) / max(1, gr[i + 1] - gr[i])
                return f"{DEL[min(2, int(andel * 3))]} sector {i + 1}"
        return None

    def _orsak(self, v, ref, k):
        return self._orsak_omrade(v, ref, range(k * BIT // STEG, (k + 1) * BIT // STEG))

    def _orsak_omrade(self, v, ref, bins):
        a = [(b, v.prov[b]) for b in bins if b in v.prov]
        r = [(b, ref.prov[b]) for b in bins if b in ref.prov]
        if len(a) < 5 or len(r) < 5:
            return None
        ab = next((b for b, p in a if p[2] >= BROMS), None)
        rb = next((b for b, p in r if p[2] >= BROMS), None)
        if ab is not None and rb is not None and (rb - ab) * STEG >= BROMS_SKILLNAD:
            return self.b.mall("coach_broms_tidigt", meter=(rb - ab) * STEG)
        amin, rmin = min(p[1] for _, p in a), min(p[1] for _, p in r)
        if rmin - amin >= FART_SKILLNAD:
            # Version am: pa banan i ord, siffran i loggen (du ville inte ha siffror nar du kor)
            print(f"  [coach] lagsta farten {rmin - amin} km/h lagre an basta varvet")
            return self.b.mall("coach_minfart_ord")
        ag, rg = self._gas_efter_min(a), self._gas_efter_min(r)
        if ag is not None and rg is not None and (ag - rg) * STEG >= GAS_SKILLNAD:
            return self.b.mall("coach_gas_sent", meter=(ag - rg) * STEG)
        aut, rut = a[-1][1][1], r[-1][1][1]
        if rut - aut >= FART_SKILLNAD:
            print(f"  [coach] utfarten {rut - aut} km/h lagre an basta varvet")
            return self.b.mall("coach_utfart_ord")
        return None

    @staticmethod
    def _gas_efter_min(prov):
        """Provet dar full gas kommer efter lagsta farten (None utan gasdata)."""
        if not prov or len(prov[0][1]) < 4:
            return None
        i = min(range(len(prov)), key=lambda j: prov[j][1][1])
        for b, p in prov[i:]:
            if p[3] is not None and p[3] >= GAS:
                return b
        return None

    def kandidat(self):
        """(poang, nyckel, text) for rutinradion: senaste varvets coachrad."""
        if not self.rad or not self.rad[1]:
            return None
        jag = self.t.jag()
        if not jag or jag.varv - 1 != self.rad[0]:
            return None                        # bara om varvet som just gatts
        return (60 if self.t.ar_tidskorning() else 45, self.rad[0], self.rad[1])

    def svar(self):
        """Fragan 'where am I losing time': senaste coachraden om den finns."""
        return self.rad[1] if self.rad and self.rad[1] else None

    # ---------- Time trial: delta efter sektor 1 och 2 ----------
    def _delta(self, jag):
        t = self.t
        forra, self._forra_sektor = self._forra_sektor, t.sektor
        if (not t.ar_tidskorning() or not getattr(self.inst, "TT_DELTA", True)
                or forra is None or t.sektor != forra + 1 or t.sektor not in (1, 2)):
            return
        pb = t.tt_pb_sektorer
        if not pb or jag.ogiltig or (jag.varv, t.sektor) in self.delta_sagt:
            return
        if self.fran_garaget:
            return                             # loggen 2026-11-07: "35.2 seconds up" fran garaget
        if t.sektor == 1:
            mitt, ref = t.s1_ms, pb[0]
        else:
            mitt, ref = t.s1_ms + t.s2_ms, pb[0] + pb[1]
        if not mitt or not ref:
            return
        if not DELTA_RIMLIG[0] <= mitt / ref <= DELTA_RIMLIG[1]:
            print(f"  [delta] sektor {t.sektor}: {mitt} ms mot PB {ref} ms, orimligt, sags inte")
            return
        self.delta_sagt.add((jag.varv, t.sektor))
        d = (mitt - ref) / 1000
        if abs(d) < DELTA_LIKA:
            text = self.b.mall("tt_delta_lika", n=t.sektor)
        else:
            text = self.b.mall("tt_delta_upp" if d < 0 else "tt_delta_ner", n=t.sektor,
                               tid=tiondelar(abs(d)) or f"{abs(d):.2f}")
        self.radio.sag(text, 2, amne="tt_delta", livstid=5)

    # ---------- Time trial: malvarvet ----------
    def malvarv_ms(self, minne_sektorer):
        """Beraknat: summan av dina basta sektorer (minnet, spelets PB och passet)."""
        kandidater = []
        if minne_sektorer:
            kandidater.append([s * 1000 for s in minne_sektorer])
        if self.t.tt_pb_sektorer:
            kandidater.append(list(self.t.tt_pb_sektorer))
        s = self.t.sektorer.get(self.t.spelare)
        if s and s.get("basta"):
            kandidater.append([x * 1000 for x in s["basta"]])
        if not kandidater:
            return None
        return round(sum(min(k[i] for k in kandidater) for i in range(3)))

    def malvarv_text(self, minne_sektorer, fraga=False):
        t = self.t
        mal = self.malvarv_ms(minne_sektorer)
        if not mal or not t.tt_pb or t.tt_pb - mal < MALVARV_UNDER * 1000:
            return self.b.mall("svar_malvarv_pb") if fraga and t.tt_pb else None
        if not fraga:
            # Version aj: nar ingen fragat bara skillnaden i ord (loggen 19:58:01: tva tider)
            d = tiondelar((t.tt_pb - mal) / 1000)
            if d:
                return self.b.mall("tt_malvarv_kort", diff=d)
        return self.b.mall("tt_malvarv", tid=varvtid_exakt(mal),
                           diff=varvtid_exakt(t.tt_pb - mal))

    def malvarv_kandidat(self, minne_sektorer, nu=None):
        nu = nu or time.time()
        mal = self.malvarv_ms(minne_sektorer)
        forra, tid = self.malvarv_sagt
        if not mal or (forra and forra - mal < 100) or nu - tid < MALVARV_PAUS:
            return None
        text = self.malvarv_text(minne_sektorer)
        return (55, mal, text) if text else None
