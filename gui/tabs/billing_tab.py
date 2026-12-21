###########receipts, treeview####



"""
gui/tabs/billing_tab.py — Billing Tab
======================================
فواتير PDF + تقرير يومي + Export Excel + عرض الجلسات.

Functions:
    build_tab(parent, app) -> tk.Frame
"""

import tkinter as tk
from tkinter import ttk, messagebox
import os
from datetime import datetime

from config import C, REPORTLAB_AVAILABLE, OPENPYXL_AVAILABLE
from billing import BillingManager


# ══════════════════════════════════
#   BUILD
# ══════════════════════════════════

def build_tab(parent: tk.Frame, app) -> tk.Frame:
    f = tk.Frame(parent, bg=C["bg"])

    tk.Label(f, text="BILLING & RECEIPTS",
             font=(C["mono"], 9, "bold"),
             bg=C["bg"], fg=C["text2"]).pack(anchor="w", pady=(4, 10))

    top = tk.Frame(f, bg=C["bg"])
    top.pack(fill="x", pady=(0, 8))
    top.columnconfigure(0, weight=1)
    top.columnconfigure(1, weight=1)

    _build_controls(top, app)
    _build_daily_summary(top, app)
    _build_filter_row(f, app)
    _build_sessions_tree(f, app)
    _build_batch_checkout(f, app)     # ← NEW
    _build_payment_section(f, app)    # ← NEW PAYMENT

    # Status label
    app.bill_status = tk.Label(f, text="",
                               font=(C["mono"], 8),
                               bg=C["bg"], fg=C["text3"])
    app.bill_status.pack(anchor="w", pady=(4, 0))

    # Register summary load function
    app._billing_summary_fn = lambda: _load_summary(app)

    _load_summary(app)
    return f


# ══════════════════════════════════
#   CONTROLS (left)
# ══════════════════════════════════

def _build_controls(parent, app):
    lf = tk.Frame(parent, bg=C["bg2"],
                  highlightbackground=C["border"], highlightthickness=1)
    lf.grid(row=0, column=0, sticky="nsew", padx=(0, 6))

    tk.Label(lf, text="GENERATE DOCUMENTS",
             font=(C["mono"], 8, "bold"),
             bg=C["bg2"], fg=C["text2"]).pack(anchor="w", padx=12, pady=(10, 6))

    app.bill_vars = {}
    for lbl, key, default in [
        ("Plate Number:",      "bill_plate", ""),
        ("Fee / Hour (EGP):", "bill_rate",  str(BillingManager.FEE_PER_HOUR)),
    ]:
        row = tk.Frame(lf, bg=C["bg2"])
        row.pack(fill="x", padx=12, pady=(0, 4))
        tk.Label(row, text=lbl, font=(C["sans"], 9),
                 bg=C["bg2"], fg=C["text2"],
                 width=18, anchor="w").pack(side="left")
        v = tk.StringVar(value=default)
        app.bill_vars[key] = v
        tk.Entry(row, textvariable=v,
                 font=(C["mono"], 10), bg=C["bg3"], fg=C["text"],
                 insertbackground=C["text"], relief="flat", width=14
                 ).pack(side="left", ipady=3)

    br = tk.Frame(lf, bg=C["bg2"])
    br.pack(fill="x", padx=12, pady=(6, 10))
    app._btn(br, "Generate PDF Receipt",
             lambda: _generate_receipt(app),
             C["info"], "#fff").pack(fill="x", pady=(0, 5))
    app._btn(br, "Generate Daily Report PDF",
             lambda: _generate_daily_report(app),
             C["success"], "#fff").pack(fill="x", pady=(0, 5))
    app._btn(br, "Export to Excel (.xlsx)",
             lambda: _export_excel(app),
             C["warning"], "#fff").pack(fill="x")

    pdf_note = "reportlab: OK" if REPORTLAB_AVAILABLE else "pip install reportlab"
    xls_note = "openpyxl: OK" if OPENPYXL_AVAILABLE else "pip install openpyxl"
    tk.Label(lf, text=f"{pdf_note}   |   {xls_note}",
             font=(C["mono"], 7), bg=C["bg2"],
             fg=C["success"] if (REPORTLAB_AVAILABLE and OPENPYXL_AVAILABLE) else C["danger"]
             ).pack(anchor="w", padx=12, pady=(0, 8))


