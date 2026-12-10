"""Leitura do estado do Wi-Fi (iw, nmcli, ip, ping). Sem dependência de GTK."""

import re
import subprocess


def sh(*cmd, timeout=20):
    try:
        return subprocess.run(cmd, check=False, capture_output=True, text=True, timeout=timeout).stdout
    except (subprocess.TimeoutExpired, FileNotFoundError):
        return ""


def curto(bssid):
    """Últimos dois octetos do BSSID, o bastante para distinguir APs de uma rede."""
    return bssid[-5:].upper() if bssid else "--"


def canal_de(freq_mhz):
    f = int(freq_mhz)
    if 2412 <= f <= 2472:
        return (f - 2407) // 5
    if f == 2484:
        return 14
    if 5000 <= f <= 5900:
        return (f - 5000) // 5
    if 5955 <= f <= 7115:
        return (f - 5950) // 5
    return 0


def dbm_para_pct(dbm):
    """Mesma escala aproximada do NetworkManager: -100 dBm = 0 %, -50 dBm = 100 %."""
    return min(100, max(0, 2 * (int(dbm) + 100)))


def classifica(perda, rtt, limites=(1, 30, 5, 150)):
    """'verde' / 'amarelo' / 'vermelho' a partir da perda (%) e do RTT (ms) até o gateway."""
    perda_ok, rtt_ok, perda_alerta, rtt_alerta = limites
    if rtt is None or perda >= 20:
        return "vermelho"
    if perda < perda_ok and rtt < rtt_ok:
        return "verde"
    if perda < perda_alerta and rtt < rtt_alerta:
        return "amarelo"
    return "vermelho"


def barras(sinal_pct):
    return 0 if sinal_pct is None else min(4, max(1, round(sinal_pct / 25)))


# ---------------------------------------------------------------- parsers
def parse_iw_link(texto):
    m = re.search(r"Connected to ([0-9a-fA-F:]{17})", texto)
    if not m:
        return None
    info = {"bssid": m.group(1).upper()}
    for chave, rx in (
        ("ssid", r"SSID: (.*)"),
        ("freq", r"freq: ([\d.]+)"),
        ("sinal_dbm", r"signal: (-?\d+)"),
        ("rx_mbit", r"rx bitrate: ([\d.]+)"),
        ("tx_mbit", r"tx bitrate: ([\d.]+)"),
    ):
        mm = re.search(rx, texto)
        info[chave] = mm.group(1).strip() if mm else ""
    info["canal"] = canal_de(float(info["freq"])) if info["freq"] else 0
    return info


def separa_nmcli(linha):
    """Divide uma linha de `nmcli -t`, respeitando os ':' escapados como '\\:'."""
    return [p.replace("\\:", ":").replace("\\\\", "\\") for p in re.split(r"(?<!\\):", linha)]


def parse_nmcli_aps(texto, ssids):
    """Saída de `nmcli -t -f BSSID,SSID,CHAN,SIGNAL dev wifi list` → {bssid: ap}."""
    aps = {}
    for linha in texto.splitlines():
        partes = separa_nmcli(linha)
        if len(partes) < 4 or partes[1] not in ssids:
            continue
        bssid = partes[0].upper()
        aps[bssid] = {"bssid": bssid, "ssid": partes[1], "canal": int(partes[2] or 0), "sinal": int(partes[3] or 0)}
    return aps


def parse_ping(texto, enviados_padrao):
    """Saída de `ping -q` → (enviados, recebidos, rtt_médio_ms, rtt_máx_ms)."""
    m = re.search(r"(\d+) packets transmitted, (\d+) received", texto)
    if not m:
        return enviados_padrao, 0, None, None
    env, rec = int(m.group(1)), int(m.group(2))
    r = re.search(r"= [\d.]+/([\d.]+)/([\d.]+)/", texto)
    return env, rec, (float(r.group(1)) if r else None), (float(r.group(2)) if r else None)


# ---------------------------------------------------------------- sistema
def interface_wifi():
    for linha in sh("nmcli", "-t", "-f", "DEVICE,TYPE", "dev").splitlines():
        dev, _, tipo = linha.partition(":")
        if tipo == "wifi":
            return dev
    return None


def link_atual(dev):
    return parse_iw_link(sh("iw", "dev", dev, "link"))


def gateway(dev):
    for linha in sh("ip", "route", "show", "default", "dev", dev).splitlines():
        p = linha.split()
        if "via" in p:
            return p[p.index("via") + 1]
    return None


def ping(alvo, n=5):
    out = sh("ping", "-n", "-q", "-c", str(n), "-i", "0.2", "-W", "1", alvo, timeout=15)
    return parse_ping(out, n)


def lista_aps(dev, ssids, rescan):
    out = sh(
        "nmcli",
        "-t",
        "-f",
        "BSSID,SSID,CHAN,SIGNAL",
        "dev",
        "wifi",
        "list",
        "ifname",
        dev,
        "--rescan",
        "yes" if rescan else "no",
        timeout=40,
    )
    return parse_nmcli_aps(out, ssids)


def perfil_ativo(dev):
    """Nome do perfil do NetworkManager ativo no dispositivo (pode diferir do SSID)."""
    for linha in sh("nmcli", "-t", "-f", "NAME,DEVICE", "con", "show", "--active").splitlines():
        partes = separa_nmcli(linha)
        if len(partes) >= 2 and partes[1] == dev:
            return partes[0]
    return None


def bssid_travado(perfil):
    if not perfil:
        return None
    out = sh("nmcli", "-g", "802-11-wireless.bssid", "con", "show", "id", perfil).strip()
    return out.replace("\\", "").upper() or None


def trava_bssid(perfil, bssid):
    """Grava (ou limpa, com bssid=None) o BSSID fixo do perfil e reconecta.

    `nmcli con up ... ap BSSID` não basta: o NetworkManager entrega só o SSID ao
    wpa_supplicant, que volta para o AP que preferir. Com 802-11-wireless.bssid
    no perfil, ele fica preso ao AP pedido até a trava ser removida.
    Retorna (ok, mensagem_de_erro).
    """
    mod = subprocess.run(
        ["nmcli", "con", "modify", "id", perfil, "802-11-wireless.bssid", bssid or ""],
        check=False,
        capture_output=True,
        text=True,
        timeout=30,
    )
    if mod.returncode != 0:
        return False, f"não consegui alterar o perfil: {mod.stderr.strip()}"
    up = subprocess.run(["nmcli", "con", "up", "id", perfil], check=False, capture_output=True, text=True, timeout=90)
    if up.returncode != 0:
        return False, up.stderr.strip()
    return True, ""
