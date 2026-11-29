# Telemetritest for F1 25
# Visar om data kommer fran spelet, vilket format det ar och vilka paket som skickas.
# Stang av med Ctrl+C.

import socket
import struct
import time

PORT = 20777

NAMN = {
    0: "Motion", 1: "Session", 2: "Lap Data", 3: "Event", 4: "Participants",
    5: "Car Setups", 6: "Car Telemetry", 7: "Car Status", 8: "Final Classification",
    9: "Lobby Info", 10: "Car Damage", 11: "Session History", 12: "Tyre Sets",
    13: "Motion Ex", 14: "Time Trial", 15: "Lap Positions",
}

sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
sock.bind(("0.0.0.0", PORT))
sock.settimeout(1.0)

print(f"Lyssnar pa port {PORT}. Starta en session i F1 25 ...")

antal = {}
format_sett = None
senast = time.time()

try:
    while True:
        try:
            data, _ = sock.recvfrom(4096)
        except socket.timeout:
            data = None

        if data and len(data) >= 29:
            paketformat = struct.unpack_from("<H", data, 0)[0]
            paket_id = data[6]
            if format_sett != paketformat:
                format_sett = paketformat
                print(f"\nData kommer! Format: {paketformat}")
            antal[paket_id] = antal.get(paket_id, 0) + 1

            # Event-paket: visa koden, t.ex. BUTN (knapp), SCAR (safety car), OVTK (omkorning)
            if paket_id == 3 and len(data) >= 33:
                kod = data[29:33].decode("ascii", errors="replace")
                print(f"  Event: {kod}")

        if time.time() - senast >= 3:
            senast = time.time()
            if antal:
                rad = ", ".join(f"{NAMN.get(i, f'Okand ({i})')}: {n}" for i, n in sorted(antal.items()))
                print(f"Senaste 3 sek -> {rad}")
                antal = {}
            else:
                print("Ingen data an ...")
except KeyboardInterrupt:
    print("\nAvslutat.")
