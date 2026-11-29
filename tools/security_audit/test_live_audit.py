import argparse
from pathlib import Path
import tempfile
import unittest
import sys
from live_audit import Runner, redact, nmap_assess, malware_assess

class LiveTests(unittest.TestCase):
    def test_risk_does_not_treat_open_challenge_port_as_intrusion(self):
        self.assertEqual(nmap_assess(0,'80/tcp open http')[0],'OBSERVED')
        self.assertEqual(nmap_assess(0,'5432/tcp open postgresql')[0],'REVIEW')
        self.assertEqual(malware_assess(2,'SCANNER_MISSING')[0],'NOT_VERIFIED')
        self.assertEqual(malware_assess(0,'EICAR_DETECTED APPLICATION_SCAN_CLEAN')[0],'OBSERVED')

    def test_log_redacts_headers_and_flags(self):
        value=redact('FLAG{secret}\nX-Team-Token: secret-value')
        self.assertNotIn('secret',value)

    def test_command_output_exit_and_manifest_are_retained(self):
        with tempfile.TemporaryDirectory() as d:
            r=Runner(argparse.Namespace(output=Path(d)))
            code,_=r.run('test','fixture',[sys.executable,'-u','-c',"print('fixture line',flush=True);raise SystemExit(7)"])
            self.assertEqual(code,7)
            r.save()
            log=next((r.folder/'test').glob('*.txt')).read_text(encoding='utf-8-sig')
            self.assertIn('LENH DANG CHAY:',log)
            self.assertIn('fixture line',log)
            self.assertIn('EXIT_CODE: 7',log)
            self.assertTrue((r.folder/'SHA256SUMS.txt').exists())

if __name__=='__main__':unittest.main()
