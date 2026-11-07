#!/usr/bin/env python3
"""
USB Diagnostic Script for Termux / BlackBerry Key2.
Verifies libusb detection, USB device permissions, and Arduino communication.
"""

import os
import sys
import glob

print("=" * 60)
print("     DIAGNOSTICA USB - TERMUX / BLACKBERRY KEY2")
print("=" * 60)
print(f"UID: {os.getuid()} ({'ROOT' if os.getuid() == 0 else 'NON-ROOT'})")
print(f"PREFIX: {os.environ.get('PREFIX', 'Non impostato')}")
print(f"LD_LIBRARY_PATH: {os.environ.get('LD_LIBRARY_PATH', 'Non impostato')}")

# 1. Verifica libusb-1.0
print("\n[1] Controllo file libusb-1.0.so:")
candidates = [
    "/data/data/com.termux/files/usr/lib/libusb-1.0.so",
    "/data/data/com.termux/files/usr/lib/libusb-1.0.so.0",
    "/usr/lib/libusb-1.0.so",
    "/usr/lib64/libusb-1.0.so",
    "/usr/lib/aarch64-linux-gnu/libusb-1.0.so",
]
found_libusb = []
for p in candidates:
    exists = os.path.exists(p)
    if exists:
        found_libusb.append(p)
        print(f"  [+] TROVATO: {p}")
    else:
        print(f"  [-] Non presente: {p}")

if not found_libusb:
    print("[!] Nessun file libusb trovato. Esegui: pkg install libusb")

# 2. Verifica PyUSB
print("\n[2] Inizializzazione PyUSB backend:")
try:
    import usb.core
    import usb.util
    import usb.backend.libusb1
    print("  [+] Modulo 'usb' importato correttamente.")

    backend = None
    for p in found_libusb:
        try:
            b = usb.backend.libusb1.get_backend(find_library=lambda x, path=p: path)
            if b is not None:
                backend = b
                print(f"  [+] Backend libusb1 inizializzato da: {p}")
                break
        except Exception as e:
            print(f"  [-] Errore caricamento {p}: {e}")

    if backend is None:
        backend = usb.backend.libusb1.get_backend()
        print(f"  [*] Backend di default: {backend}")

    if backend is None:
        print("  [-] ERRORE: Impossibile trovare un backend libusb valido!")
    else:
        print("\n[3] Dispositivi USB rilevati da PyUSB:")
        devices = list(usb.core.find(backend=backend, find_all=True))
        if not devices:
            print("  [-] Nessun dispositivo USB rilevato da PyUSB.")
        for d in devices:
            print(f"  - VID: 0x{d.idVendor:04x} PID: 0x{d.idProduct:04x} (Bus {d.bus:03d} Dev {d.address:03d})")
            if d.idVendor == 0x2341 and d.idProduct == 0x0043:
                print("    ===> ARDUINO UNO R3 RILEVATO! <===")

except ImportError as e:
    print(f"  [-] Errore importazione pyusb: {e}")
    print("  [!] Esegui: pip install pyusb")

# 3. Dispositivi in /dev
print("\n[4] Controllo permessi /dev/bus/usb:")
usb_devs = glob.glob("/dev/bus/usb/*/*")
print(f"  File trovati in /dev/bus/usb: {len(usb_devs)}")
for f in usb_devs[:5]:
    readable = os.access(f, os.R_OK)
    writable = os.access(f, os.W_OK)
    print(f"  - {f} (Read: {readable}, Write: {writable})")

print("\n[5] Controllo porte seriali /dev/ttyACM* o /dev/ttyUSB*:")
tty_devs = glob.glob("/dev/ttyACM*") + glob.glob("/dev/ttyUSB*")
if tty_devs:
    for t in tty_devs:
        print(f"  [+] Trovata porta seriale: {t}")
else:
    print("  [*] Nessun nodo ttyACM/ttyUSB nel kernel (normale su stock Android, PyUSB viene usato direttamente).")

print("=" * 60)
