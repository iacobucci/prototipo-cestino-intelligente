"""
Arduino USB & Serial Communication Layer.
Supports:
1. PyUSB directly (talking to USB endpoints - ideal for rooted Termux on BlackBerry Key2)
2. PySerial (/dev/ttyACM* or /dev/ttyUSB*)
3. Mock mode (fallback for offline host testing)
"""

import os
import sys
import time
import logging
import threading

logger = logging.getLogger("ArduinoUSB")

# Known USB Vendor/Product IDs for common Arduinos and USB-Serial chips
KNOWN_USB_IDS = [
    # Arduino Uno R3 / Leonardo / Mega
    (0x2341, 0x0043), (0x2341, 0x0001), (0x2341, 0x8036), (0x2341, 0x0042),
    # Arduino Nano / Uno clones (CH340 / CH341)
    (0x1a86, 0x7523), (0x1a86, 0x5523),
    # CP2102 / CP2104 (NodeMCU, ESP32, Cardputer)
    (0x10c4, 0xea60),
    # FTDI FT232R
    (0x0403, 0x6001),
    # Raspberry Pi Pico / RP2040
    (0x2e8a, 0x000a),
    # Espressif USB JTAG/serial (ESP32-S3 / Cardputer CDC)
    (0x303a, 0x1001), (0x303a, 0x0002)
]


