import tkinter as tk
from tkinter import messagebox
from config import C

def build_tab(parent, app):
    f = tk.Frame(parent, bg=C["bg"])
    
    tk.Label(f, text="SYSTEM USER MANAGEMENT", font=(C["mono"], 12, "bold"), 
             bg=C["bg"], fg=C["text2"]).pack(pady=20)
    
    # --- Add User Form ---
    form = tk.Frame(f, bg=C["bg2"], highlightbackground=C["border"], highlightthickness=1)
    form.pack(pady=10, padx=40, fill="x")
    
    tk.Label(form, text="Add New User", font=(C["sans"], 10, "bold"), bg=C["bg2"], fg=C["info"]).grid(row=0, column=0, columnspan=2, pady=10)
    
    tk.Label(form, text="Username:", bg=C["bg2"], fg=C["text2"]).grid(row=1, column=0, padx=10, pady=5, sticky="e")
    u_var = tk.StringVar()
    tk.Entry(form, textvariable=u_var, bg=C["bg3"], fg=C["text"], relief="flat").grid(row=1, column=1, padx=10, pady=5, sticky="w")
    
    tk.Label(form, text="Password:", bg=C["bg2"], fg=C["text2"]).grid(row=2, column=0, padx=10, pady=5, sticky="e")
    p_var = tk.StringVar()
    tk.Entry(form, textvariable=p_var, show="*", bg=C["bg3"], fg=C["text"], relief="flat").grid(row=2, column=1, padx=10, pady=5, sticky="w")
    
    tk.Label(form, text="Role:", bg=C["bg2"], fg=C["text2"]).grid(row=3, column=0, padx=10, pady=5, sticky="e")
    r_var = tk.StringVar(value="cashier")
    tk.OptionMenu(form, r_var, "admin", "cashier").grid(row=3, column=1, padx=10, pady=5, sticky="w")

    def add_u():
        if not u_var.get() or not p_var.get(): return
        if app.db.add_system_user(u_var.get(), p_var.get(), r_var.get()):
            app._log(f"User {u_var.get()} added", "OK")
            u_var.set(""); p_var.set("")
            _load_user_list(app)
        else:
            messagebox.showerror("Error", "User already exists or failed to add.")

    app._btn(form, "➕ Create User", add_u, C["success"], "#fff").grid(row=4, column=0, columnspan=2, pady=15)

    # --- User List ---
    tk.Label(f, text="Existing Users", font=(C["mono"], 10, "bold"), bg=C["bg"], fg=C["text3"]).pack(pady=(20, 5))
    
    list_fr = tk.Frame(f, bg=C["bg2"], highlightbackground=C["border"], highlightthickness=1)
    list_fr.pack(fill="both", expand=True, padx=40, pady=10)
    
    app.users_list_container = tk.Frame(list_fr, bg=C["bg2"])
    app.users_list_container.pack(fill="both", expand=True, padx=10, pady=10)
    
    _load_user_list(app)
    
    return f

def _load_user_list(app):
    for w in app.users_list_container.winfo_children(): w.destroy()
    users = app.db.get_system_users()
    for u in users:
        row = tk.Frame(app.users_list_container, bg=C["bg2"])
        row.pack(fill="x", pady=2)
        
        tk.Label(row, text=f"👤 {u['username']}", width=20, anchor="w", bg=C["bg2"], fg=C["text"]).pack(side="left")
        tk.Label(row, text=f"[{u['role'].upper()}]", width=10, bg=C["bg2"], fg=C["text3"]).pack(side="left")
        
        if u['username'] != 'admin':
            app._btn(row, "Delete", lambda name=u['username']: _del_u(app, name), C["bg3"], C["danger"]).pack(side="right")
        
        tk.Frame(app.users_list_container, height=1, bg=C["border"]).pack(fill="x")

def _del_u(app, name):
    if messagebox.askyesno("Confirm", f"Delete user {name}?"):
        app.db.delete_system_user(name)
        _load_user_list(app)
