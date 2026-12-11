// MineLoop - manual grading from the Arduino IDE Serial Monitor (no Python)
// Wiring: servo orange -> D9; servo red/brown -> red power board 5 V,
//         power board GND joined to Uno GND.
// Use: Tools > Serial Monitor, 9600 baud, line ending "Newline".
//      Type the NTU from the nephelometer and press Enter.
//      Type x if the meter is over range. You can also type A, B or C.
// Rules: below the A limit -> A (30 deg), up to the B limit -> B (90 deg), above -> C (150 deg).
//        Power-up, x, blank or anything unreadable -> C.
// Grade limits are bench working values kept OUT of the repository (AGENTS.md, D-16):
//   copy grade_limits.example.h to grade_limits.h in this folder and set them there.

#include <Servo.h>
#include "grade_limits.h"   // not in the repo - copy grade_limits.example.h

#if GRADE_A_BELOW_NTU <= 0 || GRADE_B_UP_TO_NTU <= GRADE_A_BELOW_NTU
#error "Set GRADE_A_BELOW_NTU and GRADE_B_UP_TO_NTU in grade_limits.h (see code/bench/README.md)"
#endif

const int SERVO_PIN = 9;
const int ANGLE_A = 30;
const int ANGLE_B = 90;
const int ANGLE_C = 150;
const float LIMIT_A = GRADE_A_BELOW_NTU;
const float LIMIT_B = GRADE_B_UP_TO_NTU;

Servo outlet;
int entryNo = 0;

void moveTo(char jar) {
  if (jar == 'A') outlet.write(ANGLE_A);
  else if (jar == 'B') outlet.write(ANGLE_B);
  else { jar = 'C'; outlet.write(ANGLE_C); }
  Serial.print("  -> outlet to Jar ");
  Serial.println(jar);
}

void setup() {
  Serial.begin(9600);
  outlet.attach(SERVO_PIN);
  moveTo('C');                       // always start at C
  Serial.println("MineLoop manual grading. Type the NTU and press Enter (x = over range).");
  Serial.print("LIMITS ");          // read by the laptop dashboard
  Serial.print(LIMIT_A, 1);
  Serial.print(" ");
  Serial.println(LIMIT_B, 1);
}

void loop() {
  if (!Serial.available()) return;

  String in = Serial.readStringUntil('\n');
  in.trim();
  entryNo++;
  Serial.print("#");
  Serial.print(entryNo);
  Serial.print("  entered: ");
  Serial.print(in.length() ? in : "(blank)");

  char jar = 'C';
  if (in == "A" || in == "a") jar = 'A';
  else if (in == "B" || in == "b") jar = 'B';
  else if (in == "C" || in == "c" || in == "x" || in == "X" || in.length() == 0) jar = 'C';
  else {
    // must look like a number, e.g. 87 or 12.5
    bool ok = true, dot = false;
    for (unsigned int i = 0; i < in.length(); i++) {
      char ch = in[i];
      if (ch == '.' && !dot) dot = true;
      else if (ch < '0' || ch > '9') ok = false;
    }
    if (ok) {
      float ntu = in.toFloat();
      if (ntu < LIMIT_A) jar = 'A';
      else if (ntu <= LIMIT_B) jar = 'B';
      else jar = 'C';
    } else {
      Serial.print("  (not a number, safe side)");
    }
  }
  moveTo(jar);
}
