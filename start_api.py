"""
start_api.py
============
Run the Smart Parking REST API server standalone (no GUI).
Useful when you only need the API (e.g. for Flutter mobile app testing).

Usage:
    python start_api.py

The API will be available at:
    Local:   http://localhost:5003
    Network: http://<your-ip>:5003
    Docs:    http://<your-ip>:5003/docs
"""

import socket
import sys
import os

# Make sure we run from the project root
os.chdir(os.path.dirname(os.path.abspath(__file__)))

def get_local_ip():
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except:
        return "localhost"

if __name__ == "__main__":
    local_ip = get_local_ip()

    print("=" * 55)
    print("  Smart Parking — REST API Server")
    print("=" * 55)
    print(f"  Local   : http://localhost:5003")
    print(f"  Network : http://{local_ip}:5003")
    print(f"  Docs    : http://{local_ip}:5003/docs")
    print("=" * 55)
    print()
    print("  Configure your Flutter/Mobile app with:")
    print(f"  const API_BASE = 'http://{local_ip}:5003/api/v1';")
    print()
    print("  Configure your Web app (.env or api.js) with:")
    print(f"  const API_URL = 'http://{local_ip}:5003/api/v1';")
    print("=" * 55)
    print()

    # Check dependencies
    try:
        from flask import Flask
        from flask_jwt_extended import JWTManager
    except ImportError as e:
        print(f"[ERROR] Missing dependency: {e}")
        print("Run: pip install flask flask-jwt-extended flask-cors flask-limiter")
        sys.exit(1)

    # Start the API server
    import api_server
    api_server.start_api_server()
