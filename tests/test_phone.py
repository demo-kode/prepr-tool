import json
import unittest
from ipaddress import IPv4Address
from unittest.mock import MagicMock, patch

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

    def test_forward_closes_listener_and_accepted_socket_on_timeout(self):
        connection=MagicMock()
        with patch.object(phone.socket,'create_server') as create, patch.object(phone.subprocess,'run') as run:
            server=create.return_value
            listener=server.__enter__.return_value
            listener.accept.side_effect=[(MagicMock(),('192.168.1.9',1)),(connection,('192.168.1.10',2))]
            def expire(*args,**kwargs):
                server.__exit__.assert_called_once()
                self.assertEqual(kwargs['timeout'],900)
                raise phone.subprocess.TimeoutExpired('sshd',900)
            run.side_effect=expire
            phone.serve_once('192.168.1.5','192.168.1.10',['sshd'])
            connection.shutdown.assert_called_once_with(phone.socket.SHUT_RDWR)
            connection.__exit__.assert_called_once()

    def test_no_phone_closes_listener_without_starting_ssh(self):
        with patch.object(phone.socket,'create_server') as create, patch.object(phone.subprocess,'run') as run:
            listener=create.return_value.__enter__.return_value
            listener.accept.side_effect=TimeoutError
            with self.assertRaises(SystemExit):
                phone.serve_once('192.168.1.5','192.168.1.10',['sshd'])
            self.assertLessEqual(listener.settimeout.call_args.args[0],120)
            create.return_value.__exit__.assert_called_once()
            run.assert_not_called()
