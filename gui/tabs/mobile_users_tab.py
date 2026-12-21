"""
gui/tabs/mobile_users_tab.py
=============================
Control panel for all Mobile App users (web_users table).
Pure tkinter layout — no customtkinter nesting — to ensure Treeview renders correctly.
"""

import tkinter as tk
from tkinter import ttk, messagebox, simpledialog
import hashlib
from datetime import datetime
from config import C


# ── Helpers ───────────────────────────────────────────────────────────────────

def _hash(pw: str) -> str:
    return hashlib.sha256(pw.encode()).hexdigest()


def _fmt_date(dt_str):
    if not dt_str:
        return "—"
    try:
        dt = datetime.strptime(str(dt_str)[:19], "%Y-%m-%d %H:%M:%S")
        return dt.strftime("%d %b %Y  %H:%M")
    except Exception:
        return str(dt_str)[:16]


def _apply_style():
    style = ttk.Style()
    style.configure(
        "MU.Treeview",
        background="#1e293b",
        foreground="white",
        fieldbackground="#1e293b",
        borderwidth=0,
        rowheight=32,
        font=("Segoe UI", 11),
    )
    style.map("MU.Treeview",
              background=[("selected", "#6366f1")],
              foreground=[("selected", "white")])
    style.configure(
        "MU.Treeview.Heading",
        background="#0f172a",
        foreground="#a5b4fc",
        relief="flat",
        font=("Segoe UI", 11, "bold"),
    )


# ── Main build ────────────────────────────────────────────────────────────────

