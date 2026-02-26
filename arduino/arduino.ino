#include <IRremote.hpp>
#include <DHT.h>
#include <Wire.h>
#include <LiquidCrystal_I2C.h>

#define IR_PIN 11
#define DHT_PIN 2
#define LED_GRN 5
#define LED_YEL 6
#define LED_RED 7

DHT dht(DHT_PIN, DHT11);
LiquidCrystal_I2C lcd(0x27, 16, 2);

unsigned long lastUpdate = 0;
String macTemp = "??";

void setup() {
  Serial.begin(9600);
  IrReceiver.begin(IR_PIN, ENABLE_LED_FEEDBACK);
  dht.begin();
  lcd.init();
  lcd.backlight();
  
  pinMode(LED_GRN, OUTPUT);
  pinMode(LED_YEL, OUTPUT);
  pinMode(LED_RED, OUTPUT);
  
  lcd.print("Waiting for Mac...");
}

void updateLEDs(float temp) {
  digitalWrite(LED_GRN, temp < 60);
  digitalWrite(LED_YEL, temp >= 60 && temp < 80);
  digitalWrite(LED_RED, temp >= 80);
}

void loop() {
  // 1. Handle IR Signals
  if (IrReceiver.decode()) {
    Serial.print("IR:");
    Serial.println(IrReceiver.decodedIRData.command, HEX);
    IrReceiver.resume();
  }

  // 2. Read Sensors (Every 3 seconds)
  if (millis() - lastUpdate > 3000) {
    float h = dht.readHumidity();
    float t = dht.readTemperature();
    
    if (!isnan(h) && !isnan(t)) {
      Serial.print("DHT:");
      Serial.print(t);
      Serial.print(",");
      Serial.println(h);
      
      lcd.setCursor(0, 0);
      lcd.print("R:" + String(t,1) + "C H:" + String(h,0) + "%  ");
    }
    lastUpdate = millis();
  }

  // 3. Handle Serial Commands from Mac
  if (Serial.available() > 0) {
    String input = Serial.readStringUntil('\n');
    if (input.startsWith("MAC:")) {
      macTemp = input.substring(4);
      lcd.setCursor(0, 1);
      lcd.print("Mac CPU: " + macTemp + "C   ");
      updateLEDs(macTemp.toFloat());
    }
  }
}