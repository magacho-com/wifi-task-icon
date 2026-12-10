import argparse
import signal

from . import __version__


def main():
    p = argparse.ArgumentParser(
        prog="wifi-task-icon",
        description="Tray icon that shows the Wi-Fi AP in use and the quality of every AP in the network.",
    )
    p.add_argument(
        "--ssid",
        action="append",
        metavar="NAME",
        help="SSID to track (repeatable). Default: whichever network you are on.",
    )
    p.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    args = p.parse_args()

    from .app import run  # import GTK only here, so --help works without a display

    signal.signal(signal.SIGINT, signal.SIG_DFL)
    run(ssids=args.ssid)


if __name__ == "__main__":
    main()