def build_tab(parent, app):
    _apply_style()

    # Root frame — pure tk, fills the content area
    tab = tk.Frame(parent, bg="#0d1117")
    tab.pack_propagate(False)

    # ── Header ────────────────────────────────────────────────────────────────
    hdr = tk.Frame(tab, bg="#1e1b4b", pady=0)
    hdr.pack(fill="x", padx=12, pady=(10, 4))

    tk.Label(hdr, text="📱  Mobile App Users",
             font=("Segoe UI", 18, "bold"), bg="#1e1b4b", fg="#a5b4fc"
             ).pack(side="left", padx=18, pady=12)

    # Stats labels
    total_lbl  = tk.Label(hdr, text="Total: 0",       bg="#1e1b4b", fg="#94a3b8", font=("Segoe UI", 11))
    total_lbl.pack(side="left", padx=10)
    active_lbl = tk.Label(hdr, text="With Wallet: 0", bg="#1e1b4b", fg="#34d399", font=("Segoe UI", 11))
    active_lbl.pack(side="left", padx=10)
    new_lbl    = tk.Label(hdr, text="New (7d): 0",    bg="#1e1b4b", fg="#f472b6", font=("Segoe UI", 11))
    new_lbl.pack(side="left", padx=10)

    # Search
    search_var = tk.StringVar()
    tk.Label(hdr, text="🔍", bg="#1e1b4b", fg="#94a3b8", font=("Segoe UI", 13)).pack(side="right", padx=(0, 4))
    se = tk.Entry(hdr, textvariable=search_var, bg="#2d3748", fg="white",
                  insertbackground="white", relief="flat", font=("Segoe UI", 11), width=24)
    se.pack(side="right", padx=(0, 12), ipady=5)
    se.bind("<KeyRelease>", lambda e: _refresh())

    # ── Treeview container ────────────────────────────────────────────────────
    tv_frame = tk.Frame(tab, bg="#1e293b")
    tv_frame.pack(fill="both", expand=True, padx=12, pady=4)
    tv_frame.columnconfigure(0, weight=1)
    tv_frame.rowconfigure(0, weight=1)

    cols = ("id", "name", "email", "plate", "phone", "wallet", "sessions", "joined")

    tree = ttk.Treeview(tv_frame, columns=cols, show="headings", style="MU.Treeview")

    hdefs = [
        ("id",       "# ID",         55,  "center"),
        ("name",     "👤 Name",      155, "w"),
        ("email",    "📧 Email",     210, "w"),
        ("plate",    "🚗 Plate",     115, "center"),
        ("phone",    "📞 Phone",     125, "center"),
        ("wallet",   "💰 Wallet",    100, "center"),
        ("sessions", "Sessions",     80,  "center"),
        ("joined",   "📅 Joined",    145, "center"),
    ]
    for cid, htxt, w, anch in hdefs:
        tree.heading(cid, text=htxt, anchor="center")
        tree.column(cid, width=w, minwidth=40, anchor=anch)

    vsb = tk.Scrollbar(tv_frame, orient="vertical",   command=tree.yview)
    hsb = tk.Scrollbar(tv_frame, orient="horizontal", command=tree.xview)
    tree.configure(yscrollcommand=vsb.set, xscrollcommand=hsb.set)

    tree.grid(row=0, column=0, sticky="nsew")
    vsb.grid(row=0,  column=1, sticky="ns")
    hsb.grid(row=1,  column=0, sticky="ew")

    tree.tag_configure("odd",  background="#1e293b")
    tree.tag_configure("even", background="#172030")
    tree.tag_configure("rich", background="#172030", foreground="#34d399")

    # ── Action bar ────────────────────────────────────────────────────────────
    act = tk.Frame(tab, bg="#0f172a", pady=8)
    act.pack(fill="x", padx=12, pady=(0, 8))

    status_lbl = tk.Label(act, text="", bg="#0f172a", fg="#94a3b8", font=("Segoe UI", 10))
    status_lbl.pack(side="right", padx=12)

    def _abtn(txt, cmd, bg, fg="white"):
        b = tk.Button(act, text=txt, command=cmd,
                      bg=bg, fg=fg,
                      activebackground=bg, activeforeground=fg,
                      relief="flat", font=("Segoe UI", 10, "bold"),
                      cursor="hand2", padx=10, pady=5)
        b.pack(side="left", padx=4)
        return b

    _abtn("➕ Add",       lambda: _add_user_dialog(app, _refresh), "#059669")
    _abtn("✏️ Edit",      lambda: _edit_user_dialog(app, tree, _refresh), "#6366f1")
    _abtn("🔑 Password",  lambda: _reset_password(app, tree, _refresh), "#d97706")
    _abtn("💰 Wallet",    lambda: _view_wallet(app, tree), "#0891b2")
    _abtn("🔔 Notifs",    lambda: _view_notifications(app, tree), "#7c3aed")
    _abtn("🅿️ Bookings", lambda: _view_bookings(app, tree), "#065f46")
    _abtn("🗑️ Delete",    lambda: _delete_user(app, tree, _refresh), "#dc2626")
    _abtn("🔄 Refresh",   lambda: _refresh(), "#374151")

    # ── Data helpers ──────────────────────────────────────────────────────────

    def _get_users(q=""):
        try:
            with app.db._lock:
                cur = app.db.conn.cursor()
                if q:
                    like = f"%{q}%"
                    cur.execute(
                        "SELECT * FROM web_users WHERE email LIKE ? OR name LIKE ? OR plate LIKE ? ORDER BY id DESC",
                        (like, like, like),
                    )
                else:
                    cur.execute("SELECT * FROM web_users ORDER BY id DESC")
                return [dict(r) for r in cur.fetchall()]
        except Exception as e:
            print(f"[mobile_users] _get_users error: {e}")
            return []

    def _wallet(plate):
        if not plate:
            return 0.0
        try:
            with app.db._lock:
                cur = app.db.conn.cursor()
                cur.execute("SELECT balance FROM wallets WHERE plate=?", (plate,))
                row = cur.fetchone()
                return float(row[0]) if row else 0.0
        except Exception:
            return 0.0

    def _sess_count(plate):
        if not plate:
            return 0
        try:
            with app.db._lock:
                cur = app.db.conn.cursor()
                cur.execute("SELECT COUNT(*) FROM sessions WHERE plate=?", (plate,))
                return cur.fetchone()[0]
        except Exception:
            return 0

    def _refresh():
        try:
            q = search_var.get().strip()
            users = _get_users(q)

            # clear table
            for iid in tree.get_children():
                tree.delete(iid)

            for i, u in enumerate(users):
                bal  = _wallet(u.get("plate", ""))
                sess = _sess_count(u.get("plate", ""))
                if bal > 0:
                    tag = "rich"
                elif i % 2 == 0:
                    tag = "odd"
                else:
                    tag = "even"

                tree.insert(
                    "", "end",
                    iid=str(u["id"]),
                    values=(
                        u["id"],
                        u.get("name")  or "—",
                        u.get("email") or "—",
                        u.get("plate") or "—",
                        u.get("phone") or "—",
                        f"EGP {bal:.2f}",
                        sess,
                        _fmt_date(u.get("created_at")),
                    ),
                    tags=(tag,),
                )

            # stats
            try:
                with app.db._lock:
                    cur = app.db.conn.cursor()
                    cur.execute("SELECT COUNT(*) FROM web_users")
                    total = cur.fetchone()[0]
                    cur.execute("SELECT COUNT(DISTINCT plate) FROM wallets WHERE balance>0")
                    with_w = cur.fetchone()[0]
                    cur.execute(
                        "SELECT COUNT(*) FROM web_users WHERE created_at>=datetime('now','-7 days')"
                    )
                    new7 = cur.fetchone()[0]
            except Exception:
                total = len(users); with_w = 0; new7 = 0

            total_lbl.config(text=f"Total: {total}")
            active_lbl.config(text=f"With Wallet: {with_w}")
            new_lbl.config(text=f"New (7d): {new7}")
            status_lbl.config(text=f"Showing {len(users)} user(s)")

        except Exception as e:
            print(f"[mobile_users] refresh error: {e}")
            status_lbl.config(text=f"Error: {e}")

    # ── Initial load ──────────────────────────────────────────────────────────
    _refresh()
    app._mobile_users_refresh = _refresh

    tree.bind("<Double-1>", lambda e: _edit_user_dialog(app, tree, _refresh))

    return tab


