#!/usr/bin/env bash
# ==============================================================================
# Master Build & Pre-bundle Script - Cestino Intelligente (Host msi)
# ==============================================================================
set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

echo "================================================================="
echo "   BUILD & PRE-BUNDLE PROGETTO CESTINO INTELLIGENTE"
echo "================================================================="

# 1. Pre-bundle Web App
echo ""
echo "[1/4] Pre-bundling applicazione Web per browser mobile..."
cd "$SCRIPT_DIR/web"
if [ ! -d "node_modules" ]; then
    echo "[*] Installazione dipendenze web..."
    npm install
fi
npm run build
echo "[+] Bundle statico generato con successo in: web/dist/"

# 2. Compilazione Arduino Sketch
echo ""
echo "[2/4] Verifica compilazione sketch Arduino..."
cd "$SCRIPT_DIR"
if command -v arduino-cli &> /dev/null; then
    arduino-cli compile --fqbn arduino:avr:uno arduino/cestino_servo/
    echo "[+] Sketch Arduino compilato con successo!"
else
    echo "[!] Avviso: 'arduino-cli' non installato, verifica saltata."
fi

# 3. Compilazione Firmware Cardputer
echo ""
echo "[3/4] Compilazione firmware M5Stack Cardputer..."
cd "$SCRIPT_DIR/cardputer"
if [ -x "./build.sh" ]; then
    ./build.sh
    echo "[+] Firmware Cardputer pronto in: cardputer/.pio/build/m5stack-cardputer/firmware.bin"
fi

# 4. Verifica Server Python
echo ""
echo "[4/4] Verifica componenti server Python..."
cd "$SCRIPT_DIR/server"
python3 -c "import arduino_usb; print('[+] Modulo arduino_usb caricato correttamente')"

echo ""
echo "================================================================="
echo "   TUTTI I COMPONENTI SONO PRONTI PER IL DEPLOY E LA DEMO!"
echo "================================================================="
echo "Per avviare il server in locale o su BlackBerry Key2:"
echo "   cd server && ./run.sh"
echo "================================================================="
