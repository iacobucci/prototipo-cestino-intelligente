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
