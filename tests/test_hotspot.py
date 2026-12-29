"""Run with python3 -m unittest discover -s tests. No admin privileges required."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'desktop'))
import hotspot_firewall as fw

SCOPE=('wlan0','192.168.43.0/24','192.168.43.42')


class ScopeTests(unittest.TestCase):
    def test_actual_prefix_and_invalid_interfaces(self):
        def detect(dev, mask, host='192.168.43.42'):
            links=[dict(ifname=dev,addr_info=[dict(local=host,scope='global',prefixlen=mask)])]
            return fw.wifi_scope(host,links)
        self.assertEqual(detect('wlan0',24),SCOPE)
        self.assertEqual(detect('wlo1',27)[1],'192.168.43.32/27')
        for dev,mask in [('docker0',24),('wg0',24),('wl0',0),('wl0',8),('wl0',32),('wl0 -j',24)]:
            self.assertIsNone(detect(dev,mask))
        self.assertIsNone(detect('wl0',24,'8.8.8.8'))

    def test_narrow_unique_rules(self):
        cmd=fw.unit_command(SCOPE,'hermes-a123456789abcdef',123)
        add,delete=[p.split('=/usr/bin/iptables ')[1] for p in cmd if '=/usr/bin/iptables ' in p]
        self.assertEqual(add.replace(' -A ',' -D '),delete)
        self.assertIn('-i wlan0 -s 192.168.43.0/24 -d 192.168.43.42/32 -p tcp --dport 8890',add)
        self.assertIn('--comment hermes-a123456789abcdef',add)
        self.assertNotIn('/usr/bin/ufw',cmd)

    def test_previous_rule_detection(self):
        old='### tuple ### allow tcp 8890 192.168.43.42 any 192.168.43.1 in_wlan0 comment='+fw.TAG.encode().hex()
        self.assertEqual(fw.saved_rules(old),[('wlan0','192.168.43.1','192.168.43.42')])
        self.assertEqual(fw.saved_rules(old+'ff'),[])


@unittest.skipUnless(os.environ.get('HERMES_TEST_SYSTEMD')=='1','optional systemd user integration tests')
class LifetimeTests(unittest.TestCase):
    def simulate(self,crash=False,cancel=False):
        # Real systemd user manager and pipe lifetime. Substitute a recorder
        # for BOTH privileged commands. Never invoke sudo or touch firewall rules.
        with tempfile.TemporaryDirectory() as directory:
            log=Path(directory)/'events'
            recorder=Path(directory)/'record'
            recorder.write_text('#!/bin/sh\necho "$@" >> "'+str(log)+'"\n')
            recorder.chmod(0o700)
            watch=subprocess.Popen(['/usr/bin/cat'],stdin=subprocess.PIPE,stdout=subprocess.DEVNULL)
            unit='hermes-'+fw.secrets.token_hex(8)
            cmd=fw.unit_command(SCOPE,unit,watch.pid)
            cmd=[v.replace('/usr/bin/iptables',str(recorder)) for v in cmd]
            self.assertFalse(any('iptables' in v for v in cmd))
            try:
                if cancel:
                    watch.stdin.close()
                    watch.wait(timeout=2)
                subprocess.run([cmd[0],'--user',*cmd[1:]],check=True,timeout=6)
                if cancel:
                    self.assertFalse(log.exists())
                    return
                self.assertIn(' -A ',log.read_text())
                if crash:
                    watch.kill()
                watch.stdin.close()
                watch.wait(timeout=2)
                for _ in range(40):
                    if len(log.read_text().splitlines())>=2: break
                    time.sleep(.1)
                add,delete=log.read_text().splitlines()
                self.assertEqual(add.replace(' -A ',' -D '),delete)
            finally:
                watch.stdin.close()
                watch.wait(timeout=2)

    def test_stop(self):
        self.simulate()

    def test_watcher_exit(self):
        self.simulate(crash=True)

    def test_late_authorization(self):
        self.simulate(cancel=True)
