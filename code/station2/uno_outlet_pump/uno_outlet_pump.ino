// MineLoop - Station 2 outlet servo + filtrate pump, standalone (no hub).
// Arduino Uno. Type commands in the Serial Monitor at 9600 baud.
//
// Do not use this sketch with the laptop hub: it has no heartbeat watchdog
// and does not speak the hub's protocol. Use uno_grader for that.
//
// Wiring:
//   Servo signal -> D9; servo power -> separate 5 V supply (470 uF across it)
//   Pump relay IN -> D7 (active LOW); relay VCC/GND -> the same 5 V supply
//   Uno GND joined to the 5 V supply GND
//   Pump 12 V+ goes through the hard-wired E-stop, then relay COM -> NO
//
// Commands:
//   a, b, c -> move to that jar, settle, then pump for PUMP_RUN_MS
//   on      -> pump at the current jar until off/stop (PUMP_MAX_MS limit)
//   off     -> pump off, outlet stays (a move in progress still finishes)
//   stop    -> pump off and outlet to jar C (the fail-safe position)

#include <Servo.h>

const int SERVO_PIN = 9;
const int PUMP_PIN = 7;

const bool PUMP_ACTIVE_LOW = true;

const int ANGLE_A = 45;
const int ANGLE_B = 90;
const int ANGLE_C = 135;

const char SAFE_JAR = 'C';

const int STEP_DEG = 2;
const unsigned long STEP_MS = 15;
const unsigned long SERVO_INIT_MS = 600;
const unsigned long SERVO_FINISH_MS = 300;
const bool RELEASE_AFTER_MOVE = true;

const unsigned long SETTLE_MS = 800;
const unsigned long PUMP_RUN_MS = 4000;
const unsigned long PUMP_MAX_MS = 300000;

enum State { IDLE, MOVE_STEP, MOVE_FINISH, SETTLE, PUMPING };

State state = IDLE;

bool pumpRunning = false;
bool pumpAfterMove = false;

unsigned long stateStart = 0;
unsigned long lastStepTime = 0;
unsigned long finishWaitMs = SERVO_FINISH_MS;
unsigned long pumpStart = 0;

char targetJar = SAFE_JAR;

int currentAngle = -1;   // -1 = position unknown (just powered up)
int targetAngle = ANGLE_C;

Servo chute;

int angleForJar(char jar) {
  if (jar == 'A') return ANGLE_A;
  if (jar == 'B') return ANGLE_B;
  return ANGLE_C;
}

void pumpOn() {
  // Start the clock only on off -> on, so repeating "on" cannot extend the
  // PUMP_MAX_MS limit.
  if (!pumpRunning) {
    pumpStart = millis();
    Serial.println(F("Pump ON"));
  }
  digitalWrite(PUMP_PIN, PUMP_ACTIVE_LOW ? LOW : HIGH);
  pumpRunning = true;
}

void pumpOff() {
  digitalWrite(PUMP_PIN, PUMP_ACTIVE_LOW ? HIGH : LOW);
  if (pumpRunning) {
    Serial.println(F("Pump OFF"));
  }
  pumpRunning = false;
}

void releaseServo() {
  if (RELEASE_AFTER_MOVE && chute.attached()) {
    chute.detach();
  }
}

void enter(State s) {
  state = s;
  stateStart = millis();
}

bool moving() {
  return state == MOVE_STEP || state == MOVE_FINISH || state == SETTLE;
}

// Always drives the servo, even to the jar it is already at: a released servo
// may have been knocked out of place.
void startStep(char jar, bool pumpIt) {
  pumpOff();
  targetJar = jar;
  targetAngle = angleForJar(jar);
  pumpAfterMove = pumpIt;

  if (!chute.attached()) {
    chute.attach(SERVO_PIN);
  }

  if (currentAngle < 0) {
    currentAngle = targetAngle;
    chute.write(currentAngle);
    finishWaitMs = SERVO_INIT_MS;
    enter(MOVE_FINISH);
  } else {
    lastStepTime = millis();
    finishWaitMs = SERVO_FINISH_MS;
    enter(MOVE_STEP);
  }
}

void setup() {
  // Set the level before the direction, so an active-LOW relay does not click on
  digitalWrite(PUMP_PIN, PUMP_ACTIVE_LOW ? HIGH : LOW);
  pinMode(PUMP_PIN, OUTPUT);

  Serial.begin(9600);
  Serial.setTimeout(50);

  Serial.println(F("MineLoop Station 2"));
  Serial.println(F("Servo + Outlet Pump"));
  Serial.println(F("Commands: a, b, c, on, off, stop"));

  startStep(SAFE_JAR, false);
}

void handleSerial() {
  if (!Serial.available()) return;

  String cmd = Serial.readStringUntil('\n');
  cmd.trim();
  cmd.toLowerCase();

  if (cmd.length() == 0) return;

  if (cmd == "stop") {
    startStep(SAFE_JAR, false);
    Serial.println(F("System Stopped"));
  } else if (cmd == "off") {
    pumpOff();
    pumpAfterMove = false;
    if (state == PUMPING) enter(IDLE);
  } else if (cmd == "on") {
    if (moving()) {
      Serial.println(F("Busy: outlet is moving, try again"));
    } else {
      pumpOn();
      enter(IDLE);
    }
  } else if (cmd == "a" || cmd == "b" || cmd == "c") {
    startStep((char)toupper(cmd[0]), true);
  } else {
    Serial.println(F("Invalid command"));
  }
}

void loop() {
  handleSerial();

  if (pumpRunning && millis() - pumpStart >= PUMP_MAX_MS) {
    Serial.println(F("Safety stop: Pump ran too long"));
    startStep(SAFE_JAR, false);
  }

  // Read the clock after anything above that may have restarted the state
  // timer; an older value would make the subtraction wrap around.
  unsigned long now = millis();
  unsigned long t = now - stateStart;

  switch (state) {
    case IDLE:
      break;

    case MOVE_STEP:
      if (now - lastStepTime >= STEP_MS) {
        lastStepTime = now;

        if (currentAngle < targetAngle) {
          currentAngle = min(currentAngle + STEP_DEG, targetAngle);
        } else if (currentAngle > targetAngle) {
          currentAngle = max(currentAngle - STEP_DEG, targetAngle);
        }

        chute.write(currentAngle);

        if (currentAngle == targetAngle) {
          enter(MOVE_FINISH);
        }
      }
      break;

    case MOVE_FINISH:
      if (t >= finishWaitMs) {
        releaseServo();

        Serial.print(F("Chute -> Jar "));
        Serial.println(targetJar);

        enter(SETTLE);
      }
      break;

    case SETTLE:
      if (t >= SETTLE_MS) {
        if (pumpAfterMove) {
          pumpOn();
          enter(PUMPING);
        } else {
          enter(IDLE);
        }
      }
      break;

    case PUMPING:
      if (t >= PUMP_RUN_MS) {
        pumpOff();
        enter(IDLE);
      }
      break;
  }
}
