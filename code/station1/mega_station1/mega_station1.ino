// MineLoop - Station 1 (weight) with HX711 + 2.4" MCUFRIEND TFT shield
// Arduino Mega 2560
//
// TFT shield: plugs straight onto the Mega (uses pins 2-9 and A0-A4).
// HX711 -> Mega (far end, long double header):
//   VCC -> 5V,  GND -> GND,  DT -> pin 22,  SCK -> pin 23
// Load cell -> HX711: red E+, black E-, white A-, green A+   (B-, B+ empty)
// Optional: push button between pin 24 and GND = tare.
//
// Libraries (Tools -> Manage Libraries):
//   "HX711 Arduino Library" by Bogdan Necula
//   "MCUFRIEND_kbv" by David Prentice
//   "Adafruit GFX Library" by Adafruit (install with all dependencies)
//
// Serial Monitor 9600 baud, line ending "Newline":
//   t     -> tare (tray empty)
//   c500  -> calibrate with 500 g on the tray (use your known weight)

#include "HX711.h"
#include <Adafruit_GFX.h>
#include <MCUFRIEND_kbv.h>

const int DT_PIN     = 22;
const int SCK_PIN    = 23;
const int BUTTON_PIN = 24;

// After calibrating once, paste the printed number here and upload again.
float calibrationFactor = 0;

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

long  lastShown   = -99999;
int   lastStatus  = -1;
bool  lastCalState = false;

// ---------- display ----------
void drawStatic() {
  tft.fillScreen(BLACK);
  tft.fillRect(0, 0, 320, 34, TEAL);
  tft.setTextColor(WHITE);
  tft.setTextSize(2);
  tft.setCursor(10, 9);
  tft.print("MineLoop  Station 1");

  tft.setTextColor(GREY);
  tft.setTextSize(2);
  tft.setCursor(14, 44);
  tft.print("Geotube bag weight");

  // Fill bar frame
  tft.drawRect(18, 158, 284, 28, WHITE);
  tft.setTextSize(1);
  tft.setTextColor(GREY);
  tft.setCursor(18, 190);
  tft.print("0 g");
  tft.setCursor(255, 190);
  tft.print((int)BAG_CAPACITY_G);
  tft.print(" g");
}

void drawWeight(float grams, bool calibrated) {
  tft.fillRect(10, 68, 300, 80, BLACK);
  tft.setTextColor(WHITE);
  if (!calibrated) {
    tft.setTextSize(2);
    tft.setCursor(14, 80);
    tft.print("Not calibrated yet");
    tft.setCursor(14, 108);
    tft.print("Serial: t, then c500");
    return;
  }
  long g = (long)(grams + (grams >= 0 ? 0.5 : -0.5));
  tft.setTextSize(7);
  tft.setCursor(14, 76);
  tft.print(g);
  tft.setTextSize(3);
  tft.print(" g");
}

void drawBar(float grams, uint16_t colour) {
  float frac = grams / BAG_CAPACITY_G;
  if (frac < 0) frac = 0;
  if (frac > 1) frac = 1;
  int w = (int)(frac * 280);
  tft.fillRect(20, 160, w, 24, colour);
  tft.fillRect(20 + w, 160, 280 - w, 24, BLACK);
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
  tft.fillRect(0, 205, 320, 35, bg);
  tft.setTextColor(WHITE);
  tft.setTextSize(3);
  int16_t x1, y1; uint16_t w, h;
  tft.getTextBounds(text, 0, 0, &x1, &y1, &w, &h);
  tft.setCursor((320 - w) / 2, 211);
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
void doTare() {
  Serial.println(F("Taring... keep the tray empty"));
  scale.tare(20);
  Serial.println(F("Tare done."));
  lastShown = -99999;   // force a screen refresh
}

void setup() {
  Serial.begin(9600);
  pinMode(BUTTON_PIN, INPUT_PULLUP);

  uint16_t id = tft.readID();
  if (id == 0xD3D3) id = 0x9481;   // write-only shield fallback
  tft.begin(id);
  tft.setRotation(1);              // landscape 320 x 240
  drawStatic();
  Serial.print(F("TFT ID = 0x"));
  Serial.println(id, HEX);

  scale.begin(DT_PIN, SCK_PIN);
  unsigned long start = millis();
  while (!scale.is_ready()) {
    if (millis() - start > 3000) {
      Serial.println(F("HX711 not found: check VCC, GND, DT -> 22, SCK -> 23"));
      tft.fillRect(0, 205, 320, 35, RED);
      tft.setTextColor(WHITE); tft.setTextSize(2);
      tft.setCursor(10, 214); tft.print("HX711 not found");
      start = millis();
    }
    delay(50);
  }
  if (calibrationFactor != 0) scale.set_scale(calibrationFactor);
  doTare();
  Serial.println(F("Commands: t = tare, c500 = calibrate with 500 g"));
}

void loop() {
  if (Serial.available()) {
    String cmd = Serial.readStringUntil('\n');
    cmd.trim();
    if (cmd == "t") {
      doTare();
    } else if (cmd.startsWith("c")) {
      float known = cmd.substring(1).toFloat();
      if (known > 0) {
        scale.set_scale(1.0);
        float reading = scale.get_value(20);
        if (abs(reading) < 100) {
          Serial.println(F("Reading barely changed - is the weight on the free end?"));
          if (calibrationFactor != 0) scale.set_scale(calibrationFactor);
        } else {
          calibrationFactor = reading / known;
          scale.set_scale(calibrationFactor);
          Serial.print(F("Calibrated. Put this in the code: calibrationFactor = "));
          Serial.println(calibrationFactor, 2);
          lastShown = -99999;
        }
      }
    }
  }

  if (digitalRead(BUTTON_PIN) == LOW) {
    delay(30);
    if (digitalRead(BUTTON_PIN) == LOW) {
      doTare();
      while (digitalRead(BUTTON_PIN) == LOW) {}
    }
  }

  if (!scale.is_ready()) { delay(50); return; }

  bool calibrated = (calibrationFactor != 0);
  float grams = calibrated ? scale.get_units(5) : 0;

  if (!calibrated) {
    Serial.print(F("raw change from zero = "));
    Serial.println((long)scale.get_value(5));
  } else {
    Serial.print(F("weight = "));
    Serial.print(grams, 0);
    Serial.println(F(" g"));
  }

  // Redraw only what changed, so the screen doesn't flicker
  long shown = (long)(grams + 0.5);
  int status = calibrated ? statusFor(grams) : 0;
  if (shown != lastShown || calibrated != lastCalState) {
    drawWeight(grams, calibrated);
    drawBar(calibrated ? grams : 0, colourFor(status));
    lastShown = shown;
    lastCalState = calibrated;
  }
  if (status != lastStatus) {
    drawStatus(status);
    lastStatus = status;
  }

  delay(250);
}