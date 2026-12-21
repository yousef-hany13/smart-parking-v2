import tkinter as tk
from config import C, NUM_FLOORS, NUM_SLOTS

def build_tab(parent, app):
    f = tk.Frame(parent, bg=C["bg"])
    
    tk.Label(f, text="LIVE 2D FLOOR PLAN", font=(C["mono"], 12, "bold"), 
             bg=C["bg"], fg=C["text2"]).pack(pady=10)
    
    # Floor selector
    sel_frame = tk.Frame(f, bg=C["bg"])
    sel_frame.pack(pady=5)
    
    app.map_floor_var = tk.IntVar(value=1)
    for i in range(1, NUM_FLOORS + 1):
        tk.Radiobutton(sel_frame, text=f"Floor {i}", variable=app.map_floor_var, 
                       value=i, command=lambda: _draw_map(app),
                       bg=C["bg"], fg=C["text2"], selectcolor=C["bg3"],
                       activebackground=C["bg"]).pack(side="left", padx=10)

    # Canvas
    app.map_canvas = tk.Canvas(f, bg="#1a1a1a", highlightthickness=2, 
                               highlightbackground=C["border"])
    app.map_canvas.pack(fill="both", expand=True, padx=20, pady=20)
    
    # Register refresh
    app._map_refresh_fn = lambda: _draw_map(app)
    
    return f

def _draw_map(app):
    c = app.map_canvas
    c.delete("all")
    c.update_idletasks()
    
    W = c.winfo_width() or 800
    H = c.winfo_height() or 500
    
    floor = app.map_floor_var.get()
    slots = app.building[floor]
    
    # Draw floor boundary
    c.create_rectangle(50, 50, W-50, H-50, outline=C["border"], width=2)
    
    # Draw road in middle
    c.create_rectangle(150, 50, W-150, H-50, fill="#2a2a2a", outline="")
    
    # Draw slots on both sides
    slot_w = 80
    slot_h = 120
    
    for i in range(1, NUM_SLOTS + 1):
        # Top row (slots 1-3)
        if i <= 3:
            x = 180 + (i-1) * (slot_w + 50)
            y = 60
            _draw_slot(c, x, y, slot_w, slot_h, i, slots[i], app)
        # Bottom row (slots 4-6)
        else:
            x = 180 + (i-4) * (slot_w + 50)
            y = H - 60 - slot_h
            _draw_slot(c, x, y, slot_w, slot_h, i, slots[i], app)

def _draw_slot(canvas, x, y, w, h, num, data, app):
    is_occ = data["status"] == "OCCUPIED"
    bg = C["danger"] if is_occ else C["success"]
    
    # Draw slot lines
    canvas.create_rectangle(x, y, x+w, y+h, outline="#444", width=1)
    
    if is_occ:
        # Draw car icon/box
        canvas.create_rectangle(x+10, y+20, x+w-10, y+h-20, fill=bg, outline="#fff", width=1)
        canvas.create_text(x+w/2, y+h/2, text=data["plate"], fill="#fff", font=("Arial", 8, "bold"))
        # Add a small "VIP" tag if applicable
        # (Assuming we have is_vip in building data or we fetch it)
    else:
        canvas.create_text(x+w/2, y+h/2, text=f"S{num}", fill="#666", font=("Arial", 10))
    
    # Bind click
    # canvas.tag_bind(...) - for now just visual
