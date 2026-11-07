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
 *   - "PAPER\n"    -> Inclina a sinistra (~40°), attende la caduta, torna a 90°
 *   - "PLASTIC\n"  -> Inclina a destra (~140°), attende la caduta, torna a 90°
 *   - "RESET\n"    -> Centra il piatto a 90° (orizzontale)
 *   - "PING\n"     -> Risponde "PONG\n" (heartbeat / verifica connessione)
 *   - "STATUS\n"   -> Risponde con stato corrente e angolo
 *   - "ANGLE:<deg>"-> Posizionamento manuale per calibrazione (es: "ANGLE:75")
 * ============================================================================
 */

#include <Arduino.h>
#include <Servo.h>

// --- Configurazione Pin e Angoli ---
const int SERVO_PIN = 9;         // Pin PWM di controllo del servo SG90
const int STATUS_LED_PIN = 13;   // LED integrato per segnalazione di stato

const int ANGLE_REST = 90;       // Piatto orizzontale in attesa (90 gradi)
const int ANGLE_PAPER = 20;      // Inclinazione verso il bidone CARTA
const int ANGLE_PLASTIC = 160;   // Inclinazione verso il bidone PLASTICA

const int STEP_DELAY_MS = 12;    // Ritardo per grado per un movimento fluido (anti-strappo)
const int DUMP_HOLD_MS = 1500;   // Tempo di attesa inclinata per far scivolare il rifiuto (ms)

Servo sortServo;
int currentAngle = ANGLE_REST;
bool isBusy = false;

// Buffer di ricezione seriale
String inputBuffer = "";

/**
 * Muove il servo in modo progressivo e controllato da currentAngle a targetAngle.
 * Evita scatti bruschi che potrebbero danneggiare gli ingranaggi in plastica dell'SG90.
 */
void moveToAngle(int targetAngle, int stepDelay = STEP_DELAY_MS) {
  targetAngle = constrain(targetAngle, 20, 160); // Limite di sicurezza meccanica
  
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
 * 2. Inclina il piatto verso il lato target
 * 3. Mantiene l'inclinazione per permettere lo scivolamento completo
 * 4. Riporta il piatto in orizzontale a 90 gradi
 * 5. Spegne LED
 */
void executeSortingRoutine(const char* wasteType, int targetAngle) {
  isBusy = true;
  digitalWrite(STATUS_LED_PIN, HIGH);
  Serial.print("ACTION_START:");
  Serial.println(wasteType);

  // Inclinazione
  moveToAngle(targetAngle, STEP_DELAY_MS);
  
  // Attesa caduta
  delay(DUMP_HOLD_MS);

  // Ritorno in posizione orizzontale di riposo
  moveToAngle(ANGLE_REST, STEP_DELAY_MS);

  digitalWrite(STATUS_LED_PIN, LOW);
  isBusy = false;
  Serial.print("ACTION_DONE:");
  Serial.println(wasteType);
}

void setup() {
  Serial.begin(115200);
  pinMode(STATUS_LED_PIN, OUTPUT);
  digitalWrite(STATUS_LED_PIN, LOW);

  // Inizializza servo
  sortServo.attach(SERVO_PIN);
  sortServo.write(ANGLE_REST);
  currentAngle = ANGLE_REST;
  delay(300);

  // Segnale di avvio completato
  Serial.println("CESTINO_READY:115200");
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
    Serial.println(currentAngle);
    return;
  }

  if (isBusy) {
    Serial.println("ERR:BUSY");
    return;
  }

  if (cmd == "PAPER" || cmd == "CARTA") {
    Serial.println("OK:PAPER");
    executeSortingRoutine("PAPER", ANGLE_PAPER);
  } else if (cmd == "PLASTIC" || cmd == "PLASTICA") {
    Serial.println("OK:PLASTIC");
    executeSortingRoutine("PLASTIC", ANGLE_PLASTIC);
  } else if (cmd == "RESET" || cmd == "CENTER") {
    moveToAngle(ANGLE_REST);
    Serial.println("OK:RESET");
  } else if (cmd.startsWith("ANGLE:")) {
    int requestedAngle = cmd.substring(6).toInt();
    if (requestedAngle >= 20 && requestedAngle <= 160) {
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
