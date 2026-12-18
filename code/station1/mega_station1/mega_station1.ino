// MineLoop - Station 1 (weight) with HX711 + 2.4" MCUFRIEND TFT shield
// Arduino Mega 2560
//
// TFT shield: plugs straight onto the Mega (uses pins 2-9 and A0-A4).
// HX711 -> Mega (far end, long double header):
//   VCC -> 5V,  GND -> GND,  DT -> pin 22,  SCK -> pin 23
// Load cell (20 kg) -> HX711: red E+, black E-, white A-, green A+   (B-, B+ empty)
// Optional: push button between pin 24 and GND = tare.
//
// Libraries (Tools -> Manage Libraries):
//   "HX711 Arduino Library" by Bogdan Necula
//   "MCUFRIEND_kbv" by David Prentice
//   "Adafruit GFX Library" by Adafruit (install with all dependencies)
//
// Serial Monitor 9600 baud, line ending "Newline":
//   t     -> tare (tray empty)
//   c500  -> calibrate with 500 g on the tray (use your known weight);
//            the factor is saved in EEPROM, so it survives a reset
//   x     -> forget the saved calibration
//   d     -> debug on/off: one [dbg] line per reading
//   s     -> print a one-off status report
//   ?     -> list the commands
// Debug lines start with "[dbg]" so the hub's parser ignores them.

#include "HX711.h"
#include <EEPROM.h>
#include <Adafruit_GFX.h>
#include <MCUFRIEND_kbv.h>

const int DT_PIN     = 22;
const int SCK_PIN    = 23;
const int BUTTON_PIN = 24;

// Calibration factor. 0 = use the one saved in EEPROM by the c command.
// A non-zero number here overrides EEPROM.
float calibrationFactor = 0;

// EEPROM layout: 4-byte marker, then the float factor.
const int      EE_ADDR  = 0;
const uint32_t EE_MAGIC = 0x4D4C5331;   // "MLS1"

// Screen orientation: 0/2 = portrait 240 x 320, 1/3 = landscape 320 x 240.
// 2 = portrait, upside down from 0. The layout adapts to either.
const uint8_t SCREEN_ROTATION = 2;

// Weight at which the bag counts as full (grams). Adjust for your bag.
const float BAG_CAPACITY_G = 2000;

// Colours (RGB565)
#define BLACK   0x0000
#define WHITE   0xFFFF
#define GREY    0x8410
#define TEAL    0x0451
#define AMBER   0xFD20
#define RED     0xF800
#define GREEN   0x2589
#define DARKBG  0x10A2

HX711 scale;
MCUFRIEND_kbv tft;

int16_t W = 320, H = 240;   // set from the screen after setRotation()
int16_t barY()    { return H - 82; }   // fill bar frame top
int16_t statusY() { return H - 35; }   // status strip top

int statusFor(float grams);

long  lastShown   = -99999;
int   lastStatus  = -1;
bool  lastCalState = false;

// ---------- debug ----------
bool     debugOn   = false;
uint16_t tftId     = 0;
long     lastRaw   = 0;
float    lastGrams = 0;
unsigned long tareCount = 0;
unsigned long readCount = 0;

const char* const STATUS_NAMES[] = {"empty", "filling", "nearly full", "full"};

bool loadCalibration() {
  uint32_t magic;
  float f;
  EEPROM.get(EE_ADDR, magic);
  EEPROM.get(EE_ADDR + sizeof(magic), f);
  if (magic != EE_MAGIC || isnan(f) || f == 0) return false;
  calibrationFactor = f;
  return true;
}

void saveCalibration() {
  EEPROM.put(EE_ADDR, EE_MAGIC);
  EEPROM.put(EE_ADDR + sizeof(EE_MAGIC), calibrationFactor);
}

void clearCalibration() {
  EEPROM.put(EE_ADDR, (uint32_t)0);
  calibrationFactor = 0;
  scale.set_scale(1.0);
}

int freeRam() {
  extern int __heap_start, *__brkval;
  int v;
  return (int)&v - (__brkval == 0 ? (int)&__heap_start : (int)__brkval);
}

void printHelp() {
  Serial.println(F("Commands (Newline line ending):"));
  Serial.println(F("  t      tare (tray empty)"));
  Serial.println(F("  c500   calibrate with a known weight in grams (saved)"));
  Serial.println(F("  x      forget the saved calibration"));
  Serial.println(F("  d      debug on/off"));
  Serial.println(F("  s      status report"));
  Serial.println(F("  ?      this list"));
}

