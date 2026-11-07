#!/usr/bin/env bash
# ==============================================================================
# Script di Compilazione Firmware Cardputer (PlatformIO)
# ==============================================================================
set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

echo "======================================================"
echo "  COMPILAZIONE FIRMWARE CARDPUTER (M5Stack Cardputer)"
echo "======================================================"

if ! command -v pio &> /dev/null; then
    echo "[-] Errore: PlatformIO ('pio') non trovato nel PATH."
    echo "[!] Installa platformio con: pip install platformio oppure pacman/apt"
    exit 1
fi

echo "[*] Avvio compilazione con PlatformIO..."
pio run -e m5stack-cardputer

echo ""
echo "[+] Compilazione completata con successo!"
echo "[+] Binario generato in: .pio/build/m5stack-cardputer/firmware.bin"
