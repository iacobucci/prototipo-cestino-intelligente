#!/usr/bin/env bash
# ==============================================================================
# Script di Flash & Deploy Firmware Cardputer
# ==============================================================================
set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

PORT="${1:-}"

echo "======================================================"
echo "  DEPLOY / FLASH FIRMWARE SU CARDPUTER"
echo "======================================================"

if ! command -v pio &> /dev/null; then
    echo "[-] Errore: PlatformIO ('pio') non trovato."
    exit 1
fi

if [ -z "$PORT" ]; then
    echo "[*] Rilevamento automatico della porta Cardputer..."
    # Cerca dispositivi USB ACM o USB seriali
    AUTO_PORT=$(ls /dev/ttyACM* /dev/ttyUSB* 2>/dev/null | head -n 1 || true)
    if [ -n "$AUTO_PORT" ]; then
        PORT="$AUTO_PORT"
        echo "[+] Trovata porta: $PORT"
    else
        echo "[!] Nessuna porta seriale rilevata automaticamente."
        echo "[!] Procedo con auto-upload di PlatformIO..."
    fi
fi

if [ -n "$PORT" ]; then
    echo "[*] Avvio upload su porta $PORT..."
    pio run -e m5stack-cardputer --target upload --upload-port "$PORT"
else
    pio run -e m5stack-cardputer --target upload
fi

echo ""
echo "[+] Deploy completato con successo su Cardputer!"
echo "[*] Puoi monitorare l'output seriale con:"
echo "    pio device monitor -b 115200"
