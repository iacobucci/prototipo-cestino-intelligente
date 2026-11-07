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
# Architettura del Sistema & Flusso Dati

Questo documento descrive l'architettura end-to-end del prototipo di **Cestino Intelligente**, dal rilevamento ottico tramite browser allo smistamento meccanico con servo motore SG90.

---

## 🗺️ Diagramma dell'Architettura

```mermaid
flowchart TD
    subgraph Client ["Client Web (Smartphone BlackBerry Key2 / Host)"]
        Cam["Fotocamera Browser (getUserMedia)"] --> Crop["Crop & Resize 128x128"]
        Crop --> Model["TensorFlow.js (MobileNetV2)"]
        Model --> Conf["Verifica Soglia Confidenza (>= 80%) & Debounce (3 frame)"]
        Conf -->|Non Sicuro| Wait["In Attesa / Nessuna Azione"]
        Conf -->|Sicuro| Trigger["Invia POST /api/sort"]
        Panic["Bottoni Panic (PAPER / PLASTIC / RESET)"] --> Override["Invia POST /api/panic"]
    end

    subgraph Server ["Server Python (Termux / Linux)"]
        Http["HTTP Web Server (:8080)"]
        Http --> Static["Serve web/dist pre-bundlato"]
        Trigger --> Endpoints["API Router (/api/sort, /api/panic)"]
        Override --> Endpoints
        Endpoints --> USB["arduino_usb.py (PyUSB / PySerial)"]
    end

    subgraph Hardware ["Hardware Attuazione"]
        USB -->|Cavo USB-OTG| MCU["Arduino Uno / Nano"]
        MCU -->|PWM Pin D9| SG90["Servo SG90"]
        SG90 -->|Rotazione Asse| Plate["Piatto Rotante Bilanciato"]
        Plate -->|Inclina 40°| PaperBin["Scomparto CARTA"]
        Plate -->|Inclina 140°| PlasticBin["Scomparto PLASTICA"]
    end

    subgraph Remote ["Console Cardputer (Alternativa / Telecomando)"]
        Cardputer["M5Stack Cardputer"] -->|Tasti P/L/R| CardputerUSB["USB CDC / Grove PWM"]
        CardputerUSB -.-> MCU
    end
```

---

## 🔄 Flusso Operativo Passo-Passo

1. **Posizionamento**: Il relatore o il partecipante alla demo posiziona un oggetto (carta o plastica) sul piatto rotante.
2. **Inquadratura**: La fotocamera inquadra il piatto all'interno del mirino circolare.
3. **Inferenza Client**: Ogni ~180 ms, lo script TensorFlow.js estrae la regione quadrata del piatto ed esegue l'inferenza localmente.
4. **Verifica di Confidenza**:
   - Se la confidenza è inferiore al valore impostato (default 80%), il badge mostra `INCERTO` e non accade nulla.
   - Se la confidenza supera l'80% per 3 frame consecutivi sullo stesso tipo di rifiuto, lo stato diventa `CONFERMATO`.
5. **Comando al Server**: Il client invia una richiesta `POST /api/sort` contenente la categoria identificata.
6. **Comunicazione USB Seriale**: Il server inoltra il comando seriale corrispondente (`PAPER\n` o `PLASTIC\n`) ad Arduino usando **PyUSB** su bus USB.
7. **Attuazione Meccanica**: Arduino inclina il servo SG90 con moto fluido e progressivo (1° ogni 12 ms) fino all'angolo target:
   - **40°**: Caduta nel vano Carta.
   - **140°**: Caduta nel vano Plastica.
8. **Attesa e Ritorno**: Arduino mantiene la posizione per 1.5 secondi per far scivolare il materiale, poi riallinea dolcemente il piatto a **90° (orizzontale)**.
9. **Pronto per il Prossimo Rifiuto**: Il client resetta lo stato di cooldown e torna in attesa.
# Wiring e Schema Meccanico - Servo SG90 & Arduino

Questa guida descrive il collegamento elettrico e l'assemblaggio meccanico del piatto rotante controllato da servo motore **TowerPro SG90** collegato a una scheda **Arduino** (Uno, Nano o compatibile).

---

## 📐 Assemblaggio Meccanico

Il piatto circolare è montato in bilico su un asse centrale orizzontale. La squadretta (horn) del servo motore SG90 è fissata solidale all'asse di rotazione del piatto:

