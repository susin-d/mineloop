// Raw HX711 counts only. NC E-stop sense opens on trip or wire break.
const byte DATA_PIN=2, CLOCK_PIN=3, RESET_PIN=4, ESTOP_PIN=5, LED=8;
unsigned long lastHub, lastFrame, sequence;
bool connected=false, pressed=false, resetEdge=false, trip=false;

void setup(){
  Serial.begin(115200);
  pinMode(DATA_PIN, INPUT_PULLUP);
  pinMode(CLOCK_PIN, OUTPUT);
  pinMode(RESET_PIN, INPUT_PULLUP);
  pinMode(ESTOP_PIN, INPUT_PULLUP);
  pinMode(LED, OUTPUT);
  digitalWrite(LED,HIGH);
  pressed = !digitalRead(RESET_PIN);
}

long readBridge(){
  unsigned long raw=0;
  noInterrupts();
  for(byte i=0;i<25;i++){
    digitalWrite(CLOCK_PIN,HIGH);
    delayMicroseconds(1);
    if(i<24) raw=(raw<<1)|digitalRead(DATA_PIN);
    digitalWrite(CLOCK_PIN,LOW);
    delayMicroseconds(1);
  }
  interrupts();
  return long(raw ^ 0x800000UL) - 0x800000L;
}

void loop(){
  unsigned long now=millis();
  while(Serial.available()) if(Serial.read()=='H'){lastHub=now; connected=true;}
  bool down=!digitalRead(RESET_PIN);
  resetEdge |= down && !pressed;
  pressed=down;
  trip |= digitalRead(ESTOP_PIN);
  if(trip || !connected || now-lastHub>3000) digitalWrite(LED,HIGH);
  if(now-lastFrame<250) return;
  lastFrame=now;
  long raw=digitalRead(DATA_PIN) ? -8388608L : readBridge();
  digitalWrite(LED,trip || !connected || now-lastHub>3000 || raw<=-8388608L || raw>=8388607L);
  Serial.print(++sequence); Serial.print(',');
  Serial.print(raw); Serial.print(',');
  Serial.print(trip); Serial.print(',');
  Serial.println(resetEdge);
  resetEdge=trip=false;
}
