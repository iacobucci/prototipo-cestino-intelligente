"""
Arduino USB & Serial Communication Layer.
Supports:
1. PyUSB directly (talking to USB endpoints - ideal for rooted Termux on BlackBerry Key2)
   - Auto-locates libusb-1.0.so on Android/Termux and Linux
   - Handles USB CDC-ACM control requests (SET_LINE_CODING 115200, SET_CONTROL_LINE_STATE DTR/RTS)
   - Interface claiming and kernel driver detachment
2. PySerial (/dev/ttyACM* or /dev/ttyUSB*)
3. Mock mode (fallback for offline host testing)
"""

import os
import sys
import time
import glob
import logging
import threading
import ctypes.util

logger = logging.getLogger("ArduinoUSB")

# Known USB Vendor/Product IDs for common Arduinos and USB-Serial chips
KNOWN_USB_IDS = [
    # Arduino Uno R3 / Leonardo / Mega
    (0x2341, 0x0043), (0x2341, 0x0001), (0x2341, 0x8036), (0x2341, 0x0042),
    # Arduino Uno / Nano clones (CH340 / CH341)
    (0x1a86, 0x7523), (0x1a86, 0x5523),
    # CP2102 / CP2104
    (0x10c4, 0xea60),
    # FTDI FT232R
    (0x0403, 0x6001),
    # Raspberry Pi Pico / RP2040
    (0x2e8a, 0x000a),
    # Espressif USB JTAG/serial (ESP32-S3 / Cardputer CDC)
    (0x303a, 0x1001), (0x303a, 0x0002)
]

# Possible paths for libusb-1.0 on Termux, Android and standard Linux
LIBUSB_CANDIDATE_PATHS = [
    "/data/data/com.termux/files/usr/lib/libusb-1.0.so",
    "/data/data/com.termux/files/usr/lib/libusb-1.0.so.0",
    "/usr/lib/libusb-1.0.so",
    "/usr/lib/libusb-1.0.so.0",
    "/usr/lib64/libusb-1.0.so",
    "/usr/lib/x86_64-linux-gnu/libusb-1.0.so",
    "/usr/lib/aarch64-linux-gnu/libusb-1.0.so",
    "/system/lib64/libusb.so",
    "/system/lib/libusb.so",
]


def get_libusb_backend():
    """
    Finds and initializes libusb backend, especially for Termux on Android
    where find_library('usb-1.0') fails because LD_LIBRARY_PATH isn't searched by ctypes.
    """
    try:
        import usb.backend.libusb1
    except ImportError:
        logger.error("[-] Modulo pyusb (usb.backend.libusb1) non disponibile.")
        return None

    # 1. Try finding explicit library file in candidate paths
    for path in LIBUSB_CANDIDATE_PATHS:
        if os.path.exists(path):
            try:
                backend = usb.backend.libusb1.get_backend(find_library=lambda x, p=path: p)
                if backend is not None:
                    logger.info(f"[+] Backend libusb-1.0 caricato con successo da: {path}")
                    return backend
            except Exception as e:
                logger.debug(f"Tentativo caricamento {path} fallito: {e}")

    # 2. Check if LD_LIBRARY_PATH or ctypes find_library works
    try:
        backend = usb.backend.libusb1.get_backend()
        if backend is not None:
            logger.info("[+] Backend libusb-1.0 caricato tramite ctypes.util.find_library standard.")
            return backend
    except Exception as e:
        logger.debug(f"Caricamento backend standard fallito: {e}")

    logger.warning("[-] Impossibile caricare il backend libusb-1.0. Verifica che 'libusb' sia installato (pkg install libusb).")
    return None