```
                      [ Piatto Circolare ]
                   ───────┬──────────────┬───────
                          │     Asse     │
                          └──────┬───────┘
                                 │
                          [ Squadretta Servo ]
                                 │
                            ┌────┴───┐
                            │  SG90  │ (Fissato al telaio del cestino)
                            └────────┘
                                 │
                  ┌──────────────┴──────────────┐
                  ▼                             ▼
             LATO SINISTRO                 LATO DESTRO
             (Angolo ~40°)                (Angolo ~140°)
            [ Scomparto CARTA ]         [ Scomparto PLASTICA ]
```

- **Posizione Neutra (90°)**: Il piatto è orizzontale e trattiene il rifiuto posizionato.
- **Inclinazione Carta (40°)**: Il servo ruota in senso antiorario; il piatto si inclina verso sinistra facendo scivolare il rifiuto nel vano Carta.
- **Inclinazione Plastica (140°)**: Il servo ruota in senso orario; il piatto si inclina verso destra facendo scivolare il rifiuto nel vano Plastica.

---

## 🔌 Schema dei Collegamenti Elettrici

Il micro-servo SG90 possiede un connettore femmina a 3 pin standard:

| Cavo Servo SG90 | Funzione | Pin Arduino | Note |
| :--- | :--- | :--- | :--- |
| **Marrone** | GND (Massa) | **GND** | Massa comune con alimentatore esterno |
| **Rosso** | VCC (+5V) | **5V** | 4.8V - 6.0V DC (Vedi nota alimentazione) |
| **Arancione / Giallo** | Segnale PWM | **Pin D9** | Segnale PWM a 50Hz (1ms - 2ms) |

### Schema ASCII Cablaggio

```
   ┌──────────────────────────────────────────────┐
   │                 ARDUINO UNO                  │
   │                                              │
   │ [USB OTG al BlackBerry Key2]                │
   │                                              │
   │      [Pin D9] ─────── Arancione (Segnale) ───┼──┐
   │      [Pin 5V] ─────── Rosso    (VCC +5V) ────┼──┼──┐
   │      [Pin GND]─────── Marrone  (GND Massa) ──┼──┼──┼──┐
   └──────────────────────────────────────────────┘  │  │  │
                                                     │  │  │
                     ┌───────────────────────────────┘  │  │
                     │    ┌─────────────────────────────┘  │
                     │    │    ┌───────────────────────────┘
                     ▼    ▼    ▼
                   ┌──────────────┐
                   │  SERVO SG90  │
                   └──────────────┘
```

---

## ⚠️ Note Cruciali sull'Alimentazione del Servo

1. **Picchi di Corrente**:
   L'SG90 in fase di avvio o sotto sforzo meccanico può assorbire picchi da **400mA a 600mA**. Se alimentato direttamente dal pin 5V di Arduino tramite porta USB-OTG dello smartphone, il calo di tensione (*brownout*) potrebbe causare il reset improvviso di Arduino o la disconnessione della porta USB del BlackBerry Key2.
2. **Condensatore di Disaccoppiamento (Consigliato)**:
   Collegare un condensatore elettrolitico da **100 µF - 470 µF (10V o 16V)** in parallelo tra **VCC (+5V)** e **GND** il più vicino possibile al connettore del servo (rispettando la polarità!).
3. **Alimentazione Esterna Separata (Opzione ideale per demo)**:
   In caso di carichi pesanti sul piatto, alimentare il servo con un pacco batterie da 5V / power bank dedicato, collegando sempre il filo **GND dell'alimentatore esterno al GND di Arduino** (*massa comune*).
# Firmware Arduino - Controllo Servo SG90

Il firmware risiede in `arduino/cestino_servo/cestino_servo.ino` ed è responsabile dell'attuazione meccanica del piatto tramite il servo TowerPro SG90.

---

## ⚡ Caratteristiche Principali

- **Movimento Fluido Anti-Strappo (`moveToAngle`)**:
  Invece di comandare salti improvvisi di 50-60 gradi con `servo.write(target)`, il firmware interpola il movimento a passi di 1 grado ogni 12ms. Ciò protegge gli ingranaggi in plastica del servo SG90 ed evita che il rifiuto venga scagliato bruscamente fuori dal cestino.
- **Ciclo di Scarico Completo (`executeSortingRoutine`)**:
  1. Ricezione del comando.
  2. Accensione LED di stato (Pin 13).
  3. Inclinazione controllata verso l'angolo di destinazione (40° per Carta, 140° per Plastica).
  4. Mantenimento della posizione per **1500 ms** per garantire la caduta per gravità.
  5. Ritorno controllato in posizione orizzontale neutra (90°).
  6. Notifica seriale di completamento (`ACTION_DONE:<TIPO>`).

---

