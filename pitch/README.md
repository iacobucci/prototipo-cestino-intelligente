# 📽️ SmartBin — Presentazione Slidev & Script per Pitch 90s

Questo pacchetto contiene la presentazione interattiva in **Slidev** e la guida ufficiale per il pitch di **90 secondi** del progetto **SmartBin (Cestino Intelligente)**.

Tutti i contenuti sono stati sviluppati rispettando i requisiti di:
- `consegna.txt` (90 secondi precisi, 3 temi obbligatori: Bisogno, Clienti, Proposizione di Valore).
- `indicazioni_pitch.txt` (regole di persuasione, il potere del 3, linguaggio del corpo, curva dell'attenzione).
- Lo storyboard disegnato in `pitch.png` (4 slide sincronizzate: 0s, 10s, 40s, 70s->90s).
- I dettagli di ingegnerizzazione e costi ricavati da `prototipo.png` (BOM ~30€, scocca circolare arredo, servo a gravità, retail a 89€).

---

## 🚀 Come Avviare le Slide

All'interno della cartella `pitch`:

### 1. Modalità Presentazione Normale (Schermo Intero)
```bash
npm run dev
```
Apre il browser all'indirizzo `http://localhost:3030`.  
Usa le frecce della tastiera (`←` / `→`) o la barra spaziatrice per cambiare slide.

### 2. Modalità Relatore (Presenter Mode con Timer Sincronizzato)
```bash
npm run presenter
```
Oppure, durante la normale presentazione, premi il tasto **`P`**.  
La schermata relatore mostra:
- Slide attuale e slide successiva
- **Timer cronometrico in tempo reale**
- **Note complete per lo speaker** con indicazioni su voce, postura e testo da recitare

### 3. Compilazione Bundle Statico (Deploy Web)
```bash
npm run build
```
Genera la cartella statica `dist/` pronta per essere ospitata su qualunque server web o GitHub Pages.

---

## 📁 File Inclusi

| File | Descrizione |
| :--- | :--- |
| `slides.md` | Presentazione interattiva Slidev in 4 slide ad alto impatto con Tailwind/UnoCSS e note speaker |
| `SCRIPT_PITCH_90S.md` | Guida di prova cronometrata secondo per secondo (205 parole, 90s esatti), postura e Q&A |
| `package.json` | Script npm per avvio rapido, dev server, presenter e build |
| `logo.png` | Asset grafico ufficiale ad alta risoluzione del logo SmartBin |
| `pitch.png` | Storyboard originale disegnato a mano per i 90 secondi |
| `prototipo.png` | Schemi dimensionali, calcoli di coppia e distinta base (BOM 30€) |
| `consegna.txt` | Traccia della consegna |
| `indicazioni_pitch.txt` | Linee guida metodologiche della docente su comunicazione e pitch |
