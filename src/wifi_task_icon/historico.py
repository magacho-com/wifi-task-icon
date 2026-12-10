"""Configuração, caminhos e histórico de medições por AP (CSV). Sem dependência de GTK."""
import csv
import json
import os
import statistics
import time
from collections import defaultdict, deque
from pathlib import Path

from .rede import classifica

_XDG_DATA = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local/share")
_XDG_CONF = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config")
DADOS = _XDG_DATA / "wifi-task-icon"
CONF = _XDG_CONF / "wifi-task-icon"
CSV_PATH = DADOS / "medicoes.csv"
NOMES_PATH = CONF / "nomes.json"
CONFIG_PATH = CONF / "config.json"

CAMPOS = ["ts", "bssid", "ssid", "canal", "sinal_dbm", "rx_mbit", "tx_mbit",
          "enviados", "recebidos", "rtt_med_ms", "rtt_max_ms"]

PADRAO = {
    "ssids": [],          # vazio = acompanha a rede em que você estiver conectado
    "intervalo": 10,      # segundos entre medições
    "scan_a_cada": 6,     # ciclos entre scans forçados (6 x 10 s = 1 min)
    "pings": 5,           # pings ao gateway por medição
    "hist_dias": 7,       # quantos dias de histórico entram nas estatísticas
}


def carrega_config():
    cfg = dict(PADRAO)
    if CONFIG_PATH.exists():
        try:
            cfg.update(json.loads(CONFIG_PATH.read_text()))
        except (OSError, ValueError) as e:
            print(f"config.json ignorado: {e}", flush=True)
    env = os.environ.get("WTI_SSIDS")
    if env:
        cfg["ssids"] = [s.strip() for s in env.split(",") if s.strip()]
    return cfg


def carrega_nomes():
    try:
        return json.loads(NOMES_PATH.read_text())
    except (OSError, ValueError):
        return {}


def salva_nomes(nomes):
    CONF.mkdir(parents=True, exist_ok=True)
    NOMES_PATH.write_text(json.dumps(nomes, indent=2, ensure_ascii=False))


class Historico:
    def __init__(self, caminho=CSV_PATH, dias=7):
        self.caminho = Path(caminho)
        self.por_ap = defaultdict(lambda: deque(maxlen=5000))
        self.ssid_de = {}
        self.caminho.parent.mkdir(parents=True, exist_ok=True)
        if self.caminho.exists():
            limite = time.time() - dias * 86400
            with self.caminho.open() as f:
                for r in csv.DictReader(f):
                    try:
                        if float(r["ts"]) >= limite:
                            self._add(r)
                    except (KeyError, TypeError, ValueError):
                        pass
        else:
            with self.caminho.open("w", newline="") as f:
                csv.writer(f).writerow(CAMPOS)

    def _add(self, r):
        self.ssid_de[r["bssid"]] = r.get("ssid", "")
        self.por_ap[r["bssid"]].append(
            (int(r["enviados"]), int(r["recebidos"]),
             float(r["rtt_med_ms"]) if r["rtt_med_ms"] else None))

    def grava(self, r):
        self._add(r)
        with self.caminho.open("a", newline="") as f:
            csv.DictWriter(f, CAMPOS).writerow(r)

    def resumo(self, bssid):
        amostras = self.por_ap.get(bssid)
        if not amostras:
            return None
        env = sum(a[0] for a in amostras)
        rec = sum(a[1] for a in amostras)
        rtts = sorted(a[2] for a in amostras if a[2] is not None)
        perda = 100 * (env - rec) / env if env else 0
        mediana = statistics.median(rtts) if rtts else None
        p90 = rtts[int(0.9 * (len(rtts) - 1))] if rtts else None
        return {"perda": perda, "mediana": mediana, "p90": p90, "n": len(amostras),
                "cor": classifica(perda, mediana)}
