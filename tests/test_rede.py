import tempfile
import unittest
from pathlib import Path

from wifi_task_icon import rede
from wifi_task_icon.historico import Historico

IW_LINK = """Connected to 02:11:22:33:44:01 (on wlp0s20f3)
\tSSID: Escritorio
\tfreq: 5280.0
\tsignal: -64 dBm
\trx bitrate: 432.3 MBit/s 80MHz HE-MCS 4 HE-NSS 2
\ttx bitrate: 135.4 MBit/s HE-MCS 11 HE-NSS 1
"""

NMCLI = r"""02\:11\:22\:33\:44\:02:Escritorio:140:79
02\:11\:22\:33\:44\:01:Escritorio:56:55
02\:99\:99\:99\:99\:99:Vizinho:6:89
AA\:BB\:CC\:DD\:EE\:FF:Com\:dois-pontos:1:10
"""

PING_OK = """--- 192.168.0.1 ping statistics ---
5 packets transmitted, 4 received, 20% packet loss, time 806ms
rtt min/avg/max/mdev = 2.401/4.512/9.034/2.100 ms
"""

PING_FALHA = """--- 192.168.0.1 ping statistics ---
5 packets transmitted, 0 received, 100% packet loss, time 4101ms
"""


class TestRede(unittest.TestCase):
    def test_canal(self):
        self.assertEqual(rede.canal_de(2412), 1)
        self.assertEqual(rede.canal_de(2484), 14)
        self.assertEqual(rede.canal_de(5280), 56)
        self.assertEqual(rede.canal_de(5700), 140)
        self.assertEqual(rede.canal_de(5955), 1)  # 6 GHz

    def test_classifica(self):
        self.assertEqual(rede.classifica(0, 5), "verde")
        self.assertEqual(rede.classifica(2, 50), "amarelo")
        self.assertEqual(rede.classifica(0, 500), "vermelho")
        self.assertEqual(rede.classifica(25, 5), "vermelho")
        self.assertEqual(rede.classifica(0, None), "vermelho")

    def test_barras_e_pct(self):
        self.assertEqual(rede.barras(None), 0)
        self.assertEqual(rede.barras(5), 1)
        self.assertEqual(rede.barras(100), 4)
        self.assertEqual(rede.dbm_para_pct(-64), 72)
        self.assertEqual(rede.dbm_para_pct(-30), 100)

    def test_parse_iw_link(self):
        info = rede.parse_iw_link(IW_LINK)
        self.assertEqual(info["bssid"], "02:11:22:33:44:01")
        self.assertEqual(info["ssid"], "Escritorio")
        self.assertEqual(info["canal"], 56)
        self.assertEqual(info["sinal_dbm"], "-64")
        self.assertEqual(info["rx_mbit"], "432.3")
        self.assertIsNone(rede.parse_iw_link("Not connected."))

    def test_parse_nmcli_aps(self):
        aps = rede.parse_nmcli_aps(NMCLI, {"Escritorio"})
        self.assertEqual(set(aps), {"02:11:22:33:44:02", "02:11:22:33:44:01"})
        self.assertEqual(aps["02:11:22:33:44:02"]["canal"], 140)
        self.assertEqual(aps["02:11:22:33:44:01"]["sinal"], 55)
        self.assertIn("AA:BB:CC:DD:EE:FF", rede.parse_nmcli_aps(NMCLI, {"Com:dois-pontos"}))

    def test_parse_ping(self):
        self.assertEqual(rede.parse_ping(PING_OK, 5), (5, 4, 4.512, 9.034))
        self.assertEqual(rede.parse_ping(PING_FALHA, 5), (5, 0, None, None))
        self.assertEqual(rede.parse_ping("", 5), (5, 0, None, None))


class TestHistorico(unittest.TestCase):
    def test_grava_e_resume(self):
        with tempfile.TemporaryDirectory() as d:
            caminho = Path(d) / "m.csv"
            h = Historico(caminho)
            for rtt in (2.0, 4.0, 6.0):
                h.grava(
                    {
                        "ts": "9999999999",
                        "bssid": "AA",
                        "ssid": "X",
                        "canal": 1,
                        "sinal_dbm": -50,
                        "rx_mbit": "",
                        "tx_mbit": "",
                        "enviados": 5,
                        "recebidos": 5,
                        "rtt_med_ms": str(rtt),
                        "rtt_max_ms": "",
                    }
                )
            h.grava(
                {
                    "ts": "9999999999",
                    "bssid": "AA",
                    "ssid": "X",
                    "canal": 1,
                    "sinal_dbm": -50,
                    "rx_mbit": "",
                    "tx_mbit": "",
                    "enviados": 5,
                    "recebidos": 0,
                    "rtt_med_ms": "",
                    "rtt_max_ms": "",
                }
            )
            r = h.resumo("AA")
            self.assertEqual(r["n"], 4)
            self.assertEqual(r["mediana"], 4.0)
            self.assertAlmostEqual(r["perda"], 25.0)
            self.assertEqual(r["cor"], "vermelho")  # 25 % de perda
            self.assertIsNone(h.resumo("BB"))
            # relê do disco
            self.assertEqual(Historico(caminho).resumo("AA")["n"], 4)


if __name__ == "__main__":
    unittest.main()