## 📡 Protocollo Seriale USB (Baudrate: 115200)

Il firmware comunica tramite la porta seriale/USB collegata al BlackBerry Key2 o al computer host.

| Comando (inviato dal server) | Risposta Arduino | Descrizione |
| :--- | :--- | :--- |
| `PING\n` | `PONG\n` | Heartbeat / test presenza connessione. |
| `STATUS\n` | `STATUS:READY,ANGLE:90\n` | Verifica se il servo è pronto o occupato. |
| `PAPER\n` o `CARTA\n` | `OK:PAPER\n` ... `ACTION_DONE:PAPER\n` | Esegue la routine di scarico vano CARTA. |
| `PLASTIC\n` o `PLASTICA\n` | `OK:PLASTIC\n` ... `ACTION_DONE:PLASTIC\n` | Esegue la routine di scarico vano PLASTICA. |
| `RESET\n` o `CENTER\n` | `OK:RESET\n` | Riporta istantaneamente il piatto a 90°. |
| `ANGLE:<valore>\n` | `OK:ANGLE:<valore>\n` | Posiziona il servo ad un angolo specifico (20°-160°). |

---

## 🛠️ Compilazione e Flash

### Tramite `arduino-cli`
```bash
# Compilazione
arduino-cli compile --fqbn arduino:avr:uno arduino/cestino_servo/

# Flash su Arduino collegato (es. /dev/ttyACM0 o /dev/ttyUSB0)
arduino-cli upload -p /dev/ttyACM0 --fqbn arduino:avr:uno arduino/cestino_servo/
```

### Tramite `make`
```bash
cd arduino
make compile
make upload PORT=/dev/ttyACM0
```
# Server Python & Configurazione Termux (BlackBerry Key2 Rooted)

Questa guida illustra la configurazione e l'avvio del server web Python sull'ambiente **Termux** a bordo dello smartphone **BlackBerry Key2** (con permessi di root) per il controllo di Arduino via **PyUSB**.

---

## 📱 Architettura su Smartphone

```
┌─────────────────────────────────────────────────────────────┐
│                 BLACKBERRY KEY2 (Android Root)              │
│                                                             │
│   ┌─────────────────────────────────────────────────────┐   │
│   │ Termux (Root shell via tsu / su)                    │   │
│   │                                                     │   │
│   │  [ server.py ] ─── (HTTP :8080) ────▶ Browser Web   │   │
│   │        │                               (Client ML)  │   │
│   │        │ (PyUSB / libusb)                           │   │
│   │        ▼                                            │   │
│   │  /dev/bus/usb/*/* (oppure /dev/ttyACM0)             │   │
│   └────────┬────────────────────────────────────────────┘   │
│            │                                                │
│            ▼ Cavo USB-OTG                                   │
└────────────┼────────────────────────────────────────────────┘
             │
             ▼
      [ Scheda Arduino ]
```

---

## 🚀 Setup Iniziale su Termux

1. Apri l'app **Termux** sul BlackBerry Key2.
2. Clona o copia la cartella del progetto:
   ```bash
   cd ~
   # Se copiato dal PC via adb:
   # adb push cestino-intelligente /sdcard/
   # cp -r /sdcard/cestino-intelligente ~/
   cd cestino-intelligente/server
   ```
3. Esegui lo script di configurazione automatica:
   ```bash
   chmod +x termux_setup.sh run.sh
   ./termux_setup.sh
   ```

### Cosa fa lo script `termux_setup.sh`:
- Aggiorna i repository APT di Termux (`pkg update`).
- Installa `python`, `python-pip`, `libusb`, `clang`, `tsu` e `usbutils`.
- Installa le librerie Python `pyusb` e `pyserial`.
- Concede i permessi di lettura/scrittura sui descrittori USB (`chmod -R 666 /dev/bus/usb/`).

---

## 🔌 Gestione Permessi USB con Root

Poiché Android isola l'accesso diretto ai file di dispositivo `/dev/bus/usb/...`, i permessi di root dello smartphone consentono di interagire direttamente con la porta USB tramite PyUSB:

```bash
# Avvio di una sessione root in Termux
tsu

# Verifica del dispositivo Arduino collegato via USB OTG
lsusb
# Esempio output: Bus 001 Device 003: ID 2341:0043 Arduino Uno

# Concessione permessi (eseguito automaticamente all'avvio)
chmod -R 666 /dev/bus/usb/
```

---

## ▶️ Avvio del Server

Per avviare il server in Termux:

```bash
cd cestino-intelligente/server
tsu -c "./run.sh"
```