void printStatus() {
  bool calibrated = (calibrationFactor != 0);
  Serial.println(F("[dbg] ---- status ----"));
  Serial.print(F("[dbg] uptime_ms   = ")); Serial.println(millis());
  Serial.print(F("[dbg] tft_id      = 0x")); Serial.println(tftId, HEX);
  Serial.print(F("[dbg] screen      = ")); Serial.print(W); Serial.print('x'); Serial.print(H);
  Serial.print(F(", rotation ")); Serial.println(SCREEN_ROTATION);
  Serial.print(F("[dbg] hx711_ready = ")); Serial.println(scale.is_ready() ? F("yes") : F("no"));
  Serial.print(F("[dbg] pins        = DT ")); Serial.print(DT_PIN);
  Serial.print(F(", SCK ")); Serial.print(SCK_PIN);
  Serial.print(F(", button ")); Serial.println(BUTTON_PIN);
  Serial.print(F("[dbg] button      = ")); Serial.println(digitalRead(BUTTON_PIN) == LOW ? F("pressed") : F("released"));
  Serial.print(F("[dbg] offset      = ")); Serial.println(scale.get_offset());
  Serial.print(F("[dbg] cal_factor  = ")); Serial.println(calibrationFactor, 4);
  Serial.print(F("[dbg] calibrated  = ")); Serial.println(calibrated ? F("yes") : F("no"));
  Serial.print(F("[dbg] last_raw    = ")); Serial.println(lastRaw);
  Serial.print(F("[dbg] last_grams  = ")); Serial.println(lastGrams, 1);
  Serial.print(F("[dbg] bag_cap_g   = ")); Serial.println(BAG_CAPACITY_G, 0);
  Serial.print(F("[dbg] state       = ")); Serial.println(STATUS_NAMES[calibrated ? statusFor(lastGrams) : 0]);
  Serial.print(F("[dbg] tares       = ")); Serial.println(tareCount);
  Serial.print(F("[dbg] readings    = ")); Serial.println(readCount);
  Serial.print(F("[dbg] free_ram    = ")); Serial.println(freeRam());
  Serial.print(F("[dbg] debug       = ")); Serial.println(debugOn ? F("on") : F("off"));
  Serial.println(F("[dbg] ----------------"));
}

// ---------- display ----------
void drawStatic() {
  tft.fillScreen(BLACK);
  tft.fillRect(0, 0, W, 34, TEAL);
  tft.setTextColor(WHITE);
  tft.setTextSize(2);
  tft.setCursor(10, 9);
  tft.print("MineLoop  Station 1");

  tft.setTextColor(GREY);
  tft.setTextSize(2);
  tft.setCursor(14, 44);
  tft.print("Geotube bag weight");

  // Fill bar frame
  tft.drawRect(18, barY(), W - 36, 28, WHITE);
  tft.setTextSize(1);
  tft.setTextColor(GREY);
  tft.setCursor(18, barY() + 32);
  tft.print("0 g");
  tft.setCursor(W - 65, barY() + 32);
  tft.print((int)BAG_CAPACITY_G);
  tft.print(" g");
}

void drawWeight(float grams, bool calibrated, long delta) {
  tft.fillRect(10, 68, W - 20, 80, BLACK);
  tft.setTextColor(WHITE);
  if (!calibrated) {
    // No grams yet, so show the raw change from zero: a tare visibly
    // brings it back to about 0.
    tft.setTextSize(2);
    tft.setCursor(14, 74);
    tft.print("Not calibrated yet");
    tft.setCursor(14, 100);
    tft.print("Raw: ");
    tft.print(delta);
    tft.setTextColor(GREY);
    tft.setCursor(14, 126);
    tft.print("Serial: c500");
    return;
  }
  long g = (long)(grams + (grams >= 0 ? 0.5 : -0.5));
  // Four characters fit at size 7 in portrait; the 20 kg cell can need more
  tft.setTextSize(g > 9999 || g < -999 ? 5 : 7);
  tft.setCursor(14, 76);
  tft.print(g);
  tft.setTextSize(3);
  tft.print(" g");
}