# ══════════════════════════════════
#   DAILY SUMMARY (right)
# ══════════════════════════════════

def _build_daily_summary(parent, app):
    rf = tk.Frame(parent, bg=C["bg2"],
                  highlightbackground=C["border"], highlightthickness=1)
    rf.grid(row=0, column=1, sticky="nsew")

    tk.Label(rf, text="DAILY SUMMARY",
             font=(C["mono"], 8, "bold"),
             bg=C["bg2"], fg=C["text2"]).pack(anchor="w", padx=12, pady=(10, 6))

    dr = tk.Frame(rf, bg=C["bg2"])
    dr.pack(fill="x", padx=12, pady=(0, 6))
    tk.Label(dr, text="Date:", font=(C["sans"], 9),
             bg=C["bg2"], fg=C["text2"]).pack(side="left")
    app.bill_date = tk.StringVar(value=datetime.now().strftime("%Y-%m-%d"))
    tk.Entry(dr, textvariable=app.bill_date,
             font=(C["mono"], 10), bg=C["bg3"], fg=C["text"],
             insertbackground=C["text"], relief="flat", width=13
             ).pack(side="left", padx=6, ipady=3)

    app._btn(rf, "Load Summary",
             lambda: _load_summary(app),
             C["bg3"], C["text2"]).pack(fill="x", padx=12, pady=(0, 8))

    app.summary_vars = {}
    for lbl, key, color in [
        ("Entries",   "sum_entries", C["info"]),
        ("Exits",     "sum_exits",   C["success"]),
        ("Avg (min)", "sum_avg",     C["text"]),
        ("Revenue",   "sum_rev",     C["warning"]),
    ]:
        sf = tk.Frame(rf, bg=C["bg3"],
                      highlightbackground=C["border"], highlightthickness=1)
        sf.pack(fill="x", padx=12, pady=(0, 4))
        tk.Label(sf, text=lbl, font=(C["mono"], 7),
                 bg=C["bg3"], fg=C["text3"]).pack(side="left", padx=8, pady=4)
        v = tk.StringVar(value="—")
        app.summary_vars[key] = v
        tk.Label(sf, textvariable=v,
                 font=(C["mono"], 12, "bold"),
                 bg=C["bg3"], fg=color).pack(side="right", padx=8)

    tk.Frame(rf, height=8, bg=C["bg2"]).pack()


# ══════════════════════════════════
#   FILTER ROW
# ══════════════════════════════════

def _build_filter_row(parent, app):
    fr = tk.Frame(parent, bg=C["bg"])
    fr.pack(fill="x", pady=(0, 6))

    tk.Label(fr, text="SESSIONS FOR DATE:",
             font=(C["mono"], 8), bg=C["bg"], fg=C["text3"]).pack(side="left")
    tk.Label(fr, text="  Filter plate:",
             font=(C["sans"], 9), bg=C["bg"], fg=C["text2"]).pack(side="left")

    app.bill_filter = tk.StringVar()
    tk.Entry(fr, textvariable=app.bill_filter,
             font=(C["mono"], 10), bg=C["bg3"], fg=C["text"],
             insertbackground=C["text"], relief="flat", width=14
             ).pack(side="left", padx=6, ipady=3)

    app._btn(fr, "Search",
             lambda: _load_sessions(app),
             C["bg3"], C["text2"]).pack(side="left")
    app._btn(fr, "Today",
             lambda: (app.bill_date.set(datetime.now().strftime("%Y-%m-%d")),
                      _load_summary(app)),
             C["bg3"], C["info"]).pack(side="left", padx=(6, 0))


