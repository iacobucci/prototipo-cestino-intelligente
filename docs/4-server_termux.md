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
- Installa i pacchetti di sistema (`python`, `python-pip`, `libusb`, `clang`, `tsu`, `usbutils`).
- Installa `poetry` e configura il virtualenv con le dipendenze (`poetry install`).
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

Per avviare il server in Termux tramite Poetry:

```bash
cd cestino-intelligente/server
poetry run python server.py
# Oppure con lo script:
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

- `GET /api/status`: Restituisce lo stato hardware di Arduino (`connected`, `backend`, `current_angle`, `zero_angle`, `paper_angle`, `plastic_angle`, `rotation_delta`, `last_action`).
- `GET /api/zero`: Restituisce lo zero orizzontale corrente e gli angoli di scarico derivati (±70°).
- `POST /api/zero`: Payload `{"zero": 85}`. Calibra e memorizza il riferimento di zero orizzontale in Arduino (EEPROM).
- `POST /api/sort`: Payload `{"type": "paper"|"plastic", "confidence": 0.88}`. Attiva la rotazione del servo rispetto allo zero.
- `POST /api/panic`: Payload `{"override": "paper"|"plastic"|"reset"}`. Forza immediatamente il movimento desiderato.
- `POST /api/servo`: Payload `{"command": "RESET"}`, `{"angle": 90}` o `{"zero": 85}`.
