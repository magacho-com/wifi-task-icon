import argparse
import signal

from . import __version__


def main():
    p = argparse.ArgumentParser(
        prog="wifi-task-icon",
        description="Ícone de bandeja que mostra o AP Wi-Fi em uso e a qualidade de cada AP da rede.",
    )
    p.add_argument(
        "--ssid",
        action="append",
        metavar="NOME",
        help="SSID a acompanhar (pode repetir). Padrão: a rede em que você estiver.",
    )
    p.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    args = p.parse_args()

    from .app import rodar  # importa GTK só aqui, para --help funcionar sem display

    signal.signal(signal.SIGINT, signal.SIG_DFL)
    rodar(ssids=args.ssid)


if __name__ == "__main__":
    main()
