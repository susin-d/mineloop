// MineLoop - Station 2 demo grader with HW-201 IR sensors (Arduino Uno)
// Each HW-201 has its IR LED and receiver bent to face each other through
// a clear cup. Clear water lets light through -> OUT LOW.
// Cloudy water blocks it -> OUT HIGH.
// Each sensor's blue screw is set with a sample measured on the lab
// nephelometer, so the sensor switches at that turbidity.
//
//   Sensor 1 (set at the A/B boundary sample): OUT -> D2
//   Sensor 2 (set at the B/C boundary sample): OUT -> D3   (optional)
//   Both: VCC -> 5V, GND -> GND
//   Servo: signal -> D9, power from the 5 V power board, common GND
//
// Grade:  both clear -> A   |  only sensor 2 clear -> B  |  neither -> C
// With one sensor (TWO_SENSORS false): clear -> A, cloudy -> C
// Serial Monitor: 9600 baud.

#include <Servo.h>

const bool TWO_SENSORS = false;   // set true once the second HW-201 is wired
const int S1_PIN = 2;
const int S2_PIN = 3;
const int SERVO_PIN = 9;
const int ANGLE_A = 30, ANGLE_B = 90, ANGLE_C = 150;
const int STABLE_READS = 10;      // grade must hold for 10 reads (about 0.5 s)

Servo outlet;
char current = 'C';
char candidate = 'C';
int stableCount = 0;
unsigned long lastPrint = 0;

bool clearWater(int pin) {
  return digitalRead(pin) == LOW;   // LOW = light reaches the receiver
}

char readGrade() {
  bool s1 = clearWater(S1_PIN);
  if (!TWO_SENSORS) return s1 ? 'A' : 'C';
  bool s2 = clearWater(S2_PIN);
  if (s1 && s2) return 'A';
  if (s2) return 'B';
  return 'C';                       // also covers a missing or faulty sensor
}

void moveTo(char g) {
  int angle = (g == 'A') ? ANGLE_A : (g == 'B') ? ANGLE_B : ANGLE_C;
  outlet.write(angle);
  Serial.print("GRADE ");
  Serial.print(g);
  Serial.print("  -> servo ");
  Serial.println(angle);
}

void setup() {
  pinMode(S1_PIN, INPUT_PULLUP);    // unplugged sensor reads HIGH -> C
  pinMode(S2_PIN, INPUT_PULLUP);
  Serial.begin(9600);
  outlet.attach(SERVO_PIN);
  moveTo('C');                      // fail-safe start position
  Serial.println("MineLoop IR grader - IR threshold sensor, set against lab nephelometer");
}

void loop() {
  char g = readGrade();
  if (g == candidate) {
    if (stableCount < STABLE_READS) stableCount++;
  } else {
    candidate = g;
    stableCount = 0;
  }
  if (stableCount >= STABLE_READS && candidate != current) {
    current = candidate;
    moveTo(current);
  }
  if (millis() - lastPrint > 2000) {
    lastPrint = millis();
    Serial.print("S1: ");
    Serial.print(clearWater(S1_PIN) ? "clear" : "cloudy");
    if (TWO_SENSORS) {
      Serial.print(" | S2: ");
      Serial.print(clearWater(S2_PIN) ? "clear" : "cloudy");
    }
    Serial.print(" | grade ");
    Serial.println(current);
  }
  delay(50);
}
