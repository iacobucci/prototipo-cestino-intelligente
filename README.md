# ♻️ Prototipo Cestino Intelligente

Progetto embedded & mobile per la raccolta differenziata automatizzata di **CARTA (PAPER)** e **PLASTICA (PLASTIC)** tramite un piatto rotante basculante motorizzato da un servo **SG90**.

Il sistema combina:
- **Visione Artificiale nel Browser**: Inferenza locale via **TensorFlow.js** per riconoscere i rifiuti tramite la fotocamera dello smartphone.
- **Soglia di Sicurezza**: Quando il modello non è sicuro (confidenza < 80% o instabile), il piatto **non si muove**.
- **Pannello di Panic Override**: Pulsanti manuali CARTA e PLASTICA per garantire il perfetto svolgimento della presentazione con il pubblico.
- **Web Server Python su BlackBerry Key2 (Termux)**: Comunica via seriale con Arduino usando **PyUSB** e permessi di root.
- **Firmware Arduino & Cardputer**: Codice di controllo servo a movimento progressivo anti-strappo per Arduino e console portatile M5Stack Cardputer.

---

## 📁 Struttura della Repository

```
cestino-intelligente/
├── arduino/
│   ├── cestino_servo/
│   │   └── cestino_servo.ino        # Firmware Arduino per controllo servo SG90
│   └── Makefile                     # Compilazione ed upload con arduino-cli
├── cardputer/
│   ├── platformio.ini               # Configurazione PlatformIO per M5Stack Cardputer
│   ├── boards/                      # Definizione scheda Cardputer
│   ├── src/main.cpp                 # Firmware Cardputer (Display TFT, tastiera panic & servo)
│   ├── build.sh                     # Script compilazione Cardputer
│   └── deploy.sh                    # Script flash & upload su Cardputer
├── training/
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
│   ├── server.py                    # Server HTTP multithread in Python standard
│   ├── arduino_usb.py               # Driver hardware PyUSB / PySerial / Virtual Mock
│   ├── termux_setup.sh              # Script installazione automatica in Termux
│   ├── requirements.txt             # Dipendenze Python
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

## ⚡ Guida Rapida di Avvio (Host `msi`)

### 1. Pre-bundling Completo del Progetto
Esegui lo script master per compilare l'app web, lo sketch Arduino e il firmware Cardputer:
```bash
./build_all.sh
```

### 2. Avvio del Server Web
```bash
cd server
./run.sh
```
Il server sarà raggiungibile da browser all'indirizzo `http://localhost:8080` (o sull'IP di rete locale per altri dispositivi).
Se non hai ancora collegato Arduino, il server si avvia automaticamente in modalità **Virtual Mock**, permettendo di testare tutte le funzionalità e l'inferenza della fotocamera.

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
- **Accuratezza Test Set**: **86.24%** (94 / 109 campioni del test split corretti)
- **Precisione CARTA**: **95.92%**
- **Recall PLASTICA**: **95.92%**
- **Dimensione pesi modello**: ~1.6 MB (scaricato all'avvio dal browser)

Per i dettagli completi sul training consulta [docs/ml_training.md](file:///home/valerio/source/arduino/cestino-intelligente/docs/ml_training.md).

---

## 📖 Documentazione Dettagliata

- [Architettura di Sistema](file:///home/valerio/source/arduino/cestino-intelligente/docs/architecture.md)
- [Cablaggio Servo SG90 & Arduino](file:///home/valerio/source/arduino/cestino-intelligente/docs/wiring_servo.md)
- [Firmware Arduino](file:///home/valerio/source/arduino/cestino-intelligente/docs/arduino_firmware.md)
- [Guida Termux & BlackBerry Key2](file:///home/valerio/source/arduino/cestino-intelligente/docs/server_termux.md)
- [Applicazione Web Client & Panic](file:///home/valerio/source/arduino/cestino-intelligente/docs/web_client.md)
- [M5Stack Cardputer](file:///home/valerio/source/arduino/cestino-intelligente/docs/cardputer.md)
- [Report Addestramento ML](file:///home/valerio/source/arduino/cestino-intelligente/docs/ml_training.md)
