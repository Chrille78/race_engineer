# Bantips (version au): ett urval ur bangenomgangar (forst Baku), omskrivna till egna
# repliker. Anvands nar det gar trogt i time trial: samma kurva gang pa gang.
# Kurvnumren ar kurvor.json:s (hamta_kurvor). Texterna finns i replikbank.xlsx (Mallar).

VERSION = "2026-12-09 au"

# bana -> [(kurvor, vad, mallkod, namn)]
#   vad: None = alla incidenter, "banan" = bara track limits (strukna varv utan vagg)
#   namn: vad ingenjoren kallar stallet (None = kurvans eget namn, t.ex. "Turn 2")
TIPS = {
    20: [   # Baku, urvalet som godkandes 2026-12-06
        (("2",), None, "bantips_baku_t2", None),
        (("3",), None, "bantips_baku_t3", None),
        (("7",), "banan", "bantips_baku_vita_linjen", None),
        (("8", "9", "10", "11"), None, "bantips_baku_slottet", "the castle"),
        (("12", "13"), "banan", "bantips_baku_vita_linjen", "the castle exit"),
        (("12", "13"), None, "bantips_baku_kronet", "the castle exit"),
        (("16",), None, "bantips_baku_sista", None),
    ],
}


def zon(kurvor, bana, distans, banlangd, banan=False):
    """(nyckel, namn, tipskod eller None) for platsen, eller None om ingen kurva ar nara.
    Kurvor i samma grupp (t.ex. slottet) raknas som ett stalle."""
    k = kurvor.kurva(bana, distans, banlangd) if kurvor else None
    if not k:
        return None
    nr, namn = k
    bas = nr.rstrip("ABCDEFGH")
    grupp_namn = None
    for i, (nummer, vad, kod, gnamn) in enumerate(TIPS.get(bana, [])):
        if bas not in nummer:
            continue
        grupp_namn = grupp_namn or gnamn
        if vad == "banan" and not banan:
            continue
        nyckel = f"grupp {nummer[0]}" if len(nummer) > 1 else f"Turn {bas}"
        return nyckel, gnamn or namn or f"Turn {nr}", kod
    return f"Turn {bas}", grupp_namn or namn or f"Turn {nr}", None
