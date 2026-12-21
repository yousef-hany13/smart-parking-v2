lpr_code = '''"""
services/lpr_service.py — License Plate Recognition
===================================================
Uses EasyOCR to extract plate numbers from images.
Optimized for Smart Parking application.
"""

import os
import cv2
import numpy as np

try:
    import easyocr
    EASYOCR_AVAILABLE = True
except ImportError:
    EASYOCR_AVAILABLE = False


def translate_arabic_plate(text: str) -> str:
    """
    Translates Arabic letters and Eastern Arabic numbers to English equivalents.
    Example: "س ج ط ٢٥٩٤" -> "SJT 2594"
    """
    # Eastern Arabic to Western Arabic digits
    num_map = {
        '٠': '0', '١': '1', '٢': '2', '٣': '3', '٤': '4',
        '٥': '5', '٦': '6', '٧': '7', '٨': '8', '٩': '9'
    }
    
    # Arabic letters to English phonetic equivalents (Egyptian plate mapping)
    letter_map = {
        'أ': 'A', 'ب': 'B', 'ج': 'G', 'د': 'D', 'ر': 'R',
        'س': 'S', 'ص': 'C', 'ط': 'T', 'ع': 'E', 'ف': 'F',
        'ق': 'K', 'ل': 'L', 'م': 'M', 'ن': 'N', 'ه': 'H',
        'و': 'W', 'ي': 'Y'
    }
    
    translated = []
    for char in text:
        if char in num_map:
            translated.append(num_map[char])
        elif char in letter_map:
            translated.append(letter_map[char])
        elif char.isalnum() or char.isspace() or char == '-':
            translated.append(char)
            
    return "".join(translated).upper().strip()


def detect_plate_candidates(img_bgr):
    """
    Finds license-plate-like contours in the BGR image.
    Returns a list of tuples: (crop_img, x, y, w, h)
    """
    candidates = []
    if img_bgr is None:
        return candidates
    
    h, w, _ = img_bgr.shape
    # If the image is already small, return it as the only candidate
    if h < 150 or w < 300:
        return [(img_bgr, 0, 0, w, h)]

    gray = cv2.cvtColor(img_bgr, cv2.COLOR_BGR2GRAY)
    filtered = cv2.bilateralFilter(gray, 11, 17, 17)
    edged = cv2.Canny(filtered, 30, 200)
    
    contours, _ = cv2.findContours(edged.copy(), cv2.RETR_TREE, cv2.CHAIN_APPROX_SIMPLE)
    contours = sorted(contours, key=cv2.contourArea, reverse=True)[:15]
    
    for c in contours:
        x, y, w_box, h_box = cv2.boundingRect(c)
        if h_box == 0 or w_box == 0:
            continue
            
        aspect_ratio = w_box / float(h_box)
        area = w_box * h_box
        
        # Egyptian and standard license plates aspect ratio is between 2.0 and 5.5
        if 2.0 <= aspect_ratio <= 5.5 and (0.005 * w * h < area < 0.3 * w * h):
            pad_x = int(w_box * 0.05)
            pad_y = int(h_box * 0.05)
            
            x1 = max(0, x - pad_x)
            y1 = max(0, y - pad_y)
            x2 = min(w, x + w_box + pad_x)
            y2 = min(h, y + h_box + pad_y)
            
            crop = img_bgr[y1:y2, x1:x2]
            candidates.append((crop, x1, y1, x2-x1, y2-y1))
            
    # Append the original image as fallback
    candidates.append((img_bgr, 0, 0, w, h))
    return candidates


def _preprocess_for_ocr(img_bgr):
    """
    Apply preprocessing to maximize OCR accuracy.
    Returns a list of candidate images to try OCR on.
    """
    candidates = []
    if img_bgr is None:
        return candidates

    gray = cv2.cvtColor(img_bgr, cv2.COLOR_BGR2GRAY)
    
    # 1. CLAHE enhanced
    clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
    enhanced = clahe.apply(gray)
    candidates.append(enhanced)

    # 2. Adaptive threshold
    blurred = cv2.GaussianBlur(gray, (5, 5), 0)
    adaptive = cv2.adaptiveThreshold(
        blurred, 255,
        cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
        cv2.THRESH_BINARY_INV, 11, 2
    )
    kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (3, 3))
    closed = cv2.morphologyEx(adaptive, cv2.MORPH_CLOSE, kernel)
    candidates.append(closed)
    
    # 3. Bilateral Filter + Otsu
    bilateral = cv2.bilateralFilter(gray, 11, 17, 17)
    _, binary = cv2.threshold(bilateral, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    candidates.append(binary)

    return candidates


class LPRScanner:
    """
    Service class to handle Optical Character Recognition on license plates.
    """

    def __init__(self):
        self.reader = None
        if EASYOCR_AVAILABLE:
            try:
                # Load both English and Arabic language models
                self.reader = easyocr.Reader(['ar', 'en'], gpu=False)
            except Exception as e:
                print(f"[LPR] Failed to init EasyOCR: {e}")

    def scan_image(self, image_path: str) -> tuple:
        """
        Scan a local image file.
        Returns: (translated_plate_text, confidence, crop_img)
        """
        if not self.reader or not os.path.exists(image_path):
            return "", 0.0, None

        try:
            img = cv2.imread(image_path)
            if img is None:
                return "", 0.0, None
            return self.scan_frame(img)
        except Exception as e:
            print(f"[LPR] Scan error: {e}")
            return "", 0.0, None

    def scan_frame(self, frame) -> tuple:
        """
        Scan a CV2 frame directly (for live camera feed).
        Returns: (translated_plate_text, confidence, crop_img)
        """
        if not self.reader or frame is None:
            return "", 0.0, None
        
        try:
            plate_crops = detect_plate_candidates(frame)
            
            for crop, x, y, w, h in plate_crops:
                candidates = _preprocess_for_ocr(crop)
                
                for preprocessed in candidates:
                    try:
                        results = self.reader.readtext(preprocessed)
                        raw_plate, confidence = validate_and_format_plate_with_confidence(results)
                        
                        if raw_plate and confidence > 0.60:
                            # Translate Arabic characters to English for database consistency
                            translated_plate = translate_arabic_plate(raw_plate)
                            if translated_plate:
                                return translated_plate, confidence, crop
                    except Exception:
                        continue

            return "", 0.0, None
        except Exception as e:
            print(f"[LPR] scan_frame error: {e}")
            return "", 0.0, None


def validate_and_format_plate_with_confidence(results) -> tuple:
    """
    Returns (plate_string, max_confidence) from EasyOCR results.
    """
    plate = validate_and_format_plate(results)
    if not plate or not results:
        return "", 0.0
    max_prob = max((prob for (_, _, prob) in results if prob > 0.0), default=0.0)
    return plate, max_prob


def validate_and_format_plate(results) -> str:
    """
    Processes and validates EasyOCR results.
    """
    if not results:
        return ""

    letters = []
    numbers = []
    max_prob = 0.0

    forbidden_words = {
        "مصر", "EGYPT", "EGY", "STOP", "SPEED", "LIMIT", "ENTRY", "EXIT",
        "GATE", "SLOW", "PARKING", "WELCOME", "ZONE", "CAIRO", "ALEX",
        "GOVERNMENT", "POLICE", "SHERIFF", "STATE", "ONE", "WAY", "ONLY"
    }

    for (bbox, text, prob) in results:
        if prob > 0.45:
            clean = "".join(c for c in text if c.isalnum() or c.isspace() or c in "أبجدهوزحطيكلمنسعفصقرشتثخذضظغ").strip().upper()
            if not clean:
                continue

            is_forbidden = any(word in clean for word in forbidden_words)
            if is_forbidden:
                continue

            # Check for Arabic numerals, English digits, English letters, and Arabic letters
            cur_letters = "".join(c for c in clean if c.isalpha() or c in "أبجدهوزحطيكلمنسعفصقرشتثخذضظغ")
            cur_numbers = "".join(c for c in clean if c.isdigit() or c in "٠١٢٣٤٥٦٧٨٩")

            if cur_letters:
                letters.append(cur_letters)
            if cur_numbers:
                numbers.append(cur_numbers)

            if prob > max_prob:
                max_prob = prob

    final_letters = "".join(letters).replace(" ", "")
    final_numbers = "".join(numbers).replace(" ", "")

    total_len = len(final_letters) + len(final_numbers)

    # Allowed minimum total length >= 2 to support short Egyptian plates
    if final_letters and final_numbers:
        if total_len >= 2:
            return f"{final_letters} {final_numbers}"
    elif final_numbers:
        if len(final_numbers) >= 2 and max_prob > 0.70:
            return final_numbers
    elif final_letters:
        if len(final_letters) >= 2 and max_prob > 0.70:
            return final_letters

    return ""
'''

with open("c:/Users/youse/OneDrive/Desktop/v1/services/lpr_service.py", "w", encoding="utf-8") as f:
    f.write(lpr_code)
print("lpr_service.py updated with bilingual translation, crops and confidence.")
