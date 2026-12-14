// MineLoop - pit node (NodeMCU / ESP8266): feed pump relay + level probe
//
// Wiring (see code/BENCH-WIRING.md):
//   D1 (GPIO5)  -> relay module IN
//   VIN / G     -> relay module VCC / GND   (VIN = 5 V from the USB cable)
//   D2 (GPIO4)  -> level-probe screw 1;  G -> level-probe screw 2
//   Pump power: supply + -> e-stop (normally closed) -> relay COM; relay NO -> pump +; pump - -> supply -
//
// Two modes, chosen in pit_config.h (copy pit_config.example.h; it is gitignored):
//   HUB mode  (HUB_HOST set): every second the node asks the Pi hub GET /node/pit
//             and runs the pump only while the hub says "run". No good answer for
//             NODE_WATCHDOG_MS -> pump off (D-15, D-28).
//   TEST mode (HUB_HOST ""):  type "run" or "stop" in the Serial Monitor (115200 baud).
//             A run stops by itself after TEST_RUN_MAX_S seconds.
// In both modes the pump stops at once when the level probe reads full, and the
// node never starts the pump on its own.

#include <ESP8266WiFi.h>
#include <ESP8266HTTPClient.h>
#include "pit_config.h"

#ifndef RELAY_ACTIVE_LOW
#define RELAY_ACTIVE_LOW 1
#endif
#ifndef NODE_WATCHDOG_MS
#define NODE_WATCHDOG_MS 3000
#endif
#ifndef TEST_RUN_MAX_S
#define TEST_RUN_MAX_S 60
#endif

const uint8_t PIN_RELAY = D1;
const uint8_t PIN_LEVEL = D2;
const uint8_t PIN_LED = LED_BUILTIN;     // D4, lit (LOW) while the pump runs
const unsigned long LEVEL_CONFIRM_MS = 1000;

bool pumpOn = false;
bool levelFull = false;
bool hubOk = false;
unsigned long levelChangeMs = 0;
bool levelRawLast = false;
unsigned long lastGoodHubMs = 0;
unsigned long lastPollMs = 0;
unsigned long lastPrintMs = 0;
unsigned long testRunUntil = 0;
const bool hubMode = (sizeof(HUB_HOST) > 1);

// Active-LOW relay modules are switched open-drain: OUTPUT LOW = on, high-impedance
// INPUT = off. This releases 5 V modules reliably from a 3.3 V board.
void setPump(bool on) {
  if (on && levelFull) on = false;
  pumpOn = on;
#if RELAY_ACTIVE_LOW
  if (on) { pinMode(PIN_RELAY, OUTPUT); digitalWrite(PIN_RELAY, LOW); }
  else    { pinMode(PIN_RELAY, INPUT); }
#else
  pinMode(PIN_RELAY, OUTPUT);
  digitalWrite(PIN_RELAY, on ? HIGH : LOW);
#endif
  digitalWrite(PIN_LED, on ? LOW : HIGH);
}

void readLevel() {
  bool raw = (digitalRead(PIN_LEVEL) == LOW);       // water between the screws pulls D2 LOW
  if (raw != levelRawLast) { levelRawLast = raw; levelChangeMs = millis(); }
  if (raw != levelFull && millis() - levelChangeMs >= LEVEL_CONFIRM_MS) {
    levelFull = raw;
    Serial.println(levelFull ? "LEVEL full -> pump off" : "LEVEL below the line");
  }
  if (levelFull && pumpOn) setPump(false);
}

void pollHub() {
  if (WiFi.status() != WL_CONNECTED) { hubOk = false; return; }
  WiFiClient client;
  HTTPClient http;
  String url = String("http://") + HUB_HOST + ":" + HUB_PORT + "/node/pit?level=" +
               (levelFull ? "full" : "ok") + "&pump=" + (pumpOn ? "on" : "off");
  http.setTimeout(800);
  if (!http.begin(client, url)) { hubOk = false; return; }
  int code = http.GET();
  if (code == 200) {
    String body = http.getString();
    hubOk = true;
    lastGoodHubMs = millis();
    setPump(body.indexOf("\"run\"") >= 0);
  } else {
    hubOk = false;
  }
  http.end();
}

void serialCommands() {
  if (!Serial.available()) return;
  String cmd = Serial.readStringUntil('\n');
  cmd.trim(); cmd.toLowerCase();
  if (hubMode) { Serial.println("HUB mode: use the dashboard Run/Stop buttons."); return; }
  if (cmd == "run") {
    if (levelFull) { Serial.println("Level is full - pump not started."); return; }
    testRunUntil = millis() + TEST_RUN_MAX_S * 1000UL;
    setPump(true);
    Serial.println("TEST: pump on (stops at the level line, on 'stop', or after the time limit)");
  } else if (cmd == "stop") {
    testRunUntil = 0;
    setPump(false);
    Serial.println("TEST: pump off");
  } else {
    Serial.println("Commands: run | stop");
  }
}

void setup() {
  pinMode(PIN_LED, OUTPUT);
  setPump(false);                                    // pump off before anything else
  pinMode(PIN_LEVEL, INPUT_PULLUP);
  Serial.begin(115200);
  Serial.setTimeout(100);
  delay(200);
  Serial.println();
  Serial.println(hubMode ? "MineLoop pit node - HUB mode" : "MineLoop pit node - TEST mode (type run / stop)");
  // The ESP8266 remembers Wi-Fi settings (and access points) from earlier sketches.
  // Do not save anything, and switch Wi-Fi fully off in TEST mode.
  WiFi.persistent(false);
  WiFi.softAPdisconnect(true);
  if (hubMode) {
    WiFi.mode(WIFI_STA);
    WiFi.begin(WIFI_SSID, WIFI_PASSWORD);
  } else {
    WiFi.mode(WIFI_OFF);
  }
}

void loop() {
  unsigned long now = millis();
  readLevel();
  serialCommands();

  if (hubMode) {
    if (now - lastPollMs >= 1000) { lastPollMs = now; pollHub(); }
    if (now - lastGoodHubMs > NODE_WATCHDOG_MS && pumpOn) {
      setPump(false);
      Serial.println("HUB silent -> pump off");
    }
  } else if (pumpOn && testRunUntil && (long)(now - testRunUntil) >= 0) {
    testRunUntil = 0;
    setPump(false);
    Serial.println("TEST: time limit reached -> pump off");
  }

  if (now - lastPrintMs >= 1000) {
    lastPrintMs = now;
    Serial.print("LEVEL "); Serial.print(levelFull ? "full" : "ok");
    Serial.print("  PUMP "); Serial.print(pumpOn ? "on" : "off");
    if (hubMode) {
      Serial.print("  WIFI ");
      Serial.print(WiFi.status() == WL_CONNECTED ? WiFi.localIP().toString() : String("connecting"));
      Serial.print("  HUB "); Serial.print(hubOk ? "ok" : "no answer");
    }
    Serial.println();
  }
}