class ArduinoController:
    def __init__(self, use_mock=False):
        self.lock = threading.Lock()
        self.backend = None  # 'pyusb', 'serial', or 'mock'
        self.device = None
        self.endpoint_out = None
        self.endpoint_in = None
        self.serial_conn = None
        self.connected = False
        self.port_info = "None"
        self.last_status = "READY"
        self.last_angle = 90
        self.last_action = "NONE"
        self.force_mock = use_mock

        self.connect()

    def connect(self):
        with self.lock:
            if self.force_mock:
                self._init_mock()
                return True

            # 1. Try PyUSB first
            if self._try_connect_pyusb():
                return True

            # 2. Try PySerial second
            if self._try_connect_serial():
                return True

            # 3. Fallback to mock simulation so server stays alive and responsive
            logger.warning("[!] Hardware not detected. Starting in SIMULATION (Mock) mode.")
            self._init_mock()
            return False

    def _try_connect_pyusb(self):
        try:
            import usb.core
            import usb.util

            logger.info("[*] Scanning for Arduino via PyUSB...")
            dev = None
            for vid, pid in KNOWN_USB_IDS:
                found = usb.core.find(idVendor=vid, idProduct=pid)
                if found is not None:
                    dev = found
                    logger.info(f"[+] Found USB device with VID: 0x{vid:04x}, PID: 0x{pid:04x}")
                    break

            if dev is None:
                # Search for any CDC / Communications class device (bDeviceClass == 2)
                dev = usb.core.find(bDeviceClass=2)
                if dev is not None:
                    logger.info(f"[+] Found generic CDC USB device VID: 0x{dev.idVendor:04x}, PID: 0x{dev.idProduct:04x}")

            if dev is None:
                return False

            # On Linux/Android, detach kernel driver if active
            try:
                if dev.is_kernel_driver_active(0):
                    dev.detach_kernel_driver(0)
            except Exception:
                pass

            dev.set_configuration()
            cfg = dev.get_active_configuration()
            intf = cfg[(0, 0)]

            # Locate bulk OUT and IN endpoints
            ep_out = None
            ep_in = None
            for ep in intf:
                if usb.util.endpoint_direction(ep.bEndpointAddress) == usb.util.ENDPOINT_OUT:
                    ep_out = ep
                elif usb.util.endpoint_direction(ep.bEndpointAddress) == usb.util.ENDPOINT_IN:
                    ep_in = ep

            if ep_out is None:
                # Try finding in other interfaces (e.g. data interface of CDC ACM)
                for i in cfg:
                    for ep in i:
                        if usb.util.endpoint_direction(ep.bEndpointAddress) == usb.util.ENDPOINT_OUT and ep_out is None:
                            ep_out = ep
                        elif usb.util.endpoint_direction(ep.bEndpointAddress) == usb.util.ENDPOINT_IN and ep_in is None:
                            ep_in = ep

            self.device = dev
            self.endpoint_out = ep_out
            self.endpoint_in = ep_in
            self.backend = "pyusb"
            self.connected = True
            self.port_info = f"PyUSB (VID:{dev.idVendor:04x}:PID:{dev.idProduct:04x})"
            logger.info(f"[+] Connected to Arduino via {self.port_info}")

            # Send ping
            self._write_raw(b"PING\n")
            return True

        except Exception as e:
            logger.debug(f"PyUSB connection attempt failed: {e}")
            return False

    def _try_connect_serial(self):
        try:
            import serial
            import glob

            # Candidates on Linux / Android Termux
            candidates = glob.glob("/dev/ttyACM*") + glob.glob("/dev/ttyUSB*") + glob.glob("/dev/tty.*")
            if not candidates:
                return False

            port = candidates[0]
            logger.info(f"[*] Trying serial port: {port}")
            ser = serial.Serial(port, 115200, timeout=1.0)
            time.sleep(1.5)  # Wait for Arduino DTR reset

            self.serial_conn = ser
            self.backend = "serial"
            self.connected = True
            self.port_info = f"Serial ({port})"
            logger.info(f"[+] Connected to Arduino via {self.port_info}")
            return True

        except Exception as e:
            logger.debug(f"PySerial connection attempt failed: {e}")
            return False

    def _init_mock(self):
        self.backend = "mock"
        self.connected = True
        self.port_info = "Virtual Simulation (Mock Driver)"
        self.last_status = "READY"
        self.last_angle = 90
        logger.info("[+] Virtual Arduino Mock initialized.")

    def _write_raw(self, data: bytes):
        if self.backend == "pyusb":
            if self.endpoint_out:
                self.endpoint_out.write(data, timeout=1000)
            elif self.device:
                # Fallback to endpoint 1 or 2
                self.device.write(1, data, 1000)
        elif self.backend == "serial":
            if self.serial_conn and self.serial_conn.is_open:
                self.serial_conn.write(data)
                self.serial_conn.flush()
        elif self.backend == "mock":
            pass

    def send_command(self, cmd_str: str) -> dict:
        """
        Sends a command ('PAPER', 'PLASTIC', 'RESET', 'PING', etc.)
        Returns status dictionary.
        """
        cmd_clean = cmd_str.strip().upper()
        with self.lock:
            if not self.connected:
                # Attempt reconnect
                self.connect()

            logger.info(f"[*] Sending command to Arduino: {cmd_clean}")
            self.last_action = cmd_clean

            if cmd_clean == "PAPER":
                self.last_angle = 40
                self.last_status = "SORTING_PAPER"
            elif cmd_clean == "PLASTIC":
                self.last_angle = 140
                self.last_status = "SORTING_PLASTIC"
            elif cmd_clean in ["RESET", "CENTER"]:
                self.last_angle = 90
                self.last_status = "READY"

            try:
                payload = (cmd_clean + "\n").encode("utf-8")
                self._write_raw(payload)

                response = "OK"
                if self.backend == "pyusb" and self.endpoint_in:
                    try:
                        raw = self.endpoint_in.read(64, timeout=500)
                        response = bytes(raw).decode("utf-8", errors="ignore").strip()
                    except Exception:
                        pass
                elif self.backend == "serial" and self.serial_conn:
                    try:
                        line = self.serial_conn.readline().decode("utf-8", errors="ignore").strip()
                        if line:
                            response = line
                    except Exception:
                        pass
                elif self.backend == "mock":
                    # Simulate small mechanical delay in a background thread or return OK
                    response = f"OK:{cmd_clean}"

                return {
                    "success": True,
                    "command": cmd_clean,
                    "response": response,
                    "backend": self.backend,
                    "angle": self.last_angle,
                    "status": self.last_status
                }

            except Exception as e:
                logger.error(f"[-] Error writing command '{cmd_clean}': {e}")
                self.connected = False
                return {
                    "success": False,
                    "command": cmd_clean,
                    "error": str(e),
                    "backend": self.backend
                }

    def get_info(self) -> dict:
        return {
            "connected": self.connected,
            "backend": self.backend,
            "port_info": self.port_info,
            "last_status": self.last_status,
            "current_angle": self.last_angle,
            "last_action": self.last_action
        }