# ── Dialogs ───────────────────────────────────────────────────────────────────

def _get_sel(app, tree):
    sel = tree.selection()
    if not sel:
        messagebox.showwarning("No Selection", "Please select a user first.")
        return None
    uid = int(sel[0])
    try:
        with app.db._lock:
            cur = app.db.conn.cursor()
            cur.execute("SELECT * FROM web_users WHERE id=?", (uid,))
            row = cur.fetchone()
        return dict(row) if row else None
    except Exception as e:
        messagebox.showerror("Error", str(e))
        return None


def _win(app, title, w=460, h=460):
    win = tk.Toplevel(app.root)
    win.title(title)
    win.configure(bg="#0f172a")
    win.transient(app.root)
    win.grab_set()
    win.resizable(False, False)
    win.update_idletasks()
    sw = win.winfo_screenwidth()
    sh = win.winfo_screenheight()
    win.geometry(f"{w}x{h}+{(sw-w)//2}+{(sh-h)//2}")
    return win


def _row(win, label, var, show=None):
    tk.Label(win, text=label, bg="#0f172a", fg="#94a3b8",
             font=("Segoe UI", 10)).pack(anchor="w", padx=28, pady=(8, 1))
    e = tk.Entry(win, textvariable=var, show=show or "",
                 bg="#1e293b", fg="white", insertbackground="white",
                 relief="flat", font=("Segoe UI", 11), bd=0)
    e.pack(fill="x", padx=28, ipady=7)
    tk.Frame(win, bg="#6366f1", height=2).pack(fill="x", padx=28)
    return e


def _okbtn(win, text, cmd, color="#6366f1"):
    tk.Button(win, text=text, command=cmd,
              bg=color, fg="white",
              activebackground=color, activeforeground="white",
              relief="flat", font=("Segoe UI", 11, "bold"),
              cursor="hand2"
              ).pack(fill="x", padx=28, pady=(16, 4), ipady=8)


# ── Add user ──────────────────────────────────────────────────────────────────