# ══════════════════════════════════
#   SESSIONS TREEVIEW
# ══════════════════════════════════

def _build_sessions_tree(parent, app):
    cols = ("Plate", "Floor", "Slot", "Entry", "Exit", "Duration", "Fee (EGP)", "VIP")
    wrap = tk.Frame(parent, bg=C["bg"])
    wrap.pack(fill="both", expand=True)

    app.bill_tree = ttk.Treeview(wrap, columns=cols,
                                  show="headings", style="Dark.Treeview")
    for col, w in zip(cols, [95, 55, 45, 135, 135, 80, 90, 40]):
        app.bill_tree.heading(col, text=col)
        app.bill_tree.column(col, width=w, anchor="center")

    vsb = ttk.Scrollbar(wrap, orient="vertical", command=app.bill_tree.yview)
    app.bill_tree.configure(yscrollcommand=vsb.set)
    vsb.pack(side="right", fill="y")
    app.bill_tree.pack(fill="both", expand=True)

    app.bill_tree.tag_configure("vip",    background=C["vip_bg"], foreground=C["vip_fg"])
    app.bill_tree.tag_configure("paid",   foreground=C["success"])
    app.bill_tree.tag_configure("inside", foreground=C["warning"])


# ══════════════════════════════════
#   ACTIONS
# ══════════════════════════════════

def _load_summary(app):
    date_str = app.bill_date.get().strip() or datetime.now().strftime("%Y-%m-%d")
    summary  = app.db.get_daily_summary(date_str)
    app.summary_vars["sum_entries"].set(str(summary["entries"]))
    app.summary_vars["sum_exits"].set(str(summary["exits"]))
    app.summary_vars["sum_avg"].set(f"{summary['avg_duration']}m")
    app.summary_vars["sum_rev"].set(f"{summary['revenue']} EGP")
    _load_sessions(app)


def _load_sessions(app):
    date_str = app.bill_date.get().strip() or datetime.now().strftime("%Y-%m-%d")
    plate_f  = app.bill_filter.get().strip().upper() or None
    rows     = app.db.get_sessions_by_date(date_str, plate_f)

    for item in app.bill_tree.get_children():
        app.bill_tree.delete(item)

    total_rev = 0
    for s in rows:
        if s["exit_time"] and s["entry_time"]:
            try:
                mins_v = int((
                    datetime.strptime(s["exit_time"],  "%Y-%m-%d %H:%M:%S") -
                    datetime.strptime(s["entry_time"], "%Y-%m-%d %H:%M:%S")
                ).total_seconds() / 60)
                dur = f"{mins_v}m"
            except Exception:
                dur = "—"
        else:
            dur = "Inside"

        fee_str = f"{s['fee']:.2f}" if s["fee"] else "—"
        tag = "vip" if s["is_vip"] else ("inside" if not s["exit_time"] else "paid")

        app.bill_tree.insert("", "end", values=(
            s["plate"], s["floor"], s["slot"],
            s["entry_time"][11:] if s["entry_time"] else "—",
            s["exit_time"][11:] if s["exit_time"] else "—",
            dur, fee_str,
            "VIP" if s["is_vip"] else "",
        ), tags=(tag,))

        if s["fee"]:
            total_rev += s["fee"]

    app.bill_status.configure(
        text=f"Showing {len(rows)} session(s) on {date_str}   |   "
             f"Total revenue: {round(total_rev, 2)} EGP")


