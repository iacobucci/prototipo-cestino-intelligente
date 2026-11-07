#!/usr/bin/env bash
# ==============================================================================
# Script di Avvio Web Server Cestino Intelligente (Termux / Linux / Root)
# ==============================================================================
set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

# Assicura le variabili di ambiente per Termux su Android
export PREFIX="${PREFIX:-/data/data/com.termux/files/usr}"
export PATH="$PREFIX/bin:$PATH"
export LD_LIBRARY_PATH="$PREFIX/lib:${LD_LIBRARY_PATH:-}"

# Controlla permessi di ROOT per accesso diretto USB
if [ "$(id -u)" -eq 0 ]; then
    echo "[+] Esecuzione con permessi di ROOT (accesso USB abilitato)."
    if [ -d "/dev/bus/usb" ]; then
        chmod -R 666 /dev/bus/usb/ 2>/dev/null || true
    fi
    chmod 666 /dev/ttyACM* /dev/ttyUSB* 2>/dev/null || true
    # Se SELinux è in enforcing su Android, imposta permissive per accesso hardware USB
    if command -v setenforce &> /dev/null; then
        setenforce 0 2>/dev/null || true
    fi
else
    echo "[!] Avviso: Esecuzione non-root. Su BlackBerry Key2 per accesso PyUSB è consigliato eseguire con root (tsu o sudo)."
fi

# Avvio tramite Poetry se disponibile
if command -v poetry &> /dev/null; then
    echo "[*] Avvio server tramite Poetry..."
    exec poetry run python server.py "$@"
else
    echo "[*] Avvio server tramite Python di sistema..."
    exec python3 server.py "$@"
fi
