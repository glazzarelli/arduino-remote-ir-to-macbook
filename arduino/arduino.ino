/*
 * Mac-Arduino Bridge — Elegoo Uno R3 Firmware
 *
 * Hardware:
 *   - IR receiver          → pin 11
 *   - DHT11 temp/humidity  → pin 2
 *   - I2C LCD 1602         → A4 (SDA), A5 (SCL), addr 0x27
 *   - Status LEDs          → green pin 5, yellow pin 6, red pin 7
 *
 * Serial protocol (9600 baud):
 *   TX  "IR:<hex>\n"           — IR remote command received
 *   TX  "DHT:<temp>,<hum>\n"   — room sensor reading
 *   RX  "MAC:<temp>\n"         — Mac CPU temperature from host
 */

#include <IRremote.hpp>
#include <DHT.h>
#include <Wire.h>
#include <LiquidCrystal_I2C.h>

// ── Pin assignments ──────────────────────────────────────────────────────────
#define IR_PIN    11
#define DHT_PIN   2
#define LED_GRN   5
#define LED_YEL   6
#define LED_RED   7

// ── Peripherals ──────────────────────────────────────────────────────────────
DHT dht(DHT_PIN, DHT11);
LiquidCrystal_I2C lcd(0x27, 16, 2);

// ── State ────────────────────────────────────────────────────────────────────
static unsigned long lastDhtRead   = 0;
static const unsigned long DHT_INTERVAL_MS = 3000;

static char serialBuf[32];
static uint8_t serialIdx = 0;

// ── Helpers ──────────────────────────────────────────────────────────────────

/** Set exactly one LED based on the temperature thresholds. */
static void updateLEDs(float temp) {
  digitalWrite(LED_GRN, temp < 50.0           ? HIGH : LOW);
  digitalWrite(LED_YEL, temp >= 50.0 && temp < 65.0 ? HIGH : LOW);
  digitalWrite(LED_RED, temp >= 65.0          ? HIGH : LOW);
}

/** Display room climate on LCD line 0.  Uses fixed-width formatting. */
static void showRoomClimate(float temp, float hum) {
  char line[17];
  // "R:25.1C H:48%   "
  dtostrf(temp, 4, 1, line);          // 4 chars: e.g. "25.1"
  char buf[17];
  snprintf(buf, sizeof(buf), "R:%sC H:%.0f%%", line, hum);
  lcd.setCursor(0, 0);
  lcd.print(buf);
  // Pad to 16 chars to clear stale characters
  for (uint8_t i = strlen(buf); i < 16; i++) lcd.print(' ');
}

/** Display Mac CPU temperature on LCD line 1. */
static void showMacTemp(const char *tempStr) {
  char buf[17];
  snprintf(buf, sizeof(buf), "Mac CPU: %sC", tempStr);
  lcd.setCursor(0, 1);
  lcd.print(buf);
  for (uint8_t i = strlen(buf); i < 16; i++) lcd.print(' ');
}

// ── Setup & Loop ─────────────────────────────────────────────────────────────

void setup() {
  Serial.begin(9600);

  IrReceiver.begin(IR_PIN, ENABLE_LED_FEEDBACK);
  dht.begin();

  lcd.init();
  lcd.backlight();

  pinMode(LED_GRN, OUTPUT);
  pinMode(LED_YEL, OUTPUT);
  pinMode(LED_RED, OUTPUT);

  lcd.setCursor(0, 0);
  lcd.print("Waiting for Mac");
  lcd.setCursor(0, 1);
  lcd.print("connection...");
}

void loop() {
  // ── 1. IR remote ──────────────────────────────────────────────────────────
  if (IrReceiver.decode()) {
    Serial.print("IR:");
    Serial.println(IrReceiver.decodedIRData.command, HEX);
    IrReceiver.resume();
  }

  // ── 2. DHT11 room sensor (non-blocking, every 3 s) ───────────────────────
  unsigned long now = millis();
  if (now - lastDhtRead >= DHT_INTERVAL_MS) {
    lastDhtRead = now;

    float h = dht.readHumidity();
    float t = dht.readTemperature();

    if (!isnan(h) && !isnan(t)) {
      Serial.print("DHT:");
      Serial.print(t, 1);
      Serial.print(",");
      Serial.println(h, 1);

      showRoomClimate(t, h);
    }
  }

  // ── 3. Serial commands from Mac (line-buffered, no String) ────────────────
  while (Serial.available() > 0) {
    char c = (char)Serial.read();
    if (c == '\n' || c == '\r') {
      if (serialIdx > 0) {
        serialBuf[serialIdx] = '\0';

        if (strncmp(serialBuf, "MAC:", 4) == 0) {
          const char *tempStr = serialBuf + 4;
          showMacTemp(tempStr);
          updateLEDs(atof(tempStr));
        }

        serialIdx = 0;
      }
    } else if (serialIdx < sizeof(serialBuf) - 1) {
      serialBuf[serialIdx++] = c;
    }
  }
}