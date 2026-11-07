#!/usr/bin/env bash
# ==============================================================================
# Script di Avvio Web Server Cestino Intelligente
# ==============================================================================
set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

# Controlla se siamo in ambiente root per permessi USB
if [ "$(id -u)" -eq 0 ]; then
    echo "[+] Esecuzione con permessi di ROOT (accesso USB abilitato)."
    chmod -R 666 /dev/bus/usb/ 2>/dev/null || true
    chmod 666 /dev/ttyACM* /dev/ttyUSB* 2>/dev/null || true
else
    echo "[!] Avviso: Esecuzione come utente non-root. Per accesso diretto USB su BlackBerry Key2 è consigliato avviare con 'tsu' o permessi su /dev/bus/usb/."
fi

# Se pyusb non è disponibile, avvia con fallback mock se richiesto o esegue
python3 server.py "$@"
