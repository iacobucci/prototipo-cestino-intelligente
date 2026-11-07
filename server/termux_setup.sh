#!/data/data/com.termux/files/usr/bin/bash
# ==============================================================================
# Script di Setup Termux per BlackBerry Key2 (Rooted - Poetry / Pip)
# ==============================================================================
set -e

echo "=========================================================="
echo "  SETUP TERMUX - CESTINO INTELLIGENTE (BlackBerry Key2)"
echo "=========================================================="

echo "[*] Aggiornamento repository Termux..."
pkg update -y && pkg upgrade -y

echo "[*] Installazione pacchetti di sistema (Python, libusb, tsu, clang, rust)..."
pkg install -y python python-pip libusb clang tsu usbutils

echo "[*] Installazione dipendenze Python con Poetry..."
pip install --upgrade pip
if ! command -v poetry &> /dev/null; then
    pip install poetry
fi

# Configurazione progetto server con Poetry
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"
poetry install --no-root

echo "[*] Configurazione permessi USB..."
# Se lo smartphone è rootato, diamo permessi di lettura/scrittura su bus USB
if command -v su &> /dev/null; then
    echo "[+] Rilevato binario 'su'. Impostazione permessi sui dispositivi USB..."
    su -c "chmod -R 666 /dev/bus/usb/ 2>/dev/null || true"
    su -c "chmod 666 /dev/ttyACM* /dev/ttyUSB* 2>/dev/null || true"
else
    echo "[!] Avviso: 'su' non trovato direttamente, assicurati di eseguire con tsu/root per accesso USB pieno."
fi

echo ""
echo "[+] Setup Termux completato con successo!"
echo "[*] Per avviare il server eseguire:"
echo "    ./run.sh"
echo "    oppure direttamente con poetry:"
echo "    poetry run python server.py"
echo "    oppure con privilegi root:"
echo "    tsu -c './run.sh'"
