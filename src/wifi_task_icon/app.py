"""Ícone de bandeja (AppIndicator) e laço de medição."""

import statistics
import threading
import time
from collections import deque

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("AyatanaAppIndicator3", "0.1")
from gi.repository import AyatanaAppIndicator3 as AppIndicator
from gi.repository import GLib, Gtk

from . import rede
from .historico import CSV_PATH, DADOS, Historico, carrega_config, carrega_nomes, salva_nomes
from .icones import gera_icones, icone

ICONES = DADOS / "icons"
BOLA = {"verde": "🟢", "amarelo": "🟡", "vermelho": "🔴", "cinza": "⚪"}


def notifica(titulo, msg, icone_nome="network-wireless"):
    rede.sh("notify-send", "-a", "wifi-task-icon", "-i", icone_nome, titulo, msg)


class App:
    def __init__(self, ssids=None):
        self.cfg = carrega_config()
        if ssids:
            self.cfg["ssids"] = ssids
        gera_icones(ICONES)
        self.nomes = carrega_nomes()
        self.hist = Historico(dias=self.cfg["hist_dias"])
        self.dev = rede.interface_wifi()
        self.link = None
        self.ult = None  # (perda, rtt_med, rtt_max) da última medição
        self.recentes = deque(maxlen=6)
        self.aps = {}
        self.ciclo = 0
        self.ultimo_bssid = None  # último AP visto (sobrevive a desconexões)
        self.perfil = None
        self.travado = None
        self.lock = threading.Lock()
        self.acordar = threading.Event()

        self.ind = AppIndicator.Indicator.new(
            "wifi-task-icon", icone(ICONES, "cinza", 0), AppIndicator.IndicatorCategory.HARDWARE
        )
        self.ind.set_status(AppIndicator.IndicatorStatus.ACTIVE)
        self.ind.set_title("Wi-Fi: qualidade por AP")
        self.monta_menu()
        threading.Thread(target=self.laco, daemon=True).start()

    # --- utilidades ---
    def ssids(self):
        """SSIDs acompanhados: os configurados ou, se nenhum, a rede atual."""
        if self.cfg["ssids"]:
            return set(self.cfg["ssids"])
        return {self.link["ssid"]} if self.link and self.link.get("ssid") else set()

    def nome(self, bssid):
        n = self.nomes.get(bssid)
        return f"{n} ({rede.curto(bssid)})" if n else rede.curto(bssid)

    # --- laço de medição (thread) ---
    def laco(self):
        while True:
            try:
                self.mede()
            except Exception as e:  # noqa: BLE001 — nunca derrubar o ícone
                print("erro na medição:", repr(e), flush=True)
            GLib.idle_add(self.atualiza_ui)
            self.acordar.wait(self.cfg["intervalo"])
            self.acordar.clear()

    def mede(self):
        if not self.dev:
            self.dev = rede.interface_wifi()
            return

        link = rede.link_atual(self.dev)
        anterior = self.ultimo_bssid
        if link and link["bssid"] != anterior:
            self.ultimo_bssid = link["bssid"]
            if anterior:
                self.recentes.clear()
                print(f"{time.strftime('%H:%M:%S')} troca de AP {anterior} -> {link['bssid']}", flush=True)
                notifica("Wi-Fi: troca de AP", f"{self.nome(anterior)} → {self.nome(link['bssid'])}")
        perfil = rede.perfil_ativo(self.dev) if link else self.perfil
        travado = rede.bssid_travado(perfil)

        with self.lock:
            self.link, self.perfil, self.travado = link, perfil, travado
        ssids = self.ssids()

        aps = rede.lista_aps(self.dev, ssids, rescan=self.ciclo % self.cfg["scan_a_cada"] == 0) if ssids else {}
        self.ciclo += 1

        ult = None
        if link and link["ssid"] in ssids:
            gw = rede.gateway(self.dev)
            if gw:
                env, rec, med, mx = rede.ping(gw, self.cfg["pings"])
                ult = (100 * (env - rec) / env, med, mx)
                self.recentes.append((env, rec, med))
                self.hist.grava(
                    {
                        "ts": f"{time.time():.0f}",
                        "bssid": link["bssid"],
                        "ssid": link["ssid"],
                        "canal": link["canal"],
                        "sinal_dbm": link["sinal_dbm"],
                        "rx_mbit": link["rx_mbit"],
                        "tx_mbit": link["tx_mbit"],
                        "enviados": env,
                        "recebidos": rec,
                        "rtt_med_ms": f"{med:.1f}" if med is not None else "",
                        "rtt_max_ms": f"{mx:.1f}" if mx is not None else "",
                    }
                )
        with self.lock:
            self.aps = aps
            self.ult = ult

    # --- UI (thread do GTK) ---
    def qualidade_agora(self):
        if not self.recentes:
            return None, None, "cinza"
        env = sum(r[0] for r in self.recentes)
        rec = sum(r[1] for r in self.recentes)
        rtts = [r[2] for r in self.recentes if r[2] is not None]
        perda = 100 * (env - rec) / env
        rtt = statistics.median(rtts) if rtts else None
        return perda, rtt, rede.classifica(perda, rtt)

    def atualiza_ui(self):
        with self.lock:
            link, ult, travado = self.link, self.ult, self.travado
        _perda, _rtt, cor = self.qualidade_agora()
        if not link:
            self.ind.set_icon_full(icone(ICONES, "cinza", 0), "Desconectado")
            self.ind.set_label("sem Wi-Fi", "")
        else:
            pct = rede.dbm_para_pct(link["sinal_dbm"] or -100)
            self.ind.set_icon_full(icone(ICONES, cor, rede.barras(pct)), f"AP {link['bssid']}")
            txt = ("🔒" if travado else "") + (self.nomes.get(link["bssid"]) or rede.curto(link["bssid"]))
            if ult and ult[1] is not None:
                txt += f" {ult[1]:.0f}ms"
            elif ult:
                txt += " sem resposta"
            self.ind.set_label(txt, "")
        self.monta_menu()
        return False

    def item(self, menu, texto, cb=None, sensivel=True, dica=None):
        it = Gtk.MenuItem(label=texto)
        it.set_sensitive(sensivel)
        if cb:
            it.connect("activate", cb)
        if dica:
            it.set_tooltip_text(dica)
        menu.append(it)
        return it

    def monta_menu(self):
        menu = Gtk.Menu()
        with self.lock:
            link, ult, aps, travado = self.link, self.ult, dict(self.aps), self.travado

        if link:
            perda, rtt, cor = self.qualidade_agora()
            self.item(
                menu,
                f"Conectado: {self.nome(link['bssid'])}  ·  {link['ssid']}  ·  canal {link['canal']}",
                sensivel=False,
            )
            self.item(
                menu, f"Sinal {link['sinal_dbm']} dBm  ·  ↓{link['rx_mbit']} ↑{link['tx_mbit']} Mbit/s", sensivel=False
            )
            if perda is not None:
                ptxt = f"{rtt:.0f} ms" if rtt is not None else "sem resposta"
                maxtxt = f" (último: máx {ult[2]:.0f} ms)" if ult and ult[2] is not None else ""
                self.item(
                    menu,
                    f"{BOLA[cor]} Ping gateway (último minuto): {ptxt}, perda {perda:.0f}%{maxtxt}",
                    sensivel=False,
                )
        else:
            self.item(menu, "Sem conexão Wi-Fi", sensivel=False)
        if travado:
            self.item(menu, f"🔒 Travado em {self.nome(travado)} (roaming desligado)", sensivel=False)

        menu.append(Gtk.SeparatorMenuItem())
        ssids = self.ssids()
        rotulo = ", ".join(sorted(ssids)) if ssids else "(nenhuma rede)"
        self.item(menu, f"APs de {rotulo} (clique para travar nele):", sensivel=False)
        todos = dict(aps)
        for b in self.hist.por_ap:  # inclui APs com histórico fora de alcance agora
            if self.hist.ssid_de.get(b) not in ssids:
                continue
            todos.setdefault(b, {"bssid": b, "ssid": "", "canal": 0, "sinal": None})
        for ap in sorted(todos.values(), key=lambda a: -(a["sinal"] if a["sinal"] is not None else -1)):
            b = ap["bssid"]
            r = self.hist.resumo(b)
            marca = "▶ " if link and link["bssid"] == b else "    "
            sinal = f"{ap['sinal']}%" if ap["sinal"] is not None else "fora de alcance"
            canal = f"ch {ap['canal']}" if ap["canal"] else ""
            if r:
                med = f"{r['mediana']:.0f}" if r["mediana"] is not None else "–"
                p90 = f"{r['p90']:.0f}" if r["p90"] is not None else "–"
                hist = f"{BOLA[r['cor']]} mediana {med} ms · p90 {p90} ms · perda {r['perda']:.1f}% · {r['n']} medições"
            else:
                hist = "⚪ sem histórico"
            visivel = ap["sinal"] is not None
            self.item(
                menu,
                f"{marca}{self.nome(b)}  {canal}  {sinal}  —  {hist}",
                (lambda _w, bb=b: self.conecta(bb)) if visivel else None,
                sensivel=visivel,
                dica=b,
            )

        menu.append(Gtk.SeparatorMenuItem())
        self.item(menu, "Atualizar agora (scan)", self.forca_scan)
        if link:
            self.item(menu, "Dar nome ao AP atual…", lambda _w, bb=link["bssid"]: self.nomear(bb))
        self.item(
            menu,
            "Voltar ao roaming automático" + (" (destravar)" if travado else ""),
            lambda _w: self.conecta(None),
            sensivel=bool(travado),
        )
        self.item(menu, "Abrir planilha de medições", lambda _w: rede.sh("xdg-open", str(CSV_PATH)))
        self.item(menu, "Sair", lambda _w: Gtk.main_quit())
        menu.show_all()
        self.ind.set_menu(menu)

    # --- ações ---
    def forca_scan(self, _w=None):
        self.ciclo = 0
        self.acordar.set()

    def conecta(self, bssid):
        def run():
            perfil = self.perfil
            if not perfil:
                notifica("Wi-Fi", "Não achei o perfil de conexão ativo.", "dialog-error")
                return
            notifica("Wi-Fi", f"Trocando para {self.nome(bssid)}…" if bssid else "Voltando ao roaming automático…")
            ok, erro = rede.trava_bssid(perfil, bssid)
            atual = (rede.link_atual(self.dev) or {}).get("bssid")
            if not ok:
                msg = f"Falhou: {erro}"
            elif bssid and atual != bssid:
                msg = f"Pedi {self.nome(bssid)} mas conectou em {self.nome(atual)}"
            else:
                msg = f"Conectado em {self.nome(atual)}" + (" (travado)" if bssid else " (roaming automático)")
            notifica("Wi-Fi", msg, "network-wireless" if ok else "dialog-error")
            self.recentes.clear()
            self.acordar.set()

        threading.Thread(target=run, daemon=True).start()

    def nomear(self, bssid):
        d = Gtk.Dialog(title=f"Nome do AP {bssid}", flags=0)
        d.add_buttons("Cancelar", Gtk.ResponseType.CANCEL, "OK", Gtk.ResponseType.OK)
        e = Gtk.Entry(text=self.nomes.get(bssid, ""), activates_default=True)
        e.set_placeholder_text("ex.: Sala 3, Copa, Recepção")
        d.set_default_response(Gtk.ResponseType.OK)
        d.get_content_area().add(e)
        d.show_all()
        if d.run() == Gtk.ResponseType.OK:
            n = e.get_text().strip()
            if n:
                self.nomes[bssid] = n
            else:
                self.nomes.pop(bssid, None)
            salva_nomes(self.nomes)
        d.destroy()
        self.atualiza_ui()


def rodar(ssids=None):
    App(ssids)
    Gtk.main()
