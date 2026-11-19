# Firmware Arduino - Controllo Servo SG90

Il firmware risiede in `arduino/cestino_servo/cestino_servo.ino` ed è responsabile dell'attuazione meccanica del piatto tramite il servo TowerPro SG90.

---

## ⚡ Caratteristiche Principali

- **Movimento Fluido Anti-Strappo (`moveToAngle`)**:
  Invece di comandare salti improvvisi di 50-60 gradi con `servo.write(target)`, il firmware interpola il movimento a passi di 1 grado ogni 12ms. Ciò protegge gli ingranaggi in plastica del servo SG90 ed evita che il rifiuto venga scagliato bruscamente fuori dal cestino.
- **Ciclo di Scarico Completo (`executeSortingRoutine`)**:
  1. Ricezione del comando.
  2. Accensione LED di stato (Pin 13).
  3. Inclinazione controllata verso l'angolo di destinazione calcolato (Zero - 70° per Carta, Zero + 70° per Plastica).
  4. Mantenimento della posizione per **1500 ms** per garantire la caduta per gravità.
  5. Ritorno controllato in posizione orizzontale neutra (angolo di Zero memorizzato).
  6. Notifica seriale di completamento (`ACTION_DONE:<TIPO>`).
- **Calibrazione Zero e Persistenza EEPROM**:
  L'angolo orizzontale di default (105° di riferimento globale) può essere calibrato e salvato in EEPROM (indirizzi 0-1) con il comando `ZERO:<deg>`. Anche in caso di riavvio o distacco USB, Arduino ricorda la posizione orizzontale calibrata.

---

## 📡 Protocollo Seriale USB (Baudrate: 115200)

Il firmware comunica tramite la porta seriale/USB collegata al BlackBerry Key2 o al computer host.

| Comando (inviato dal server) | Risposta Arduino | Descrizione |
| :--- | :--- | :--- |
| `PING\n` | `PONG\n` | Heartbeat / test presenza connessione. |
| `STATUS\n` | `STATUS:READY,ANGLE:105,ZERO:105,PAPER:35,PLASTIC:175\n` | Verifica stato, angolo attuale, zero e angoli di scarico. |
| `ZERO:<valore>\n` | `OK:ZERO:<valore>,PAPER:<p>,PLASTIC:<l>\n` | Imposta e memorizza in EEPROM il nuovo zero orizzontale. |
| `GET_ZERO\n` | `ZERO:<valore>\n` | Restituisce il valore corrente di zero orizzontale. |
| `PAPER\n` o `CARTA\n` | `OK:PAPER\n` ... `ACTION_DONE:PAPER\n` | Esegue la routine di scarico CARTA (Zero - 70°). |
| `PLASTIC\n` o `PLASTICA\n` | `OK:PLASTIC\n` ... `ACTION_DONE:PLASTIC\n` | Esegue la routine di scarico PLASTICA (Zero + 70°). |
| `RESET\n` o `CENTER\n` | `OK:RESET:<zero>\n` | Riporta istantaneamente il piatto all'angolo di zero orizzontale. |
| `ANGLE:<valore>\n` | `OK:ANGLE:<valore>\n` | Posiziona il servo ad un angolo specifico (0°-180°) per test live. |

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
- **`[P]`** o **`[1]`**: Scarico CARTA (Zero - 70°)
- **`[L]`** o **`[2]`**: Scarico PLASTICA (Zero + 70°)
- **`[R]`** o **`[0]`**: Centra piatto (riferimento Zero)
- **`[Z]`**: Imposta e salva in EEPROM il nuovo riferimento di Zero orizzontale
- **`[A]`**: Imposta un angolo manuale (es. 65°)
- **`[S]`**: Interroga lo stato corrente del servo e angoli calcolati
- **`[T]`**: Ciclo automatico di test (carta + plastica)
- **`[Q]`**: Esci

### Modalità a Riga di Comando (One-shot)
```bash
./arduino/servo_control.sh paper       # Scarico carta (Zero - 70°)
./arduino/servo_control.sh plastic     # Scarico plastica (Zero + 70°)
./arduino/servo_control.sh reset       # Centratura all'angolo di zero
./arduino/servo_control.sh zero 85     # Calibra zero a 85° (salva in EEPROM)
./arduino/servo_control.sh status      # Interroga stato
./arduino/servo_control.sh angle 55    # Muove all'angolo specificato
./arduino/servo_control.sh test        # Esegue ciclo demo completo
```
