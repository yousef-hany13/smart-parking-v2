import tkinter as tk
from tkinter import ttk, messagebox, filedialog
import requests
from config import C

def build_tab(parent: tk.Frame, app) -> tk.Frame:
    tab = tk.Frame(parent, bg=C["bg"])
    
    # Grid layout: left column for Send form & Status, right column for Logs
    tab.columnconfigure(0, weight=2) # Form & Status
    tab.columnconfigure(1, weight=3) # Logs Treeview
    tab.rowconfigure(0, weight=1)
    
    # Left Frame (Status + Manual Send)
    left_frame = tk.Frame(tab, bg=C["bg"], padx=10, pady=10)
    left_frame.grid(row=0, column=0, sticky="nsew")
    left_frame.columnconfigure(0, weight=1)
    
    # Right Frame (Logs)
    right_frame = tk.Frame(tab, bg=C["bg"], padx=10, pady=10)
    right_frame.grid(row=0, column=1, sticky="nsew")
    right_frame.rowconfigure(1, weight=1)
    right_frame.columnconfigure(0, weight=1)
    
    # ── 1. STATUS PANEL (Left) ──
    status_card = tk.Frame(left_frame, bg=C["bg2"], highlightbackground=C["border"], highlightthickness=1, padx=15, pady=12)
    status_card.pack(fill="x", pady=(0, 15))
    
    tk.Label(status_card, text="🔌 WHATSAPP SERVICE STATUS", font=(C["mono"], 9, "bold"), bg=C["bg2"], fg=C["text3"]).pack(anchor="w")
    
    status_row = tk.Frame(status_card, bg=C["bg2"], pady=5)
    status_row.pack(fill="x")
    
    status_indicator = tk.Label(status_row, text="CHECKING...", font=(C["sans"], 10, "bold"), bg=C["warning"], fg="#000", padx=10, pady=2)
    status_indicator.pack(side="left")
    
    # ── 2. MANUAL SEND FORM (Left) ──
    send_card = tk.Frame(left_frame, bg=C["bg2"], highlightbackground=C["border"], highlightthickness=1, padx=15, pady=15)
    send_card.pack(fill="both", expand=True)
    
    tk.Label(send_card, text="✉️ SEND MANUAL MESSAGE", font=(C["mono"], 9, "bold"), bg=C["bg2"], fg=C["text3"]).pack(anchor="w", pady=(0, 12))
    
    # Phone
    tk.Label(send_card, text="Recipient Phone (e.g. 201142141090):", font=(C["sans"], 9), bg=C["bg2"], fg=C["text2"]).pack(anchor="w")
    phone_var = tk.StringVar()
    phone_ent = tk.Entry(send_card, textvariable=phone_var, font=(C["mono"], 11), bg=C["bg3"], fg=C["text"], insertbackground=C["text"], relief="flat")
    phone_ent.pack(fill="x", pady=(4, 10), ipady=5)
    
    # Message Body
    tk.Label(send_card, text="Message Body:", font=(C["sans"], 9), bg=C["bg2"], fg=C["text2"]).pack(anchor="w")
    body_text = tk.Text(send_card, font=(C["sans"], 10), bg=C["bg3"], fg=C["text"], insertbackground=C["text"], relief="flat", height=6, wrap="word")
    body_text.pack(fill="x", pady=(4, 10))
    
    # PDF Path
    tk.Label(send_card, text="Attach PDF (Optional):", font=(C["sans"], 9), bg=C["bg2"], fg=C["text2"]).pack(anchor="w")
    pdf_row = tk.Frame(send_card, bg=C["bg2"])
    pdf_row.pack(fill="x", pady=(4, 15))
    
    pdf_var = tk.StringVar()
    pdf_ent = tk.Entry(pdf_row, textvariable=pdf_var, font=(C["mono"], 10), bg=C["bg3"], fg=C["text"], insertbackground=C["text"], relief="flat")
    pdf_ent.pack(side="left", fill="x", expand=True, ipady=4)
    
    def browse_pdf():
        path = filedialog.askopenfilename(filetypes=[("PDF files", "*.pdf")])
        if path:
            pdf_var.set(path)
            
    browse_btn = tk.Button(pdf_row, text="Browse...", font=(C["sans"], 9), bg=C["border"], fg=C["text"], relief="flat", activebackground=C["bg3"], cursor="hand2", padx=10, command=browse_pdf)
    browse_btn.pack(side="right", padx=(5, 0))
    
    # ── 3. LOGS PANEL (Right) ──
    tk.Label(right_frame, text="📋 WHATSAPP SENT LOGS", font=(C["mono"], 9, "bold"), bg=C["bg"], fg=C["text2"]).grid(row=0, column=0, sticky="w", pady=(0, 10))
    
    # Logs Treeview
    cols = ("id", "phone", "message", "pdf", "sent_at", "status")
    tree_frame = tk.Frame(right_frame, bg=C["bg2"], highlightbackground=C["border"], highlightthickness=1)
    tree_frame.grid(row=1, column=0, sticky="nsew")
    
    tree = ttk.Treeview(tree_frame, columns=cols, show="headings", style="Dark.Treeview")
    tree.pack(side="left", fill="both", expand=True)
    
    tree.heading("id", text="ID")
    tree.heading("phone", text="Phone")
    tree.heading("message", text="Message")
    tree.heading("pdf", text="Attached PDF")
    tree.heading("sent_at", text="Sent At")
    tree.heading("status", text="Status")
    
    tree.column("id", width=40, anchor="center")
    tree.column("phone", width=120)
    tree.column("message", width=220)
    tree.column("pdf", width=120)
    tree.column("sent_at", width=130, anchor="center")
    tree.column("status", width=80, anchor="center")
    
    vsb = tk.Scrollbar(tree_frame, orient="vertical", command=tree.yview, bg=C["bg3"])
    tree.configure(yscrollcommand=vsb.set)
    vsb.pack(side="right", fill="y")
    
    # Refresh function for status and logs
    def refresh_status():
        try:
            res = requests.post("http://localhost:3000/api/send", json={}, timeout=2)
            # If it requires phone number, the server is online and client is ready
            if res.status_code == 400 and "Phone number is required" in res.text:
                status_indicator.configure(text="● CONNECTED & READY", bg="#10b981", fg="#fff")
            else:
                status_indicator.configure(text="● NOT CONNECTED / SCAN QR", bg="#ef4444", fg="#fff")
        except Exception:
            status_indicator.configure(text="● SERVER OFFLINE (PORT 3000)", bg="#ef4444", fg="#fff")
            
    def refresh_logs():
        # Clear existing logs
        for item in tree.get_children():
            tree.delete(item)
        
        # Load from DB
        try:
            logs = app.db.get_whatsapp_logs(limit=100)
            for l in logs:
                tree.insert("", "end", values=(
                    l.get("id", ""),
                    l.get("phone", ""),
                    l.get("message", "").replace("\n", " "),
                    l.get("pdf_path", "") or "None",
                    l.get("sent_at", ""),
                    l.get("status", "Success")
                ))
        except Exception as e:
            print("Error loading WhatsApp logs:", e)
            
    def send_now():
        phone = phone_var.get().strip()
        msg = body_text.get("1.0", "end").strip()
        pdf = pdf_var.get().strip() or None
        
        if not phone or not msg:
            messagebox.showwarning("Validation Error", "Please fill both Phone and Message fields.")
            return
            
        send_btn.configure(state="disabled", text="Sending...")
        
        def _send():
            app.send_whatsapp_logged(msg, phone, pdf)
            app.root.after(1500, lambda: [
                send_btn.configure(state="normal", text="🚀 Send Message"),
                phone_var.set(""),
                body_text.delete("1.0", "end"),
                pdf_var.set(""),
                refresh_logs()
            ])
            
        import threading
        threading.Thread(target=_send, daemon=True).start()

    # Action Buttons
    btn_row = tk.Frame(status_card, bg=C["bg2"])
    btn_row.pack(side="right")
    
    tk.Button(btn_row, text="🔄 Refresh", font=(C["sans"], 9, "bold"), bg=C["border"], fg=C["text"], relief="flat", cursor="hand2", padx=10, command=lambda: [refresh_status(), refresh_logs()]).pack(side="left", padx=5)
    
    send_btn = tk.Button(send_card, text="🚀 Send Message", font=(C["sans"], 10, "bold"), bg="#10b981", fg="#fff", relief="flat", cursor="hand2", pady=8, command=send_now)
    send_btn.pack(fill="x", pady=10)
    
    # Bottom Actions for Logs (Right side)
    log_actions = tk.Frame(right_frame, bg=C["bg"])
    log_actions.grid(row=2, column=0, sticky="e", pady=(10, 0))
    
    tk.Button(log_actions, text="🔄 Refresh Logs", font=(C["sans"], 9), bg=C["border"], fg=C["text"], relief="flat", cursor="hand2", padx=10, command=refresh_logs).pack(side="left")
    
    # Initial load
    refresh_status()
    refresh_logs()
    
    # Save refresh callbacks on app so it can trigger them automatically when sending message from backend
    app._whatsapp_refresh_fn = refresh_logs
    
    return tab