void drawBar(float grams, uint16_t colour) {
  float frac = grams / BAG_CAPACITY_G;
  if (frac < 0) frac = 0;
  if (frac > 1) frac = 1;
  int inner = W - 40;
  int w = (int)(frac * inner);
  tft.fillRect(20, barY() + 2, w, 24, colour);
  tft.fillRect(20 + w, barY() + 2, inner - w, 24, BLACK);
}

void drawStatus(int status) {
  const char* text;
  uint16_t bg;
  switch (status) {
    case 0:  text = "Empty - waiting";  bg = DARKBG; break;
    case 1:  text = "Filling...";       bg = TEAL;   break;
    case 2:  text = "Nearly full";      bg = AMBER;  break;
    default: text = "BAG FULL!";        bg = RED;    break;
  }
  tft.fillRect(0, statusY(), W, 35, bg);
  tft.setTextColor(WHITE);
  int16_t x1, y1; uint16_t w, h;
  uint8_t size = 3;                 // drop to size 2 if it won't fit (portrait)
  tft.setTextSize(size);
  tft.getTextBounds(text, 0, 0, &x1, &y1, &w, &h);
  if (w > W - 8) {
    size = 2;
    tft.setTextSize(size);
    tft.getTextBounds(text, 0, 0, &x1, &y1, &w, &h);
  }
  tft.setCursor((W - w) / 2, statusY() + (size == 3 ? 6 : 10));
  tft.print(text);
}

int statusFor(float grams) {
  if (grams < 20) return 0;
  if (grams < BAG_CAPACITY_G * 0.8) return 1;
  if (grams < BAG_CAPACITY_G) return 2;
  return 3;
}

uint16_t colourFor(int status) {
  return status == 3 ? RED : status == 2 ? AMBER : GREEN;
}

// ---------- scale ----------
void showTaring() {
  tft.fillRect(0, statusY(), W, 35, AMBER);
  tft.setTextColor(WHITE);
  tft.setTextSize(2);
  int16_t x1, y1; uint16_t w, h;
  tft.getTextBounds("Taring...", 0, 0, &x1, &y1, &w, &h);
  tft.setCursor((W - w) / 2, statusY() + 10);
  tft.print("Taring...");
}

void doTare() {
  Serial.println(F("Taring... keep the tray empty"));
  showTaring();                // the tare takes about 2 s
  scale.tare(20);
  tareCount++;
  Serial.println(F("Tare done."));
  if (debugOn) {
    Serial.print(F("[dbg] new offset = "));
    Serial.println(scale.get_offset());
  }
  lastShown  = -99999;  // force the weight to redraw
  lastStatus = -1;      // and the status strip, to clear "Taring..."
}

void setup() {
  Serial.begin(9600);
  pinMode(BUTTON_PIN, INPUT_PULLUP);

  Serial.println(F("MineLoop Station 1 (Mega TFT) starting"));
  uint16_t id = tft.readID();
  if (id == 0xD3D3) id = 0x9481;   // write-only shield fallback
  tftId = id;
  tft.begin(id);
  tft.setRotation(SCREEN_ROTATION);
  W = tft.width();
  H = tft.height();
  drawStatic();
  Serial.print(F("TFT ID = 0x"));
  Serial.println(id, HEX);

  scale.begin(DT_PIN, SCK_PIN);
  unsigned long start = millis();
  while (!scale.is_ready()) {
    if (millis() - start > 3000) {
      Serial.println(F("HX711 not found: check VCC, GND, DT -> 22, SCK -> 23"));
      tft.fillRect(0, statusY(), W, 35, RED);
      tft.setTextColor(WHITE); tft.setTextSize(2);
      tft.setCursor(10, statusY() + 9); tft.print("HX711 not found");
      start = millis();
    }
    delay(50);
  }
  if (calibrationFactor != 0) {
    Serial.println(F("Calibration from the code."));
  } else if (loadCalibration()) {
    Serial.print(F("Calibration loaded from EEPROM: "));
    Serial.println(calibrationFactor, 2);
  } else {
    Serial.println(F("Not calibrated: send t, then c500 with 500 g on the tray."));
  }
  if (calibrationFactor != 0) scale.set_scale(calibrationFactor);
  doTare();
  printHelp();
}

