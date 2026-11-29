# Resursmatning - skriver ut hur mycket programmet belastar datorn.

import os
import time

try:
    import psutil
    _proc = psutil.Process()
except ImportError:      # valfritt: pip install psutil for RAM-matning
    _proc = None


class Resurs:
    def __init__(self, intervall):
        self.intervall = intervall
        self._t0, self._cpu0, self.paket = time.time(), time.process_time(), 0

    def tick(self, nu, radio):
        if not self.intervall or nu - self._t0 < self.intervall:
            return
        dt = nu - self._t0
        cpu = (time.process_time() - self._cpu0) / dt * 100
        ram = f"{_proc.memory_info().rss / 1e6:.0f} MB" if _proc else "? MB (installera psutil)"
        tts = radio.tts_tider
        tts_txt = f", rost {sum(tts) / len(tts):.2f} s/replik" if tts else ""
        print(f"  [resurs] CPU {cpu / (os.cpu_count() or 1):.2f} % av datorn "
              f"({cpu:.1f} % av en karna), RAM {ram}, {self.paket / dt:.0f} paket/s{tts_txt}")
        self._t0, self._cpu0, self.paket = nu, time.process_time(), 0
