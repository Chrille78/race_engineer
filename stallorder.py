# Stallorder. Spelets AI-stallkamrat lyssnar inte pa var ingenjor, sa ordern galler
# alltid DIG, aldrig honom. Allt bygger pa spelets varden: m_teamId (Participants),
# placering, avstand och varvtider (LapData), dack (CarStatus).
#   * "Let him through": stallkamraten precis bakom inom 1 s, klart snabbare tva varv i rad
#     eller mycket farskare dack, och ingen annan bil hotar.
#   * "Hold positions": de sista varven, ni ligger intill varandra nara, i poangen.
#   * Uppfoljning: tack om du slapper forbi, papekande om du inte gor det, och om du kor om
#     honom trots "hold positions".

import time

VERSION = "2026-12-17 av"   # visas vid start, sa att man ser om filen ar bytt

NARA = 1.0          # sek: stallkamraten sa nara bakom
SNABBARE = 0.4      # sek per varv: "klart snabbare" (tva varv i rad)
FARSKARE = 8        # varv yngre dack = "mycket farskare"
HOT_GAP = 1.5       # sek: en annan bil sa nara bakom stallkamraten = hot, ingen order
HALL_VARV = 5       # sista varven da "hold positions" kan komma (och bara andra halvan av racet)
HALL_EFTER_ATTACK = 30   # version ap: ingen "hold positions" strax efter "ga for det" (loggen 20:18)
HALL_GAP = 1.5      # sek mellan er for "hold positions"
POANG = 10          # bada i poangen


