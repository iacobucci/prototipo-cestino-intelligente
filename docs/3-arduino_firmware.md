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

---

## 🎮 Controller Bash per Host di Sviluppo (`servo_control.sh`)

Per testare e controllare il piatto rotante direttamente dal computer di sviluppo senza aprire IDE o serial monitor complessi, è presente lo script [`arduino/servo_control.sh`](file:///home/valerio/source/arduino/cestino-intelligente/arduino/servo_control.sh).

### Modalità Interattiva (TUI)
Avviando lo script senza parametri:
```bash
./arduino/servo_control.sh
# Oppure specificando la porta:
./arduino/servo_control.sh -p /dev/ttyACM0
# Oppure tramite make:
make -C arduino control
```
Verrà visualizzato un menu a risposta rapida (lettura tasto singolo):
- **`[P]`** o **`[1]`**: Scarico CARTA (inclinazione 40°)
- **`[L]`** o **`[2]`**: Scarico PLASTICA (inclinazione 140°)
- **`[R]`** o **`[0]`**: Centra piatto (90°)
- **`[A]`**: Imposta un angolo manuale (es. 65°)
- **`[S]`**: Interroga lo stato corrente del servo
- **`[T]`**: Ciclo automatico di test (carta + plastica)
- **`[Q]`**: Esci

### Modalità a Riga di Comando (One-shot)
```bash
./arduino/servo_control.sh paper       # Scarico carta
./arduino/servo_control.sh plastic     # Scarico plastica
./arduino/servo_control.sh reset       # Centratura a 90°
./arduino/servo_control.sh status      # Interroga stato
./arduino/servo_control.sh angle 55    # Muove all'angolo specificato
./arduino/servo_control.sh test        # Esegue ciclo demo completo
```
