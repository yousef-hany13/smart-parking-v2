#include "esp_camera.h"
#include <WiFi.h>
#include <HTTPClient.h>
#include <ESP32Servo.h>

// ========================================================
// 1. إعدادات شبكة الواي فاي
// ========================================================
const char* ssid     = "YOUR_WIFI_NAME";      // ضع اسم شبكتك هنا (مثلاً: iPhone)
const char* password = "YOUR_WIFI_PASSWORD";  // ضع رقم المرور الخاص بالشبكة

// ========================================================
// 2. إعدادات السيرفر والسيرفو
// ========================================================
// ضع الـ IP الخاص بجهاز الكمبيوتر الذي يعمل عليه النظام
String serverName = "http://172.20.10.4:5002/upload_entry"; 

// إعدادات السيرفو (البوابة)
Servo gateServo;
const int SERVO_PIN = 12; // يمكنك تغييره حسب السلك الموصل به السيرفو (مثلاً 12، 13، 14، 2)
const int GATE_CLOSED_ANGLE = 0;
const int GATE_OPEN_ANGLE = 90;
const int GATE_OPEN_TIME_MS = 7000; // البوابة تظل مفتوحة لمدة 5 ثواني

// إذا كانت هذه كاميرا الدخول اتركها upload_entry
// إذا كانت هذه كاميرا الخروج غيرها لتصبح upload_exit

// ========================================================
// 3. إعدادات الكاميرا (AI-THINKER)
// ========================================================
#define PWDN_GPIO_NUM     32
#define RESET_GPIO_NUM    -1
#define XCLK_GPIO_NUM      0
#define SIOD_GPIO_NUM     26
#define SIOC_GPIO_NUM     27
#define Y9_GPIO_NUM       35
#define Y8_GPIO_NUM       34
#define Y7_GPIO_NUM       39
#define Y6_GPIO_NUM       36
#define Y5_GPIO_NUM       21
#define Y4_GPIO_NUM       19
#define Y3_GPIO_NUM       18
#define Y2_GPIO_NUM        5
#define VSYNC_GPIO_NUM    25
#define HREF_GPIO_NUM     23
#define PCLK_GPIO_NUM     22

void setup() {
  Serial.begin(115200);
  Serial.println();
  
  // ── إعداد الواي فاي ──
  WiFi.begin(ssid, password);
  Serial.print("Connecting to WiFi");
  while (WiFi.status() != WL_CONNECTED) {
    delay(500);
    Serial.print(".");
  }
  Serial.println("\nWiFi connected.");
  Serial.print("IP Address: ");
  Serial.println(WiFi.localIP());

  // ── إعداد السيرفو ──
  gateServo.setPeriodHertz(50); // Standard 50Hz servo
  gateServo.attach(SERVO_PIN, 500, 2400); 
  gateServo.write(GATE_CLOSED_ANGLE); // إغلاق البوابة مبدئياً

  // ── إعداد الكاميرا ──
  camera_config_t config;
  config.ledc_channel = LEDC_CHANNEL_0;
  config.ledc_timer = LEDC_TIMER_0;
  config.pin_d0 = Y2_GPIO_NUM;
  config.pin_d1 = Y3_GPIO_NUM;
  config.pin_d2 = Y4_GPIO_NUM;
  config.pin_d3 = Y5_GPIO_NUM;
  config.pin_d4 = Y6_GPIO_NUM;
  config.pin_d5 = Y7_GPIO_NUM;
  config.pin_d6 = Y8_GPIO_NUM;
  config.pin_d7 = Y9_GPIO_NUM;
  config.pin_xclk = XCLK_GPIO_NUM;
  config.pin_pclk = PCLK_GPIO_NUM;
  config.pin_vsync = VSYNC_GPIO_NUM;
  config.pin_href = HREF_GPIO_NUM;
  config.pin_sscb_sda = SIOD_GPIO_NUM;
  config.pin_sscb_scl = SIOC_GPIO_NUM;
  config.pin_pwdn = PWDN_GPIO_NUM;
  config.pin_reset = RESET_GPIO_NUM;
  config.xclk_freq_hz = 20000000;
  config.pixel_format = PIXFORMAT_JPEG;
  
  // جودة الصورة
  config.frame_size = FRAMESIZE_VGA; // دقة جيدة جداً لتعرف اللوحات وبحجم صغير
  config.jpeg_quality = 12;
  config.fb_count = 1;

  // تهيئة الكاميرا
  esp_err_t err = esp_camera_init(&config);
  if (err != ESP_OK) {
    Serial.printf("Camera init failed with error 0x%x", err);
    return;
  }
  
  // تعديلات إضافية لضبط الإضاءة تلقائياً
  sensor_t * s = esp_camera_sensor_get();
  s->set_vflip(s, 1); // اقلب الصورة عمودياً إذا كانت الكاميرا مقلوبة. (0 لعدم القلب)
  s->set_hmirror(s, 1); // اقلب الصورة أفقياً
  s->set_brightness(s, 1); // زيادة الإضاءة قليلاً (من -2 إلى 2)
  s->set_contrast(s, 1);
  s->set_saturation(s, -1);
}

