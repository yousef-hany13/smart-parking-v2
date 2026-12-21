"""
services/lpr_service.py — License Plate Recognition
===================================================
Uses EasyOCR to extract plate numbers from images.
Optimized for Smart Parking application — Egyptian plates (Arabic + English).
"""

import os
import cv2
import numpy as np
import re

try:
    import easyocr
    EASYOCR_AVAILABLE = True
except ImportError:
    EASYOCR_AVAILABLE = False


# ── Arabic → English Mapping ──────────────────────────────────────────────────

# Eastern Arabic digits → Western Arabic digits
ARABIC_NUM_MAP = {
    '٠': '0', '١': '1', '٢': '2', '٣': '3', '٤': '4',
    '٥': '5', '٦': '6', '٧': '7', '٨': '8', '٩': '9'
}

# Egyptian plate letters → English phonetic equivalents
ARABIC_LETTER_MAP = {
    'أ': 'A', 'ا': 'A', 'إ': 'A',
    'ب': 'B',
    'ج': 'G',
    'د': 'D',
    'ر': 'R',
    'س': 'S',
    'ص': 'C',
    'ط': 'T',
    'ع': 'E',
    'ف': 'F',
    'ق': 'K',
    'ل': 'L',
    'م': 'M',
    'ن': 'N',
    'ه': 'H',
    'و': 'W',
    'ي': 'Y',
    'ى': 'Y',
    'ز': 'Z',
    'ح': 'H',
    'خ': 'KH',
    'ذ': 'Z',
    'ش': 'SH',
    'ض': 'D',
    'ظ': 'Z',
    'غ': 'GH',
    'ث': 'TH',
    'ت': 'T',
    'ك': 'K',
    'ء': 'A',
}

# Words to completely reject (signs, road text etc.)
FORBIDDEN_WORDS = {
    "مصر", "EGYPT", "EGY", "STOP", "SPEED", "LIMIT", "ENTRY", "EXIT",
    "GATE", "SLOW", "PARKING", "WELCOME", "ZONE", "CAIRO", "ALEX",
    "GOVERNMENT", "POLICE", "SHERIFF", "STATE", "ONE", "WAY", "ONLY",
    "ROAD", "STREET", "AVENUE", "HIGHWAY", "BRIDGE", "TUNNEL"
}


def translate_arabic_plate(text: str) -> str:
    """
    Translates Arabic letters and Eastern Arabic numbers to English equivalents.
    Example: "س ج ط ٢٥٩٤"  ->  "SGT 2594"
    """
    translated = []
    for char in text:
        if char in ARABIC_NUM_MAP:
            translated.append(ARABIC_NUM_MAP[char])
        elif char in ARABIC_LETTER_MAP:
            translated.append(ARABIC_LETTER_MAP[char])
        elif char.isascii() and (char.isalnum() or char in ' -'):
            translated.append(char.upper())
        # Skip other chars (punctuation, unknown Unicode)
    return "".join(translated).strip()


# ── Image Preprocessing ───────────────────────────────────────────────────────

def detect_plate_candidates(img_bgr):
    """
    Finds license-plate-like contours in the BGR image.
    Returns a list of tuples: (crop_img, x, y, w, h)
    """
    candidates = []
    if img_bgr is None:
        return candidates

    h, w = img_bgr.shape[:2]

    # If the image is already small, use it directly as-is
    if h < 150 or w < 300:
        return [(img_bgr, 0, 0, w, h)]

    gray = cv2.cvtColor(img_bgr, cv2.COLOR_BGR2GRAY)
    filtered = cv2.bilateralFilter(gray, 11, 17, 17)
    edged = cv2.Canny(filtered, 30, 200)

    contours, _ = cv2.findContours(edged.copy(), cv2.RETR_TREE, cv2.CHAIN_APPROX_SIMPLE)
    contours = sorted(contours, key=cv2.contourArea, reverse=True)[:20]

    for c in contours:
        x, y, w_box, h_box = cv2.boundingRect(c)
        if h_box == 0 or w_box == 0:
            continue

        aspect_ratio = w_box / float(h_box)
        area = w_box * h_box

        # Egyptian plates: wider than tall, aspect ratio 1.8–6.0
        if 1.8 <= aspect_ratio <= 6.0 and (0.004 * w * h < area < 0.35 * w * h):
            pad_x = int(w_box * 0.08)
            pad_y = int(h_box * 0.10)

            x1 = max(0, x - pad_x)
            y1 = max(0, y - pad_y)
            x2 = min(w, x + w_box + pad_x)
            y2 = min(h, y + h_box + pad_y)

            crop = img_bgr[y1:y2, x1:x2]
            if crop.size > 0:
                candidates.append((crop, x1, y1, x2 - x1, y2 - y1))

    # Always append original full image as last fallback
    candidates.append((img_bgr, 0, 0, w, h))
    return candidates


