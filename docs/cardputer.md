# Firmware e Guida Cardputer (M5Stack Cardputer)

Il dispositivo **M5Stack Cardputer** (basato su ESP32-S3 con tastiera QWERTY completa e display IPS a colori da 1.14") è integrato nel progetto per fungere da:
1. **Console di Panic Tascabile**: Consente al relatore di avere in mano un telecomando hardware per forzare lo smistamento durante la presentazione.
2. **Attuatore Servo Alternativo**: Può pilotare direttamente il servo SG90 tramite la porta Grove (G1 = GPIO 1), sostituendo Arduino in setup ultra-compatti.
3. **Monitor Hardware Seriale**: Visualizza in tempo reale lo stato, l'angolo del servo e l'ultimo comando ricevuto su porta USB-CDC a 115200 baud.

---

## ⌨️ Mappatura Tasti Fisici

| Tasto Cardputer | Azione Eseguita | Risposta Acustica / Visiva |
| :--- | :--- | :--- |
| **`[P]`** | Scarta **CARTA** (Inclinazione 35°) | Beep acuto (800 Hz) + Display "PANIC: PAPER" |
| **`[L]`** | Scarta **PLASTICA** (Inclinazione 175°) | Beep bitonale (1400 Hz) + Display "PANIC: PLASTIC" |
| **`[R]`** | **RESET** / Centratura Piatto (105°) | Beep breve (1000 Hz) + Display "RESET CENTRO" |
| **`[SPAZIO]`** | **DEMO CYCLE**: Esegue carta poi plastica | Ciclo completo automatico di test |

---

## 📱 Modalità BLE Keyboard (Firmware Bruce)

Se il Cardputer esegue il firmware **Bruce** in modalità tastiera Bluetooth (BLE Keyboard / BadUSB / HID):
- Associa il Cardputer via Bluetooth al BlackBerry Key2 o al dispositivo su cui gira l'app web.
- L'interfaccia web cattura globalmente i tasti (anche se il focus è altrove o su un elemento della pagina):
  - **`P`** oppure **`]`**: attiva istantaneamente lo scarico **CARTA** (35°).
  - **`L`** oppure **`'`**: attiva istantaneamente lo scarico **PLASTICA** (175°).
  - **`R`**: centra il piatto al riferimento **ZERO** (105°).
- La pagina web riproduce il feedback sonoro, anima visivamente il pulsante corrispondente e blocca eventuali doppi invii accidentali.

---

## 🛠️ Compilazione e Deploy

La cartella `cardputer/` contiene un progetto pronto per **PlatformIO**:

### 1. Compilazione
Esegui lo script:
```bash
./cardputer/build.sh
```
Lo script richiama PlatformIO con la configurazione personalizzata per `m5stack-cardputer` e compila il binario in `.pio/build/m5stack-cardputer/firmware.bin`.

### 2. Deploy / Flash
Collega il Cardputer al computer con cavo USB-C ed esegui:
```bash
./cardputer/deploy.sh
```
Lo script rileva automaticamente la porta seriale del Cardputer (es. `/dev/ttyACM0`) e programma la memoria flash a 1.5 MBaud. Se desideri specificare manualmente la porta:
```bash
./cardputer/deploy.sh /dev/ttyACM0
```

---

## 🔌 Collegamento Servo su Cardputer (Opzionale)

Se desideri pilotare il servo direttamente dal Cardputer senza passare da Arduino:
- Connetti il servo SG90 alla porta Grove superiore di Cardputer:
  - **Pin G1 (GPIO 1)** -> Cavo Arancione SG90 (Segnale PWM)
  - **Pin 5V** -> Cavo Rosso SG90 (Alimentazione 5V)
  - **Pin GND** -> Cavo Marrone SG90 (Massa)