class Stallorder:
    def __init__(self, plan, inst):
        self.p, self.t, self.h, self.b, self.r = plan, plan.t, plan.h, plan.b, plan.r
        self.radio, self.inst = plan.radio, inst
        self.nollstall()

    def nollstall(self):
        self.order = None          # {"typ": "slapp"/"hall", "varv", "gang"}
        self.hall_sagt = False
        self.slapp_antal = 0       # sa manga "let him through" i racet (hogst 2 per order)
        self.hans_varv = {}        # varv -> hans varvtid (s), spelets m_lastLapTimeInMS
        self._hans_forra = None
        self.fore = None           # (min placering, hans placering) senaste tick

    def skyddad(self, idx):
        """Version ar: efter "hold positions" ingen attack mot stallkamraten (loggen
        2026-11-29 11:23:32: "Use all the energy now. Piastri is right there.")."""
        return bool(self.hall_sagt and idx is not None and self.t.stallkamrat(idx))

    def flashback(self):
        self.order = None
        self.fore = None

    def _pa(self):
        return getattr(self.inst, "STALLORDER", True)

    def _farsk(self):
        t = self.t
        return t.ar_race() and t.farsk(2) and t.start_gjord() and t.sc_status == 0

    # ---------- Varje tick ----------
    def tick(self, nu):
        t, jag = self.t, self.t.jag()
        if not self._pa() or not self._farsk() or not jag or not jag.pos or t.i_depan():
            return
        i = t.stallkamrat_idx()
        if i is None:
            return
        han = t.bilar[i]
        self._logga(han)
        if han.pit or han.resultat != 2:
            return
        self._uppfoljning(i, jag, han)
        if self.order is None:
            self._ny_order(i, jag, han)
        self.fore = (jag.pos, han.pos)

    def _logga(self, han):
        if self._hans_forra is not None and han.varv > self._hans_forra and han.sista_ms:
            self.hans_varv[han.varv - 1] = han.sista_ms / 1000
        self._hans_forra = han.varv

    def _snabbare(self, jag):
        """Spelets varvtider: hans tva senaste hela varv vs dina (samma varvnummer)."""
        mina = {v["nr"]: v["tid"] for v in self.h.varv if not v["pit"] and not v["sc"]}
        gemensamma = sorted(n for n in self.hans_varv if n in mina)[-2:]
        if len(gemensamma) < 2:
            return False
        return all(mina[n] - self.hans_varv[n] >= SNABBARE for n in gemensamma)

    def _farskare(self, han):
        t = self.t
        return (self.r._status_ok() and han.dackalder is not None and t.dackalder is not None
                and t.dackalder - han.dackalder >= FARSKARE)

    def _ny_order(self, i, jag, han):
        t = self.t
        namn = self.r.namn(i, "bak")
        kvar = t.varv_kvar()
        # Hold positions: sista varven, intill varandra, nara, bada i poangen
        # Andra halvan: loggen 2026-11-04 gav ordern pa varv 1 av 5 ("sista 5 varven").
        andra_halvan = jag.varv > t.varv_totalt / 2
        nyss_attack = time.time() - getattr(self.p, "attack_tid", -1e9) < HALL_EFTER_ATTACK
        if (not self.hall_sagt and kvar is not None and kvar <= HALL_VARV and andra_halvan
                and not nyss_attack
                and abs(han.pos - jag.pos) == 1 and max(han.pos, jag.pos) <= POANG):
            gap = (han.delta_fram_ms if han.pos > jag.pos else jag.delta_fram_ms) / 1000
            if 0 < gap <= HALL_GAP:
                def tappad():
                    self.hall_sagt, self.order = False, None
                self.hall_sagt = True
                order = self.order = {"typ": "hall", "varv": jag.varv, "gang": 1, "hord": False}
                fore = (jag.pos, han.pos)
                if not self.p.sag_hort("stall_hall", 2, "stallorder", vid_tappad=tappad,
                                       vid_hord=lambda: order.update(hord=True),
                                       villkor=lambda: self._samma(fore), namn=namn):
                    tappad()
                return
        # Let him through: han ar precis bakom, nara, klart snabbare och ingen annan hotar
        if self.slapp_antal or han.pos != jag.pos + 1 or kvar is None or kvar <= 1:
            return
        box = getattr(self.p.samtal, "box_varv", None)
        if box is not None and box <= jag.varv:
            return      # version av: du boxar detta varv (loggen 2026-12-17 19:55:45)
        gap = han.delta_fram_ms / 1000
        if not 0 < gap <= NARA:
            return
        bakom = t.bil_pa_position(han.pos + 1)
        if bakom is not None and 0 < t.bilar[bakom].delta_fram_ms / 1000 <= HOT_GAP:
            return
        snabbare, farskare = self._snabbare(jag), self._farskare(han)
        if not (snabbare or farskare):
            return
        def tappad():
            self.slapp_antal, self.order = 0, None
        self.slapp_antal = 1
        order = self.order = {"typ": "slapp", "varv": jag.varv, "gang": 1, "hord": False}
        fore = (jag.pos, han.pos)
        hord, villkor = (lambda: order.update(hord=True)), (lambda: self._samma(fore))
        if snabbare:
            ok = self.p.sag_hort("stall_slapp_snabbare", 2, "stallorder", vid_tappad=tappad,
                                 vid_hord=hord, villkor=villkor, namn=namn)
        else:
            ok = self.p.sag_hort("stall_slapp_dack", 2, "stallorder", vid_tappad=tappad,
                                 vid_hord=hord, villkor=villkor, namn=namn)
        if not ok:
            tappad()

    def _samma(self, fore):
        """Villkor for en koad order: placeringarna ar desamma som nar den bestamdes."""
        jag, i = self.t.jag(), self.t.stallkamrat_idx()
        return bool(jag and i is not None and (jag.pos, self.t.bilar[i].pos) == fore)

    def _uppfoljning(self, i, jag, han):
        o = self.order
        if not o or not o.get("hord", True):
            return          # ordern har inte hörts an (loggen: tillrattavisning fore ordern)
        namn = self.r.namn(i, "bak")
        if o["typ"] == "slapp":
            if han.pos < jag.pos:                       # han ar forbi
                self.p.mall("stall_tack", prio=3, amne="stallorder")
                self.order = None
            elif jag.varv >= o["varv"] + 2 and han.pos == jag.pos + 1:
                if o["gang"] == 1:
                    self.p.mall("stall_slapp_igen", prio=2, amne="stallorder", namn=namn)
                    o["gang"], o["varv"] = 2, jag.varv
                else:
                    self.order = None                   # vi tjatar inte mer
            elif han.pos > jag.pos + 1:
                self.order = None                       # han tappade sjalv, ordern galler inte
        elif o["typ"] == "hall":
            fore = self.fore
            if fore and fore[0] > fore[1] and jag.pos < han.pos:   # du korde om honom
                self.p.mall("stall_hall_bruten", prio=2, amne="stallorder", namn=namn)
                self.order = None

    # ---------- Fragor ----------
    def svar(self):
        """Du ber om stallorder ('tell him to let me by')."""
        if not self.t.ar_race():
            return self.b.mall("svar_ej_race")
        if self.order and self.order["typ"] == "hall":
            return self.b.mall("svar_stallorder_hall")
        return self.b.mall("svar_stallorder_nej")
