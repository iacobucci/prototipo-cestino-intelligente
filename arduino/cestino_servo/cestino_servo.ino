/*
 * ============================================================================
 * Progetto Cestino Intelligente - Firmware Arduino Servo SG90
 * ============================================================================
 * Controlla il servo motore SG90 collegato all'asse del piatto rotante
 * per lo smistamento automatico di Carta (PAPER) e Plastica (PLASTIC).
 * 
 * Comunicazione seriale / USB (115200 baud) con BlackBerry Key2 (PyUSB/PySerial).
 * 
 * Protocollo comandi:
 *   - "PAPER\n"     -> Inclina verso CARTA (zero - 70°), attende la caduta, torna a zero
 *   - "PLASTIC\n"   -> Inclina verso PLASTICA (zero + 70°), attende la caduta, torna a zero
 *   - "RESET\n"     -> Centra il piatto all'angolo di zero (orizzontale)
 *   - "ZERO:<deg>"  -> Imposta e salva in EEPROM il nuovo riferimento di zero (es: "ZERO:85")
 *   - "GET_ZERO\n"  -> Risponde con il valore corrente dello zero ("ZERO:85\n")
 *   - "PING\n"      -> Risponde "PONG\n" (heartbeat / verifica connessione)
 *   - "STATUS\n"    -> Risponde con stato corrente, angolo attuale, zero e angoli calcolati
 *   - "ANGLE:<deg>" -> Posizionamento manuale per calibrazione live (es: "ANGLE:75")
 * ============================================================================
 */

#include <Arduino.h>
#include <Servo.h>
#include <EEPROM.h>

// --- Configurazione Pin e Parametri Servo ---
const int SERVO_PIN = 9;         // Pin PWM di controllo del servo SG90
const int STATUS_LED_PIN = 13;   // LED integrato per segnalazione di stato

const int ROTATION_DELTA = 70;   // Rotazione di 70 gradi rispetto allo zero per far cadere il rifiuto
const int DEFAULT_ZERO = 105;    // Angolo zero di riferimento globale (105 gradi)
const int MIN_ZERO = 50;         // Limite inferiore per calibrazione zero
const int MAX_ZERO = 130;        // Limite superiore per calibrazione zero

const int STEP_DELAY_MS = 12;    // Ritardo per grado per un movimento fluido (anti-strappo)
const int DUMP_HOLD_MS = 1500;   // Tempo di attesa inclinata per far scivolare il rifiuto (ms)

// EEPROM storage per la persistenza del riferimento di zero
const int EEPROM_MAGIC_ADDR = 0;
const int EEPROM_ZERO_ADDR = 1;
const byte EEPROM_MAGIC_BYTE = 0x5A;

Servo sortServo;
int zeroAngle = DEFAULT_ZERO;    // Piatto orizzontale (zero di riferimento)
int currentAngle = DEFAULT_ZERO;
bool isBusy = false;

// Buffer di ricezione seriale
String inputBuffer = "";

// Calcolo dinamico degli angoli di scarico basati sul riferimento zero
int getPaperAngle() {
  return constrain(zeroAngle - ROTATION_DELTA, 0, 180);
}

int getPlasticAngle() {
  return constrain(zeroAngle + ROTATION_DELTA, 0, 180);
}

void loadZeroFromEEPROM() {
  if (EEPROM.read(EEPROM_MAGIC_ADDR) == EEPROM_MAGIC_BYTE) {
    byte val = EEPROM.read(EEPROM_ZERO_ADDR);
    if (val >= MIN_ZERO && val <= MAX_ZERO) {
      zeroAngle = val;
      return;
    }
  }
  zeroAngle = DEFAULT_ZERO;
}

void saveZeroToEEPROM(int newZero) {
  zeroAngle = constrain(newZero, MIN_ZERO, MAX_ZERO);
  EEPROM.update(EEPROM_MAGIC_ADDR, EEPROM_MAGIC_BYTE);
  EEPROM.update(EEPROM_ZERO_ADDR, (byte)zeroAngle);
}

/**
 * Muove il servo in modo progressivo e controllato da currentAngle a targetAngle.
 * Evita scatti bruschi che potrebbero danneggiare gli ingranaggi in plastica dell'SG90.
 */
void moveToAngle(int targetAngle, int stepDelay = STEP_DELAY_MS) {
  targetAngle = constrain(targetAngle, 0, 180); // Limite di sicurezza meccanica servo
  
  if (targetAngle == currentAngle) return;

  int step = (targetAngle > currentAngle) ? 1 : -1;
  while (currentAngle != targetAngle) {
    currentAngle += step;
    sortServo.write(currentAngle);
    delay(stepDelay);
  }
}

