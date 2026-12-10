# wifi-task-icon

Ícone de bandeja para Linux que mostra **em qual AP (access point) você está conectado** e
**a qualidade de cada AP da rede**, para descobrir qual deles está com problema.

Em redes com vários APs e o mesmo SSID (escritórios, por exemplo), "o Wi-Fi está ruim" quase
sempre quer dizer "*um* AP está ruim". O ícone mede a latência e a perda até o gateway a cada
10 s, grava tudo por AP e deixa você travar a conexão em cada um para comparar.

## O que ele mostra

**Na barra:** barras de sinal coloridas pela qualidade, mais o AP atual e o ping, ex.: `11:DD 23ms`.

| Cor | Critério (ping até o gateway, último minuto) |
|---|---|
| 🟢 | perda < 1 % e mediana < 30 ms |
| 🟡 | perda < 5 % e mediana < 150 ms |
| 🔴 | pior que isso, ou sem resposta |

**No menu:**

- AP atual: canal, sinal (dBm), taxas de download/upload do link, ping e perda.
- Todos os APs da rede, ordenados por sinal, com o histórico de quando você esteve em cada um:
  mediana, p90, % de perda e número de medições.
- **Clicar num AP trava a conexão nele** (🔒 na barra). *Voltar ao roaming automático* destrava.
- *Dar nome ao AP atual…* (ex.: "Sala 3", "Copa"): os nomes aparecem no lugar do BSSID.
- *Abrir planilha de medições*: o CSV com todas as medições.
- Notificação a cada troca de AP, inclusive as automáticas (roaming).

## Requisitos

- Linux com NetworkManager, `iw` e `ping`.
- Python 3 do sistema com PyGObject e AyatanaAppIndicator3.
- No GNOME, a extensão AppIndicator (já vem ativa no Ubuntu). KDE, XFCE, Cinnamon e afins já
  mostram ícones de bandeja.

No Ubuntu/Debian:

```bash
sudo apt install network-manager iw libnotify-bin python3-gi gir1.2-ayatanaappindicator3-0.1
```

## Instalação

```bash
git clone <url-do-repositório> wifi-task-icon
cd wifi-task-icon
./install.sh
```

Instala só para o seu usuário (sem `sudo`), em `~/.local`, e abre sozinho no login.
Para remover: `./uninstall.sh` (ou `./uninstall.sh --tudo` para apagar também o histórico).

Para rodar sem instalar:

```bash
PYTHONPATH=src /usr/bin/python3 -m wifi_task_icon
```

## Como mapear os APs

1. Fique alguns minutos em cada AP: clique nele no menu e use o computador normalmente.
2. Dê um nome a cada um conforme o lugar (*Dar nome ao AP atual…*).
3. Compare as cores, o p90 e a perda no menu, ou analise o CSV.
4. No fim, clique em *Voltar ao roaming automático*. **Enquanto estiver travado, o computador
   não troca de AP sozinho, mesmo se você mudar de sala.**

## Configuração

Por padrão ele acompanha a rede em que você estiver conectado. Para fixar um ou mais SSIDs:

```bash
wifi-task-icon --ssid Escritorio --ssid Escritorio-5G
# ou
WTI_SSIDS=Escritorio,Escritorio-5G wifi-task-icon
```

Ou crie `~/.config/wifi-task-icon/config.json` (todas as chaves são opcionais):

```json
{
  "ssids": ["Escritorio"],
  "intervalo": 10,
  "scan_a_cada": 6,
  "pings": 5,
  "hist_dias": 7
}
```

| Chave | Padrão | Significado |
|---|---|---|
| `ssids` | `[]` | SSIDs acompanhados; vazio = a rede atual |
| `intervalo` | `10` | segundos entre medições |
| `scan_a_cada` | `6` | ciclos entre scans forçados (6 × 10 s = 1 min). Scans podem causar picos pequenos de latência |
| `pings` | `5` | pings ao gateway por medição |
| `hist_dias` | `7` | dias de histórico usados nas estatísticas |

## Arquivos

| Caminho | Conteúdo |
|---|---|
| `~/.local/share/wifi-task-icon/medicoes.csv` | uma linha por medição: data, BSSID, SSID, canal, sinal, taxas, pings, RTT médio e máximo |
| `~/.config/wifi-task-icon/nomes.json` | nomes que você deu aos APs |
| `~/.config/wifi-task-icon/config.json` | configuração (opcional) |

## Como funciona

- `iw dev <if> link`: AP atual, sinal e taxas.
- `nmcli dev wifi list`: APs visíveis do SSID (com `--rescan yes` a cada `scan_a_cada` ciclos).
- `ping` até o gateway padrão: latência e perda. O gateway é o primeiro salto, então o número
  reflete o Wi-Fi e não a internet.
- **Travar num AP** grava `802-11-wireless.bssid` no perfil do NetworkManager e reconecta. O mais
  óbvio, `nmcli con up <perfil> ap <BSSID>`, não funciona: o NetworkManager passa só o SSID ao
  `wpa_supplicant`, que volta para o AP que preferir.

## Desenvolvimento

```bash
PYTHONPATH=src python3 -m unittest discover -s tests -v
```

Os módulos `rede.py` e `historico.py` não dependem de GTK e têm testes; `app.py` é a interface.

## Licença

[MIT](LICENSE)
