// MineLoop - Station 2 outlet servo, driven from the laptop hub over USB
// Wiring: servo signal (orange) -> D9; servo red/brown -> separate 5 V supply
//         (red power board) with its GND joined to the Uno GND.
// Commands over USB serial (9600 baud), one character each:
//   'A' / 'B' / 'C'  -> swing the outlet to jar A / B / C
//   'H'              -> heartbeat (the computer sends one every second)
// Fail-safe: outlet goes to C at power-up, and again if the computer
// goes silent for 5 seconds. The on-board LED (pin 13) lights while the
// link is lost.

#include <Servo.h>

const int SERVO_PIN = 9;
const int ALARM_LED = 13;
const int ANGLE_A = 30;
const int ANGLE_B = 90;
const int ANGLE_C = 150;
const unsigned long LINK_TIMEOUT_MS = 5000;

Servo outlet;
char currentJar = 'C';
unsigned long lastMessageMs = 0;
bool linkOk = false;

void moveTo(char jar) {
  int angle = ANGLE_C;
  if (jar == 'A') angle = ANGLE_A;
  else if (jar == 'B') angle = ANGLE_B;
  else jar = 'C';
  outlet.write(angle);
  currentJar = jar;
  Serial.print("OUTLET ");
  Serial.println(jar);
}

void setup() {
  Serial.begin(9600);
  pinMode(ALARM_LED, OUTPUT);
  digitalWrite(ALARM_LED, HIGH);   // alarm on until the computer connects
  outlet.attach(SERVO_PIN);
  moveTo('C');                     // always start at C
  Serial.println("READY");
}

void loop() {
  while (Serial.available() > 0) {
    char c = Serial.read();
    if (c == 'A' || c == 'B' || c == 'C') {
      lastMessageMs = millis();
      linkOk = true;
      moveTo(c);
    } else if (c == 'H') {
      lastMessageMs = millis();
      static unsigned long sequence = 0;
      Serial.print("LINK ");
      Serial.print(++sequence);
      Serial.print(" ");
      Serial.println(currentJar);
      linkOk = true;
    }
  }

  if (linkOk && millis() - lastMessageMs > LINK_TIMEOUT_MS) {
    linkOk = false;
    Serial.println("FAULT LINK_LOST");
    moveTo('C');
  }

  // A passive monitor never sends H. Repeat the selected outlet when the
  // control link is down, without renewing its watchdog or driving the servo.
  static unsigned long lastReport = 0;
  if (!linkOk && millis() - lastReport >= 1000 && Serial.availableForWrite() >= 12) {
    lastReport = millis();
    Serial.print("OUTLET ");
    Serial.println(currentJar);
  }

  digitalWrite(ALARM_LED, linkOk ? LOW : HIGH);
}
