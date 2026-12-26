"""Use the installed ESP32 uploader with a locally prompted, non-command-line password."""

import argparse
import getpass
import importlib.util
import inspect
import logging
import os
from pathlib import Path
import random
import socket
import sys


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host", required=True, help="Device hostname.local or IPv4 address")
    parser.add_argument("--espota", required=True, type=Path, help="Installed ESP32 core tools\\espota.py")
    parser.add_argument(
        "--firmware", type=Path,
        default=Path(os.environ["LOCALAPPDATA"]) / "ArduinoBuilds" / "NewYearPatterns" / "NewYearPatterns.ino.bin",
    )
    args = parser.parse_args()
    if not args.firmware.is_file() or not args.espota.is_file():
        parser.error("Both the compiled firmware and installed espota.py must exist.")
    if not sys.stdin.isatty():
        parser.error("Run from an interactive terminal so the OTA password can be entered privately.")
    try:
        address = socket.gethostbyname(args.host)
    except socket.gaierror:
        parser.error(
            f"Cannot resolve '{args.host}'; no upload attempted. Use the device's IPv4 address "
            "from your router's connected-device list or serial monitor. "
            "For .local names, use a hostname with letters, digits, and hyphens (no underscores), "
            "and connect the computer and panel to the same trusted LAN."
        )
    spec = importlib.util.spec_from_file_location("espota", args.espota)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    # This wrapper targets the serve API shipped with ESP32 Arduino core 3.3.8.
    if "md5_target" not in inspect.signature(module.serve).parameters:
        parser.error("Unsupported espota.py API; use the ESP32 Arduino core 3.3.8 uploader.")
    password = getpass.getpass("OTA password (not saved): ")
    if not password:
        parser.error("An OTA password is required; unauthenticated uploads are not allowed.")
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
    module.PROGRESS = True
    module.TIMEOUT = 10
    return module.serve(
        address, "0.0.0.0", 3232, random.randint(10000, 60000),
        password, False, str(args.firmware),
    )


if __name__ == "__main__":
    sys.exit(main())
