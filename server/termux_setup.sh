#!/data/data/com.termux/files/usr/bin/bash
# ==============================================================================
# Script di Setup Termux per BlackBerry Key2 (Rooted)
# ==============================================================================
set -e

echo "=========================================================="
echo "  SETUP TERMUX - CESTINO INTELLIGENTE (BlackBerry Key2)"
echo "=========================================================="

echo "[*] Aggiornamento repository Termux..."
pkg update -y && pkg upgrade -y

echo "[*] Installazione pacchetti di sistema (Python, libusb, tsu, clang)..."
pkg install -y python python-pip libusb clang tsu usbutils

echo "[*] Installazione dipendenze Python (PyUSB, PySerial)..."
pip install --upgrade pip
pip install pyusb pyserial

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
echo "    oppure con privilegi root:"
echo "    tsu -c './run.sh'"
