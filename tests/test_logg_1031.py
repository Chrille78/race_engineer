# Fel fran loggen 2026-10-31 (version s, 18 varv med formationsvarv och tva depastopp).
import os
import shutil
import tempfile
import unittest
import warnings
import zipfile

import paketbyggare as P
from replikbank import Replikbank
from tests.hjalp import BANK, JAG, SystemTest
from tests.test_logg_1030 import fran

MAPP = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# Det Excel lagger till nar man gor en listruta (dataverifiering) i en flik
X14 = ('<extLst><ext uri="{CCE6A557-97BC-4b89-ADB6-D9C93CAAB3DF}" '
       'xmlns:x14="http://schemas.microsoft.com/office/spreadsheetml/2009/9/main">'
       '<x14:dataValidations xmlns:xm="http://schemas.microsoft.com/office/excel/2006/main" '
       'count="1"><x14:dataValidation type="list" allowBlank="1"><x14:formula1>'
       '<xm:f>Situationer!$A$5:$A$10</xm:f></x14:formula1><xm:sqref>A5</xm:sqref>'
       '</x14:dataValidation></x14:dataValidations></ext></extLst>')


class ExcelVarning(unittest.TestCase):
    def test_ingen_varning_nar_excel_lagt_till_listruta(self):
        # Loggen: "UserWarning: Data Validation extension is not supported and will be removed"
        mapp = tempfile.mkdtemp()
        try:
            fil = os.path.join(mapp, "replikbank.xlsx")
            with zipfile.ZipFile(os.path.join(MAPP, "replikbank.xlsx")) as zin, \
                    zipfile.ZipFile(fil, "w", zipfile.ZIP_DEFLATED) as zut:
                for namn in zin.namelist():
                    data = zin.read(namn)
                    if namn.startswith("xl/worksheets/"):
                        data = data.replace(b"</worksheet>", X14.encode() + b"</worksheet>")
                    zut.writestr(namn, data)
            with warnings.catch_warnings(record=True) as w:
                warnings.simplefilter("always")
                bank = Replikbank(fil)
            self.assertEqual([str(x.message) for x in w], [])
            self.assertEqual(bank.uttal, BANK.uttal)              # allt lastes anda
            self.assertEqual(len(bank.mallar), len(BANK.mallar))
        finally:
            shutil.rmtree(mapp)


class StoppMedObetaltStraff(SystemTest):
    def stopp(self, sg_efter):
        """Stop-go kom precis fore depan (som i loggen) men avtjanas kanske inte nu."""
        s = self.s
        self.starta(varv=3, pos=8, dacktyp=18, dackalder=2, delar={"front left wing": 40})
        s.kor(1, sg=1)
        s.kor(1, pit=1, fart=80, sg=1)
        s.kor(3, pit=2, fart=80, sg=1, depa_aktiv=1, depa_ms=3000)
        s.kor(2, pit=2, fart=0, sg=1, depa_aktiv=1, depa_ms=6000, stopp_ms=1500)
        s.kor(1, pit=2, fart=0, sg=sg_efter, depa_aktiv=1, depa_ms=7000, stopp_ms=2900,
              dacktyp=17, dackalder=0, delar={})
        s.kor(4, pit=2, fart=60, sg=sg_efter, depa_aktiv=1, depa_ms=11000, stopp_ms=2900)
        return s.radio.texter()

    def test_stopptid_sags_nar_straffet_inte_avtjanades(self):
        # Loggen: stop-go 6 s fore infarten, avtjanad forst nasta stopp. Ingen stopprad kom.
        t = self.stopp(sg_efter=1)
        rad = fran(t, "depa_stopp_dack_vinge")
        self.assertTrue(rad, t)
        self.assertIn("2.9", rad[0])

    def test_ingen_stopptid_nar_straffet_avtjanades(self):
        t = self.stopp(sg_efter=0)
        stopp = [x for kod in ("depa_stopp", "depa_stopp_dack", "depa_stopp_vinge",
                               "depa_stopp_dack_vinge") for x in fran(t, kod)]
        self.assertEqual(stopp, [], t)

    def test_ingen_stopptid_efter_avtjanat_handelse(self):
        s = self.s
        self.starta(varv=3, pos=8, dacktyp=18, dackalder=2)
        s.kor(1, pit=1, fart=80)
        s.kor(3, pit=2, fart=80, depa_aktiv=1)
        s.kor(2, pit=2, fart=0, depa_aktiv=1, stopp_ms=5000)
        s.skicka(P.event("SGSV", s.st, s.frame, bytes([JAG, 0]), spelare=JAG))
        s.kor(4, pit=2, fart=60, depa_aktiv=1, stopp_ms=10200)
        t = s.radio.texter()
        self.assertEqual(fran(t, "depa_stopp"), [], t)


if __name__ == "__main__":
    unittest.main()