def _add_user_dialog(app, refresh_fn):
    win = _win(app, "➕  Add Mobile User", 460, 530)
    tk.Label(win, text="Add New Mobile User", bg="#0f172a", fg="#a5b4fc",
             font=("Segoe UI", 15, "bold")).pack(pady=(20, 6))

    fields = {}
    for lbl, key, show in [
        ("Full Name",    "name",     None),
        ("Email",        "email",    None),
        ("Password",     "password", "*"),
        ("Phone",        "phone",    None),
        ("Plate Number", "plate",    None),
    ]:
        v = tk.StringVar()
        _row(win, lbl, v, show)
        fields[key] = v

    def save():
        d = {k: v.get().strip() for k, v in fields.items()}
        if "@" not in d.get("email", ""):
            return messagebox.showerror("Error", "Valid email required.", parent=win)
        if not d["password"]:
            return messagebox.showerror("Error", "Password required.", parent=win)
        try:
            with app.db._lock:
                cur = app.db.conn.cursor()
                cur.execute("SELECT id FROM web_users WHERE email=?", (d["email"],))
                if cur.fetchone():
                    return messagebox.showerror("Error", "Email already exists.", parent=win)
                cur.execute(
                    "INSERT INTO web_users (email,password,name,phone,plate,created_at) VALUES (?,?,?,?,?,?)",
                    (d["email"], _hash(d["password"]), d["name"], d["phone"],
                     d["plate"], datetime.now().strftime("%Y-%m-%d %H:%M:%S")),
                )
                app.db.conn.commit()
            messagebox.showinfo("Created", f"User {d['email']} created!", parent=win)
            refresh_fn()
            win.destroy()
        except Exception as e:
            messagebox.showerror("Error", str(e), parent=win)

    _okbtn(win, "✅  Create User", save, "#059669")
    _okbtn(win, "Cancel", win.destroy, "#374151")


# ── Edit user ─────────────────────────────────────────────────────────────────

def _edit_user_dialog(app, tree, refresh_fn):
    u = _get_sel(app, tree)
    if not u:
        return
    win = _win(app, f"✏️  Edit User #{u['id']}", 460, 500)
    tk.Label(win, text=f"Edit: {u.get('email','')}", bg="#0f172a", fg="#a5b4fc",
             font=("Segoe UI", 14, "bold")).pack(pady=(20, 6))

    fields = {}
    for lbl, key in [("Full Name","name"),("Email","email"),
                     ("Phone","phone"),("Plate","plate")]:
        v = tk.StringVar(value=u.get(key) or "")
        _row(win, lbl, v)
        fields[key] = v

    def save():
        d = {k: v.get().strip() for k, v in fields.items()}
        if "@" not in d.get("email", ""):
            return messagebox.showerror("Error", "Valid email required.", parent=win)
        try:
            with app.db._lock:
                cur = app.db.conn.cursor()
                cur.execute("SELECT id FROM web_users WHERE email=? AND id!=?",
                            (d["email"], u["id"]))
                if cur.fetchone():
                    return messagebox.showerror("Error", "Email used by another account.", parent=win)
                cur.execute(
                    "UPDATE web_users SET name=?,email=?,phone=?,plate=? WHERE id=?",
                    (d["name"], d["email"], d["phone"], d["plate"], u["id"]),
                )
                app.db.conn.commit()
            messagebox.showinfo("Saved", "User updated.", parent=win)
            refresh_fn()
            win.destroy()
        except Exception as e:
            messagebox.showerror("Error", str(e), parent=win)

    _okbtn(win, "💾  Save Changes", save, "#6366f1")
    _okbtn(win, "Cancel", win.destroy, "#374151")


# ── Reset password ────────────────────────────────────────────────────────────

def _reset_password(app, tree, refresh_fn):
    u = _get_sel(app, tree)
    if not u:
        return
    win = _win(app, "🔑  Reset Password", 420, 300)
    tk.Label(win, text=f"Reset Password\n{u.get('email','')}", bg="#0f172a",
             fg="#fbbf24", font=("Segoe UI", 13, "bold")).pack(pady=(22, 8))

    pw1 = tk.StringVar(); pw2 = tk.StringVar()
    _row(win, "New Password",     pw1, show="*")
    _row(win, "Confirm Password", pw2, show="*")

    def save():
        p1 = pw1.get().strip(); p2 = pw2.get().strip()
        if not p1:
            return messagebox.showerror("Error", "Password cannot be empty.", parent=win)
        if p1 != p2:
            return messagebox.showerror("Error", "Passwords do not match.", parent=win)
        if len(p1) < 6:
            return messagebox.showerror("Error", "Min 6 characters.", parent=win)
        try:
            with app.db._lock:
                cur = app.db.conn.cursor()
                cur.execute("UPDATE web_users SET password=? WHERE id=?", (_hash(p1), u["id"]))
                app.db.conn.commit()
            messagebox.showinfo("Done", "Password reset!", parent=win)
            win.destroy()
        except Exception as e:
            messagebox.showerror("Error", str(e), parent=win)

    _okbtn(win, "🔑  Reset", save, "#d97706")
    _okbtn(win, "Cancel", win.destroy, "#374151")