All'avvio, la console mostrerà:
```
=================================================================
      CESTINO INTELLIGENTE - WEB SERVER PYTHON
=================================================================
[*] Arduino Connection : PyUSB (VID:2341:PID:0043)
[*] Backend Mode       : pyusb
[*] Local URL          : http://localhost:8080
[*] Network URL (Phone): http://192.168.43.1:8080
=================================================================
```

### Accesso alla Web App:
- Sullo stesso BlackBerry Key2: Apri Chrome o il browser integrato su `http://localhost:8080`.
- Da un altro dispositivo collegato all'hotspot Wi-Fi del telefono: Apri l'URL di rete indicato (es. `http://192.168.43.1:8080`).

---

## 🛠️ API REST Esposte

- `GET /api/status`: Restituisce lo stato hardware di Arduino (`connected`, `backend`, `current_angle`, `last_action`).
- `POST /api/sort`: Payload `{"type": "paper"|"plastic", "confidence": 0.88}`. Attiva la rotazione del servo.
- `POST /api/panic`: Payload `{"override": "paper"|"plastic"|"reset"}`. Forza immediatamente il movimento desiderato.
- `POST /api/servo`: Payload `{"command": "RESET"}` o `{"angle": 90}`.
# Client Web, Inferenza ML & Panic Console

L'applicazione web client è progettata per girare direttamente nel browser dello smartphone (o di un computer/tablet collegato). Essa unisce tre funzioni essenziali:
1. **Acquisizione video in tempo reale** del piatto rotante con mirino di puntamento.
2. **Classificazione locale con Machine Learning** via TensorFlow.js (senza inviare immagini al server).
3. **Pannello di controllo Panic Override** per gestire la demo con il pubblico in massima sicurezza.

---

## 🏗️ Pre-bundling Diretto da Host (`msi`)

Come richiesto, l'applicazione web viene compilata e impacchettata direttamente sull'host di sviluppo (`msi`) prima del deploy.

Per ricompilare il bundle statico:
```bash
cd web
npm run build
```
L'output risiede in `web/dist/` e contiene:
- `index.html`: Entry point minificato.
- `assets/`: Bundle JavaScript (incluso TensorFlow.js ottimizzato) e fogli di stile CSS.
- `model/`: Pesi e manifest del modello addestrato (`model.json`, `group1-shard1of1.bin`, `weights.bin`).

Il server Python legge ed eroga direttamente i file da questa directory pre-bundlata, rendendo l'intero sistema **completamente offline e indipendente da connessioni internet esterne**.

---

## 🎯 Puntamento della Fotocamera & Mirino

All'apertura della pagina, il browser richiede l'accesso alla fotocamera tramite `navigator.mediaDevices.getUserMedia`:
- Di default viene selezionata la fotocamera posteriore (`facingMode: { ideal: "environment" }`).
- Il pulsante **📷 Cambia Cam** consente di commutare tra fotocamera frontale e posteriore.
- Un cerchio tratteggiato in sovraimpressione (**Mirino Piatto**) guida l'inquadratura: posizionare il telefono in modo che il piatto rotante si trovi all'interno del mirino circolare.
- La porzione centrale inquadrata viene ritagliata e riscalata a **128x128 pixel** per alimentare la rete neurale.

---

## 🧠 Logica di Riconoscimento & Soglia di Sicurezza

> [!IMPORTANT]
> **Regola Fondamentale**: *"Quando il modello non è sicuro non deve far cadere il rifiuto."*

Per soddisfare questa specifica, la classe `WasteClassifier` implementa un filtro a tre stadi:

1. **Soglia di Confidenza Minima (Regolabile via Slider, default 80%)**:
   - Se sia la probabilità di CARTA che di PLASTICA sono inferiori alla soglia (es. max prob < 80%), lo stato viene impostato su **`UNCERTAIN` (INCERTO)**.
   - Il piatto rimane fermo in orizzontale a 90° e il sistema mostra un avviso color ambra/rosso.
2. **Debounce Multi-Frame (Stabilità di 3 Frame consecutivi)**:
   - Per evitare falsi positivi dovuti al movimento della mano durante il posizionamento del rifiuto, il modello deve classificare **la stessa categoria con confidenza sopra soglia per almeno 3 frame consecutivi**.
   - Solo al raggiungimento del terzo frame stabile viene inviato il comando di scarico.
3. **Lock di Cooldown Post-Scarico (4.5 secondi)**:
   - Una volta attivato lo scarico, l'inferenza viene temporaneamente bloccata per consentire al servo di completare l'inclinazione, far cadere il rifiuto e tornare in posizione piana.

---

