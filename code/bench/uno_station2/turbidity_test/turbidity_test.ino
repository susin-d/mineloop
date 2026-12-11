// MineLoop - turbidity sensor test (Arduino Uno)
// Wiring: sensor VCC -> 5V, GND -> GND, OUT -> A0 (switch on the sensor board set to "A")
// Open Serial Monitor at 9600 baud. One line per second.
// Clear water gives a HIGH number; muddy water gives a LOWER number.

const int SENSOR_PIN = A0;

void setup() {
  Serial.begin(9600);
  Serial.println("MineLoop turbidity test - reading every second");
  Serial.println("ADC (0-1023)   Volts");
}

void loop() {
  long sum = 0;
  for (int i = 0; i < 50; i++) {      // average 50 readings to smooth noise
    sum += analogRead(SENSOR_PIN);
    delay(2);
  }
  float adc = sum / 50.0;
  float volts = adc * 5.0 / 1023.0;
  Serial.print(adc, 0);
  Serial.print("            ");
  Serial.println(volts, 2);
  delay(900);
}