# ── Wallet ────────────────────────────────────────────────────────────────────

def _view_wallet(app, tree):
    u = _get_sel(app, tree)
    if not u:
        return
    plate = u.get("plate", "")
    if not plate:
        return messagebox.showinfo("No Plate", "User has no plate linked.")

    try:
        with app.db._lock:
            cur = app.db.conn.cursor()
            cur.execute("SELECT balance,updated_at FROM wallets WHERE plate=?", (plate,))
            wallet = cur.fetchone()
            cur.execute("SELECT * FROM wallet_transactions WHERE plate=? ORDER BY created_at DESC LIMIT 30",
                        (plate,))
            txns = [dict(r) for r in cur.fetchall()]
    except Exception as e:
        return messagebox.showerror("Error", str(e))

    balance = float(wallet[0]) if wallet else 0.0
    updated = _fmt_date(wallet[1]) if wallet else "—"

    win = _win(app, f"💰 Wallet — {plate}", 540, 520)
    tk.Label(win, text=f"💰  {plate}  —  EGP {balance:.2f}",
             bg="#0f172a", fg="#34d399", font=("Segoe UI", 14, "bold")).pack(pady=(18, 2))
    tk.Label(win, text=f"Last updated: {updated}",
             bg="#0f172a", fg="#64748b", font=("Segoe UI", 10)).pack()

    fr = tk.Frame(win, bg="#0f172a")
    fr.pack(fill="both", expand=True, padx=16, pady=8)
    fr.columnconfigure(0, weight=1)
    fr.rowconfigure(0, weight=1)

    cols = ("date","type","amount","note")
    tv = ttk.Treeview(fr, columns=cols, show="headings", height=10)
    for c, h, w in [("date","Date",130),("type","Type",80),
                    ("amount","Amount",100),("note","Note",170)]:
        tv.heading(c, text=h); tv.column(c, width=w, anchor="center")
    vsb2 = tk.Scrollbar(fr, orient="vertical", command=tv.yview)
    tv.configure(yscrollcommand=vsb2.set)
    tv.grid(row=0, column=0, sticky="nsew")
    vsb2.grid(row=0, column=1, sticky="ns")

    for t in txns:
        sign = "+" if t.get("type") == "credit" else "-"
        tv.insert("", "end", values=(
            _fmt_date(t["created_at"]),
            t.get("type","—"),
            f"{sign}{t['amount']:.2f}",
            t.get("note","—"),
        ))
    if not txns:
        tv.insert("", "end", values=("—","—","—","No transactions"))

    def _add():
        amt_s = simpledialog.askstring("Add Funds", "Amount (EGP):", parent=win)
        if not amt_s:
            return
        try:
            amt = float(amt_s)
            assert amt > 0
        except Exception:
            return messagebox.showerror("Error", "Invalid amount.", parent=win)
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        try:
            with app.db._lock:
                cur = app.db.conn.cursor()
                cur.execute("INSERT OR IGNORE INTO wallets (plate,balance,updated_at) VALUES (?,0,?)", (plate, now))
                cur.execute("UPDATE wallets SET balance=balance+?,updated_at=? WHERE plate=?", (amt, now, plate))
                cur.execute("INSERT INTO wallet_transactions (plate,amount,type,ref,note,created_at) VALUES (?,?,?,?,?,?)",
                            (plate, amt, "credit", "ADMIN", "Manual top-up", now))
                app.db.conn.commit()
            messagebox.showinfo("Done", f"EGP {amt:.2f} added.", parent=win)
            win.destroy()
            _view_wallet(app, tree)
        except Exception as e:
            messagebox.showerror("Error", str(e), parent=win)

    tk.Button(win, text="➕  Add Funds", command=_add,
              bg="#059669", fg="white", activebackground="#047857",
              relief="flat", font=("Segoe UI", 10, "bold"), cursor="hand2"
              ).pack(fill="x", padx=16, pady=8, ipady=6)


