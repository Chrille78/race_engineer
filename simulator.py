# Simulator - skickar paket i F1 25 format 2026 till race_engineer.py.
# For att testa utan spelet:
#   Fonster 1: python race_engineer.py --text
#   Fonster 2: python simulator.py            (--fart 3 = tre ganger snabbare)
#
# Scenariot (20 varv a VARV_SEK sekunder):
#   start      1 s pa griden (som i F1 25), 5 s startljus, lampor ut. Du startar P7.
#              --formationsvarv: ett formationsvarv forst. Som i F1 25: LGOT (utan STLG)
#              nar formationsvarvet borjar, tiden gar, gul flagga ett ogonblick. Sedan
#              star tiden still pa griden till STLG/LGOT.
#   varv 1-12  medium, slitage ca 4 %/varv. Bransle minskar mot minus.
#   varv 4     (--flashback) spolas 20 s tillbaka mitt i varvet
#   varv 3     track limits-varning (PENA + m_cornerCuttingWarnings)
#   varv 4     du tappar en halv sekund i sektor 2 (Session History, paket 11, en bil per paket)
#   varv 4     gul flagga (sedan gron)
#   varv 5     kontakt med bilen framfor (COLL grad 1), sedan 5 s tidsstraff (PENA + m_penalties)
#   varv 6-7   safety car (ut varv 6, pa vag in slutet av varv 7)
#   varv 8     omkorning: du gar fran P5 till P4
#   varv 9     skada pa vanster framvinge (25 %) efter hard kontakt med Russell (COLL grad 2)
#   varv 11    bilen framfor (Verstappen) far 5 s tidsstraff
#   varv 10-13 latt regn, varv 14-15 kraftigt regn (du ar kvar pa slicks)
#   varv 12/13 depastopp, byte till hard
#   varv 16    virtuell safety car
#   varv 18    bla flagga (en snabbare bil varvar dig)
#   varv 17    (--rodflagg) rod flagg
#   sista      ledaren tar flaggan (CHQF), sedan gar du i mal (resultatstatus 3)
#   (--ny-session) efter malgang startar en ny session med nytt sessions-ID
#   (--paus X) pausar efter X sekunder i 10 s (sessionstiden star still)

import argparse
import random
import socket
import time

import paketbyggare as P

VARV_SEK = 30
VARV = 20
BANA = 5000.0
JAG = 3
NAMN = ["NORRIS", "PIASTRI", "VERSTAPPEN", "Player", "LECLERC", "HAMILTON", "RUSSELL",
        "ANTONELLI", "ALONSO", "STROLL", "GASLY", "COLAPINTO", "ALBON", "SAINZ", "OCON",
        "BEARMAN", "LAWSON", "HADJAR", "HULKENBERG", "BORTOLETO", "PEREZ", "BOTTAS"]
BILAR = len(NAMN)


