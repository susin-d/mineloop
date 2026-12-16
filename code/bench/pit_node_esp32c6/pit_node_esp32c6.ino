// MineLoop - pump node for the ESP32-C6 Super Mini
// Fills the feed jar: runs the pump until the level probe reads "full",
// then stops by itself. Control it from the Serial Monitor or a browser.
//
// Wiring (see the build sheet "ESP32-C6 Super Mini pump node"):
//   GPIO20 -> relay S        5V -> relay 5V        GND -> relay G
//   GPIO14 -> probe screw 1  GND -> probe screw 2
//   GPIO3  -> STOP button (tactile switch) -> GND
//   12 V + -> relay COM ; relay NO -> pump + ; pump - -> 12 V -  (leave NC empty)
//
// Arduino IDE settings: Board "ESP32C6 Dev Module" (esp32 by Espressif, 3.x),
// USB CDC On Boot: "Enabled" (so the Serial Monitor works over USB-C).
// Serial Monitor: 115200 baud, "Newline".

#include <WiFi.h>
#include <WebServer.h>
#if __has_include("pit_config.h")
#include "pit_config.h"
#include <MineLoopPit.h>
#endif

// ---------- settings you may need to change ----------
const int  RELAY_PIN   = 20;
const int  PROBE_PIN   = 14;
const int  STOP_PIN    = 3;     // tactile STOP button to GND
const bool RELAY_ON    = HIGH;   // your relay test: if the relay clicks ON with LOW, change to LOW
const unsigned long MAX_RUN_MS   = 120000; // safety: never run the pump longer than 2 minutes
const unsigned long WEB_SILENT_MS = 3000;  // web start: stop if the page goes quiet for 3 s

const bool USE_WIFI = true;               // false = Serial Monitor only
// Type your hotspot details on your own computer only. Never commit a real
// Wi-Fi name or password to the repository (AGENTS.md, privacy rules).
const char* WIFI_NAME = "YOUR_HOTSPOT";   // phone hotspot name (2.4 GHz)
const char* WIFI_PASS = "YOUR_PASSWORD";
// -----------------------------------------------------

WebServer server(80);

bool pumpOn = false;
bool startedFromWeb = false;
unsigned long pumpStartMs = 0;
unsigned long lastWebMs = 0;
String lastStop = "none yet";
int fullCount = 0;                // debounce: needs several "full" readings in a row

void relayWrite(bool on) {
  digitalWrite(RELAY_PIN, on ? RELAY_ON : !RELAY_ON);
}

bool probeFull() {
  // Water between the two screws pulls the pin LOW.
  return digitalRead(PROBE_PIN) == LOW;
}

void stopPump(const String& why) {
  relayWrite(false);
  if (pumpOn) {
    Serial.print("PUMP OFF - ");
    Serial.println(why);
  }
  pumpOn = false;
  startedFromWeb = false;
  lastStop = why;
}

bool stopPressed() {
  return digitalRead(STOP_PIN) == LOW;
}

void startPump(bool fromWeb) {
  if (stopPressed()) {
    Serial.println("Not started: STOP button is pressed");
    lastStop = "stop button held";
    return;
  }
  if (probeFull()) {
    Serial.println("Not started: feed jar already full");
    lastStop = "already full";
    return;
  }
  pumpOn = true;
  startedFromWeb = fromWeb;
  pumpStartMs = millis();
  lastWebMs = millis();
  fullCount = 0;
  relayWrite(true);
  Serial.println(fromWeb ? "PUMP ON (web)" : "PUMP ON (serial)");
}

String statusJson() {
  String s = "{";
  s += "\"pump\":\"" + String(pumpOn ? "on" : "off") + "\",";
  s += "\"jar\":\"" + String(probeFull() ? "full" : "not full") + "\",";
  s += "\"run_s\":" + String(pumpOn ? (millis() - pumpStartMs) / 1000 : 0) + ",";
  s += "\"last_stop\":\"" + lastStop + "\"";
  s += "}";
  return s;
}

void printStatus() {
  Serial.print("Pump: ");
  Serial.print(pumpOn ? "ON" : "OFF");
  Serial.print(" | Jar: ");
  Serial.print(probeFull() ? "FULL" : "not full");
  Serial.print(" | STOP button: ");
  Serial.print(stopPressed() ? "pressed" : "released");
  Serial.print(" | Last stop: ");
  Serial.println(lastStop);
}

// ---------- web page ----------
const char PAGE[] PROGMEM = R"HTML(<!DOCTYPE html><html><head>
<meta name="viewport" content="width=device-width,initial-scale=1"><title>MineLoop pump node</title>
<style>body{font-family:Arial;margin:20px}button{font-size:22px;padding:14px 26px;margin:6px}
#s{font-size:20px;margin:16px 0}</style></head><body>
<h2>MineLoop pump node</h2><div id="s">loading...</div>
<button onclick="fetch('/start')">Start fill</button>
<button onclick="fetch('/stop')">Stop</button>
<p>Keep this page open while the pump runs: if it closes, the pump stops in 3 s.</p>
<script>
setInterval(async()=>{try{const r=await fetch('/status');const j=await r.json();
document.getElementById('s').textContent='Pump: '+j.pump+' | Jar: '+j.jar+' | Running: '+j.run_s+' s | Last stop: '+j.last_stop;}
catch(e){document.getElementById('s').textContent='No connection';}},1000);
</script></body></html>)HTML";

