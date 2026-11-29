# Alla mallar och repliker som koden anvander finns, och variablerna stammer.
import ast
import glob
import os
import string
import unittest

from openpyxl import load_workbook

from replikbank import STANDARD_MALLAR
from tests.hjalp import BANK, MAPP


def variabler(text):
    return {f for _, f, _, _ in string.Formatter().parse(text) if f}


def anrop_i_koden():
    """(kod, {nyckelord}) for varje .mall("kod", ...)-anrop i programmet."""
    ut = []
    for fil in glob.glob(os.path.join(MAPP, "*.py")):
        with open(fil, encoding="utf-8") as f:
            trad = ast.parse(f.read())
        for nod in ast.walk(trad):
            if (isinstance(nod, ast.Call) and getattr(nod.func, "attr", None) in
                    ("mall", "stall_fraga", "foljdfraga", "sag_hort") and nod.args
                    and isinstance(nod.args[0], ast.Constant)):
                namn = set()
                for kw in nod.keywords:
                    if kw.arg:
                        namn.add(kw.arg)
                    elif isinstance(kw.value, ast.Dict):
                        namn |= {k.value for k in kw.value.keys}
                namn -= {"prio", "amne", "tyst"}
                ut.append((os.path.basename(fil), nod.args[0].value, namn))
    return ut


class Mallar(unittest.TestCase):
    def test_alla_koder_finns_med_ratt_variabler(self):
        fel = []
        for fil, kod, namn in anrop_i_koden():
            if kod in ("ja", "nej"):
                continue
            texter = BANK.mallar.get(kod)
            if not texter:
                fel.append(f"{fil}: mallen {kod} saknas")
                continue
            for t in texter:
                saknas = variabler(t) - namn
                if saknas:
                    fel.append(f"{fil}: {kod} '{t}' behover {saknas}, koden ger {namn}")
        self.assertEqual(fel, [])

    def test_varje_mall_kan_fyllas(self):
        for kod, texter in BANK.mallar.items():
            for t in texter:
                t.format(**{v: "1" for v in variabler(t)})

    def test_excel_kolumnen_variabler_stammer(self):
        ws = load_workbook(os.path.join(MAPP, "replikbank.xlsx"), read_only=True)["Mallar"]
        for kod, text, var, *_ in ws.iter_rows(min_row=5, values_only=True):
            if kod and text:
                angivna = {v.strip() for v in str(var or "").split(",") if v.strip()}
                self.assertEqual(variabler(text), angivna, f"{kod}: {text}")

    def test_situationer_har_repliker_och_prioritet(self):
        for sit in ["safety_car", "red_flag", "damage", "rain_coming", "position_gained",
                    "position_lost", "tyre_wear", "fastest_lap", "idle_joke"]:
            self.assertTrue(BANK.repliker.get(sit), sit)
            self.assertIn(sit, BANK.prio)

    def test_reservmallar_finns_ocksa_i_excel(self):
        ws = load_workbook(os.path.join(MAPP, "replikbank.xlsx"), read_only=True)["Mallar"]
        i_excel = {r[0] for r in ws.iter_rows(min_row=5, values_only=True) if r[0]}
        self.assertEqual(set(STANDARD_MALLAR) - i_excel, set())


if __name__ == "__main__":
    unittest.main()


class Versioner(unittest.TestCase):
    def test_alla_moduler_har_samma_version(self):
        import importlib
        import race_engineer
        for m, v in race_engineer.FORVANTAT.items():
            self.assertEqual(importlib.import_module(m).VERSION, v, m)
