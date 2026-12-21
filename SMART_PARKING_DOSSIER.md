# 📂 ملف توثيق المشروع: منظومة المواقف الذكية المتكاملة (Smart Parking AI Ecosystem)
**مرجع تقني للمستثمرين ولجان التحكيم — الإصدار 2.0**

---

## 1. الرؤية العامة للهيكل التقني (Technical Architecture)

يعتمد المشروع على بنية **Decoupled Full-Stack Architecture**، حيث ينفصل "المحرك" (الخلفية) عن "واجهات العرض"، مما يسمح للنظام بالعمل على المتصفح، الجوال، وجهاز الكمبيوتر في نفس الوقت وبمزامنة لحظية عبر بروتوكولات Websockets.

### 📊 مخطط تدفق البيانات والعلاقات (System Integration)

```mermaid
graph TD
    %% Central Core
    subgraph Core ["Central Intelligence (Backend)"]
        API[Flask API Server]
        DB[(SQLite Database)]
        LPR[AI Plate Recognition Engine]
        Pricing[Dynamic Pricing Engine]
    end

    %% Interfaces
    subgraph Interfaces ["User & Admin Interfaces"]
        GUI[Desktop GUI - Python/Tkinter]
        Web[Web Dashboard - React/Vite]
        Mobile[Mobile App - React Native/Expo]
    end

    %% Hardware
    subgraph Hardware ["IoT & Edge Devices"]
        ESP[ESP32-CAM Cameras]
        Arduino[Arduino Uno - Gates/Sensors]
    end

    %% Connections
    ESP -- "Upload Image" --> API
    API -- "Process Image" --> LPR
    LPR -- "Result" --> API
    
    API <--> DB
    
    GUI <--> API
    Web <--> API
    Mobile <--> API
    
    API -- "Control Signal" --> Arduino
    Arduino -- "Sensor Events" --> GUI
    
    API -- "Real-time Sync (Socket.IO)" --> Web
    API -- "Real-time Sync (Socket.IO)" --> Mobile
```

---

## 2. التحليل التفصيلي للمكونات (Deep Dive)

### أ. محرك النظام والخلفية (The Backend API)
*   **اللغة:** Python 3.11+
*   **التقنيات:** Flask, Flask-SocketIO, Flask-JWT-Extended.
*   **الوظيفة:** هو "العقل" الذي يدير كافة العمليات. يقوم بمعالجة طلبات الحجز من الجوال، وإدارة جلسات المستخدمين (Authentication) باستخدام توكنز مشفرة (JWT)، وضمان أمن البيانات.
*   **المزامنة:** يستخدم تقنية **Socket.IO** لإرسال تحديثات "لحظية". بمجرد دخول سيارة، تتغير حالة الموقف في كل شاشات النظام حول العالم في أقل من 100 ملي ثانية.

### ب. مركز التحكم الإداري (Desktop Management Center)
*   **التقنيات:** Python, CustomTkinter, OpenCV.
*   **الوظيفة:** لوحة التحكم المركزية للموظفين. صممت لتكون "برج مراقبة" كامل يدعم:
    *   **التحكم اليدوي والآلي:** فتح البوابات بضغطة زر أو عبر الذكاء الاصطناعي.
    *   **إدارة الحساسات:** قراءة بيانات الأردوينو لحظياً وعرضها على خريطة مواقف تفاعلية.
    *   **إصدار التقارير:** توليد ملفات PDF (عبر ReportLab) وملفات Excel (عبر OpenPyXL) للتحليل المالي.

### ج. منصة تحليل البيانات (Web Dashboard)
*   **التقنيات:** React 19, Vite, Tailwind CSS, Recharts.
*   **الوظيفة:** مخصصة لأصحاب القرار والمستثمرين. تعرض رسوم بيانية (Analytics) توضح:
    *   صافي الأرباح اليومية والشهرية.
    *   نسبة الإشغال (Occupancy Rate) وتحليل أوقات الذروة.
    *   خريطة حرارية (Heatmap) توضح أكثر المواقف طلباً.

### د. تطبيق الجوال للمستخدم (Mobile Experience)
*   **التقنيات:** React Native (Expo SDK), Axios.
*   **الوظيفة:** واجهة العميل للبحث عن موقف، الحجز المسبق، عرض رمز الـ QR للدخول، والدفع الإلكتروني. يدعم الإشعارات اللحظية (Push Notifications).

---

## 3. الذكاء الاصطناعي و الـ IoT (Intelligence Layer)

### 🧠 التعرف على اللوحات (ALPR Integration)
النظام لا يحتاج لموظف عند البوابة. 
1. تلتقط كاميرا **ESP32-CAM** صورة للسيارة.
2. يتم إرسال الصورة لنموذج ذكاء اصطناعي (PyTorch/EasyOCR) لقراءة اللوحة.
3. إذا كانت السيارة مسجلة أو لديها حجز مسبق، يرسل النظام أمراً للبوابة بالفتح آلياً.

### 🏷️ محرك التسعير الديناميكي (Dynamic Pricing Engine)
خوارزمية ذكية توازن بين الربحية ورضا العميل:
*   **سعر الطلب المرتفع:** يرتفع السعر آلياً عند الازدحام.
*   **نظام الولاء:** خصومات تلقائية بناءً على عدد الزيارات المخزن في جدول `customers`.
*   **خصومات EV:** تشجيع أصحاب السيارات الكهربائية بأسعار مخفضة في مواقف شحن.

---

## 4. هندسة قواعد البيانات (Data Architecture)

نستخدم قاعدة بيانات **SQLite** مهيأة للعمل في بيئة متعددة المسارات (Multi-threaded).

| الجدول | الدور الوظيفي |
| :--- | :--- |
| `sessions` | سجلات الحركة المالية والزمنية لكل سيارة. |
| `bookings` | إدارة الحجوزات القادمة من الويب والموبايل. |
| `heatmap` | تخزين إحصائيات الاستخدام لتحليل سلوك العملاء. |
| `customers` | إدارة بيانات الولاء، النقاط، والصفة (VIP/Regular). |
| `ev_stations` | مراقبة حالة شواحن السيارات الكهربائية واستهلاكها. |
| `pricing_log` | سجل القرارات التي اتخذها محرك التسعير الذكي للمراجعة. |

---

## 5. القيمة الاستثمارية (Investment Value & Scalability)

1.  **Automation:** النظام يحول الموقف إلى "كيان يعمل ذاتياً" (Autonomous Entity) مما يقلل تكاليف العمالة بنسبة تصل إلى 80%.
2.  **Accuracy:** الدقة المتناهية في حساب الفواتير تمنع تسرب الإيرادات أو الأخطاء البشرية.
3.  **Scalability:** النظام مصمم ليدعم إضافة مئات المواقف (Multiple Locations) والتحكم فيها من لوحة واحدة.
4.  **Future-Proof:** جاهز للربط مع بوابات الدفع الإلكتروني (Paymob/Stripe) ونظم المدن الذكية.

---

## 🛠️ قائمة التقنيات الكاملة (Technical Stack Summary)

*   **Language:** Python 3.x, Javascript (ES6+).
*   **Backend:** Flask, Socket.IO, JWT Auth.
*   **AI:** EasyOCR, PyTorch, OpenCV.
*   **Frontend:** React 19, CustomTkinter.
*   **Mobile:** React Native (Expo).
*   **Hardware:** Arduino Uno, ESP32-CAM, Ultrasonic Sensors.
*   **Storage:** SQLite with Thread-safe Locks.

---
**تم إعداد هذا الكتيب ليكون الدليل الشامل لمناقشة المشروع تقنياً واستثمارياً.**