class Lopp:
    """Raknar ut spelets tillstand fran sessionstiden och skapar paketen."""

    def __init__(self, rodflagg=False, uid=123456789, seed=1, forstart=0.0,
                 formationsvarv=False):
        """forstart: sekunder fore lamporna ute. Utan formationsvarv ar det som i F1 25:
        1 s pa griden, sedan 5 s startljus. Med formationsvarv kor alla i lag fart forst."""
        self.rodflagg, self.uid, self.forstart = rodflagg, uid, forstart
        self.formationsvarv = formationsvarv
        self.slump = random.Random(seed)
        self.skickat = set()
        self.tider = {}
        self.avslutade = {}                       # bil -> [(ms, (s1, s2, s3)), ...] (paket 11)
        self.senast_session = self.senast_delt = self.senast_skada = -99.0
        self.klar = False

    def _en_gang(self, nyckel):
        if nyckel in self.skickat:
            return False
        self.skickat.add(nyckel)
        return True

    def _griden(self, st, frame):
        """Fore starten: alla star still pa griden, startljusen tands sista 5 sekunderna.
        Som i F1 25 star sessionstiden still (0) tills lamporna slocknar."""
        u, kvar = [], self.forstart - st
        formation = self.formationsvarv and kvar > 6
        if formation:                              # F1 25: tiden gar under formationsvarvet
            if self._en_gang("lgot_formation"):
                u.append(P.event("LGOT", st, frame, b"", JAG, self.uid))   # utan STLG
        else:                                      # pa griden star tiden still
            st = max(0.0, self.forstart - 6) if self.formationsvarv else 0.0
        bilar = [None] * 24
        ordning = [i for i in range(BILAR) if i != JAG]
        ordning.insert(6, JAG)                     # du startar P7
        for p, i in enumerate(ordning):
            bilar[i] = P.bil(pos=p + 1, varv=1, distans=-20.0 - 8 * p, grid=p + 1)
        u.append(P.lap(st, frame, bilar, JAG, self.uid))
        u.append(P.tele(st, frame, 120 if formation else 0, JAG, self.uid))
        u.append(P.status(st, frame, JAG, self.uid, bransle_varv=0.6, dacktyp=17, dackalder=0,
                          fia=3 if formation and st < 2 else 0))   # F1 25: gul nar varvet borjar
        if st - self.senast_skada >= 0.1:
            self.senast_skada = st
            u.append(P.skada(st, frame, (0, 0, 0, 0), spelare=JAG, uid=self.uid))
        if st - self.senast_session >= 0.5:
            self.senast_session = st
            u.append(P.session(st, frame, JAG, self.uid, vader=1, varv_totalt=VARV,
                               banlangd=int(BANA), prognos=[(0, 1, 0), (30, 3, 60)],
                               pit=(12, 15, 9), sc=3 if formation else 0))
        if st - self.senast_delt >= 5:
            self.senast_delt = st
            u.append(P.deltagare(st, frame, NAMN, JAG, self.uid))
        for n in range(1, 6):
            if kvar <= 6 - n and self._en_gang(f"stlg{n}"):
                u.append(P.event("STLG", st, frame, bytes([n]), JAG, self.uid))
        if kvar <= 0.06 and self._en_gang("lgot_ev"):
            u.append(P.event("LGOT", st, frame, b"", JAG, self.uid))
        return u

    def tillstand(self, st):
        varv_f = st / VARV_SEK
        varv = min(int(varv_f) + 1, VARV)
        dist = (varv_f % 1) * BANA if st < VARV * VARV_SEK else BANA - 1
        i_mal = st >= VARV * VARV_SEK
        return varv_f, varv, dist, i_mal

    def paket(self, st, frame):
        if st < self.forstart:
            return self._griden(st, frame)
        forsenade = []
        if self.forstart and "lgot_ev" not in self.skickat:     # tiden hoppade forbi ljusen
            forsenade = [p for p in self._griden(self.forstart, frame) if p[6] == 3]
        st -= self.forstart
        u = forsenade
        varv_f, varv, dist, i_mal = self.tillstand(st)
        pos_jag = 5 if varv < 8 else 4
        ordning = [i for i in range(BILAR) if i not in (JAG, 6)]
        ordning.insert(pos_jag - 1, JAG)
        ordning.insert(pos_jag, 6)                     # Russell precis bakom
        pit = 1 if (varv == 12 and dist > 4500) or (varv == 13 and dist < 300) else 0
        # Depastoppet: 80 km/h i depafilen, stilla i boxen (varv 13, de forsta 100 m)
        fart_jag, stopp_ms = (0 if i_mal else 280), 0
        if pit:
            i_boxen = varv == 13 and dist < 100
            fart_jag = 0 if i_boxen else 80
            if varv == 13:
                stopp_ms = int(min(dist, 100) / 100 * 2600)     # stopptiden raknar upp
        stint = varv if varv <= 12 else varv - 12
        bilar = [None] * 24
        for p, i in enumerate(ordning):
            pos = p + 1
            if i == JAG:
                fram_s = 1.2 + 0.1 * varv              # tappar mot bilen framfor
            elif i == 6:
                fram_s = max(0.4, 2.4 - 0.2 * varv)    # Russell narmar sig
            else:
                fram_s = 0.0 if pos == 1 else 1.0 + 0.05 * i
            if i not in self.tider or self.tider[i][0] != varv:
                if i in self.tider and varv > self.tider[i][0]:
                    ms = int(self.tider[i][1] * 1000)
                    s1, s2 = int(ms * 0.31), int(ms * 0.36)
                    if i == JAG and self.tider[i][0] == 4:
                        s2 += 500                      # varv 4: tappar i sektor 2
                        ms += 500
                    self.avslutade.setdefault(i, []).append((ms, (s1, s2, ms - s1 - s2)))
                bas = 92.0 + (0.25 * varv if i == JAG else 0) + self.slump.uniform(-0.2, 0.2)
                self.tider[i] = (varv, bas)
            resultat = 3 if (i_mal and i == JAG) else 2
            grid = 7 if i == JAG else pos
            straff = {}
            if i == JAG:
                tl = int(varv > 3 or (varv == 3 and dist > 2000))
                straff = dict(varningar=tl, cc_varningar=tl,
                              straff_sek=5 if varv > 5 or (varv == 5 and dist > 1700) else 0)
            elif i == 2 and (varv > 11 or (varv == 11 and dist > 1000)):
                straff = dict(straff_sek=5)
            bilar[i] = P.bil(pos=pos, varv=varv, distans=dist, sista_ms=int(self.tider[i][1] * 1000),
                             grid=grid if self.forstart else pos,
                             fram_ms=int(fram_s * 1000), ledare_ms=int(fram_s * 1000 * pos),
                             pit=pit if i == JAG else 0, stopp=1 if (i == JAG and varv > 12) else 0,
                             resultat=resultat, stopp_ms=stopp_ms if i == JAG else 0, **straff)
        u.append(P.lap(st, frame, bilar, JAG, self.uid))
        u.append(P.tele(st, frame, fart_jag, JAG, self.uid))
        fia = 0
        if varv == 4 and 1000 < dist < 2500:
            fia = 3                                    # gul flagga en bit av varv 4
        elif varv == 4 and dist >= 2500:
            fia = 1                                    # gron igen
        elif varv == 18 and 2000 < dist < 2600:
            fia = 2                                    # bla flagga: blir varvad
        u.append(P.status(st, frame, JAG, self.uid, bransle_varv=0.6 - 0.05 * varv,
                          dacktyp=17 if varv <= 12 else 18, dackalder=stint - 1, fia=fia))
        if st - self.senast_skada >= 0.1:
            self.senast_skada = st
            w = 4.0 * (stint - 1 + varv_f % 1)
            vinge = 25 if (varv > 9 or (varv == 9 and dist > 2000)) and varv <= 12 else 0
            u.append(P.skada(st, frame, (w + 2, w + 3, w, w + 1), {"front left wing": vinge},
                             spelare=JAG, uid=self.uid))
        if st - self.senast_session >= 0.5:
            self.senast_session = st
            vader = 0
            if 10 <= varv <= 13:
                vader = 3
            elif 14 <= varv <= 15:
                vader = 4
            elif varv >= 16:
                vader = 2
            sc = 1 if 6 <= varv <= 7 else (2 if varv == 16 and dist < 3000 else 0)
            prov = [(0, vader, 0), (5, 1, 20), (10, 2, 40), (15, 3, 70), (30, 3, 80)]
            u.append(P.session(st, frame, JAG, self.uid, vader=vader, varv_totalt=VARV,
                               banlangd=int(BANA), sc=sc, prognos=prov, pit=(12, 15, 9)))
        if st - self.senast_delt >= 5:
            self.senast_delt = st
            u.append(P.deltagare(st, frame, NAMN, JAG, self.uid))
        bil = frame % BILAR                           # Session History: en bil per paket
        lista = self.avslutade.get(bil, [])
        if lista:
            basta = [1 + min(range(len(lista)), key=lambda k: lista[k][0])]
            basta += [1 + min(range(len(lista)), key=lambda k, j=j: lista[k][1][j]) for j in range(3)]
            u.append(P.historik(st, frame, bil, [(ms, sek, 0x0F) for ms, sek in lista], basta,
                                JAG, self.uid))
        # Handelser
        if varv == 6 and self._en_gang("sc_ut"):
            u.append(P.event("SCAR", st, frame, bytes([1, 0]), JAG, self.uid))
        if varv == 7 and dist > 4000 and self._en_gang("sc_in"):
            u.append(P.event("SCAR", st, frame, bytes([1, 1]), JAG, self.uid))
        if varv == 3 and dist > 2000 and self._en_gang("tl"):
            u.append(P.straff(st, frame, 5, 7, JAG, spelare=JAG, uid=self.uid))
        if varv == 5 and dist > 1500 and self._en_gang("kontakt1"):
            u.append(P.kollision(st, frame, JAG, ordning[pos_jag - 2], 1, JAG, self.uid))
        if varv == 5 and dist > 1700 and self._en_gang("straff1"):
            u.append(P.straff(st, frame, 4, 4, JAG, ordning[pos_jag - 2], spelare=JAG,
                              uid=self.uid))
        if varv == 9 and dist > 2000 and self._en_gang("kontakt2"):
            u.append(P.kollision(st, frame, 6, JAG, 2, JAG, self.uid))
        if varv == 11 and dist > 1000 and self._en_gang("rival_straff"):
            u.append(P.straff(st, frame, 4, 7, 2, spelare=JAG, uid=self.uid))
        if varv == 8 and self._en_gang("ovtk"):
            u.append(P.event("OVTK", st, frame, bytes([JAG, 2]), JAG, self.uid))
        if varv == 16 and self._en_gang("vsc_ut"):
            u.append(P.event("SCAR", st, frame, bytes([2, 0]), JAG, self.uid))
        if varv == 16 and dist >= 3000 and self._en_gang("vsc_in"):
            u.append(P.event("SCAR", st, frame, bytes([2, 1]), JAG, self.uid))
        if self.rodflagg and varv == 17 and self._en_gang("rdfl"):
            u.append(P.event("RDFL", st, frame, b"", JAG, self.uid))
        if st >= VARV * VARV_SEK - 15 and self._en_gang("chqf"):
            u.append(P.event("CHQF", st, frame, b"", JAG, self.uid))
        if i_mal and st >= VARV * VARV_SEK + 20:
            self.klar = True
        return u


