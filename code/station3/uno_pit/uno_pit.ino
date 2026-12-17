// MineLoop - Station 3 backup pit node on an Arduino Uno (feed pump relay + level probe)
//
// Use this only when the NodeMCU pit node (pit_node) is not working (D-64, D-65).
// USB serial at 115200 baud. Two modes, chosen by what arrives first:
//
//   HUB mode:  the hub runs with --pit-uno <port>. Every second the Uno sends
//              "PIT <boot> <seq> <full 0/1> <pump 0/1>" and the hub answers "R" (run)
//              or "S" (stop). The pump runs only while the latest answer is R.
//              No answer for HUB_WATCHDOG_MS -> pump off. Once the hub has answered,
//              typed commands are refused until the Uno is reset.
//   TEST mode: type "run" or "stop" in the Serial Monitor (Newline line ending).
//              A run stops by itself after TEST_RUN_MAX_S seconds.
//
// Wiring (same parts as the NodeMCU node, see code/BENCH-WIRING.md):
//   D7          -> relay module IN
//   5V / GND    -> relay module VCC / GND
//   D2          -> level-probe screw 1;  GND -> level-probe screw 2
//   Pump power: supply + -> e-stop (normally closed) -> relay COM; relay NO -> pump +; pump - -> supply -
//
// In both modes:
//   - The pump is off at power-up and after every reset (opening the USB port resets the Uno).
//   - The pump stops at once when the level probe reads wet, and will not start while wet.
//   - The node never starts the pump on its own.
//   - The e-stop cuts pump power in hardware, independent of this sketch.
//
// Every second it also prints "LEVEL <full|ok>  PUMP <on|off>", the same status line as
// the NodeMCU, which the hub's read-only USB monitor shows once the port is set to Pit.

const uint8_t PIN_RELAY = 7;
const uint8_t PIN_LEVEL = 2;
const uint8_t PIN_LED = LED_BUILTIN;       // D13, lit while the pump runs

const bool RELAY_ACTIVE_LOW = true;        // most 5 V relay modules switch on when IN is LOW
const unsigned long LEVEL_CONFIRM_MS = 1000;
const unsigned long TEST_RUN_MAX_S = 60;
const unsigned long HUB_WATCHDOG_MS = 3000;

bool pumpOn = false;
bool levelFull = false;
bool levelRawLast = false;
bool wetSinceFrame = false;                // probe read wet since the last PIT frame
unsigned long levelChangeMs = 0;
unsigned long lastFrameMs = 0;
unsigned long runStartMs = 0;

bool hubMode = false;
bool hubRun = false;                       // latest hub answer was R
unsigned long lastHubMs = 0;
unsigned long sequence = 0;
char boot[17];

char line[24];
uint8_t lineLen = 0;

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
  wetSinceFrame |= raw;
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

void hubAnswer(bool run) {
  if (!hubMode) Serial.println(F("HUB mode: the hub controls the pump"));
  hubMode = true;
  hubRun = run;
  lastHubMs = millis();
  if (!run) setPump(false);
  else if (!pumpOn && !levelFull && !probeWet()) setPump(true);
}

void typedCommand(const char *cmd) {
  if (hubMode) { Serial.println(F("HUB mode: use the dashboard Run/Stop buttons.")); return; }
  if (strcasecmp(cmd, "run") == 0) {
    if (levelFull || probeWet()) { Serial.println(F("Level is full - pump not started.")); return; }
    runStartMs = millis();
    setPump(true);
    Serial.println(F("TEST: pump on (stops at the level line, on 'stop', or after the time limit)"));
  } else if (strcasecmp(cmd, "stop") == 0) {
    setPump(false);
    Serial.println(F("TEST: pump off"));
  } else {
    Serial.println(F("Commands: run | stop"));
  }
}

void readSerial() {
  while (Serial.available() > 0) {
    char c = Serial.read();
    if (c == '\r') continue;
    if (c != '\n') {
      if (lineLen < sizeof(line) - 1) line[lineLen++] = c;
      continue;
    }
    line[lineLen] = '\0';
    lineLen = 0;
    if (strcmp(line, "R") == 0) hubAnswer(true);
    else if (strcmp(line, "S") == 0) hubAnswer(false);
    else if (line[0] != '\0') typedCommand(line);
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

  // A new boot id each start lets the hub tell a restart from a frozen counter.
  randomSeed(analogRead(A0) ^ (analogRead(A1) << 5) ^ micros());
  snprintf(boot, sizeof(boot), "%04x%04x", (unsigned)random(0x10000), (unsigned)random(0x10000));

  Serial.begin(115200);
  Serial.println();
  Serial.println(F("MineLoop pit node (Uno backup) - TEST mode until the hub answers (type run / stop)"));
}

void loop() {
  unsigned long now = millis();
  readLevel();
  readSerial();

  if (hubMode) {
    if (pumpOn && (!hubRun || now - lastHubMs > HUB_WATCHDOG_MS)) {
      setPump(false);
      Serial.println(F("HUB silent -> pump off"));
    }
  } else if (pumpOn && now - runStartMs >= TEST_RUN_MAX_S * 1000UL) {
    setPump(false);
    Serial.println(F("TEST: time limit reached -> pump off"));
  }

  if (now - lastFrameMs >= 1000) {
    lastFrameMs = now;
    Serial.print(F("PIT "));
    Serial.print(boot);
    Serial.print(' ');
    Serial.print(++sequence);
    Serial.print(' ');
    // Report full on any wet reading since the last frame, so the hub sees why the
    // pump stopped and ends the run instead of faulting on a missing relay.
    Serial.print(levelFull || wetSinceFrame ? 1 : 0);
    Serial.print(' ');
    Serial.println(pumpOn ? 1 : 0);
    wetSinceFrame = false;
    Serial.print(F("LEVEL "));
    Serial.print(levelFull ? F("full") : F("ok"));
    Serial.print(F("  PUMP "));
    Serial.println(pumpOn ? F("on") : F("off"));
  }
}
