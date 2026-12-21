"""
main.py — Entry Point
=====================
تشغيل التطبيق من هنا فقط.

Usage:
    python main.py           -> GUI + API + Web Dashboard (full system)
    python start_api.py      -> API only (no GUI, useful for mobile testing)
"""

import sys
import io

# Force UTF-8 output so Arabic text, emoji, and special chars don't crash on Windows cp1252
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8', errors='replace')

import tkinter as tk
from tkinter import messagebox
import threading
import socket
import os
from gui.app import SmartParkingApp
from config import C, API_SERVER_PORT
from database import ParkingDB


def get_local_ip():
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)   
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except:
        return "localhost"


def _launch_api_server():
    """Start Flask API server in a background daemon thread."""
    try:
        import api_server
        api_server.start_api_server()
    except Exception as e:
        print(f"[main] API server error: {e}")


def _launch_react_app():
    """Start React web app (npm run dev) in background if available."""
    import subprocess
    web_app_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "web_app")
    if not os.path.exists(web_app_dir):
        return
    node_modules = os.path.join(web_app_dir, "node_modules")
    if not os.path.exists(node_modules):
        print("[main] Installing web app npm packages...")
        subprocess.run("npm install", shell=True, cwd=web_app_dir)
    subprocess.Popen(
        "npm run dev",
        shell=True,
        cwd=web_app_dir,
        creationflags=subprocess.CREATE_NEW_CONSOLE if os.name == "nt" else 0,
    )
    print(f"[web_dashboard] Dashboard running -> http://localhost:5173")


# ─────────────────────────────────────────────────────────────────────────────
#   Login Window
# ─────────────────────────────────────────────────────────────────────────────

class LoginWindow:
    def __init__(self, root, on_success):
        self.root = root
        self.on_success = on_success
        self.db = ParkingDB()
        self.root.title("Smart Parking - Login")
        self.root.geometry("400x380")
        self.root.configure(bg=C["bg"])

        # Center the window
        self.root.eval('tk::PlaceWindow . center')

        tk.Label(root, text="🅿️ SMART PARKING", font=(C["mono"], 18, "bold"), bg=C["bg"], fg=C["text"]).pack(pady=(40, 10))
        tk.Label(root, text="Sign in to continue", font=(C["sans"], 10), bg=C["bg"], fg=C["text3"]).pack(pady=(0, 20))

        f = tk.Frame(root, bg=C["bg"])
        f.pack(pady=10)

        tk.Label(f, text="Username (admin or cashier)", font=(C["mono"], 8), bg=C["bg"], fg=C["text2"]).grid(row=0, column=0, sticky="w", pady=5)
        self.user_var = tk.StringVar()
        self.user_entry = tk.Entry(f, textvariable=self.user_var, font=(C["sans"], 11), width=25, bg=C["bg2"], fg=C["text"], insertbackground="white")
        self.user_entry.grid(row=1, column=0, ipady=4, pady=(0, 10))

        tk.Label(f, text="Password", font=(C["mono"], 8), bg=C["bg"], fg=C["text2"]).grid(row=2, column=0, sticky="w", pady=5)
        self.pass_var = tk.StringVar()
        self.pass_entry = tk.Entry(f, textvariable=self.pass_var, show="•", font=(C["sans"], 11), width=25, bg=C["bg2"], fg=C["text"], insertbackground="white")
        self.pass_entry.grid(row=3, column=0, ipady=4, pady=(0, 20))

        self.user_entry.bind('<Return>', lambda e: self.pass_entry.focus())
        self.pass_entry.bind('<Return>', lambda e: self.login())

        tk.Button(root, text="LOGIN", font=(C["sans"], 10, "bold"), bg=C["info"], fg="white",
                  activebackground="#2563eb", relief="flat", cursor="hand2",
                  command=self.login, width=25).pack(ipady=5)

        # Show network info at the bottom of login screen
        ip = get_local_ip()
        tk.Label(root,
                 text=f"API: http://{ip}:{API_SERVER_PORT}  |  Web: http://{ip}:5173",
                 font=(C["mono"], 7), bg=C["bg"], fg=C["text3"]).pack(side="bottom", pady=5)
        tk.Label(root, text="Need help? Contact system administrator",
                 font=(C["sans"], 7), bg=C["bg"], fg=C["text3"]).pack(side="bottom", pady=5)

    def login(self):
        user = self.user_var.get().strip().lower()
        pwd  = self.pass_var.get().strip()

        if not user or not pwd:
            messagebox.showwarning("Login", "Please enter both username and password.")
            return

        role = self.db.authenticate_user(user, pwd)
        if role:
            self.on_success(role, user)
        else:
            messagebox.showerror("Login Failed", "Invalid username or password.")


# ─────────────────────────────────────────────────────────────────────────────
#   App launcher
# ─────────────────────────────────────────────────────────────────────────────

def start_app(role, username):
    for widget in root.winfo_children():
        widget.destroy()
    root.geometry("")        # reset geometry
    root.geometry("1200x800")
    SmartParkingApp(root, role=role, user_name=username)


# ─────────────────────────────────────────────────────────────────────────────
#   Entry point
# ─────────────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    # ── 1. Start API server early (before GUI login) so mobile can connect ──
    api_thread = threading.Thread(
        target=_launch_api_server,
        daemon=True,
        name="api-server-thread",
    )
    api_thread.start()

    # ── 2. Start React web app in background ────────────────────────────────
    react_thread = threading.Thread(
        target=_launch_react_app,
        daemon=True,
        name="react-starter-thread",
    )
    react_thread.start()

    # ── 3. Start Tkinter GUI ─────────────────────────────────────────────────
    root = tk.Tk()
    LoginWindow(root, start_app)
    root.mainloop()