def main():
    a = argparse.ArgumentParser()
    a.add_argument("--fart", type=float, default=1.0, help="snabbare tid, t.ex. 3")
    a.add_argument("--paus", type=float, default=0, help="pausa efter X sekunder (i 10 s)")
    a.add_argument("--flashback", action="store_true", help="flashback 20 s tillbaka pa varv 4")
    a.add_argument("--rodflagg", action="store_true", help="rod flagg pa varv 17")
    a.add_argument("--ny-session", action="store_true", help="ny session efter malgang")
    a.add_argument("--ingen-start", action="store_true", help="hoppa over griden och startljusen")
    a.add_argument("--formationsvarv", action="store_true", help="formationsvarv fore starten")
    a = a.parse_args()
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    mal = ("127.0.0.1", 20777)
    lopp = Lopp(rodflagg=a.rodflagg, formationsvarv=a.formationsvarv,
                forstart=0 if a.ingen_start else (60 if a.formationsvarv else 6))
    start, frame, st = time.time(), 0, 0.0
    flashback_gjord = False
    senaste = []
    print("Simulerar race ... Ctrl+C for att sluta.")
    try:
        while True:
            time.sleep(0.05)
            verklig = time.time() - start
            if a.paus and a.paus < verklig < a.paus + 10:
                for p in senaste:
                    s.sendto(p, mal)          # samma sessionstid = pausat
                continue
            st += 0.05 * a.fart
            frame += 1
            if a.flashback and not flashback_gjord and st >= 3.5 * VARV_SEK:
                flashback_gjord = True
                st -= 20
                s.sendto(P.flashback(st, frame, st, JAG), mal)
                print(f"Flashback till {st:.1f} s")
            senaste = lopp.paket(st, frame)
            for p in senaste:
                s.sendto(p, mal)
            if lopp.klar:
                if a.ny_session:
                    print("Ny session startar.")
                    lopp, st = Lopp(uid=987654321), 0.0
                    s.sendto(P.event("SSTA", 0.0, frame, b"", JAG, 987654321), mal)
                    a.ny_session = False
                    continue
                print("Malgang, simuleringen slutar.")
                break
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
