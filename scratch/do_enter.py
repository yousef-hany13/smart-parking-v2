942:     def do_enter(self, plate=None, manual=True):
943:         """إدخال سيارة — لو plate=None يأخذ من plate_var أو يختار عشوائي."""
944:         import json
945:         import os
946:         log_file = "parking_events.json"
947: 
948:         if not plate:
949:             plate = getattr(self, "plate_var", tk.StringVar()).get().strip().upper()
950:         if not plate:
951:             plate = random.choice(SAMPLE_PLATES)
952:         if hasattr(self, "plate_var"):
953:             self.plate_var.set("")
954: 
955:         # 🛡️ VALIDATION: Reject noise/garbage
956:         plate = plate.strip().upper()
957:         if len(plate) < 2:
958:             self._log(f"LPR Noise Filtered: '{plate}' is too short", "INFO")
959:             return
960: 
961:         # 🔒 QR / Booking Gate Check
962:         if self.require_qr and plate not in VIP_PLATES:
963:             if not self.db.has_confirmed_booking(plate):
964:                 msg = (
965:                     f"Entry DENIED for {plate}!\n\n"
966:                     "This facility requires a confirmed booking or QR ticket.\n"
967:                     "Please scan your QR ticket or make a reservation first."
968:                 )
969:                 self._log(f"🔒 GATE DENIED: {plate} — no confirmed booking", "ERR")
970:                 self.voice.speak(f"Entry denied for plate {plate}")
971:                 self.root.after(0, lambda: messagebox.showwarning("🔒 Entry Denied", msg))
972:                 return
973: 
974:         # Check if already parked (Database check is safer)
975:         if self.db.get_open_session(plate):
976:             self._log(f"Plate {plate} is already inside.", "INFO")
977:             return
978: 
979:         # NEW CUSTOMER CHECK & AUTO-REGISTRATION
980:         customer = self.db.get_customer(plate)
981:         if not customer:
982:             self._log(f"📝 Auto-registering new customer: {plate}", "INFO")
983:             self.db.register_customer(plate, "New Customer", "")
984:             customer = self.db.get_customer(plate)
985: 
986:         # REGISTERED CUSTOMER ENTRY
987:         ok, floor, slot, msg = building_enter(
988:             self.building, plate, getattr(self, "elevator_floor", 1))
989:         tag = "VIP" if (ok and plate in VIP_PLATES) else ("OK" if ok else "ERR")
990:         self._log(msg, tag)
991: 
992:         if ok:
993:             vtype = "car"  # Default vehicle type since we removed the popup
994:             is_vip = 1 if plate in VIP_PLATES else 0
995:             session_id = self.db.log_entry(plate, floor, slot, is_vip=is_vip, vtype=vtype)
996:             
997:             # --- JSON LOGGING ---
998:             event = {
999:                 "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
1000:                 "action": "Entry",
1001:                 "plate": plate,
1002:                 "floor": floor,
1003:                 "slot": slot,
1004:                 "manual": manual
1005:             }
1006:             try:
1007:                 events = []
1008:                 if os.path.exists(log_file):
1009:                     with open(log_file, "r") as f:
1010:                         events = json.load(f)
1011:                 events.append(event)
1012:                 if len(events) > 1000: events = events[-1000:]
1013:                 with open(log_file, "w") as f:
1014:                     json.dump(events, f, indent=2)
1015:             except: pass
1016: 
1017:             self.db.increment_heatmap(floor, slot)
1018:             self.usage_count[floor][slot] += 1
1019:             self.total_entries += 1
1020:             self.elevator_floor = floor
1021:             if hasattr(self, "elev_var"): self.elev_var.set(floor)
1022:             if hasattr(self, "elevator_lbl"): self.elevator_lbl.configure(text=f"Floor {floor}")
1023:             self._check_alerts()
1024:             
1025:             # Update cache
1026:             self.building[floor][slot]["vehicle_type"] = vtype
1027:             
1028:             # Prepare customer data for notifications
1029:             customer_dict = dict(customer) if customer else {}
1030:             
1031:             # 📱 QR / Location Popup (Always show for guidance)
1032:             is_new = (not customer or customer_dict.get("name") == "New Customer" or not customer_dict.get("phone"))
1033:             
1034:             if getattr(self, "qr_manager", None) and self.qr_manager.enabled:
1035:                 entry_t = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
1036:                 # If new, QR manager handles registration; if registered, it shows welcome/location
1037:                 self.root.after(300, lambda: self.qr_manager.show_qr_popup(
1038:                     self.root, plate, session_id, floor, slot, entry_t, is_new=is_new
1039:                 ))
1040:             
1041:             # WhatsApp Notification (Always send if phone exists)
1042:             if hasattr(self, "whatsapp") and self.whatsapp.enabled:
1043:                 phone = customer_dict.get("phone")
1044:                 if phone:
1045:                     entry_t = datetime.now().strftime("%I:%M %p")
1046:                     wa_msg = (
1047:                         f"Welcome to Smart Parking! 🅿️\n\n"
1048:                         f"🚗 Plate: {plate}\n"
1049:                         f"📍 Spot: S{slot} (Floor {floor})\n"
1050:                         f"⏰ Entry: {entry_t}\n\n"
1051:                         f"Enjoy your stay!"
1052:                     )
1053:                     import threading
1054:                     threading.Thread(target=self.whatsapp.send, args=(wa_msg, phone), daemon=True).start()
1055:             
1056:             # 🔊 Smart Voice Welcome
1057:             if plate in VIP_PLATES:
1058:                 self.voice.welcome_vip(plate, floor, slot)
1059:             else:
1060:                 self.voice.welcome_car(plate, floor, slot, vtype)
1061:             self._log(f"💡 AI Suggestion: Floor {floor} Slot {slot} is best for your {vtype}!", "INFO")
1062:             
1063:             # 🚪 Hardware Gate Trigger (Backgrounded to prevent UI freeze)
1064:             def _trigger_gates():
1065:                 try:
1066:                     self.serial_listener.send_command("GATE_ENTRY_OPEN")
1067:                     self.mqtt_listener.send_command("smart_parking/gates", "ENTRY_OPEN")
1068:                 except: pass
1069:             threading.Thread(target=_trigger_gates, daemon=True).start()
1070:             