# ── Notifications ─────────────────────────────────────────────────────────────

def _view_notifications(app, tree):
    u = _get_sel(app, tree)
    if not u:
        return
    plate = u.get("plate", "")
    if not plate:
        return messagebox.showinfo("No Plate", "User has no plate linked.")

    try:
        with app.db._lock:
            cur = app.db.conn.cursor()
            cur.execute("SELECT * FROM notifications WHERE plate=? ORDER BY created_at DESC LIMIT 50", (plate,))
            notifs = [dict(r) for r in cur.fetchall()]
    except Exception as e:
        return messagebox.showerror("Error", str(e))

    win = _win(app, f"🔔 Notifications — {plate}", 580, 460)
    tk.Label(win, text=f"🔔  Notifications for {plate}  ({len(notifs)})",
             bg="#0f172a", fg="#c084fc", font=("Segoe UI", 13, "bold")).pack(pady=(16, 6))

    fr = tk.Frame(win, bg="#0f172a")
    fr.pack(fill="both", expand=True, padx=14, pady=4)
    fr.columnconfigure(0, weight=1); fr.rowconfigure(0, weight=1)

    cols = ("date","title","type","read")
    tv = ttk.Treeview(fr, columns=cols, show="headings", height=10)
    for c, h, w in [("date","Date",130),("title","Title",210),
                    ("type","Type",100),("read","Read",60)]:
        tv.heading(c, text=h); tv.column(c, width=w, anchor="center")
    vsb2 = tk.Scrollbar(fr, orient="vertical", command=tv.yview)
    tv.configure(yscrollcommand=vsb2.set)
    tv.grid(row=0, column=0, sticky="nsew")
    vsb2.grid(row=0, column=1, sticky="ns")

    for n in notifs:
        tv.insert("", "end", values=(
            _fmt_date(n["created_at"]),
            n.get("title","—"),
            n.get("type","—"),
            "✅" if n.get("is_read") else "🔴",
        ))
    if not notifs:
        tv.insert("", "end", values=("—","No notifications","—","—"))

    def _send():
        sw = _win(app, "📤 Send Notification", 420, 280)
        tk.Label(sw, text="Send Notification", bg="#0f172a", fg="#c084fc",
                 font=("Segoe UI", 13, "bold")).pack(pady=(18, 6))
        tv2 = tk.StringVar(value="Smart Parking Alert")
        bv  = tk.StringVar()
        _row(sw, "Title", tv2)
        _row(sw, "Body",  bv)

        def _do():
            t = tv2.get().strip(); b = bv.get().strip()
            if not t or not b:
                return messagebox.showerror("Error", "Fill title and body.", parent=sw)
            now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            try:
                with app.db._lock:
                    cur = app.db.conn.cursor()
                    cur.execute(
                        "INSERT INTO notifications (plate,title,body,type,is_read,created_at) VALUES (?,?,?,?,0,?)",
                        (plate, t, b, "admin", now)
                    )
                    app.db.conn.commit()
                messagebox.showinfo("Sent", "Notification added.", parent=sw)
                sw.destroy()
                win.destroy()
                _view_notifications(app, tree)
            except Exception as e:
                messagebox.showerror("Error", str(e), parent=sw)

        _okbtn(sw, "📤 Send", _do, "#7c3aed")

    tk.Button(win, text="📤  Send Notification", command=_send,
              bg="#7c3aed", fg="white", activebackground="#6d28d9",
              relief="flat", font=("Segoe UI", 10, "bold"), cursor="hand2"
              ).pack(fill="x", padx=14, pady=8, ipady=6)


# ── Bookings / Sessions ───────────────────────────────────────────────────────

