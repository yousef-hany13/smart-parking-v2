#####canvas heatmap draw####



"""
gui/tabs/heatmap_tab.py — Heatmap Tab
======================================
عرض خريطة الحرارة لاستخدام كل slot في كل طابق.

Functions:
    build_tab(parent, app) -> tk.Frame
"""

import tkinter as tk
import random

from config import C, NUM_FLOORS, NUM_SLOTS, FLOOR_COLORS, HEAT_RAMP


# ══════════════════════════════════
#   BUILD
# ══════════════════════════════════

def build_tab(parent: tk.Frame, app) -> tk.Frame:
    f = tk.Frame(parent, bg=C["bg"])

    tk.Label(f, text="SLOT USAGE HEATMAP",
             font=(C["mono"], 9, "bold"),
             bg=C["bg"], fg=C["text2"]).pack(anchor="w", pady=(4, 10))

    # Canvas
    app.heatmap_canvas = tk.Canvas(f, bg=C["bg"],
                                   highlightthickness=0, height=320)
    app.heatmap_canvas.pack(fill="x", pady=(0, 10))

    # Legend
    leg = tk.Frame(f, bg=C["bg"])
    leg.pack(fill="x")
    tk.Label(leg, text="Cold (0)",
             font=(C["sans"], 8), bg=C["bg"], fg=C["text3"]).pack(side="left")
    for col in HEAT_RAMP:
        tk.Frame(leg, bg=col, width=22, height=12).pack(side="left", padx=1)
    tk.Label(leg, text="Hot",
             font=(C["sans"], 8), bg=C["bg"], fg=C["text3"]).pack(side="left", padx=4)

    # Buttons
    sb = tk.Frame(f, bg=C["bg"])
    sb.pack(fill="x", pady=(12, 0))
    app._btn(sb, "Simulate 50 Random Events",
             lambda: _simulate(app),
             C["info"], "#fff").pack(side="left", padx=(0, 8))
    app._btn(sb, "Reset Heatmap",
             lambda: _reset(app),
             C["bg3"], C["danger"]).pack(side="left")

    app.heat_info = tk.Label(f, text="",
                             font=(C["sans"], 9),
                             bg=C["bg"], fg=C["text2"])
    app.heat_info.pack(anchor="w", pady=(8, 0))

    # Register draw function on app
    app._heatmap_draw_fn = lambda: _draw(app)

    return f


# ══════════════════════════════════
#   DRAW
# ══════════════════════════════════

def _draw(app):
    c = app.heatmap_canvas
    c.delete("all")
    c.update_idletasks()

    W       = c.winfo_width() or 800
    cell_w  = (W - 80) // NUM_SLOTS
    cell_h  = 70
    pad_x   = 60
    pad_y   = 30

    data = app.db.get_heatmap()
    mx   = max(
        (data[f][s] for f in range(1, NUM_FLOORS + 1) for s in range(1, NUM_SLOTS + 1)),
        default=1,
    ) or 1

    for fi, floor in enumerate(range(1, NUM_FLOORS + 1)):
        y = pad_y + fi * (cell_h + 14)
        c.create_text(pad_x - 10, y + cell_h // 2,
                      text=f"F{floor}", anchor="e",
                      font=(C["mono"], 9, "bold"),
                      fill=FLOOR_COLORS[floor])
        for si, slot in enumerate(range(1, NUM_SLOTS + 1)):
            x   = pad_x + si * (cell_w + 4)
            cnt = data[floor][slot]
            idx = min(int((cnt / mx) * 9), 9)
            color = HEAT_RAMP[idx]
            c.create_rectangle(x, y, x + cell_w, y + cell_h,
                                fill=color, outline=C["border"], width=1)
            txt_col = "#ffffff" if idx >= 4 else C["text3"]
            c.create_text(x + cell_w // 2, y + cell_h // 2 - 8,
                          text=str(cnt),
                          font=(C["mono"], 14, "bold"), fill=txt_col)
            c.create_text(x + cell_w // 2, y + cell_h // 2 + 14,
                          text=f"S{slot}",
                          font=(C["mono"], 8), fill=txt_col)

    # Column headers
    for si, slot in enumerate(range(1, NUM_SLOTS + 1)):
        x = pad_x + si * (cell_w + 4) + cell_w // 2
        c.create_text(x, 12, text=f"Slot {slot}",
                      font=(C["mono"], 8), fill=C["text3"])

    # Info label
    best_f, best_s = max(
        ((f, s) for f in range(1, NUM_FLOORS + 1) for s in range(1, NUM_SLOTS + 1)),
        key=lambda fs: data[fs[0]][fs[1]],
        default=(1, 1),
    )
    best_cnt   = data[best_f][best_s]
    total_heat = sum(data[f][s] for f in range(1, 4) for s in range(1, 7))
    if best_cnt > 0:
        app.heat_info.configure(
            text=f"Most used: Floor {best_f} Slot {best_s} ({best_cnt} entries)   Total: {total_heat}")


# ══════════════════════════════════
#   ACTIONS
# ══════════════════════════════════

def _simulate(app):
    for _ in range(50):
        fl = random.randint(1, NUM_FLOORS)
        sl = random.randint(1, NUM_SLOTS)
        if random.random() < 0.35:
            fl, sl = 1, random.randint(1, 2)
        app.db.increment_heatmap(fl, sl)
        app.usage_count[fl][sl] += 1
        app.total_entries += 1
    _draw(app)
    app._log("Simulated 50 heatmap events", "INFO")


def _reset(app):
    from collections import defaultdict
    app.db.reset_heatmap()
    app.usage_count = defaultdict(lambda: defaultdict(int))
    _draw(app)
    app._log("Heatmap reset", "INFO")