void loop() {
  if (Serial.available()) {
    String cmd = Serial.readStringUntil('\n');
    cmd.trim();
    if (debugOn && cmd.length() > 0) {
      Serial.print(F("[dbg] command = '"));
      Serial.print(cmd);
      Serial.println('\'');
    }
    if (cmd == "t") {
      doTare();
    } else if (cmd == "d") {
      debugOn = !debugOn;
      Serial.print(F("Debug "));
      Serial.println(debugOn ? F("on") : F("off"));
      if (debugOn) Serial.println(F("[dbg] ms, raw, delta, grams, state, button, loop_ms"));
    } else if (cmd == "x") {
      clearCalibration();
      Serial.println(F("Saved calibration cleared."));
      lastShown = -99999;
    } else if (cmd == "s") {
      printStatus();
    } else if (cmd == "?" || cmd == "h") {
      printHelp();
    } else if (cmd.startsWith("c")) {
      float known = cmd.substring(1).toFloat();
      if (known <= 0) {
        Serial.println(F("Usage: c<grams>, for example c500"));
      } else {
        scale.set_scale(1.0);
        float reading = scale.get_value(20);
        if (debugOn) {
          Serial.print(F("[dbg] calibration reading = "));
          Serial.println(reading, 1);
        }
        if (abs(reading) < 100) {
          Serial.println(F("Reading barely changed - is the weight on the free end?"));
          if (calibrationFactor != 0) scale.set_scale(calibrationFactor);
        } else {
          calibrationFactor = reading / known;
          scale.set_scale(calibrationFactor);
          saveCalibration();
          Serial.print(F("Calibrated and saved: calibrationFactor = "));
          Serial.println(calibrationFactor, 2);
          Serial.println(F("Weight is shown in grams now; t re-zeros it."));
          lastShown = -99999;
        }
      }
    } else if (cmd.length() > 0) {
      Serial.print(F("Unknown command '"));
      Serial.print(cmd);
      Serial.println(F("' - send ? for the list"));
    }
  }

  if (digitalRead(BUTTON_PIN) == LOW) {
    delay(30);
    if (digitalRead(BUTTON_PIN) == LOW) {
      if (debugOn) Serial.println(F("[dbg] tare button pressed"));
      doTare();
      while (digitalRead(BUTTON_PIN) == LOW) {}
    }
  }

  if (!scale.is_ready()) {
    static unsigned long lastWarn = 0;
    if (debugOn && millis() - lastWarn > 2000) {
      Serial.println(F("[dbg] HX711 not ready"));
      lastWarn = millis();
    }
    delay(50);
    return;
  }

  unsigned long t0 = millis();
  bool calibrated = (calibrationFactor != 0);
  // One averaged read serves both the weight and the debug line
  long  raw   = scale.read_average(5);
  long  delta = raw - scale.get_offset();
  float grams = calibrated ? delta / scale.get_scale() : 0;
  lastRaw = raw;
  lastGrams = grams;
  readCount++;

  if (!calibrated) {
    Serial.print(F("raw change from zero = "));
    Serial.println(delta);
  } else {
    Serial.print(F("weight = "));
    Serial.print(grams, 0);
    Serial.println(F(" g"));
  }

  // Redraw only what changed, so the screen doesn't flicker.
  // Uncalibrated: redraw when the raw change moves by 100 counts or more.
  long shown = calibrated ? (long)(grams + 0.5) : delta / 100;
  int status = calibrated ? statusFor(grams) : 0;
  if (shown != lastShown || calibrated != lastCalState) {
    drawWeight(grams, calibrated, delta);
    drawBar(calibrated ? grams : 0, colourFor(status));
    lastShown = shown;
    lastCalState = calibrated;
  }
  if (status != lastStatus) {
    if (debugOn) {
      Serial.print(F("[dbg] state -> "));
      Serial.println(STATUS_NAMES[status]);
    }
    drawStatus(status);
    lastStatus = status;
  }

  if (debugOn) {
    Serial.print(F("[dbg] "));
    Serial.print(millis());        Serial.print(F(", "));
    Serial.print(raw);             Serial.print(F(", "));
    Serial.print(delta);           Serial.print(F(", "));
    Serial.print(grams, 1);        Serial.print(F(", "));
    Serial.print(STATUS_NAMES[status]); Serial.print(F(", "));
    Serial.print(digitalRead(BUTTON_PIN) == LOW ? F("down") : F("up")); Serial.print(F(", "));
    Serial.println(millis() - t0);
  }

  delay(250);
}