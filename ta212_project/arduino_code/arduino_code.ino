#include <AccelStepper.h>

// ----------- STEPPER (A4988/DRV8825) -----------
#define STP_STEP 6
#define STP_DIR  5
#define STP_EN   3

AccelStepper stepper(AccelStepper::DRIVER, STP_STEP, STP_DIR);
const float STP_MAX_SPEED = 800.0;   // steps/s
const float STP_ACCEL     = 400.0;   // steps/s^2
const long  STEPS_PER_REV = 3200;    // keep in sync with Python

// ----------- DC DRIVER (CJMCU H-bridge) ----------
#define DC_EN   7   // enable (HIGH=on)
#define DC_INA 10   // direction A
#define DC_INB 11   // direction B
#define DC_PWM  9   // PWM speed (must be PWM pin)
#define DC_CS   A0  // current sense (optional)

// DC behavior after stepper completes:
const int DC_PWM_ON = 200;            // 0..255 speed
const unsigned long DC_RUN_MS = 1000; // run duration after stepper finishes (1s)

// ----------- SERIAL PARSING -----------
String line;

// ----------- HELPERS -----------
void dcEnable(bool en) {
  digitalWrite(DC_EN, en ? HIGH : LOW);
}

void dcSet(int pwm, bool forward) {
  pwm = constrain(pwm, 0, 255);
  if (forward) { digitalWrite(DC_INA, HIGH); digitalWrite(DC_INB, LOW);  }
  else         { digitalWrite(DC_INA, LOW);  digitalWrite(DC_INB, HIGH); }
  analogWrite(DC_PWM, pwm);
}

void dcStopCoast() {
  analogWrite(DC_PWM, 0);
  // Optional: coast or brake — for brake, drive INA/INB both HIGH if your driver supports it.
}

void runDCFor(unsigned long ms, int pwm = DC_PWM_ON, bool forward = true) {
  dcEnable(true);
  dcSet(pwm, forward);
  unsigned long t0 = millis();
  while (millis() - t0 < ms) {
    // keep stepper service running (non-blocking) if needed
    stepper.run();
    // (optional) read current sense:
    // int cs = analogRead(DC_CS);
    // if (cs too high) break; // implement simple overcurrent shutoff if you want
  }
  dcStopCoast();
  dcEnable(false);
  Serial.println("DC DONE");
}

void runStepperToDone() {
  while (stepper.distanceToGo() != 0) {
    stepper.run();
  }
  Serial.println("DONE (stepper)");
  // trigger DC motor for 1 second after stepper completes
  runDCFor(DC_RUN_MS, DC_PWM_ON, true);
}

void setup() {
  Serial.begin(115200);

  // Stepper pins
  pinMode(STP_EN, OUTPUT);
  digitalWrite(STP_EN, LOW); // enable A4988/DRV8825 (LOW active)
  stepper.setEnablePin(STP_EN);
  stepper.enableOutputs();
  stepper.setMaxSpeed(STP_MAX_SPEED);
  stepper.setAcceleration(STP_ACCEL);

  // DC driver pins
  pinMode(DC_EN, OUTPUT);
  pinMode(DC_INA, OUTPUT);
  pinMode(DC_INB, OUTPUT);
  pinMode(DC_PWM, OUTPUT);
  pinMode(DC_CS, INPUT);
  dcEnable(false);
  dcStopCoast();

  Serial.println("Stepper+DC ready. Send: DELTA:<steps> or ABS:<steps>");
}

void loop() {
  // Keep stepper responsive between commands
  stepper.run();

  // Read one line from serial
  while (Serial.available()) {
    char c = Serial.read();
    if (c == '\n' || c == '\r') {
      line.trim();
      if (line.length()) {
        String low = line; low.toLowerCase();

        if (low.startsWith("delta:") || low.startsWith("delta ")) {
          long d = (low.indexOf(':') != -1) ? line.substring(line.indexOf(':') + 1).toInt()
                                            : line.substring(6).toInt();
          Serial.print("DELTA "); Serial.println(d);
          stepper.move(d);
          runStepperToDone();
        }
        else if (low.startsWith("abs:") || low.startsWith("abs ")) {
          long t = (low.indexOf(':') != -1) ? line.substring(line.indexOf(':') + 1).toInt()
                                            : line.substring(4).toInt();
          Serial.print("ABS "); Serial.println(t);
          stepper.moveTo(t);
          runStepperToDone();
        }
        else {
          Serial.print("UNKNOWN "); Serial.println(line);
        }
      }
      line = "";
    } else {
      line += c;
      if (line.length() > 120) line = "";
    }
  }
}