void loop() {
  if (WiFi.status() != WL_CONNECTED) {
    Serial.println("WiFi disconnected. Reconnecting...");
    WiFi.begin(ssid, password);
    delay(5000);
    return;
  }

  // التقاط الصورة
  camera_fb_t * fb = esp_camera_fb_get();
  if (!fb) {
    Serial.println("Camera capture failed");
    delay(2000);
    return;
  }

  // إرسال الصورة إلى السيرفر
  Serial.println("Sending image to Python Server...");
  HTTPClient http;
  
  http.begin(serverName);
  
  // تحديد صيغة الإرسال (multipart/form-data)
  String boundary = "----WebKitFormBoundary7MA4YWxkTrZu0gW";
  http.addHeader("Content-Type", "multipart/form-data; boundary=" + boundary);

  // بناء هيكل الطلب (Request Body)
  String head = "--" + boundary + "\r\n";
  head += "Content-Disposition: form-data; name=\"image\"; filename=\"esp32_cam.jpg\"\r\n";
  head += "Content-Type: image/jpeg\r\n\r\n";
  String tail = "\r\n--" + boundary + "--\r\n";

  size_t totalLen = head.length() + fb->len + tail.length();

  // إرسال البيانات
  http.sendRequest("POST", (uint8_t *)head.c_str(), head.length());
  int httpResponseCode = http.sendRequest("POST", fb->buf, fb->len);
  http.sendRequest("POST", (uint8_t *)tail.c_str(), tail.length());
  
  if (httpResponseCode > 0) {
    Serial.print("HTTP Response code: ");
    Serial.println(httpResponseCode);
    String response = http.getString();
    Serial.println(response);

    // التحقق من أن السيرفر أعطى أمر فتح البوابة
    if (response.indexOf("\"open_gate\": true") > 0 || response.indexOf("\"open_gate\":true") > 0 || response.indexOf("\"open_gate\": True") > 0) {
      Serial.println("✅ ACCESS GRANTED! Opening Gate...");
      gateServo.write(GATE_OPEN_ANGLE);
      
      // الانتظار حتى تمر السيارة
      delay(GATE_OPEN_TIME_MS);
      
      Serial.println("🚪 Closing Gate.");
      gateServo.write(GATE_CLOSED_ANGLE);
    }

  } else {
    Serial.print("Error code: ");
    Serial.println(httpResponseCode);
  }
  
  // إنهاء الاتصال
  http.end();
  
  // مسح الصورة من الذاكرة لتمكين التقاط صورة جديدة
  esp_camera_fb_return(fb);

  // الانتظار ثانية واحدة قبل أخذ لقطة جديدة (لا داعي لتقليل الوقت لأن السيرفر يحتاج لمعالجتها)
  delay(1000); 
}
