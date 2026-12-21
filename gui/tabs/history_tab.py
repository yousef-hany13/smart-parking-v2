"""
gui/tabs/history_tab.py — History Tab
======================================
عرض كل الجلسات من DB مع فلترة بالـ plate / التاريخ.

Functions:
    build_tab(parent, app) -> tk.Frame
"""

import tkinter as tk
from tkinter import ttk, messagebox
import os

from config import C, DB_PATH
from billing import generate_db_history_excel


# ══════════════════════════════════
#   BUILD
# ══════════════════════════════════

def build_tab(parent: tk.Frame, app) -> tk.Frame:
    f = tk.Frame(parent, bg=C["bg"])

    tk.Label(f, text="DATABASE HISTORY - All Sessions",
             font=(C["mono"], 9, "bold"),
             bg=C["bg"], fg=C["text2"]).pack(anchor="w", pady=(4, 6))

    _build_filter_row(f, app)
    _build_action_row(f, app)
    _build_tree(f, app)

    app.hist_summary = tk.Label(f, text="",
                                font=(C["mono"], 8),
                                bg=C["bg"], fg=C["text3"])
    app.hist_summary.pack(anchor="w", pady=(6, 0))

    # Register refresh function
    app._history_refresh_fn = lambda: _refresh(app)

    return f


# ══════════════════════════════════
#   FILTER ROW
# ══════════════════════════════════

def _build_filter_row(parent, app):
    frow = tk.Frame(parent, bg=C["bg"])
    frow.pack(fill="x", pady=(0, 6))

    tk.Label(frow, text="Filter plate:",
             font=(C["sans"], 9), bg=C["bg"], fg=C["text2"]).pack(side="left")
    app.hist_plate_filter = tk.StringVar()
    tk.Entry(frow, textvariable=app.hist_plate_filter,
             font=(C["mono"], 10), bg=C["bg3"], fg=C["text"],
             insertbackground=C["text"], relief="flat", width=14
             ).pack(side="left", padx=6, ipady=3)

    tk.Label(frow, text="From:",
             font=(C["sans"], 9), bg=C["bg"], fg=C["text2"]).pack(side="left")
    app.hist_from = tk.StringVar()
    tk.Entry(frow, textvariable=app.hist_from,
             font=(C["mono"], 10), bg=C["bg3"], fg=C["text"],
             insertbackground=C["text"], relief="flat", width=12
             ).pack(side="left", padx=4, ipady=3)

    tk.Label(frow, text="To:",
             font=(C["sans"], 9), bg=C["bg"], fg=C["text2"]).pack(side="left")
    app.hist_to = tk.StringVar()
    tk.Entry(frow, textvariable=app.hist_to,
             font=(C["mono"], 10), bg=C["bg3"], fg=C["text"],
             insertbackground=C["text"], relief="flat", width=12
             ).pack(side="left", padx=4, ipady=3)

    app._btn(frow, "Search",
             lambda: _refresh(app),
             C["info"], "#fff").pack(side="left", padx=(6, 0))
    app._btn(frow, "Clear filters",
             lambda: _clear_filters(app),
             C["bg3"], C["text3"]).pack(side="left", padx=4)


# ══════════════════════════════════
#   ACTION ROW
# ══════════════════════════════════

def _build_action_row(parent, app):
    br = tk.Frame(parent, bg=C["bg"])
    br.pack(fill="x", pady=(0, 6))

    app._btn(br, "Refresh All",
             lambda: _refresh(app),
             C["info"], "#fff").pack(side="left", padx=(0, 8))
    app._btn(br, "Export to Excel",
             lambda: _export_excel(app),
             C["warning"], "#fff").pack(side="left", padx=(0, 8))
    app._btn(br, "Clear All Sessions",
             lambda: _clear_sessions(app),
             C["bg3"], C["danger"]).pack(side="left")


# ══════════════════════════════════
#   TREEVIEW
# ══════════════════════════════════

def _build_tree(parent, app):
    # Style (only needs to be set once globally but safe to repeat)
    style = ttk.Style()
    style.theme_use("clam")
    style.configure("Dark.Treeview",
                    background=C["bg2"], foreground=C["text"],
                    fieldbackground=C["bg2"], rowheight=24,
                    font=(C["mono"], 8))
    style.configure("Dark.Treeview.Heading",
                    background=C["bg3"], foreground=C["text2"],
                    font=(C["mono"], 8, "bold"))
    style.map("Dark.Treeview",
              background=[("selected", C["border"])],
              foreground=[("selected", C["text"])])

    cols = ("ID", "Plate", "Floor", "Slot", "Entry Time", "Exit Time", "Fee (EGP)", "VIP")
    tree_frame = tk.Frame(parent, bg=C["bg"])
    tree_frame.pack(fill="both", expand=True)

    app.hist_tree = ttk.Treeview(tree_frame, columns=cols,
                                  show="headings", style="Dark.Treeview")
    for col, w in zip(cols, [40, 90, 55, 45, 145, 145, 90, 45]):
        app.hist_tree.heading(col, text=col)
        app.hist_tree.column(col, width=w, anchor="center")

    vsb = ttk.Scrollbar(tree_frame, orient="vertical",
                        command=app.hist_tree.yview)
    app.hist_tree.configure(yscrollcommand=vsb.set)
    vsb.pack(side="right", fill="y")
    app.hist_tree.pack(fill="both", expand=True)