def _view_bookings(app, tree):
    u = _get_sel(app, tree)
    if not u:
        return
    plate = u.get("plate", "")
    if not plate:
        return messagebox.showinfo("No Plate", "User has no plate linked.")

    try:
        with app.db._lock:
            cur = app.db.conn.cursor()
            cur.execute("SELECT * FROM bookings WHERE plate=? ORDER BY created_at DESC LIMIT 30", (plate,))
            bookings = [dict(r) for r in cur.fetchall()]
            cur.execute("SELECT * FROM sessions WHERE plate=? ORDER BY entry_time DESC LIMIT 20", (plate,))
            sessions = [dict(r) for r in cur.fetchall()]
    except Exception as e:
        return messagebox.showerror("Error", str(e))

    win = _win(app, f"🅿️ Activity — {plate}", 680, 540)
    tk.Label(win, text=f"🅿️  Activity for {plate}",
             bg="#0f172a", fg="#34d399", font=("Segoe UI", 13, "bold")).pack(pady=(14, 4))

    nb = tk.Frame(win, bg="#0f172a")
    nb.pack(fill="both", expand=True, padx=14, pady=6)

    # Bookings
    tk.Label(nb, text=f"📅 Bookings ({len(bookings)})", bg="#0f172a",
             fg="#94a3b8", font=("Segoe UI", 11, "bold")).pack(anchor="w", pady=(4, 2))
    tb = ttk.Treeview(nb, columns=("created","arrive","depart","floor","slot","ok"),
                      show="headings", height=5)
    for c, h, w in [("created","Created",120),("arrive","Arrive",120),
                    ("depart","Depart",120),("floor","Floor",55),
                    ("slot","Slot",55),("ok","Confirmed",75)]:
        tb.heading(c, text=h); tb.column(c, width=w, anchor="center")
    tb.pack(fill="x")
    for b in bookings:
        tb.insert("", "end", values=(
            _fmt_date(b.get("created_at")), _fmt_date(b.get("arrive_time")),
            _fmt_date(b.get("depart_time")), b.get("floor","—"), b.get("slot","—"),
            "✅" if b.get("confirmed") else "⏳",
        ))
    if not bookings:
        tb.insert("", "end", values=("No bookings","—","—","—","—","—"))

    # Sessions
    tk.Label(nb, text=f"🚗 Sessions ({len(sessions)})", bg="#0f172a",
             fg="#94a3b8", font=("Segoe UI", 11, "bold")).pack(anchor="w", pady=(10, 2))
    ts = ttk.Treeview(nb, columns=("entry","exit","floor","slot","fee","method"),
                      show="headings", height=5)
    for c, h, w in [("entry","Entry",120),("exit","Exit",120),("floor","Floor",55),
                    ("slot","Slot",55),("fee","Fee (EGP)",90),("method","Method",90)]:
        ts.heading(c, text=h); ts.column(c, width=w, anchor="center")
    ts.pack(fill="x")
    for s in sessions:
        ts.insert("", "end", values=(
            _fmt_date(s.get("entry_time")),
            _fmt_date(s.get("exit_time")) if s.get("exit_time") else "In Garage",
            s.get("floor","—"), s.get("slot","—"),
            f"{s['fee']:.2f}" if s.get("fee") is not None else "—",
            s.get("payment_method","—"),
        ))
    if not sessions:
        ts.insert("", "end", values=("No sessions","—","—","—","—","—"))


# ── Delete ────────────────────────────────────────────────────────────────────

def _delete_user(app, tree, refresh_fn):
    u = _get_sel(app, tree)
    if not u:
        return
    if not messagebox.askyesno(
        "⚠️ Confirm Delete",
        f"Delete mobile user account?\n\n"
        f"Email:  {u.get('email','')}\n"
        f"Name:   {u.get('name','')}\n"
        f"Plate:  {u.get('plate','')}\n\n"
        f"Parking history will be kept."
    ):
        return
    try:
        with app.db._lock:
            cur = app.db.conn.cursor()
            cur.execute("DELETE FROM web_users WHERE id=?", (u["id"],))
            app.db.conn.commit()
        messagebox.showinfo("Deleted", f"User {u.get('email','')} removed.")
        refresh_fn()
    except Exception as e:
        messagebox.showerror("Error", str(e))
