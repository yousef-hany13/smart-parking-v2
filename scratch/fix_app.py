with open("c:/Users/youse/OneDrive/Desktop/v1/gui/app.py", "r", encoding="utf-8") as f:
    lines = f.readlines()

# Part 1: up to line 607 (0-indexed: 0 to 607, so first 607 lines)
part1 = lines[:607]

# Part 2: the correct methods we need to put back
inserted_code = """        elif name == "reports"   and self._reports_refresh_fn:
            self.root.after(50, self._reports_refresh_fn)
        elif name == "b2b"       and self._b2b_refresh_fn:
            self.root.after(50, self._b2b_refresh_fn)
        elif name == "ev"        and self._ev_refresh_fn:
            self.root.after(50, self._ev_refresh_fn)
        elif name == "valet"     and self._valet_refresh_fn:
            self.root.after(50, self._valet_refresh_fn)
        elif name == "customers" and self._customers_refresh_fn:
            self.root.after(50, self._customers_refresh_fn)
        elif name == "maintenance" and self._maintenance_refresh_fn:
            self.root.after(50, self._maintenance_refresh_fn)
        elif name == "map"         and self._map_refresh_fn:
            self.root.after(50, self._map_refresh_fn)
        elif name == "multi"     and self._multi_parking_refresh_fn:
            self.root.after(50, self._multi_parking_refresh_fn)

    def _toggle_theme(self):
        self.current_theme = "light" if self.current_theme == "dark" else "dark"
        switch_theme(self.current_theme)
        
        # Save current tab
        last_tab = self.current_tab
        
        # Destroy and Rebuild UI
        self.main_container.destroy()
        self.root.configure(bg=C["bg"])
        self._build_ui()
        self._switch_tab(last_tab)
        self._refresh()

    def _do_search(self):
        plate = self.search_var.get().strip().upper()
        if not plate: return
        
        found = False
        for f in range(1, NUM_FLOORS + 1):
            for s in range(1, NUM_SLOTS + 1):
                if self.building[f][s]["plate"] == plate:
                    found = True
                    self._switch_tab("map") # or "parking"
                    # Highlight logic for Map
                    self.map_floor_var.set(f)
                    self._map_refresh_fn()
                    # Add a highlight circle on canvas
                    # (In a real app, we'd pass coords)
                    messagebox.showinfo("Search", f"Vehicle {plate} found at Floor {f}, Slot {s}")
                    break
            if found: break
            
        if not found:
            messagebox.showwarning("Search", f"Vehicle {plate} not found in the lot.")
        self.search_var.set("")

    # ══════════════════════════════════════════════════════════════════════════
    #   SENSOR / IOT CALLBACK
    # ══════════════════════════════════════════════════════════════════════════

    def _sensor_callback(self, event_type, data):
        self.root.after(0, self._handle_sensor_event, event_type, data)

    def _handle_sensor_event(self, event_type, data):
        if event_type == "serial_status":
            if data.get("connected"):
                self._log(f"Arduino connected on {data['port']}", "OK")
                self.conn_serial_lbl.configure(
                    text=f"Serial: {data['port']}", fg=C["success"])
            else:
                self._log(f"Serial error: {data.get('error','?')}", "ERR")
                self.conn_serial_lbl.configure(
                    text="Serial: disconnected", fg=C["danger"])

        elif event_type == "mqtt_status":
            if data.get("connected"):
                self._log(f"MQTT connected: {data['broker']}", "OK")
                self.conn_mqtt_lbl.configure(
                    text=f"MQTT: {data['broker']}", fg=C["success"])
            else:
                self.conn_mqtt_lbl.configure(
                    text="MQTT: disconnected", fg=C["danger"])

        elif event_type == "sensor":
            slot  = data.get("slot")
            state = data.get("state", "").upper()
            if slot in self.sensor_status_display:
                self.sensor_status_display[slot] = state
                self._log(f"[SENSOR] Spot {slot} status: {state}", "INFO")

"""

# Part 3: from line 698 onwards (0-indexed: 698 to end)
part3 = lines[698:]

# Combine them all
new_content = "".join(part1) + inserted_code + "\n\n" + "".join(part3)

with open("c:/Users/youse/OneDrive/Desktop/v1/gui/app.py", "w", encoding="utf-8") as f:
    f.write(new_content)

print("Spliced successfully!")
