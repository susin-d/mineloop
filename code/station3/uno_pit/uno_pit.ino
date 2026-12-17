// MineLoop - Station 3 backup pit node on an Arduino Uno (feed pump relay + level probe)
//
// Use this only when the NodeMCU pit node (pit_node) is not working (D-64).
// The Uno has no Wi-Fi, so it cannot get signed run permits from the hub.
// It runs in TEST mode only: type "run" or "stop" in the Serial Monitor
// (115200 baud, Newline line ending).
//
// Wiring (same parts as the NodeMCU node, see code/BENCH-WIRING.md):
//   D7          -> relay module IN
//   5V / GND    -> relay module VCC / GND
//   D2          -> level-probe screw 1;  GND -> level-probe screw 2
//   Pump power: supply + -> e-stop (normally closed) -> relay COM; relay NO -> pump +; pump - -> supply -
//
// Safety, same as the NodeMCU node:
//   - The pump is off at power-up and after every reset (opening the USB port resets the Uno).
//   - The pump stops at once when the level probe reads full, and will not start while full.
//   - A run stops by itself after TEST_RUN_MAX_S seconds.
//   - The node never starts the pump on its own; only a typed "run" does.
//   - The e-stop cuts pump power in hardware, independent of this sketch.
//
// Every second it prints "LEVEL <full|ok>  PUMP <on|off>", the same line as the
// NodeMCU, so the hub's USB monitor shows it on the Station 3 page once this
// port is assigned to Pit.

const uint8_t PIN_RELAY = 7;
const uint8_t PIN_LEVEL = 2;
const uint8_t PIN_LED = LED_BUILTIN;       // D13, lit while the pump runs

const bool RELAY_ACTIVE_LOW = true;        // most 5 V relay modules switch on when IN is LOW
const unsigned long LEVEL_CONFIRM_MS = 1000;
const unsigned long TEST_RUN_MAX_S = 60;

bool pumpOn = false;
bool levelFull = false;
bool levelRawLast = false;
unsigned long levelChangeMs = 0;
unsigned long lastPrintMs = 0;
unsigned long runStartMs = 0;

void setPump(bool on) {
  if (on && levelFull) on = false;
  pumpOn = on;
  bool pinHigh = RELAY_ACTIVE_LOW ? !on : on;
  digitalWrite(PIN_RELAY, pinHigh ? HIGH : LOW);
  digitalWrite(PIN_LED, on ? HIGH : LOW);
}

bool probeWet() {
  return digitalRead(PIN_LEVEL) == LOW;    // water between the screws pulls D2 LOW
}

void readLevel() {
  bool raw = probeWet();
  if (raw != levelRawLast) { levelRawLast = raw; levelChangeMs = millis(); }
  if (raw != levelFull && millis() - levelChangeMs >= LEVEL_CONFIRM_MS) {
    levelFull = raw;
    Serial.println(levelFull ? F("LEVEL full -> pump off") : F("LEVEL below the line"));
  }
  // Stop on the first wet reading; only the restart waits for the confirmed level.
  if (pumpOn && (levelFull || raw)) {
    setPump(false);
    Serial.println(F("Level line reached -> pump off"));
  }
}

void serialCommands() {
  if (!Serial.available()) return;
  String cmd = Serial.readStringUntil('\n');
  cmd.trim();
  cmd.toLowerCase();
  if (cmd.length() == 0) return;
  if (cmd == "run") {
    if (levelFull || probeWet()) { Serial.println(F("Level is full - pump not started.")); return; }
    runStartMs = millis();
    setPump(true);
    Serial.println(F("TEST: pump on (stops at the level line, on 'stop', or after the time limit)"));
  } else if (cmd == "stop") {
    setPump(false);
    Serial.println(F("TEST: pump off"));
  } else {
    Serial.println(F("Commands: run | stop"));
  }
}

void setup() {
  // Set the off level before the pin becomes an output, so the relay never clicks on at boot.
  digitalWrite(PIN_RELAY, RELAY_ACTIVE_LOW ? HIGH : LOW);
  pinMode(PIN_RELAY, OUTPUT);
  pinMode(PIN_LED, OUTPUT);
  setPump(false);
  pinMode(PIN_LEVEL, INPUT_PULLUP);
  levelRawLast = probeWet();
  levelFull = levelRawLast;                // treat a wet probe at power-up as full
  levelChangeMs = millis();
  Serial.begin(115200);
  Serial.setTimeout(100);
  Serial.println();
  Serial.println(F("MineLoop pit node (Uno backup) - TEST mode (type run / stop)"));
}

void loop() {
  unsigned long now = millis();
  readLevel();
  serialCommands();

  if (pumpOn && now - runStartMs >= TEST_RUN_MAX_S * 1000UL) {
    setPump(false);
    Serial.println(F("TEST: time limit reached -> pump off"));
  }

  if (now - lastPrintMs >= 1000) {
    lastPrintMs = now;
    Serial.print(F("LEVEL "));
    Serial.print(levelFull ? F("full") : F("ok"));
    Serial.print(F("  PUMP "));
    Serial.println(pumpOn ? F("on") : F("off"));
  }
}