def _generate_receipt(app):
    plate = app.bill_vars["bill_plate"].get().strip().upper()
    if not plate:
        messagebox.showwarning("Missing", "Enter a plate number.")
        return
    row = app.db.get_last_completed_session(plate)
    if not row:
        messagebox.showinfo("Not found",
            f"No completed session found for {plate}.\n"
            "Make sure the car has exited first.")
        return
    mins = int((
        datetime.strptime(row["exit_time"],  "%Y-%m-%d %H:%M:%S") -
        datetime.strptime(row["entry_time"], "%Y-%m-%d %H:%M:%S")
    ).total_seconds() / 60)
    path = BillingManager.generate_receipt_pdf(
        plate=row["plate"], floor=row["floor"], slot=row["slot"],
        entry_time=row["entry_time"], exit_time=row["exit_time"],
        duration_m=mins, fee=row["fee"], is_vip=bool(row["is_vip"]))
    if path:
        app._log(f"Receipt PDF saved: {path}", "OK")
        messagebox.showinfo("Receipt Generated",
            f"PDF receipt saved to:\n{os.path.abspath(path)}")
    else:
        messagebox.showwarning("Missing Library",
            "reportlab is not installed.\nRun:  pip install reportlab")


def _generate_daily_report(app):
    date_str = app.bill_date.get().strip() or datetime.now().strftime("%Y-%m-%d")
    sessions = app.db.get_sessions_by_date(date_str)
    summary  = app.db.get_daily_summary(date_str)
    path     = BillingManager.generate_daily_report_pdf(date_str, sessions, summary)
    if path:
        app._log(f"Daily report saved: {path}", "OK")
        messagebox.showinfo("Report Generated",
            f"Daily report saved to:\n{os.path.abspath(path)}")
    else:
        messagebox.showwarning("Missing Library",
            "reportlab is not installed.\nRun:  pip install reportlab")


def _export_excel(app):
    date_str       = app.bill_date.get().strip() or datetime.now().strftime("%Y-%m-%d")
    sessions       = app.db.get_sessions_by_date(date_str)
    summary        = app.db.get_daily_summary(date_str)
    weekly_revenue = app.db.get_weekly_revenue()
    path = BillingManager.export_to_excel(sessions, summary, weekly_revenue)
    if path:
        app._log(f"Excel exported: {path}", "OK")
        messagebox.showinfo("Excel Exported",
            f"File saved to:\n{os.path.abspath(path)}")
    else:
        messagebox.showwarning("Missing Library",
            "openpyxl is not installed.\nRun:  pip install openpyxl")


# ══════════════════════════════════
#   BATCH CHECKOUT  (NEW)
# ══════════════════════════════════

def _build_batch_checkout(parent, app):
    """
    Batch checkout section — exit multiple plates at once.
    Useful for closing-time flush of all inside vehicles.
    """
    sec = tk.Frame(parent, bg=C["bg2"],
                   highlightbackground=C["border"], highlightthickness=1)
    sec.pack(fill="x", pady=(8, 0))

    hdr = tk.Frame(sec, bg=C["bg2"])
    hdr.pack(fill="x", padx=14, pady=(10, 4))
    tk.Label(hdr, text="BATCH CHECKOUT",
             font=(C["mono"], 8, "bold"),
             bg=C["bg2"], fg=C["text2"]).pack(side="left")
    tk.Label(hdr, text="(exit multiple cars at once)",
             font=(C["mono"], 7),
             bg=C["bg2"], fg=C["text3"]).pack(side="left", padx=6)

    body = tk.Frame(sec, bg=C["bg2"])
    body.pack(fill="x", padx=14, pady=(0, 8))
    body.columnconfigure(0, weight=1)
    body.columnconfigure(1, weight=2)

    # ── Left: input ───────────────────────────────────────────────────────────
    left = tk.Frame(body, bg=C["bg2"])
    left.grid(row=0, column=0, sticky="nsew", padx=(0, 10))

    tk.Label(left, text="Plates to exit (one per line):",
             font=(C["sans"], 9), bg=C["bg2"], fg=C["text2"]).pack(anchor="w", pady=(0, 4))

    app.batch_text = tk.Text(left, font=(C["mono"], 9),
                              bg=C["bg3"], fg=C["text"],
                              relief="flat", wrap="none",
                              height=6, width=20,
                              insertbackground=C["text"])
    app.batch_text.pack(fill="both", expand=True)

    tk.Label(left, text="—  or  —",
             font=(C["mono"], 7), bg=C["bg2"], fg=C["text3"]).pack(pady=4)

    def _fill_inside():
        """Populate from currently inside cars."""
        inside = _get_inside_plates(app)
        app.batch_text.delete("1.0", "end")
        app.batch_text.insert("end", "\n".join(inside))

    app._btn(left, "Fill from Inside Cars",
             _fill_inside, C["bg3"], C["text2"]).pack(fill="x", pady=(0, 4))
    app._btn(left, "🚗 CHECKOUT ALL",
             lambda: _do_batch_checkout(app),
             C["danger"], "#fff").pack(fill="x", pady=(0, 4))

    # ── Right: results ────────────────────────────────────────────────────────
    right = tk.Frame(body, bg=C["bg2"])
    right.grid(row=0, column=1, sticky="nsew")

    tk.Label(right, text="RESULTS",
             font=(C["mono"], 7), bg=C["bg2"], fg=C["text3"]).pack(anchor="w", pady=(0, 4))

    cols = ("Plate", "Status", "Fee (EGP)", "Tier")
    app.batch_tree = ttk.Treeview(right, columns=cols,
                                   show="headings", style="Dark.Treeview", height=6)
    for col, w in zip(cols, [90, 60, 80, 80]):
        app.batch_tree.heading(col, text=col)
        app.batch_tree.column(col, width=w, anchor="center")

    app.batch_tree.tag_configure("ok",  foreground=C["success"])
    app.batch_tree.tag_configure("err", foreground=C["danger"])
    app.batch_tree.pack(fill="both", expand=True)

    app.batch_total_lbl = tk.Label(right, text="Total: — EGP",
                                    font=(C["mono"], 9, "bold"),
                                    bg=C["bg2"], fg=C["warning"])
    app.batch_total_lbl.pack(anchor="e", pady=(4, 0))


