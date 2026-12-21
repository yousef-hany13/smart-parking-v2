with open("c:/Users/youse/OneDrive/Desktop/v1/api_server.py", "r", encoding="utf-8") as f:
    content = f.read()

# Add LAST_SEEN_PLATES dictionary initialization before handle_esp32_cam
marker_init = "db = ParkingDB()\nengine = DynamicPricingEngine()\nlpr_scanner = LPRScanner()"
replacement_init = "db = ParkingDB()\nengine = DynamicPricingEngine()\nlpr_scanner = LPRScanner()\nLAST_SEEN_PLATES = {}"

content = content.replace(marker_init, replacement_init)

# Now let's locate and patch the body of handle_esp32_cam
target_lpr = """        # Process with LPR
        plate_text = lpr_scanner.scan_frame(img)
        
        if not plate_text:
            return jsonify({"status": "fail", "open_gate": False, "message": "No valid plate"}), 200

        print(f"✅ {action} Detected: '{plate_text}'")"""

replacement_lpr = """        # Process with LPR
        res = lpr_scanner.scan_frame(img)
        if isinstance(res, tuple):
            plate_text, confidence, crop_img = res
        else:
            plate_text, confidence, crop_img = res, 0.90, None
            
        if not plate_text:
            return jsonify({"status": "fail", "open_gate": False, "message": "No valid plate"}), 200

        # Anti-Flicker Debounce check (10 seconds)
        import time
        now = time.time()
        last_seen = LAST_SEEN_PLATES.get(plate_text, 0)
        if now - last_seen < 10:
            print(f"[Debounce] Duplicate read ignored for plate: {plate_text}")
            return jsonify({"status": "success", "open_gate": False, "message": "Duplicate reading ignored (debounce)"}), 200
        LAST_SEEN_PLATES[plate_text] = now

        # Save crop image
        crop_path = ""
        if crop_img is not None:
            crop_filename = f"{save_dir}/crop_{action}_{plate_text}_{timestamp}.jpg"
            cv2.imwrite(crop_filename, crop_img)
            crop_path = crop_filename

        print(f"✅ {action} Detected: '{plate_text}' (Confidence: {confidence:.2f})")"""

content = content.replace(target_lpr, replacement_lpr)

# Update socketio.emit('esp32_activity', ...)
target_emit = "socketio.emit('esp32_activity', {\"action\": action, \"ip\": req.remote_addr})"
replacement_emit = 'socketio.emit(\'esp32_activity\', {"action": action, "ip": req.remote_addr, "plate": plate_text, "confidence": float(confidence), "crop_path": crop_path})'

content = content.replace(target_emit, replacement_emit)

# Update socketio.emit('occupancy_update', ...) for Entry
target_entry_occ = """                    # Broadcast occupancy update
                    socketio.emit('occupancy_update', {
                        "event": "entry",
                        "plate": plate_text,
                        "floor": floor,
                        "slot": slot,
                        "manual": False,
                        "session_id": session_id
                    })"""

replacement_entry_occ = """                    # Broadcast occupancy update
                    socketio.emit('occupancy_update', {
                        "event": "entry",
                        "plate": plate_text,
                        "floor": floor,
                        "slot": slot,
                        "manual": False,
                        "session_id": session_id,
                        "confidence": float(confidence),
                        "crop_path": crop_path
                    })"""

content = content.replace(target_entry_occ, replacement_entry_occ)

# Update socketio.emit('occupancy_update', ...) for Exit
target_exit_occ = """                # Broadcast occupancy update
                socketio.emit('occupancy_update', {
                    "event": "exit",
                    "plate": plate_text,
                    "floor": floor,
                    "slot": slot,
                    "fee": fee,
                    "duration_m": duration_m,
                    "tier": tier
                })"""

replacement_exit_occ = """                # Broadcast occupancy update
                socketio.emit('occupancy_update', {
                    "event": "exit",
                    "plate": plate_text,
                    "floor": floor,
                    "slot": slot,
                    "fee": fee,
                    "duration_m": duration_m,
                    "tier": tier,
                    "confidence": float(confidence),
                    "crop_path": crop_path
                })"""

content = content.replace(target_exit_occ, replacement_exit_occ)

with open("c:/Users/youse/OneDrive/Desktop/v1/api_server.py", "w", encoding="utf-8") as f:
    f.write(content)

print("api_server.py patched successfully!")