void setupWeb() {
  server.on("/", []() { lastWebMs = millis(); server.send_P(200, "text/html", PAGE); });
  server.on("/status", []() { lastWebMs = millis(); server.send(200, "application/json", statusJson()); });
  server.on("/start", []() { startPump(true); server.send(200, "application/json", statusJson()); });
  server.on("/stop", []() { stopPump("stop button (web)"); server.send(200, "application/json", statusJson()); });
  server.begin();
}

#ifdef PIT_KEY
volatile bool stopEdge = false;
void ARDUINO_ISR_ATTR rememberStop() {
  stopEdge = true;
  digitalWrite(RELAY_PIN, !RELAY_ON);
}
#endif

void setup() {
  pinMode(RELAY_PIN, OUTPUT);
  relayWrite(false);                 // pump OFF at power-up, before anything else
  pinMode(PROBE_PIN, INPUT_PULLUP);
  pinMode(STOP_PIN, INPUT_PULLUP);

  Serial.begin(115200);
  delay(1500);
  Serial.println();
  Serial.println("MineLoop pump node (ESP32-C6)");
  Serial.println("Commands: p = start fill, s = stop, r = relay click test, ? = status");

#ifdef PIT_KEY
  attachInterrupt(digitalPinToInterrupt(STOP_PIN), rememberStop, FALLING);
  WiFi.mode(WIFI_STA);
  WiFi.begin(WIFI_SSID,WIFI_PASSWORD);
  return;
#endif
  if (USE_WIFI) {
    WiFi.mode(WIFI_STA);
    WiFi.begin(WIFI_NAME, WIFI_PASS);
    Serial.print("Connecting to Wi-Fi");
    unsigned long t = millis();
    while (WiFi.status() != WL_CONNECTED && millis() - t < 15000) {
      delay(500);
      Serial.print(".");
    }
    Serial.println();
    if (WiFi.status() == WL_CONNECTED) {
      Serial.print("Open in a browser on the same hotspot: http://");
      Serial.println(WiFi.localIP());
      setupWeb();
    } else {
      Serial.println("Wi-Fi not connected - Serial Monitor control still works");
    }
  }
  printStatus();
}

// Optional USB telemetry. Drop a report if the host is not draining USB.
// The output pin reports relay demand, not measured pump flow.
void reportUsb() {
  static unsigned long lastReport = 0, sequence = 0;
  unsigned long now = millis();
  if (now - lastReport < 1000) return;
  lastReport = now;
  if (Serial.availableForWrite() < 24) return;
  char frame[24];
  int length = snprintf(frame, sizeof(frame), "PIT %lu %d %d %d\n",
                        ++sequence, int(probeFull()),
                        int(digitalRead(RELAY_PIN) == RELAY_ON), int(stopPressed()));
  if (length > 0 && length < int(sizeof(frame))) {
    Serial.write(reinterpret_cast<const uint8_t*>(frame), length);
  }
}

void loop() {
#ifdef PIT_KEY
  static unsigned long pollAt=0;
  static bool trip=false;
  if(stopEdge || stopPressed() || (pumpOn && millis()-pumpStartMs>=MAX_RUN_MS)) trip=true;
  if(trip || probeFull() || millis()-pollAt>WEB_SILENT_MS) stopPump("interlock");
  if(millis()-pollAt>=1000){
    pollAt=millis();
    if (stopEdge) { trip=true; stopEdge=false; }
    bool allow=permitPump(probeFull(),pumpOn,trip,"ESP32-C6");
    if(!allow || stopEdge || stopPressed() || probeFull()) stopPump("hub stop");
    else if(!pumpOn) startPump(false);
    if(stopEdge) stopPump("STOP");
    if(hubOk && !stopEdge && !stopPressed() && !allow) trip=false;
  }
  reportUsb();
  delay(1);
  return;
#endif
  if (USE_WIFI && WiFi.status() == WL_CONNECTED) server.handleClient();

  // Serial commands
  if (Serial.available()) {
    char c = Serial.read();
    if (c == 'p') startPump(false);
    else if (c == 's') stopPump("stop command (serial)");
    else if (c == '?') printStatus();
    else if (c == 'r') {
      if (pumpOn) {
        Serial.println("Stop the pump first (s)");
      } else {
        Serial.println("Relay test: ON for 1 s - listen for the click");
        relayWrite(true);
        delay(1000);
        relayWrite(false);
        Serial.println("Relay test: OFF");
      }
    }
  }

  // 0. STOP button: always checked, stops the pump at once
  if (pumpOn && stopPressed()) stopPump("STOP button");

  if (pumpOn) {
    // 1. Level probe: stop after 5 "full" readings in a row (about 0.25 s)
    if (probeFull()) {
      fullCount++;
      if (fullCount >= 5) stopPump("feed jar full");
    } else {
      fullCount = 0;
    }
    // 2. Safety timer
    if (pumpOn && millis() - pumpStartMs > MAX_RUN_MS) stopPump("safety timer - check pump, hose and valve");
    // 3. Web watchdog: started from the page and the page went quiet
    if (pumpOn && startedFromWeb && millis() - lastWebMs > WEB_SILENT_MS) stopPump("web page went quiet");
  }

  reportUsb();
  delay(50);
}