def _get_inside_plates(app) -> list:
    """Return plates of all cars currently inside the building."""
    try:
        with app.db._lock:
            cur = app.db.conn.cursor()
            cur.execute(
                "SELECT plate FROM sessions WHERE exit_time IS NULL ORDER BY entry_time DESC"
            )
            return [r["plate"] for r in cur.fetchall()]
    except Exception:
        return []


def _do_batch_checkout(app):
    """Run batch exit for all plates listed in the batch_text widget."""
    raw    = app.batch_text.get("1.0", "end").strip()
    plates = [p.strip().upper() for p in raw.splitlines() if p.strip()]
    if not plates:
        messagebox.showwarning("Batch Checkout", "Enter at least one plate number.")
        return

    if not messagebox.askyesno("Batch Checkout",
            f"Exit {len(plates)} car(s)?\n\n" + "\n".join(plates)):
        return

    # Clear results tree
    for item in app.batch_tree.get_children():
        app.batch_tree.delete(item)

    results     = app.do_batch_exit(plates)
    total_fee   = 0.0
    ok_count    = 0
    err_count   = 0

    for r in results:
        tag     = "ok" if r["ok"] else "err"
        status  = "✅ Exited" if r["ok"] else "❌ Failed"
        fee_str = f"{r['fee']:.2f}" if r["ok"] else "—"
        tier    = r.get("tier", "—") if r["ok"] else "—"
        app.batch_tree.insert("", "end",
                              values=(r["plate"], status, fee_str, tier.upper()),
                              tags=(tag,))
        if r["ok"]:
            total_fee += r["fee"]
            ok_count  += 1
        else:
            err_count += 1

    app.batch_total_lbl.configure(
        text=f"Total: {round(total_fee, 2)} EGP  |  ✅ {ok_count} exited  ❌ {err_count} failed"
    )
    _load_summary(app)


# ══════════════════════════════════
#   PAYMENT GATEWAY (NEW)
# ══════════════════════════════════