# ══════════════════════════════════
#   ACTIONS
# ══════════════════════════════════

def _refresh(app):
    for row in app.hist_tree.get_children():
        app.hist_tree.delete(row)

    plate_f = app.hist_plate_filter.get().strip().upper() or None
    from_d  = app.hist_from.get().strip() or None
    to_d    = app.hist_to.get().strip() or None

    with app.db._lock:
        cur    = app.db.conn.cursor()
        # عرض كل الجلسات — المكتملة والداخلين حاليًا
        query  = ("SELECT rowid AS id,plate,floor,slot,entry_time,exit_time,fee,is_vip "
                  "FROM sessions WHERE 1=1")
        params = []
        if plate_f:
            query += " AND plate LIKE ?"; params.append(f"%{plate_f}%")
        if from_d:
            query += " AND date(entry_time) >= ?"; params.append(from_d)
        if to_d:
            query += " AND date(entry_time) <= ?"; params.append(to_d)
        query += " ORDER BY rowid DESC LIMIT 200"
        cur.execute(query, params)
        rows = cur.fetchall()

    for r in rows:
        # لون مختلف للسيارات اللي جوه لسه
        still_inside = r["exit_time"] is None
        tags = ()
        if r["is_vip"]:
            tags = ("vip",)
        elif still_inside:
            tags = ("inside",)

        app.hist_tree.insert("", "end", values=(
            r["id"], r["plate"], r["floor"], r["slot"],
            r["entry_time"],
            r["exit_time"] if r["exit_time"] else "⏳ Inside",
            f"{r['fee']:.2f}" if r["fee"] else ("—" if still_inside else "0.00"),
            "VIP" if r["is_vip"] else "",
        ), tags=tags)

    # إضافة ألوان للـ tags
    app.hist_tree.tag_configure("vip",    background=C["vip_bg"], foreground=C["vip_fg"])
    app.hist_tree.tag_configure("inside", foreground=C["warning"])

    stats = app.db.get_stats()
    currently_inside = sum(1 for r in rows if r["exit_time"] is None)
    app.hist_summary.configure(
        text=f"Showing {len(rows)} records  ({currently_inside} currently inside)   |   "
             f"Total entries: {stats['total_entries']}   "
             f"Exits: {stats['total_exits']}   "
             f"Avg: {stats['avg_duration']} min   "
             f"Revenue: {stats['revenue']} EGP")

    if os.path.exists(DB_PATH):
        app.db_lbl.configure(
            text=f"DB: {DB_PATH}  ({os.path.getsize(DB_PATH):,} bytes)")


def _clear_filters(app):
    app.hist_plate_filter.set("")
    app.hist_from.set("")
    app.hist_to.set("")
    _refresh(app)


def _clear_sessions(app):
    if messagebox.askyesno("Confirm", "Delete all session records from DB?"):
        with app.db._lock:
            app.db.conn.execute("DELETE FROM sessions")
            app.db.conn.commit()
        _refresh(app)
        app._log("All sessions cleared from DB", "INFO")

def _export_excel(app):
    plate_f = app.hist_plate_filter.get().strip().upper() or None
    from_d  = app.hist_from.get().strip() or None
    to_d    = app.hist_to.get().strip() or None
    
    # We use get_sessions_filtered which gets exactly what is on the screen for completed sessions,
    # or we can just fetch all depending on filters. For simplicity, we fetch all filtered
    with app.db._lock:
        cur    = app.db.conn.cursor()
        query  = ("SELECT rowid AS id,plate,floor,slot,entry_time,exit_time,fee,is_vip "
                  "FROM sessions WHERE 1=1")
        params = []
        if plate_f:
            query += " AND plate LIKE ?"; params.append(f"%{plate_f}%")
        if from_d:
            query += " AND date(entry_time) >= ?"; params.append(from_d)
        if to_d:
            query += " AND date(entry_time) <= ?"; params.append(to_d)
        query += " ORDER BY rowid DESC"
        cur.execute(query, params)
        rows = [dict(r) for r in cur.fetchall()]
        
    if not rows:
        messagebox.showinfo("Empty", "No data to export.")
        return
        
    path = generate_db_history_excel(rows)
    if path:
        app._log(f"DB History Excel saved: {path}", "OK")
        messagebox.showinfo("Exported", f"Excel saved to:\n{os.path.abspath(path)}")
    else:
        messagebox.showwarning("Missing Library", "openpyxl not installed.")