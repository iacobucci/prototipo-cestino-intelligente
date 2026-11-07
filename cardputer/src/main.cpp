/*
 * ============================================================================
 * Progetto Cestino Intelligente - Firmware Cardputer (M5Stack Cardputer)
 * ============================================================================
 * Funzionalità:
 * 1. Controller / Panic Console con tastiera fisica e schermo a colori (1.14" IPS)
 * 2. Riceve comandi via USB-CDC da BlackBerry Key2 / Host (115200 baud)
 * 3. Tasti rapidi di Panic per la demo dal vivo:
 *    - [P] -> Scarta CARTA (Paper)
 *    - [L] -> Scarta PLASTICA (Plastic)
 *    - [R] -> Resetta / Centra piatto (90°)
 *    - [Spazio] -> Ciclo di test automatico
 * 4. Driver SG90 Servo opzionale su porta Grove (GPIO 1 / G1)
 * ============================================================================
 */

#include <M5Cardputer.h>
#include <ESP32Servo.h>

// Pin servo su porta Grove Cardputer (G1 = GPIO 1)
const int SERVO_PIN = 1;

// Angoli di lavoro
const int ANGLE_REST = 90;
const int ANGLE_PAPER = 40;
const int ANGLE_PLASTIC = 140;
const int STEP_DELAY_MS = 12;
const int DUMP_HOLD_MS = 1500;

Servo sortServo;
int currentAngle = ANGLE_REST;
bool isBusy = false;
String lastEvent = "INIZIALIZZATO";

void updateDisplay();
void moveToAngle(int targetAngle);
void executeSortingRoutine(const char* wasteType, int targetAngle);

void setup() {
  auto cfg = M5.config();
  M5Cardputer.begin(cfg, true);
  Serial.begin(115200);

  // Inizializza Servo su GPIO 1
  ESP32PWM::allocateTimer(0);
  sortServo.setPeriodHertz(50);
  sortServo.attach(SERVO_PIN, 500, 2400);
  sortServo.write(ANGLE_REST);
  currentAngle = ANGLE_REST;

  // Beep di benvenuto
  M5Cardputer.Speaker.tone(1200, 100);

  // Configurazione display
  M5Cardputer.Display.setRotation(1);
  M5Cardputer.Display.fillScreen(BLACK);
  updateDisplay();

  Serial.println("CARDPUTER_CESTINO_READY:115200");
}

void loop() {
  M5Cardputer.update();

  // 1. Gestione tastiera Cardputer (Panic buttons fisici)
  if (M5Cardputer.Keyboard.isChange()) {
    if (M5Cardputer.Keyboard.isPressed()) {
      Keyboard_Class::KeysState status = M5Cardputer.Keyboard.keysState();
      for (auto i : status.word) {
        char key = tolower(i);
        if (key == 'p') {
          M5Cardputer.Speaker.tone(800, 80);
          lastEvent = "PANIC: PAPER";
          updateDisplay();
          executeSortingRoutine("PAPER", ANGLE_PAPER);
        } else if (key == 'l') {
          M5Cardputer.Speaker.tone(1400, 80);
          lastEvent = "PANIC: PLASTIC";
          updateDisplay();
          executeSortingRoutine("PLASTIC", ANGLE_PLASTIC);
        } else if (key == 'r') {
          M5Cardputer.Speaker.tone(1000, 50);
          lastEvent = "RESET CENTRO";
          moveToAngle(ANGLE_REST);
          updateDisplay();
        } else if (key == ' ') {
          lastEvent = "DEMO CYCLE";
          updateDisplay();
          executeSortingRoutine("PAPER", ANGLE_PAPER);
          delay(500);
          executeSortingRoutine("PLASTIC", ANGLE_PLASTIC);
        }
      }
    }
  }

  // 2. Gestione comandi Seriali USB (dal BlackBerry Key2 o PC)
  if (Serial.available()) {
    String cmd = Serial.readStringUntil('\n');
    cmd.trim();
    cmd.toUpperCase();

    if (cmd == "PING") {
      Serial.println("PONG");
    } else if (cmd == "STATUS") {
      Serial.printf("STATUS:%s,ANGLE:%d\n", isBusy ? "BUSY" : "READY", currentAngle);
    } else if (cmd == "PAPER" || cmd == "CARTA") {
      Serial.println("OK:PAPER");
      lastEvent = "SERIAL: PAPER";
      updateDisplay();
      executeSortingRoutine("PAPER", ANGLE_PAPER);
    } else if (cmd == "PLASTIC" || cmd == "PLASTICA") {
      Serial.println("OK:PLASTIC");
      lastEvent = "SERIAL: PLASTIC";
      updateDisplay();
      executeSortingRoutine("PLASTIC", ANGLE_PLASTIC);
    } else if (cmd == "RESET") {
      Serial.println("OK:RESET");
      lastEvent = "SERIAL: RESET";
      moveToAngle(ANGLE_REST);
      updateDisplay();
    }
  }
}

void moveToAngle(int targetAngle) {
  targetAngle = constrain(targetAngle, 20, 160);
  if (targetAngle == currentAngle) return;

  int step = (targetAngle > currentAngle) ? 1 : -1;
  while (currentAngle != targetAngle) {
    currentAngle += step;
    sortServo.write(currentAngle);
    delay(STEP_DELAY_MS);
  }
}

void executeSortingRoutine(const char* wasteType, int targetAngle) {
  isBusy = true;
  Serial.printf("ACTION_START:%s\n", wasteType);

  moveToAngle(targetAngle);
  delay(DUMP_HOLD_MS);
  moveToAngle(ANGLE_REST);

  isBusy = false;
  Serial.printf("ACTION_DONE:%s\n", wasteType);
  updateDisplay();
}

void updateDisplay() {
  M5Cardputer.Display.fillScreen(BLACK);

  // Barra del titolo
  M5Cardputer.Display.fillRect(0, 0, 240, 24, BLUE);
  M5Cardputer.Display.setTextColor(WHITE);
  M5Cardputer.Display.setTextSize(1.5);
  M5Cardputer.Display.drawString("CESTINO INTELLIGENTE", 10, 5);

  // Stato e Angolo
  M5Cardputer.Display.setTextSize(1);
  M5Cardputer.Display.setTextColor(YELLOW);
  M5Cardputer.Display.drawString("STATO:", 10, 32);
  M5Cardputer.Display.setTextColor(isBusy ? RED : GREEN);
  M5Cardputer.Display.drawString(isBusy ? "IN AZIONE..." : "PRONTO / IDLE", 65, 32);

  M5Cardputer.Display.setTextColor(YELLOW);
  M5Cardputer.Display.drawString("ANGOLO:", 10, 48);
  M5Cardputer.Display.setTextColor(WHITE);
  M5Cardputer.Display.drawString(String(currentAngle) + " deg", 65, 48);

  // Ultimo Evento
  M5Cardputer.Display.setTextColor(CYAN);
  M5Cardputer.Display.drawString("ULTIMO EVENTO:", 10, 66);
  M5Cardputer.Display.setTextColor(WHITE);
  M5Cardputer.Display.drawString(lastEvent, 10, 80);

  // Guida Tasti
  M5Cardputer.Display.drawFastHLine(0, 98, 240, DARKGREY);
  M5Cardputer.Display.setTextColor(ORANGE);
  M5Cardputer.Display.drawString("[P] CARTA    [L] PLASTICA", 10, 104);
  M5Cardputer.Display.drawString("[R] RESET    [SPAZIO] DEMO", 10, 118);
}