/**
 * Routine di scarico rifiuto:
 * 1. Accende LED di attività
 * 2. Inclina il piatto verso l'angolo target calcolato (zeroAngle +/- 70°)
 * 3. Mantiene l'inclinazione per permettere lo scivolamento completo del rifiuto
 * 4. Riporta il piatto in posizione orizzontale di riposo (nuovo riferimento zeroAngle)
 * 5. Spegne LED
 */
void executeSortingRoutine(const char* wasteType, int targetAngle) {
  isBusy = true;
  digitalWrite(STATUS_LED_PIN, HIGH);
  Serial.print("ACTION_START:");
  Serial.println(wasteType);

  // Inclinazione verso angolo di scarico target
  moveToAngle(targetAngle, STEP_DELAY_MS);
  
  // Attesa caduta
  delay(DUMP_HOLD_MS);

  // Ritorno in posizione orizzontale di riposo (nuovo riferimento zeroAngle)
  moveToAngle(zeroAngle, STEP_DELAY_MS);

  digitalWrite(STATUS_LED_PIN, LOW);
  isBusy = false;
  Serial.print("ACTION_DONE:");
  Serial.println(wasteType);
}

void setup() {
  Serial.begin(115200);
  pinMode(STATUS_LED_PIN, OUTPUT);
  digitalWrite(STATUS_LED_PIN, LOW);

  loadZeroFromEEPROM();

  // Inizializza servo sul riferimento zero
  sortServo.attach(SERVO_PIN);
  sortServo.write(zeroAngle);
  currentAngle = zeroAngle;
  delay(300);

  // Segnale di avvio completato
  Serial.print("CESTINO_READY:115200,ZERO:");
  Serial.println(zeroAngle);
}

void loop() {
  // Lettura comandi dalla porta seriale / USB
  while (Serial.available() > 0) {
    char c = (char)Serial.read();
    if (c == '\n' || c == '\r') {
      if (inputBuffer.length() > 0) {
        inputBuffer.trim();
        inputBuffer.toUpperCase();
        processCommand(inputBuffer);
        inputBuffer = "";
      }
    } else {
      if (inputBuffer.length() < 64) {
        inputBuffer += c;
      }
    }
  }
}

void processCommand(const String& cmd) {
  if (cmd == "PING") {
    Serial.println("PONG");
    return;
  }

  if (cmd == "STATUS") {
    Serial.print("STATUS:");
    Serial.print(isBusy ? "BUSY" : "READY");
    Serial.print(",ANGLE:");
    Serial.print(currentAngle);
    Serial.print(",ZERO:");
    Serial.print(zeroAngle);
    Serial.print(",PAPER:");
    Serial.print(getPaperAngle());
    Serial.print(",PLASTIC:");
    Serial.println(getPlasticAngle());
    return;
  }

  if (cmd == "GET_ZERO") {
    Serial.print("ZERO:");
    Serial.println(zeroAngle);
    return;
  }

  if (isBusy) {
    Serial.println("ERR:BUSY");
    return;
  }

  if (cmd == "PAPER" || cmd == "CARTA") {
    Serial.println("OK:PAPER");
    executeSortingRoutine("PAPER", getPaperAngle());
  } else if (cmd == "PLASTIC" || cmd == "PLASTICA") {
    Serial.println("OK:PLASTIC");
    executeSortingRoutine("PLASTIC", getPlasticAngle());
  } else if (cmd == "RESET" || cmd == "CENTER") {
    moveToAngle(zeroAngle);
    Serial.print("OK:RESET:");
    Serial.println(zeroAngle);
  } else if (cmd.startsWith("ZERO:") || cmd.startsWith("SET_ZERO:")) {
    int colonIdx = cmd.indexOf(':');
    int requestedZero = cmd.substring(colonIdx + 1).toInt();
    if (requestedZero >= MIN_ZERO && requestedZero <= MAX_ZERO) {
      saveZeroToEEPROM(requestedZero);
      moveToAngle(zeroAngle);
      Serial.print("OK:ZERO:");
      Serial.print(zeroAngle);
      Serial.print(",PAPER:");
      Serial.print(getPaperAngle());
      Serial.print(",PLASTIC:");
      Serial.println(getPlasticAngle());
    } else {
      Serial.println("ERR:ZERO_OUT_OF_BOUNDS");
    }
  } else if (cmd.startsWith("ANGLE:")) {
    int requestedAngle = cmd.substring(6).toInt();
    if (requestedAngle >= 0 && requestedAngle <= 180) {
      moveToAngle(requestedAngle);
      Serial.print("OK:ANGLE:");
      Serial.println(currentAngle);
    } else {
      Serial.println("ERR:ANGLE_OUT_OF_BOUNDS");
    }
  } else {
    Serial.print("ERR:UNKNOWN_COMMAND:");
    Serial.println(cmd);
  }
}
