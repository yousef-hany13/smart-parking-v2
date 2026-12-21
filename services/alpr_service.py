import cv2
import threading
import time
import queue
import easyocr
import numpy as np
from services.lpr_service import validate_and_format_plate

class ALPRService:
    """
    Service for Automatic License Plate Recognition using a real camera.
    Uses OpenCV for image capture and EasyOCR logic.
    Refactored to use Producer-Consumer architecture for robust RTSP streaming.
    """
    def __init__(self, camera_index=0):
        self.camera_index = camera_index
        self.running = False
        self.last_detected_plate = None
        self.last_detection_time = 0
        self.current_frame = None
        
        # Frame queue (maxsize=2) to hold only the most recent frames
        # We discard old frames if OCR is too slow, preventing stream lag
        self.frame_queue = queue.Queue(maxsize=2)
        
        # Initialize EasyOCR Reader
        try:
            self.reader = easyocr.Reader(['ar', 'en']) 
            self.ocr_available = True
        except Exception:
            self.ocr_available = False

    def scan_frame(self, frame):
        """Scan a frame and extract a validated plate."""
        if not self.ocr_available or frame is None: return None
        try:
            gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
            results = self.reader.readtext(gray)
            plate_text = validate_and_format_plate(results)
            if plate_text:
                self.last_detected_plate = plate_text
                return plate_text
        except Exception as e:
            print(f"OCR Scan Error: {e}")
        return None

    def capture_and_read(self):
        """Capture one frame and try OCR once (Synchronous fallback)."""
        if self.camera_index is None: return None
        cap = cv2.VideoCapture(self.camera_index)
        if not cap.isOpened(): return None
        ret, frame = cap.read()
        cap.release()
        if not ret: return None
        return self.scan_frame(frame)

    def start_auto_scan(self, callback_fn):
        """Background thread monitoring the feed."""
        if self.running: return
        self.running = True
        
        # Thread 1: Producer (Grabs frames from RTSP as fast as possible to keep buffer clean)
        def _frame_producer():
            if self.camera_index is None or "localhost:0" in str(self.camera_index):
                return
                
            cap = cv2.VideoCapture(self.camera_index)
            # Minimize internal OpenCV buffer for lowest latency
            cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
            
            while self.running:
                if not cap.isOpened():
                    time.sleep(5)
                    cap.open(self.camera_index)
                    continue
                
                ret, frame = cap.read()
                if not ret:
                    time.sleep(2)
                    cap.open(self.camera_index)
                    continue
                    
                self.current_frame = frame
                
                # Push to queue, overwrite oldest if full
                if self.frame_queue.full():
                    try: self.frame_queue.get_nowait()
                    except queue.Empty: pass
                self.frame_queue.put(frame)
                
            cap.release()

        # Thread 2: Consumer (Processes frames through OCR without blocking camera stream)
        def _ocr_consumer():
            while self.running:
                try:
                    frame = self.frame_queue.get(timeout=1.0)
                except queue.Empty:
                    continue
                
                now = time.time()
                # Run OCR at most once every 3 seconds to save CPU for now (Phase 1)
                # This will be replaced by YOLO activation zones in Phase 2
                if self.ocr_available and (now - self.last_detection_time > 3.0):
                    plate_text = self.scan_frame(frame)
                    
                    if plate_text:
                        # Prevent duplicate reads within 15 seconds
                        if plate_text != self.last_detected_plate or (now - self.last_detection_time > 15.0):
                            self.last_detected_plate = plate_text
                            self.last_detection_time = now
                            callback_fn(plate_text)
                            
        # Start both threads
        threading.Thread(target=_frame_producer, daemon=True, name="RTSP_Producer").start()
        threading.Thread(target=_ocr_consumer, daemon=True, name="OCR_Consumer").start()

    def stop(self):
        self.running = False
