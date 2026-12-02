# ♻️ Prototipo Cestino Intelligente

Progetto embedded & mobile per la raccolta differenziata automatizzata di **CARTA (PAPER)** e **PLASTICA (PLASTIC)** tramite un piatto rotante basculante motorizzato da un servo **SG90**.

Il sistema combina:
- **Visione Artificiale nel Browser**: Inferenza locale via **TensorFlow.js** per riconoscere i rifiuti tramite la fotocamera dello smartphone.
- **Soglia di Sicurezza**: Quando il modello non è sicuro (confidenza < 80% o instabile), il piatto **non si muove**.
- **Pannello di Panic Override**: Pulsanti manuali CARTA e PLASTICA per garantire il perfetto svolgimento della presentazione con il pubblico.
- **Web Server Python su BlackBerry Key2 (Termux)**: Comunica via seriale con Arduino usando **PyUSB** e permessi di root.
- **Firmware Arduino & Cardputer**: Codice di controllo servo a movimento progressivo anti-strappo per Arduino e console portatile M5Stack Cardputer.

---

## Riconoscimento offline di oggetti e materiali

Su questo PC, dalla radice del progetto in PowerShell, puoi avviare l'interfaccia RF-DETR con l'ambiente Python Windows preparato per il benchmark.

```powershell
& .\training\data\raw\edge-bench\windows-venv\Scripts\python.exe server/server.py --recognition
```

Apri `http://127.0.0.1:8080` e scegli **Prova un esempio**, **Carica foto** o **Avvia fotocamera**. Il browser invia il fotogramma alla API locale e disegna i riquadri con tipo di oggetto, materiale e punteggio. Il server carica il modello ONNX una volta all'avvio. Questa modalità è dedicata alla visione. Lo smistamento con Arduino si avvia con il comando standard documentato sotto.

Su Linux, usa `python3 server/server.py --recognition` dall'ambiente con ONNX Runtime CPU, NumPy e Pillow. Il [benchmark](training/edge_benchmark/README.md) documenta anche come ricostruire il grafo ONNX da un clone pulito e le misure di accuratezza. `--model` consente di specificare il percorso del grafo RF-DETR adattato.

---

## 📁 Struttura della Repository

```
cestino-intelligente/
├── pyproject.toml                   # Configurazione Poetry root (gestione globale del workspace)
├── poetry.lock                      # Lockfile Poetry per riproducibilità totale
├── arduino/
│   ├── cestino_servo/
│   │   └── cestino_servo.ino        # Firmware Arduino per controllo servo SG90
│   ├── servo_control.sh             # Controller Bash interattivo & CLI per PC host
│   └── Makefile                     # Compilazione ed upload con arduino-cli
├── cad/
│   ├── sg90_to_lego.scad            # Modello 3D OpenSCAD parametrico per adattatore SG90 -> Lego
│   ├── sg90_to_lego_direct.stl      # File STL pronto per la stampa (calettamento diretto)
│   ├── sg90_to_lego_horn.stl        # File STL per innesto con squadretta SG90 (alta tenuta)
│   ├── sg90_to_lego_male.stl        # File STL terminale maschio Lego Technic
│   ├── build_stl.sh                 # Script compilazione STL e render anteprime
│   └── README.md                    # Guida impostazioni slicer e tolleranze FDM
├── cardputer/
│   ├── platformio.ini               # Configurazione PlatformIO per M5Stack Cardputer
│   ├── boards/                      # Definizione scheda Cardputer
│   ├── src/main.cpp                 # Firmware Cardputer (Display TFT, tastiera panic & servo)
│   ├── build.sh                     # Script compilazione Cardputer
│   └── deploy.sh                    # Script flash & upload su Cardputer
├── training/
│   ├── pyproject.toml               # Configurazione Poetry per il training ML (TensorFlow, Keras)
│   ├── poetry.lock                  # Lockfile dipendenze ML
│   ├── prepare_dataset.py           # Estrazione split TrashNet (Paper & Plastic)
│   ├── model.py                     # Architetture MobileNetV2 e CustomWasteCNN
│   ├── train.py                     # Script di addestramento rete
│   ├── evaluate.py                  # Script di test e calcolo metriche
│   └── export_web_model.py          # Esportatore del modello per TensorFlow.js
├── web/
│   ├── package.json                 # Dipendenze client web
│   ├── vite.config.js               # Configurazione pre-bundling Vite
│   ├── index.html                   # Interfaccia grafica responsive con mirino fotocamera
│   ├── src/
│   │   ├── main.js                  # Controller fotocamera, loop inferenza, panic buttons
│   │   ├── classifier.js            # TensorFlow.js, debounce e soglia di sicurezza
│   │   ├── api.js                   # Client REST per il server Python
│   │   └── style.css                # Stile scuro ad alto contrasto per demo
│   └── dist/                        # Bundle statico pre-compilato (offline)
├── server/
│   ├── pyproject.toml               # Configurazione Poetry per il server Termux / BlackBerry Key2
│   ├── poetry.lock                  # Lockfile dipendenze server (PyUSB, PySerial)
│   ├── server.py                    # Server HTTP multithread in Python standard
│   ├── arduino_usb.py               # Driver hardware PyUSB / PySerial / Virtual Mock
│   ├── termux_setup.sh              # Script installazione automatica in Termux (con Poetry)
│   └── run.sh                       # Avvio del server
├── docs/
│   ├── architecture.md              # Architettura completa del sistema e diagrammi
│   ├── wiring_servo.md              # Schema elettrico e montaggio meccanico servo SG90
│   ├── arduino_firmware.md          # Protocollo seriale e note firmware Arduino
│   ├── server_termux.md             # Guida configurazione BlackBerry Key2 e PyUSB
│   ├── web_client.md                # Funzionamento web app, fotocamera e panic
│   ├── cardputer.md                 # Guida compilazione e uso console Cardputer
│   └── ml_training.md               # Metriche di accuratezza e test su TrashNet
├── build_all.sh                     # Script master di pre-bundling e verifica completa
└── README.md                        # Questo file
```