## 🚨 Comandi Rapidi di Panic (Override Manuale)

Durante una presentazione live, l'ordine di smistamento non è prevedibile: il pubblico può decidere se buttare prima plastica o carta, oppure possono verificarsi condizioni di luce impreviste.

I pulsanti di **PANIC OVERRIDE** bypassano istantaneamente l'inferenza client e forzano l'azione desiderata:
- 📄 **SCARTA CARTA (PANIC)**: Invia `POST /api/panic` con `override=paper`. Il piatto si inclina a sinistra (40°).
- 🧴 **SCARTA PLASTICA (PANIC)**: Invia `POST /api/panic` con `override=plastic`. Il piatto si inclina a destra (140°).
- 🔄 **CENTRA PIATTO (RESET)**: Riporta immediatamente il servo a 90° orizzontale.
- ⏸️ **Sospendi AI**: Mette in pausa l'attivazione automatica lasciando attiva la visualizzazione della fotocamera.
# Addestramento Rete Neurale & Risultati Test (TrashNet)

Questo documento riassume la procedura di addestramento, l'architettura utilizzata e i test di accuratezza eseguiti sul dataset **TrashNet** (Gary Thung & Mindy Yang, Stanford University).

---

## 📦 Dataset e Split

Il prototipo è focalizzato sullo smistamento binario tra **PAPER (Carta)** e **PLASTIC (Plastica)**:

- **Immagini totali di classe**:
  - `paper`: 594 immagini
  - `plastic`: 482 immagini
  - *Totale*: 1076 immagini fotografate su fondo bianco in condizioni controllate.
- **Ripartizione (Seed: 42)**:
  - **Train (80%)**: 860 immagini (475 Carta, 385 Plastica) con data augmentation (rotazione ±15°, flip orizzontale/verticale, zoom ±10%, contrasto casuale).
  - **Validation (10%)**: 107 immagini (59 Carta, 48 Plastica).
  - **Test (10%)**: 109 immagini (60 Carta, 49 Plastica) mantenute completamente separate per la valutazione finale.

Lo script `training/prepare_dataset.py` automatizza il download e la ripartizione dei dati.

---

## 🧠 Architettura della Rete

Per massimizzare l'accuratezza con campioni limitati, è stata utilizzata una tecnica di **Transfer Learning** basata su **MobileNetV2** (alpha=0.35, pre-addestrata su ImageNet) con testa di classificazione personalizzata:

```
Input Frame (128x128x3 RGB)
       │
       ▼
[Rescaling [-1.0, 1.0]]
       │
       ▼
[MobileNetV2 Backbone (alpha=0.35)]  --> Estrazione feature
       │
       ▼
[GlobalAveragePooling2D]            --> Riduzione a vettore di feature
       │
       ▼
[Dropout (rate=0.2)]                --> Regolarizzazione
       │
       ▼
[Dense (2 unità, Softmax)]          --> Probabilità [P(Paper), P(Plastic)]
```

- **Parametri Totali**: 412,770 (~1.57 MB)
- **Dimensione file pesi convertito**: ~1.6 MB (scaricato una sola volta dal browser in pochi millisecondi).

---

## 📊 Risultati della Valutazione sul Test Set

I test eseguiti con `training/evaluate.py` sul test set (109 immagini mai viste) hanno restituito:

| Metrica | Risultato Ottenuto |
| :--- | :--- |
| **Accuratezza Globale (Test Accuracy)** | **86.24%** (94 / 109 predizioni corrette) |
| **Precisione CARTA (Paper Precision)** | **95.92%** |
| **Recall CARTA (Paper Recall)** | **78.33%** |
| **Precisione PLASTICA (Plastic Precision)** | **78.33%** |
| **Recall PLASTICA (Plastic Recall)** | **95.92%** |

### Matrice di Confusione

```
                     Predetto CARTA   Predetto PLASTICA
  Reale CARTA:             47                13
  Reale PLASTICA:           2                47
```

> [!NOTE]
> Solo **2 campioni** di plastica sono stati erroneamente classificati come carta. La combinazione con la soglia di confidenza al **80%** e la stabilità a 3 frame azzera praticamente i falsi inneschi sul dispositivo fisico.

---

## 🛠️ Come Riprodurre l'Addestramento

```bash
# 1. Preparazione dataset
python3 training/prepare_dataset.py

# 2. Addestramento rete (genera best_model.keras)
python3 training/train.py --epochs 8 --model-type mobilenet

# 3. Valutazione standalone
python3 training/evaluate.py

# 4. Esportazione per il client Web
python3 training/export_web_model.py
```