class ArduinoController:
    def __init__(self, use_mock=False):
        self.lock = threading.Lock()
        self.backend = None  # 'pyusb', 'serial', or 'mock'
        self.device = None
        self.endpoint_out = None
        self.endpoint_in = None
        self.serial_conn = None
        self.intf_comm = None
        self.intf_data = None
        self.connected = False
        self.port_info = "None"
        self.last_status = "READY"
        self.zero_angle = 105
        self.rotation_delta = 70
        self.last_angle = 105
        self.last_action = "NONE"
        self.force_mock = use_mock

        self.connect()

    def connect(self):
        with self.lock:
            if self.force_mock:
                self._init_mock()
                return True

            # 1. Prova PyUSB (comunicazione diretta USB bulk/CDC)
            if self._try_connect_pyusb():
                return True

            # 2. Prova PySerial (/dev/ttyACM* o /dev/ttyUSB*)
            if self._try_connect_serial():
                return True

            # 3. Fallback a simulazione Mock se nessun hardware è raggiungibile
            logger.warning("[!] Hardware non rilevato o non accessibile. Avvio in modalità SIMULATION (Mock).")
            self._init_mock()
            return False

    def _try_connect_pyusb(self):
        try:
            import usb.core
            import usb.util
        except ImportError:
            logger.warning("[-] Libreria 'pyusb' non installata nel virtualenv.")
            return False

        backend = get_libusb_backend()
        if backend is None:
            logger.warning("[-] Nessun backend libusb disponibile per PyUSB.")
            return False

        logger.info("[*] Scansione dispositivi USB con PyUSB...")
        dev = None

        # 1. Ricerca tramite VendorID / ProductID noti
        for vid, pid in KNOWN_USB_IDS:
            try:
                found = usb.core.find(backend=backend, idVendor=vid, idProduct=pid)
                if found is not None:
                    dev = found
                    logger.info(f"[+] Rilevato dispositivo Arduino compatibile: VID 0x{vid:04x}, PID 0x{pid:04x}")
                    break
            except Exception as e:
                logger.warning(f"Errore durante find(0x{vid:04x}:0x{pid:04x}): {e}")

        # 2. Ricerca generica tra tutti i dispositivi USB
        if dev is None:
            try:
                for d in usb.core.find(backend=backend, find_all=True):
                    # Se è un dispositivo CDC ACM (bDeviceClass == 2) o vendor specifico
                    if d.bDeviceClass == 2 or (d.idVendor in [0x2341, 0x1a86, 0x10c4, 0x0403]):
                        dev = d
                        logger.info(f"[+] Rilevato dispositivo CDC generico: VID 0x{d.idVendor:04x}, PID 0x{d.idProduct:04x}")
                        break
            except Exception as e:
                logger.warning(f"Errore scansione generica USB: {e}")

        if dev is None:
            logger.info("[-] Nessun Arduino trovato sul bus USB.")
            return False

        logger.info(f"[+] Inizializzazione protocollo USB per dispositivo VID:0x{dev.idVendor:04x} PID:0x{dev.idProduct:04x}...")

        try:
            # Stacca driver del kernel se attivi (es. cdc-acm) su tutte le interfacce
            for intf_num in range(4):
                try:
                    if dev.is_kernel_driver_active(intf_num):
                        dev.detach_kernel_driver(intf_num)
                        logger.info(f"[+] Driver kernel staccato per interfaccia {intf_num}.")
                except Exception:
                    pass

            # Imposta configurazione USB attiva
            try:
                dev.set_configuration()
            except usb.core.USBError:
                # Spesso solleva 'Device or resource busy' se la config è già 1, ignorabile
                pass

            cfg = dev.get_active_configuration()
            ep_out = None
            ep_in = None
            intf_comm_num = 0
            intf_data_num = 1

            # Ispezione interfacce e individuazione endpoint BULK
            for intf in cfg:
                bClass = intf.bInterfaceClass
                bNum = intf.bInterfaceNumber

                if bClass == 2: # CDC Communication
                    intf_comm_num = bNum
                elif bClass == 10 or bClass == 0xFF or bClass == 0: # CDC Data or Vendor
                    intf_data_num = bNum

                for ep in intf:
                    ep_dir = usb.util.endpoint_direction(ep.bEndpointAddress)
                    ep_type = usb.util.endpoint_type(ep.bmAttributes)

                    if ep_type == usb.util.ENDPOINT_TYPE_BULK:
                        if ep_dir == usb.util.ENDPOINT_OUT and ep_out is None:
                            ep_out = ep
                            intf_data_num = bNum
                        elif ep_dir == usb.util.ENDPOINT_IN and ep_in is None:
                            ep_in = ep

            # Fallback se non trovati specificamente come BULK
            if ep_out is None or ep_in is None:
                for intf in cfg:
                    for ep in intf:
                        ep_dir = usb.util.endpoint_direction(ep.bEndpointAddress)
                        if ep_dir == usb.util.ENDPOINT_OUT and ep_out is None:
                            ep_out = ep
                            intf_data_num = intf.bInterfaceNumber
                        elif ep_dir == usb.util.ENDPOINT_IN and ep_in is None:
                            ep_in = ep

            if ep_out is None:
                logger.error("[-] Impossibile trovare endpoint OUT per scrittura USB.")
                return False

            # Claim interfaccia dati
            try:
                usb.util.claim_interface(dev, intf_data_num)
                logger.info(f"[+] Interfaccia dati USB {intf_data_num} acquisita (Claimed).")
            except Exception as e:
                logger.warning(f"[!] Claim interfaccia {intf_data_num}: {e}")

            # Configurazione CDC-ACM: SET_LINE_CODING (115200 8N1) e SET_CONTROL_LINE_STATE (DTR=1, RTS=1)
            # Questo è indispensabile per far funzionare la seriale USB dell'Arduino Uno (ATmega16U2)
            try:
                # 115200 baud, 1 stop bit, no parity, 8 data bits
                line_coding = (115200).to_bytes(4, byteorder='little') + bytes([0x00, 0x00, 0x08])
                dev.ctrl_transfer(0x21, 0x20, 0, intf_comm_num, line_coding, timeout=1000)
                # DTR (bit 0 = 1) e RTS (bit 1 = 1) -> 0x03
                dev.ctrl_transfer(0x21, 0x22, 0x03, intf_comm_num, None, timeout=1000)
                logger.info("[+] Line Coding CDC-ACM impostato (115200 baud, DTR/RTS abilitati).")
            except Exception as e:
                logger.debug(f"Control transfer CDC-ACM opzionale: {e}")

            self.device = dev
            self.endpoint_out = ep_out
            self.endpoint_in = ep_in
            self.intf_comm = intf_comm_num
            self.intf_data = intf_data_num
            self.backend = "pyusb"
            self.connected = True
            self.port_info = f"PyUSB (VID:0x{dev.idVendor:04x}:PID:0x{dev.idProduct:04x} EP:{hex(ep_out.bEndpointAddress)})"
            logger.info(f"[+] Connessione stabilita con successo ad Arduino via {self.port_info}")

            # Attendi 1.5s per eventuale reset DTR dell'ATmega328P
            time.sleep(1.5)

            # Invia PING iniziale
            self._write_raw(b"PING\n")
            return True

        except Exception as e:
            logger.error(f"[-] Errore configurazione PyUSB: {e}", exc_info=True)
            return False

    def _try_connect_serial(self):
        try:
            import serial
            candidates = glob.glob("/dev/ttyACM*") + glob.glob("/dev/ttyUSB*") + glob.glob("/dev/tty.*")
            if not candidates:
                logger.info("[-] Nessuna porta /dev/ttyACM* o /dev/ttyUSB* presente.")
                return False

            port = candidates[0]
            logger.info(f"[*] Tentativo di connessione seriale su: {port}")
            ser = serial.Serial(port, 115200, timeout=1.0)
            time.sleep(1.5)

            self.serial_conn = ser
            self.backend = "serial"
            self.connected = True
            self.port_info = f"Serial ({port})"
            logger.info(f"[+] Connesso ad Arduino via {self.port_info}")
            return True

        except Exception as e:
            logger.debug(f"Tentativo PySerial fallito: {e}")
            return False

    def _init_mock(self):
        self.backend = "mock"
        self.connected = True
        self.port_info = "Virtual Simulation (Mock Driver)"
        self.last_status = "READY"
        self.last_angle = self.zero_angle
        logger.info("[+] Virtual Arduino Mock inizializzato.")

    def _parse_response_tags(self, response: str):
        if not response:
            return
        # Parse tags like ZERO:85, ANGLE:90, STATUS:READY
        for part in response.replace(",", " ").split():
            if ":" in part:
                try:
                    k, v = part.split(":", 1)
                    k = k.upper().strip()
                    v = v.strip()
                    if k == "ZERO" and v.isdigit():
                        self.zero_angle = int(v)
                    elif k == "ANGLE" and v.isdigit():
                        self.last_angle = int(v)
                except Exception:
                    pass

    def set_zero(self, zero_angle: int) -> dict:
        return self.send_command(f"ZERO:{zero_angle}")

    def _write_raw(self, data: bytes):
        if self.backend == "pyusb":
            if self.endpoint_out:
                self.endpoint_out.write(data, timeout=1000)
            elif self.device:
                self.device.write(1, data, timeout=1000)
        elif self.backend == "serial":
            if self.serial_conn and self.serial_conn.is_open:
                self.serial_conn.write(data)
                self.serial_conn.flush()
        elif self.backend == "mock":
            pass

    def send_command(self, cmd_str: str) -> dict:
        cmd_clean = cmd_str.strip().upper()
        with self.lock:
            if not self.connected or self.backend == "mock":
                # Se eravamo in mock, proviamo una riconnessione hardware veloce se disponibile
                if not self.force_mock:
                    if self._try_connect_pyusb() or self._try_connect_serial():
                        logger.info("[+] Hardware rilevato durante il ciclo di comando!")

            logger.info(f"[*] Invio comando ad Arduino: {cmd_clean}")
            self.last_action = cmd_clean

            if cmd_clean.startswith("ZERO:") or cmd_clean.startswith("SET_ZERO:"):
                try:
                    colon_idx = cmd_clean.find(":")
                    deg = int(cmd_clean[colon_idx + 1:])
                    self.zero_angle = max(50, min(130, deg))
                    self.last_angle = self.zero_angle
                    self.last_status = "READY"
                except Exception:
                    pass
            elif cmd_clean in ["PAPER", "CARTA"]:
                self.last_angle = max(0, min(180, self.zero_angle - self.rotation_delta))
                self.last_status = "SORTING_PAPER"
            elif cmd_clean in ["PLASTIC", "PLASTICA"]:
                self.last_angle = max(0, min(180, self.zero_angle + self.rotation_delta))
                self.last_status = "SORTING_PLASTIC"
            elif cmd_clean in ["RESET", "CENTER"]:
                self.last_angle = self.zero_angle
                self.last_status = "READY"
            elif cmd_clean.startswith("ANGLE:"):
                try:
                    deg = int(cmd_clean.split(":")[1])
                    self.last_angle = max(0, min(180, deg))
                except Exception:
                    pass

            try:
                payload = (cmd_clean + "\n").encode("utf-8")
                self._write_raw(payload)

                response = "OK"
                if self.backend == "pyusb" and self.endpoint_in:
                    try:
                        raw = self.endpoint_in.read(64, timeout=800)
                        response = bytes(raw).decode("utf-8", errors="ignore").strip()
                        self._parse_response_tags(response)
                    except Exception:
                        pass
                elif self.backend == "serial" and self.serial_conn:
                    try:
                        line = self.serial_conn.readline().decode("utf-8", errors="ignore").strip()
                        if line:
                            response = line
                            self._parse_response_tags(response)
                    except Exception:
                        pass
                elif self.backend == "mock":
                    if cmd_clean.startswith("ZERO:") or cmd_clean.startswith("SET_ZERO:"):
                        response = f"OK:ZERO:{self.zero_angle},PAPER:{max(0, self.zero_angle - self.rotation_delta)},PLASTIC:{min(180, self.zero_angle + self.rotation_delta)}"
                    elif cmd_clean == "GET_ZERO":
                        response = f"ZERO:{self.zero_angle}"
                    elif cmd_clean == "STATUS":
                        response = f"STATUS:{self.last_status},ANGLE:{self.last_angle},ZERO:{self.zero_angle},PAPER:{max(0, self.zero_angle - self.rotation_delta)},PLASTIC:{min(180, self.zero_angle + self.rotation_delta)}"
                    else:
                        response = f"OK:{cmd_clean}"

                paper_angle = max(0, min(180, self.zero_angle - self.rotation_delta))
                plastic_angle = max(0, min(180, self.zero_angle + self.rotation_delta))

                return {
                    "success": True,
                    "command": cmd_clean,
                    "response": response,
                    "backend": self.backend,
                    "angle": self.last_angle,
                    "zero_angle": self.zero_angle,
                    "paper_angle": paper_angle,
                    "plastic_angle": plastic_angle,
                    "rotation_delta": self.rotation_delta,
                    "status": self.last_status
                }

            except Exception as e:
                logger.error(f"[-] Errore invio comando '{cmd_clean}': {e}")
                self.connected = False
                return {
                    "success": False,
                    "command": cmd_clean,
                    "error": str(e),
                    "backend": self.backend
                }

    def get_info(self) -> dict:
        paper_angle = max(0, min(180, self.zero_angle - self.rotation_delta))
        plastic_angle = max(0, min(180, self.zero_angle + self.rotation_delta))
        return {
            "connected": self.connected,
            "backend": self.backend,
            "port_info": self.port_info,
            "last_status": self.last_status,
            "current_angle": self.last_angle,
            "zero_angle": self.zero_angle,
            "paper_angle": paper_angle,
            "plastic_angle": plastic_angle,
            "rotation_delta": self.rotation_delta,
            "last_action": self.last_action
        }
