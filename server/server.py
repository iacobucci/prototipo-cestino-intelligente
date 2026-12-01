#!/usr/bin/env python3
"""
Web Server for Cestino Intelligente.
Designed to run in Termux on BlackBerry Key2 (with root) and on Linux host.

Features:
- Serves the pre-bundled web application (static dist).
- Exposes REST API for sorting triggers, panic override buttons, and servo status.
- Communicates with Arduino via PyUSB (or PySerial / Virtual Mock).
- Pure Python standard library HTTP server + multithreading (zero fragile pip web framework dependencies).
"""

import argparse
import os
import json
import time
import socket
import logging
from pathlib import Path
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
import urllib.parse

from arduino_usb import ArduinoController

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s"
)
logger = logging.getLogger("CestinoServer")

BASE_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = BASE_DIR.parent
DIST_DIR = PROJECT_ROOT / "web" / "dist"

HOST = "0.0.0.0"
PORT = 8080

arduino = None


def get_local_ip():
    """Returns local LAN IP for display so users can connect their phone/browser."""
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return "127.0.0.1"


class CestinoHTTPHandler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        # Serve from DIST_DIR if it exists, otherwise fall back to web/
        serve_dir = DIST_DIR if DIST_DIR.exists() else (PROJECT_ROOT / "web")
        super().__init__(*args, directory=str(serve_dir), **kwargs)

    def log_message(self, format, *args):
        # Filter out noisy repetitive status polling from console
        if "/api/status" not in args[0]:
            logger.info("%s - - [%s] %s" % (self.client_address[0], self.log_date_time_string(), format % args))

    def _send_json(self, status_code: int, data: dict):
        body = json.dumps(data).encode("utf-8")
        self.send_response(status_code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.end_headers()
        self.wfile.write(body)

    def do_OPTIONS(self):
        # Handle CORS preflight
        self.send_response(200)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.end_headers()

    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)

        if parsed.path == "/api/status":
            info = arduino.get_info()
            info["server_time"] = time.time()
            info["host_ip"] = get_local_ip()
            info["port"] = self.server.server_port
            self._send_json(200, info)
            return

        if parsed.path == "/api/zero":
            info = arduino.get_info()
            self._send_json(200, {
                "success": True,
                "zero_angle": info["zero_angle"],
                "paper_angle": info["paper_angle"],
                "plastic_angle": info["plastic_angle"],
                "rotation_delta": info["rotation_delta"],
                "current_angle": info["current_angle"]
            })
            return

        if parsed.path == "/api/ping":
            res = arduino.send_command("PING")
            self._send_json(200, res)
            return

        # Serve static web app files
        # SPA routing: if requesting a path without extension that isn't found, serve index.html
        req_path = (DIST_DIR if DIST_DIR.exists() else PROJECT_ROOT / "web") / parsed.path.lstrip("/")
        if not req_path.exists() and not parsed.path.startswith("/api"):
            self.path = "/index.html"

        super().do_GET()

    def do_POST(self):
        parsed = urllib.parse.urlparse(self.path)
        content_length = int(self.headers.get("Content-Length", 0))
        body = self.rfile.read(content_length).decode("utf-8") if content_length > 0 else "{}"

        try:
            payload = json.loads(body) if body else {}
        except Exception:
            payload = {}

        if parsed.path == "/api/sort":
            waste_type = payload.get("type", "").lower()
            confidence = payload.get("confidence", 0.0)
            logger.info(f"[+] Client ML inference triggered sort: {waste_type.upper()} (conf: {confidence*100:.1f}%)")

            if waste_type in ["paper", "carta"]:
                res = arduino.send_command("PAPER")
                self._send_json(200, res)
            elif waste_type in ["plastic", "plastica"]:
                res = arduino.send_command("PLASTIC")
                self._send_json(200, res)
            else:
                self._send_json(400, {"success": False, "error": f"Invalid waste type: '{waste_type}'"})
            return

        if parsed.path == "/api/panic":
            override_type = payload.get("override", "").lower()
            logger.warning(f"[!] PANIC OVERRIDE BUTTON PRESSED: {override_type.upper()}")

            if override_type in ["paper", "carta"]:
                res = arduino.send_command("PAPER")
                self._send_json(200, res)
            elif override_type in ["plastic", "plastica"]:
                res = arduino.send_command("PLASTIC")
                self._send_json(200, res)
            elif override_type in ["reset", "center"]:
                res = arduino.send_command("RESET")
                self._send_json(200, res)
            else:
                self._send_json(400, {"success": False, "error": f"Invalid panic override: '{override_type}'"})
            return

        if parsed.path == "/api/zero":
            zero = payload.get("zero", None)
            if zero is None:
                zero = payload.get("angle", None)
            if zero is not None:
                try:
                    zero_val = int(zero)
                    if 50 <= zero_val <= 130:
                        logger.info(f"[+] Impostazione nuovo ZERO piatto: {zero_val}°")
                        res = arduino.set_zero(zero_val)
                        self._send_json(200, res)
                    else:
                        self._send_json(400, {"success": False, "error": "Zero angle out of bounds (50-130)"})
                except (ValueError, TypeError) as e:
                    self._send_json(400, {"success": False, "error": f"Invalid zero value: {e}"})
            else:
                self._send_json(400, {"success": False, "error": "Missing 'zero' in request body"})
            return

        if parsed.path == "/api/servo":
            cmd = payload.get("command", "").upper()
            angle = payload.get("angle", None)
            zero = payload.get("zero", None)

            if zero is not None:
                res = arduino.set_zero(int(zero))
            elif angle is not None:
                res = arduino.send_command(f"ANGLE:{angle}")
            elif cmd:
                res = arduino.send_command(cmd)
            else:
                res = {"success": False, "error": "Missing 'command', 'angle' or 'zero'"}
            self._send_json(200, res)
            return

        self._send_json(404, {"error": "Endpoint not found"})


def main():
    global arduino

    parser = argparse.ArgumentParser(description="Cestino Intelligente")
    parser.add_argument("--mock", action="store_true", help="Simulate Arduino")
    parser.add_argument("--recognition", action="store_true", help="Start the local RF-DETR camera and photo interface")
    parser.add_argument("--model", type=Path, help="Override the ONNX model used with --recognition")
    parser.add_argument("--port", type=int, default=PORT)
    args = parser.parse_args()
    if args.recognition:
        from recognition import serve

        try:
            serve(PROJECT_ROOT, args.port, args.model)
        except (ImportError, OSError, RuntimeError) as error:
            parser.exit(1, f"Riconoscimento offline: {error}\n")
        return
    if args.model is not None:
        parser.error("--model requires --recognition")

    arduino = ArduinoController(use_mock=args.mock)

    lan_ip = get_local_ip()
    print("=" * 65)
    print("      CESTINO INTELLIGENTE - WEB SERVER PYTHON")
    print("=" * 65)
    print(f"[*] Arduino Connection : {arduino.port_info}")
    print(f"[*] Backend Mode       : {arduino.backend}")
    print(f"[*] Local URL          : http://localhost:{args.port}")
    print(f"[*] Network URL (Phone): http://{lan_ip}:{args.port}")
    print("=" * 65)
    print("[*] Server avviato. Premi Ctrl+C per interrompere.\n")

    server = ThreadingHTTPServer((HOST, args.port), CestinoHTTPHandler)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n[*] Arresto server in corso...")
    finally:
        server.server_close()
        print("[+] Server terminato.")


if __name__ == "__main__":
    main()
