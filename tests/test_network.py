import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from wifi_task_icon import history, network
from wifi_task_icon.history import FIELDS, LEGACY_FIELDS, History, migrate_legacy_files

IW_LINK = """Connected to 02:11:22:33:44:01 (on wlp0s20f3)
\tSSID: Office
\tfreq: 5280.0
\tsignal: -64 dBm
\trx bitrate: 432.3 MBit/s 80MHz HE-MCS 4 HE-NSS 2
\ttx bitrate: 135.4 MBit/s HE-MCS 11 HE-NSS 1
"""

NMCLI = r"""02\:11\:22\:33\:44\:02:Office:140:79
02\:11\:22\:33\:44\:01:Office:56:55
02\:99\:99\:99\:99\:99:Neighbour:6:89
AA\:BB\:CC\:DD\:EE\:FF:With\:colon:1:10
"""

PING_OK = """--- 192.168.0.1 ping statistics ---
5 packets transmitted, 4 received, 20% packet loss, time 806ms
rtt min/avg/max/mdev = 2.401/4.512/9.034/2.100 ms
"""

PING_FAIL = """--- 192.168.0.1 ping statistics ---
5 packets transmitted, 0 received, 100% packet loss, time 4101ms
"""


def row(rtt, received=5):
    return {
        "ts": "9999999999",
        "bssid": "AA",
        "ssid": "X",
        "channel": 1,
        "signal_dbm": -50,
        "rx_mbit": "",
        "tx_mbit": "",
        "sent": 5,
        "received": received,
        "rtt_avg_ms": str(rtt) if rtt is not None else "",
        "rtt_max_ms": "",
    }


class TestNetwork(unittest.TestCase):
    def test_channel(self):
        self.assertEqual(network.channel_of(2412), 1)
        self.assertEqual(network.channel_of(2484), 14)
        self.assertEqual(network.channel_of(5280), 56)
        self.assertEqual(network.channel_of(5700), 140)
        self.assertEqual(network.channel_of(5955), 1)  # 6 GHz

    def test_classify(self):
        self.assertEqual(network.classify(0, 5), "green")
        self.assertEqual(network.classify(2, 50), "yellow")
        self.assertEqual(network.classify(0, 500), "red")
        self.assertEqual(network.classify(25, 5), "red")
        self.assertEqual(network.classify(0, None), "red")

    def test_bars_and_pct(self):
        self.assertEqual(network.bars(None), 0)
        self.assertEqual(network.bars(5), 1)
        self.assertEqual(network.bars(100), 4)
        self.assertEqual(network.dbm_to_pct(-64), 72)
        self.assertEqual(network.dbm_to_pct(-30), 100)

    def test_parse_iw_link(self):
        info = network.parse_iw_link(IW_LINK)
        self.assertEqual(info["bssid"], "02:11:22:33:44:01")
        self.assertEqual(info["ssid"], "Office")
        self.assertEqual(info["channel"], 56)
        self.assertEqual(info["signal_dbm"], "-64")
        self.assertEqual(info["rx_mbit"], "432.3")
        self.assertIsNone(network.parse_iw_link("Not connected."))

    def test_parse_nmcli_aps(self):
        aps = network.parse_nmcli_aps(NMCLI, {"Office"})
        self.assertEqual(set(aps), {"02:11:22:33:44:02", "02:11:22:33:44:01"})
        self.assertEqual(aps["02:11:22:33:44:02"]["channel"], 140)
        self.assertEqual(aps["02:11:22:33:44:01"]["signal"], 55)
        self.assertIn("AA:BB:CC:DD:EE:FF", network.parse_nmcli_aps(NMCLI, {"With:colon"}))

    def test_parse_ping(self):
        self.assertEqual(network.parse_ping(PING_OK, 5), (5, 4, 4.512, 9.034))
        self.assertEqual(network.parse_ping(PING_FAIL, 5), (5, 0, None, None))
        self.assertEqual(network.parse_ping("", 5), (5, 0, None, None))


class TestHistory(unittest.TestCase):
    def test_record_and_summary(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "m.csv"
            h = History(path)
            for rtt in (2.0, 4.0, 6.0):
                h.record(row(rtt))
            h.record(row(None, received=0))
            s = h.summary("AA")
            self.assertEqual(s["n"], 4)
            self.assertEqual(s["median"], 4.0)
            self.assertAlmostEqual(s["loss"], 25.0)
            self.assertEqual(s["color"], "red")  # 25 % loss
            self.assertIsNone(h.summary("BB"))
            # re-read from disk
            self.assertEqual(History(path).summary("AA")["n"], 4)


class TestLegacyMigration(unittest.TestCase):
    def test_migrates_v01_files_keeping_rows(self):
        with tempfile.TemporaryDirectory() as d:
            data, conf = Path(d) / "data", Path(d) / "conf"
            data.mkdir()
            conf.mkdir()
            (data / "medicoes.csv").write_text(",".join(LEGACY_FIELDS) + "\r\n9999999999,AA,X,1,-50,,,5,4,3.0,\r\n")
            (conf / "nomes.json").write_text(json.dumps({"AA": "Room 3"}))

            migrate_legacy_files(data, conf)

            self.assertFalse((data / "medicoes.csv").exists())
            self.assertFalse((conf / "nomes.json").exists())
            self.assertEqual(json.loads((conf / "names.json").read_text()), {"AA": "Room 3"})
            new_csv = data / "measurements.csv"
            self.assertEqual(new_csv.read_text().splitlines()[0], ",".join(FIELDS))
            # rows are kept byte for byte, CRLF included (csv writes \r\n)
            self.assertEqual(new_csv.read_bytes().split(b"\r\n", 1)[1], b"9999999999,AA,X,1,-50,,,5,4,3.0,\r\n")
            s = History(new_csv).summary("AA")
            self.assertEqual((s["n"], s["median"]), (1, 3.0))

    def test_leaves_unknown_header_and_existing_files_alone(self):
        with tempfile.TemporaryDirectory() as d:
            data = Path(d)
            (data / "medicoes.csv").write_text("something,else\r\n")
            migrate_legacy_files(data, data)
            self.assertTrue((data / "medicoes.csv").exists())
            self.assertFalse((data / "measurements.csv").exists())

            (data / "nomes.json").write_text("{}")
            (data / "names.json").write_text('{"BB": "new"}')
            migrate_legacy_files(data, data)
            self.assertEqual((data / "names.json").read_text(), '{"BB": "new"}')

    def test_config_accepts_legacy_keys(self):
        with tempfile.TemporaryDirectory() as d:
            cfg_path = Path(d) / "config.json"
            cfg_path.write_text(json.dumps({"intervalo": 30, "hist_dias": 2, "pings": 3}))
            with mock.patch.object(history, "CONFIG_PATH", cfg_path), mock.patch.dict("os.environ", {}, clear=False):
                cfg = history.load_config()
            self.assertEqual((cfg["interval"], cfg["history_days"], cfg["pings"]), (30, 2, 3))
            self.assertNotIn("intervalo", cfg)


if __name__ == "__main__":
    unittest.main()