def _build_payment_section(parent, app):
    sec = tk.Frame(parent, bg=C["bg2"], highlightbackground=C["border"], highlightthickness=1)
    sec.pack(fill="x", pady=(8, 0))

    hdr = tk.Frame(sec, bg=C["bg2"])
    hdr.pack(fill="x", padx=14, pady=(10, 4))
    tk.Label(hdr, text="PAYMENT GATEWAY", font=(C["mono"], 8, "bold"), bg=C["bg2"], fg=C["text2"]).pack(side="left")

    body = tk.Frame(sec, bg=C["bg2"])
    body.pack(fill="x", padx=14, pady=(0, 8))

    tk.Label(body, text="Plate:", font=(C["sans"], 9), bg=C["bg2"], fg=C["text2"]).pack(side="left")
    plate_var = tk.StringVar()
    tk.Entry(body, textvariable=plate_var, font=(C["mono"], 10), bg=C["bg3"], fg=C["text"], width=10).pack(side="left", padx=(4,10))

    tk.Label(body, text="Amount:", font=(C["sans"], 9), bg=C["bg2"], fg=C["text2"]).pack(side="left")
    amount_var = tk.StringVar()
    tk.Entry(body, textvariable=amount_var, font=(C["mono"], 10), bg=C["bg3"], fg=C["text"], width=8).pack(side="left", padx=(4,10))

    tk.Label(body, text="Phone:", font=(C["sans"], 9), bg=C["bg2"], fg=C["text2"]).pack(side="left")
    phone_var = tk.StringVar()
    tk.Entry(body, textvariable=phone_var, font=(C["mono"], 10), bg=C["bg3"], fg=C["text"], width=12).pack(side="left", padx=(4,10))

    method_var = tk.StringVar(value="cash")
    for val, text in [("cash", "Cash"), ("fawry", "Fawry"), ("vodafone_cash", "VF Cash")]:
        tk.Radiobutton(body, text=text, variable=method_var, value=val, bg=C["bg2"], fg=C["text"], selectcolor=C["bg3"]).pack(side="left", padx=2)

    status_lbl = tk.Label(body, text="Status: N/A", font=(C["mono"], 9, "bold"), bg=C["bg2"], fg=C["text3"])
    status_lbl.pack(side="right", padx=10)
    
    app.last_payment_ref = None

    def do_pay():
        from payment_gateway import PaymentGateway
        p = plate_var.get().strip()
        a = amount_var.get().strip()
        ph = phone_var.get().strip()
        m = method_var.get()
        if not p or not a:
            messagebox.showwarning("Payment", "Plate and Amount required")
            return
        try:
            amt = float(a)
        except:
            return messagebox.showwarning("Payment", "Invalid amount")
            
        status_lbl.configure(text="Processing...", fg=C["warning"])
        app.update()
        
        res = PaymentGateway.process_payment(p, amt, m, ph)
        PaymentGateway.log_payment(app.db, p, res)
        
        app.last_payment_ref = res.reference
        if res.success:
            status_lbl.configure(text=f"PAID (Ref: {res.reference})", fg=C["success"])
        else:
            status_lbl.configure(text=f"PENDING (Ref: {res.reference})", fg=C["warning"])

    def do_check():
        from payment_gateway import PaymentGateway
        ref = app.last_payment_ref
        m = method_var.get()
        if not ref: return
        status_lbl.configure(text="Checking...", fg=C["warning"])
        app.update()
        if m == "fawry":
            st = PaymentGateway.check_fawry_status(ref)
            ok = st["status"] == "PAID"
        elif m == "vodafone_cash":
            st = PaymentGateway.check_vodafone_status(ref)
            ok = st["status"] == "SUCCESS"
        else:
            ok = True
            
        if ok:
            status_lbl.configure(text=f"PAID (Ref: {ref})", fg=C["success"])
        else:
            status_lbl.configure(text=f"PENDING (Ref: {ref})", fg=C["warning"])

    app._btn(body, "Process Payment", do_pay, C["info"], "#fff").pack(side="left", padx=(10, 4))
    app._btn(body, "Check Status", do_check, C["bg3"], C["text2"]).pack(side="left")