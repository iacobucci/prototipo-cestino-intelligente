#!/usr/bin/env bash
# ==============================================================================
# Script di Compilazione STL e Render CAD (OpenSCAD)
# ==============================================================================
set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

echo "======================================================"
echo "  COMPILAZIONE MODELLI 3D (SG90 -> LEGO TECHNIC AXLE)"
echo "======================================================"

if ! command -v openscad &> /dev/null; then
    echo "[-] Errore: OpenSCAD non trovato."
    exit 1
fi

echo "[1/3] Generazione sg90_to_lego_direct.stl (MODE=1: Calettamento Diretto Millerighe)..."
openscad --export-format binstl -o sg90_to_lego_direct.stl -D "MODE=1" sg90_to_lego.scad
openscad --imgsize 800,600 --autocenter --viewall --colorscheme Nature -D "MODE=1" -o preview_direct.png sg90_to_lego.scad

echo "[2/3] Generazione sg90_to_lego_horn.stl (MODE=2: Alloggiamento Squadretta SG90)..."
openscad --export-format binstl -o sg90_to_lego_horn.stl -D "MODE=2" sg90_to_lego.scad
openscad --imgsize 800,600 --autocenter --viewall --colorscheme Nature -D "MODE=2" -o preview_horn.png sg90_to_lego.scad

echo "[3/3] Generazione sg90_to_lego_male.stl (MODE=3: Albero Maschio Lego Technic)..."
openscad --export-format binstl -o sg90_to_lego_male.stl -D "MODE=3" sg90_to_lego.scad

echo ""
echo "[+] Tutti i file STL binari e le anteprime PNG sono stati generati con successo in cad/!"
ls -lh *.stl *.png
