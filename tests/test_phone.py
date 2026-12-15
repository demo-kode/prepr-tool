import json
import unittest
from ipaddress import IPv4Address
from unittest.mock import patch

from tooling import phone


class PhoneTests(unittest.TestCase):
    def route(self, wifi, device='wlan0', host='192.168.1.5', peer='192.168.1.10', **extra):
        route = json.dumps([dict(dev=device, prefsrc=host, **extra)])
        with patch.object(phone.subprocess, 'check_output', return_value=route), \
             patch.object(phone.Path, 'is_dir', return_value=device == 'wlan0'):
            return str(phone.local_address(IPv4Address(peer), wifi))

    def test_same_wifi_requires_direct_private_wireless_route(self):
        self.assertEqual(self.route(True), '192.168.1.5')
        for invalid in [dict(device='eth0'), dict(gateway='192.168.1.1'), dict(peer='8.8.8.8'),
                        dict(host='0.0.0.0'), dict(host='127.0.0.1'), dict(peer='192.168.1.5')]:
            with self.subTest(invalid=invalid), self.assertRaises(SystemExit):
                self.route(True, **invalid)

    def test_netbird_never_falls_back_to_wifi(self):
        with self.assertRaises(SystemExit):
            self.route(False)
        self.assertEqual(self.route(False, 'wt0', '100.64.1.2', '100.64.1.3'), '100.64.1.2')
