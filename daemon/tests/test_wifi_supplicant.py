import os
import sys
import unittest
from contextlib import nullcontext
from unittest.mock import patch

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
from internal_apps import supplicant


class SupplicantTests(unittest.TestCase):
    def test_encoded_ssid(self):
        self.assertEqual(supplicant.ssid_bytes(r'Lab\x20\xe7\xbd\x91\\5'), 'Lab 网\\5'.encode())

    def exercise_connect(self, fail_save=False):
        calls = []
        def reply(sock, command):
            calls.append(command)
            if command == 'STATUS':
                return 'wpa_state=COMPLETED\nid=' + ('0' if len(calls) == 1 else '4')
            if command == 'LIST_NETWORKS':
                return 'network id / ssid / bssid / flags\n0\toriginal\tany\t[CURRENT]\n1\toffline\tany\t[DISABLED]'
            if command == 'ADD_NETWORK':
                return '4'
            if command == 'SAVE_CONFIG' and fail_save:
                raise RuntimeError('WiFi SAVE_CONFIG: FAIL')
            return 'OK'
        with patch.object(supplicant, 'control', return_value=nullcontext(None)), patch.object(supplicant, 'request', side_effect=reply):
            if fail_save:
                with self.assertRaisesRegex(RuntimeError, 'SAVE_CONFIG'):
                    supplicant.connect('lab', 'WPA-PSK', 'example-key')
            else:
                supplicant.connect('lab', 'WPA-PSK', 'example-key')
        return calls

    def test_new_network_preserves_other_profiles(self):
        calls = self.exercise_connect()
        self.assertIn('SET_NETWORK 4 ssid 6c6162', calls)
        self.assertIn('ENABLE_NETWORK 0', calls)
        self.assertNotIn('ENABLE_NETWORK 1', calls)
        self.assertNotIn('example-key', str(calls))
        self.assertEqual(calls[-1], 'SAVE_CONFIG')

    def test_failed_save_restores_previous_network(self):
        calls = self.exercise_connect(fail_save=True)
        self.assertIn('REMOVE_NETWORK 4', calls)
        self.assertIn('SELECT_NETWORK 0', calls)
        self.assertNotIn('ENABLE_NETWORK 1', calls)