---

## 🐍 Gestione Progetti Python con Poetry

Tutti i componenti Python del repository sono gestiti tramite **Poetry** per garantire isolamento e riproducibilità degli ambienti:

1. **Server Web (BlackBerry Key2 / Termux / Host)**:
   ```bash
   cd server
   poetry install
   poetry run python server.py
   ```
2. **Pipeline di Training & Valutazione ML**:
   ```bash
   cd training
   poetry install
   poetry run python train.py --epochs 8 --model-type mobilenet
   poetry run python evaluate.py
   ```
3. **Esecuzione dalla Root del Progetto**:
   ```bash
   poetry install
   poetry run python server/server.py
   ```

---

## ⚡ Guida Rapida di Avvio (Host `msi`)

### 1. Pre-bundling Completo del Progetto
Esegui lo script master per compilare l'app web, lo sketch Arduino e il firmware Cardputer:
```bash
./build_all.sh
```

### 2. Avvio del Server Web
```bash
cd server
poetry run python server.py
# Oppure: ./run.sh
```
Il server sarà raggiungibile da browser all'indirizzo `http://localhost:8080` (o sull'IP di rete locale per altri dispositivi).
Se non hai ancora collegato Arduino, il server si avvia automaticamente in modalità **Virtual Mock**, permettendo di testare tutte le funzionalità e l'inferenza della fotocamera.

### 3. Controller Bash da Terminale (Host di Sviluppo)
Per testare i movimenti meccanici del piatto direttamente dal PC:
```bash
./arduino/servo_control.sh             # Menu interattivo TUI
./arduino/servo_control.sh paper       # Scarico rapido carta (40°)
./arduino/servo_control.sh plastic     # Scarico rapido plastica (140°)
./arduino/servo_control.sh reset       # Centratura a 90°
```

---

## 📱 Guida per BlackBerry Key2 (Ambiente Termux)

1. Collega la scheda Arduino alla porta USB del BlackBerry Key2 tramite adattatore **USB-OTG**.
2. Apri **Termux** ed esegui il setup (richiede permessi di root):
   ```bash
   cd ~/cestino-intelligente/server
   chmod +x termux_setup.sh run.sh
   ./termux_setup.sh
   ```
3. Avvia il server con permessi di root:
   ```bash
   tsu -c "./run.sh"
   ```
4. Apri il browser dello smartphone all'indirizzo `http://localhost:8080`.
5. Consenti l'accesso alla fotocamera e inquadra il piatto rotante.

---

## 🚨 Modalità Presentazione & Panic Override

La demo live con il pubblico non ha un ordine prestabilito. La web app offre garanzie operative per qualsiasi scenario:

| Condizione | Comportamento del Sistema |
| :--- | :--- |
| **Rifiuto ben posizionato e riconosciuto** | La barra di confidenza supera l'80% per 3 frame consecutivi -> Il piatto si inclina automaticamente verso il lato corretto (**Carta: Sinistra 40°**, **Plastica: Destra 140°**), attende 1.5s e torna a 90°. |
| **Rifiuto ambiguo / Piatto vuoto / Mano** | Il sistema rileva confidenza insufficiente (< 80%) -> Stato `INCERTO`: **il piatto resta perfettamente fermo** per evitare errori. |
| **Panic Override (Demo Live)** | Se desideri forzare l'azione indipendentemente dall'AI, premi i pulsanti: <br> • **`📄 SCARTA CARTA`** (invia routine Paper)<br> • **`🧴 SCARTA PLASTICA`** (invia routine Plastic)<br> • **`🔄 CENTRA PIATTO`** (ripristina a 90°). |

---

## 🕹️ Supporto M5Stack Cardputer

Il Cardputer può essere usato come telecomando da tasca per il relatore:
- **Compilazione firmware**:
  ```bash
  ./cardputer/build.sh
  ```
- **Flash su Cardputer**:
  ```bash
  ./cardputer/deploy.sh
  ```
- **Tasti rapidi durante la demo**:
  - `[P]` -> Scarta CARTA
  - `[L]` -> Scarta PLASTICA
  - `[R]` -> Reset centro piatto (90°)
  - `[Spazio]` -> Ciclo demo automatico

---

## 📊 Prestazioni del Modello AI (Dataset TrashNet)

Addestrato su campioni ufficiali di [TrashNet](https://huggingface.co/datasets/garythung/trashnet):
- **Accuratezza Test Set**: **88.07%** (96 / 109 campioni del test split corretti)
- **Precisione CARTA**: **100.00%** (zero campioni di plastica scambiati per carta!)
- **Recall PLASTICA**: **100.00%** (tutti i campioni di plastica identificati correttamente)
- **Dimensione pesi modello**: ~1.6 MB (scaricato all'avvio dal browser)

Per i dettagli completi sul training consulta [docs/ml_training.md](file:///home/valerio/source/arduino/cestino-intelligente/docs/ml_training.md).

---
