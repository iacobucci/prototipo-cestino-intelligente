#!/usr/bin/env bash
# ==============================================================================
# Script di Avvio Web Server Cestino Intelligente (Gestito con Poetry)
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

# Avvio con Poetry se presente, altrimenti fallback con python3
if command -v poetry &> /dev/null; then
    echo "[*] Avvio server tramite Poetry..."
    exec poetry run python server.py "$@"
else
    echo "[*] Avvio server tramite Python di sistema..."
    exec python3 server.py "$@"
fi