def _preprocess_for_ocr(img_bgr):
    """
    Apply preprocessing to maximize OCR accuracy.
    Returns a list of candidate images to try OCR on.
    """
    candidates = []
    if img_bgr is None or img_bgr.size == 0:
        return candidates

    # Make sure we work on a copy
    if len(img_bgr.shape) == 3:
        gray = cv2.cvtColor(img_bgr, cv2.COLOR_BGR2GRAY)
    else:
        gray = img_bgr.copy()

    # Scale up small crops for better OCR
    scale = 1.0
    if gray.shape[0] < 60:
        scale = max(2.0, 60.0 / gray.shape[0])
    if scale > 1.0:
        gray = cv2.resize(gray, None, fx=scale, fy=scale, interpolation=cv2.INTER_CUBIC)

    # 1. CLAHE enhanced (good for low-contrast plates)
    clahe = cv2.createCLAHE(clipLimit=3.0, tileGridSize=(8, 8))
    enhanced = clahe.apply(gray)
    candidates.append(enhanced)

    # 2. Sharpened CLAHE (boost edges)
    kernel = np.array([[0, -1, 0], [-1, 5, -1], [0, -1, 0]])
    sharpened = cv2.filter2D(enhanced, -1, kernel)
    candidates.append(sharpened)

    # 3. Adaptive threshold (helps with uneven lighting)
    blurred = cv2.GaussianBlur(gray, (5, 5), 0)
    adaptive = cv2.adaptiveThreshold(
        blurred, 255,
        cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
        cv2.THRESH_BINARY, 11, 2
    )
    candidates.append(adaptive)

    # 4. Otsu binary
    bilateral = cv2.bilateralFilter(gray, 11, 17, 17)
    _, binary = cv2.threshold(bilateral, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    candidates.append(binary)

    return candidates


# ── OCR Result Parsing ────────────────────────────────────────────────────────

def _is_arabic_char(c):
    return '\u0600' <= c <= '\u06FF'


def _parse_ocr_results(results, min_prob=0.45):
    """
    Parse EasyOCR results into a structured plate representation.
    Returns (letters_part, numbers_part, max_confidence).
    Keeps the natural left-to-right order of detected text boxes.
    """
    if not results:
        return "", "", 0.0

    max_prob = 0.0
    plate_segments = []  # list of (text, is_number)

    for (bbox, text, prob) in results:
        if prob < min_prob:
            continue
        if not text or not text.strip():
            continue

        # Strip whitespace
        text = text.strip()

        # Check if this is a forbidden word (check original and ASCII-upper version)
        text_check = text.upper().replace(" ", "")
        # Also check word-by-word
        if any(fw.upper() in text_check for fw in FORBIDDEN_WORDS):
            continue
        # Check each word separately
        if any(word.upper() in {w.upper() for w in text.split()} for word in FORBIDDEN_WORDS):
            continue

        # Separate Arabic/English letters from digits in this segment
        seg_letters = []
        seg_digits = []

        for ch in text:
            if ch in ARABIC_NUM_MAP:
                seg_digits.append(ARABIC_NUM_MAP[ch])
            elif ch in ARABIC_LETTER_MAP:
                seg_letters.append(ARABIC_LETTER_MAP[ch])
            elif ch.isdigit():
                seg_digits.append(ch)
            elif ch.isalpha() and ch.isascii():
                seg_letters.append(ch.upper())
            elif _is_arabic_char(ch):
                # Unknown Arabic char — skip
                pass
            # else skip punctuation etc.

        if seg_digits:
            plate_segments.append(("".join(seg_digits), True))
        if seg_letters:
            plate_segments.append(("".join(seg_letters), False))

        if prob > max_prob:
            max_prob = prob

    if not plate_segments:
        return "", "", 0.0

    # Combine all letters and all numbers separately
    all_letters = "".join(p for p, is_num in plate_segments if not is_num)
    all_numbers = "".join(p for p, is_num in plate_segments if is_num)

    return all_letters, all_numbers, max_prob


def validate_and_format_plate(results) -> str:
    """
    Processes EasyOCR results into a clean plate string.
    Returns empty string if result doesn't look like a valid plate.
    """
    letters, numbers, conf = _parse_ocr_results(results)

    total_len = len(letters) + len(numbers)

    # Must have at least 2 characters total
    if total_len < 2:
        return ""

    if letters and numbers:
        return f"{letters} {numbers}"
    elif numbers and len(numbers) >= 2:
        return numbers
    elif letters and len(letters) >= 2:
        return letters

    return ""


def validate_and_format_plate_with_confidence(results) -> tuple:
    """
    Returns (plate_string, max_confidence) from EasyOCR results.
    """
    letters, numbers, conf = _parse_ocr_results(results)
    total_len = len(letters) + len(numbers)
    if total_len < 2:
        return "", 0.0

    if letters and numbers:
        plate = f"{letters} {numbers}"
    elif numbers and len(numbers) >= 2:
        plate = numbers
    elif letters and len(letters) >= 2:
        plate = letters
    else:
        return "", 0.0

    return plate, conf


# ── LPR Scanner Class ─────────────────────────────────────────────────────────

class LPRScanner:
    """
    Service class to handle Optical Character Recognition on license plates.
    """

    def __init__(self):
        self.reader = None
        if EASYOCR_AVAILABLE:
            try:
                print("[LPR] Loading EasyOCR models (Arabic + English)...")
                self.reader = easyocr.Reader(['ar', 'en'], gpu=False)
                print("[LPR] EasyOCR ready ✓")
            except Exception as e:
                print(f"[LPR] Failed to init EasyOCR: {e}")

    def scan_image(self, image_path: str) -> tuple:
        """
        Scan a local image file.
        Returns: (translated_plate_text, confidence, crop_img)
        """
        if not self.reader:
            return "", 0.0, None
        if not os.path.exists(image_path):
            print(f"[LPR] File not found: {image_path}")
            return "", 0.0, None

        try:
            img = cv2.imread(image_path)
            if img is None:
                print(f"[LPR] Could not decode image: {image_path}")
                return "", 0.0, None
            return self.scan_frame(img)
        except Exception as e:
            print(f"[LPR] Scan error: {e}")
            return "", 0.0, None

    def scan_frame(self, frame) -> tuple:
        """
        Scan a CV2 frame directly (for live camera feed or API upload).
        Returns: (translated_plate_text, confidence, crop_img)
        """
        if not self.reader or frame is None:
            return "", 0.0, None

        try:
            plate_crops = detect_plate_candidates(frame)
            best_plate = ""
            best_conf = 0.0
            best_crop = None

            for crop, x, y, w, h in plate_crops:
                preprocessed_list = _preprocess_for_ocr(crop)

                for preprocessed in preprocessed_list:
                    try:
                        results = self.reader.readtext(preprocessed)
                        if not results:
                            continue

                        plate, conf = validate_and_format_plate_with_confidence(results)

                        if plate and conf > 0.45 and conf > best_conf:
                            best_plate = plate
                            best_conf = conf
                            best_crop = crop
                            print(f"[LPR] Candidate: '{plate}' ({conf:.2f}) from crop ({w}x{h})")

                    except Exception as ocr_e:
                        print(f"[LPR] OCR attempt failed: {ocr_e}")
                        continue

            if best_plate:
                print(f"[LPR] ✅ Best plate: '{best_plate}' ({best_conf:.2f})")
                return best_plate, best_conf, best_crop

            print("[LPR] No valid plate found in any candidate")
            return "", 0.0, None

        except Exception as e:
            print(f"[LPR] scan_frame error: {e}")
            import traceback
            traceback.print_exc()
            return "", 0.0, None
