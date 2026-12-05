#include <WiFi.h>
#include <HTTPClient.h>

const char* ssid = "Heygetalife";
const char* password = "11221122";
const char* serverURL = "http://10.53.11.184:5000/data";
const char* apiKey = "my_secret_key_123";

void setup() {
    Serial.begin(115200);
    WiFi.begin(ssid, password);

    while (WiFi.status() != WL_CONNECTED) {
        delay(500);
        Serial.print(".");
    }
    Serial.println("Connected: " + WiFi.localIP().toString());
}

void loop() {
    if (WiFi.status() == WL_CONNECTED) {
        HTTPClient http;
        http.begin(serverURL);
        http.addHeader("Content-Type", "application/json");
        http.addHeader("X-API-Key", apiKey);

        String payload = "{\"value\": 42}";
        int code = http.POST(payload);
        Serial.println("Response: " + String(code));
        http.end();
    }
    delay(2000);
}