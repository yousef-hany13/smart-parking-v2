####Flask, SocketIO, HTML template####


"""
==============================================
  Smart Parking System — web_dashboard.py
  Flask + SocketIO live web dashboard.

  Opens at: http://localhost:5000
  Pushes state every 1.5 s via WebSocket.
  No page refresh needed.
==============================================

  Dependencies (install only if you want the web view):
      pip install flask flask-socketio

  Usage:
      from web_dashboard import start_web_server
      app, sio = start_web_server(state_getter_fn, port=5000)

  The caller supplies a `state_getter` — a zero-argument
  callable that returns the current parking state dict.
  See _build_state_dict() docstring for the expected schema.
==============================================
"""

import time
import threading

from config import FLASK_AVAILABLE, WEB_PORT, NUM_FLOORS, NUM_SLOTS, FLOOR_COLORS, VIP_PLATES
from database import ParkingDB
from pricing_engine import DynamicPricingEngine

if FLASK_AVAILABLE:
    from flask import Flask, render_template_string
    from flask_socketio import SocketIO


# ══════════════════════════════════════════════════════════════════════════════
#   HTML TEMPLATE
#   Served at GET /
#   Connects to the SocketIO server and listens for "state_update" events.
#   All rendering is done client-side in plain JavaScript — no framework needed.
# ══════════════════════════════════════════════════════════════════════════════

_WEB_HTML = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Smart Parking — Live Dashboard</title>
<script src="https://cdn.socket.io/4.7.2/socket.io.min.js"></script>
<style>
/* ── Reset ─────────────────────────────────────────────────────────────── */
*, *::before, *::after { box-sizing: border-box; margin: 0; padding: 0; }

/* ── Base ──────────────────────────────────────────────────────────────── */
body {
  background: #111827;
  color: #f9fafb;
  font-family: 'Segoe UI', system-ui, sans-serif;
  font-size: 13px;
  min-height: 100vh;
}

/* ── Header ────────────────────────────────────────────────────────────── */
header {
  background: #1f2937;
  border-bottom: 1px solid #4b5563;
  padding: 14px 24px;
  display: flex;
  justify-content: space-between;
  align-items: center;
  position: sticky;
  top: 0;
  z-index: 10;
}
header h1 { font-size: 16px; font-weight: 600; letter-spacing: .3px; }
header .subtitle { font-size: 11px; color: #d1d5db; margin-top: 2px; }

/* ── Status badge ──────────────────────────────────────────────────────── */
.badge {
  background: #10b981;
  color: #ffffff;
  font-size: 11px;
  font-weight: 700;
  padding: 4px 12px;
  border-radius: 20px;
  letter-spacing: .5px;
  transition: background .4s;
}
.badge.busy { background: #f59e0b; }
.badge.full { background: #ef4444; color: #fff; }

/* ── KPI cards ─────────────────────────────────────────────────────────── */
.stats {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(130px, 1fr));
  gap: 10px;
  padding: 14px;
}
.stat-card {
  background: #1f2937;
  border: 1px solid #4b5563;
  border-radius: 10px;
  padding: 14px 10px;
  text-align: center;
  box-shadow: 0 1px 3px rgba(0,0,0,0.2);
}
.stat-card .val { font-size: 30px; font-weight: 700; line-height: 1.1; }
.stat-card .lbl { font-size: 10px; color: #9ca3af; margin-top: 5px; letter-spacing: .4px; }

/* ── Occupancy bar ─────────────────────────────────────────────────────── */
.bar-wrap { margin: 0 14px 12px; }
.bar-meta {
  display: flex;
  justify-content: space-between;
  font-size: 10px;
  color: #9ca3af;
  margin-bottom: 5px;
  letter-spacing: .3px;
}
.bar-track {
  background: #374151;
  border-radius: 5px;
  height: 10px;
  overflow: hidden;
}
.bar-fill {
  height: 10px;
  border-radius: 5px;
  background: #10b981;
  transition: width .6s ease, background .4s;
}

/* ── Floor grid ────────────────────────────────────────────────────────── */
.floors {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(300px, 1fr));
  gap: 10px;
  padding: 0 14px 14px;
}
.floor-card {
  background: #1f2937;
  border: 1px solid #4b5563;
  border-radius: 10px;
  padding: 12px;
  box-shadow: 0 1px 3px rgba(0,0,0,0.2);
}
.floor-title {
  font-size: 12px;
  font-weight: 700;
  letter-spacing: .4px;
  margin-bottom: 10px;
}

/* ── Slot cells ────────────────────────────────────────────────────────── */
.slots {
  display: grid;
  grid-template-columns: repeat(6, 1fr);
  gap: 5px;
}
.slot {
  border-radius: 7px;
  padding: 7px 3px;
  text-align: center;
  font-size: 10px;
  line-height: 1.3;
  transition: all .3s;
  user-select: none;
}
.slot .icon { font-size: 16px; display: block; margin-bottom: 2px; }
.slot.free     { background: #064e3b; border: 1px solid #059669; color: #34d399; }
.slot.occupied { background: #1e3a8a; border: 1px solid #2563eb; color: #60a5fa; }
.slot.vip      { background: #581c87; border: 1px solid #9333ea; color: #c084fc; }
.slot.reserved { background: #78350f; border: 1px solid #d97706; color: #fbbf24; }

/* ── ML prediction bars ────────────────────────────────────────────────── */
.predict {
  margin: 0 14px 12px;
  background: #1f2937;
  border: 1px solid #4b5563;
  border-radius: 10px;
  padding: 12px;
  box-shadow: 0 1px 3px rgba(0,0,0,0.2);
}
.predict h3 { font-size: 11px; color: #9ca3af; margin-bottom: 10px; letter-spacing: .4px; }
.predict-bars {
  display: flex;
  gap: 6px;
  align-items: flex-end;
  height: 64px;
}
.predict-bar {
  flex: 1;
  background: #3b82f6;
  border-radius: 3px 3px 0 0;
  display: flex;
  align-items: flex-end;
  justify-content: center;
  padding-bottom: 3px;
  font-size: 9px;
  color: #fff;
  min-height: 8px;
  transition: height .5s ease;
}

/* ── Alerts panel ──────────────────────────────────────────────────────── */
.alerts {
  margin: 0 14px 14px;
  background: #1f2937;
  border: 1px solid #4b5563;
  border-radius: 10px;
  padding: 12px;
  max-height: 180px;
  overflow-y: auto;
  box-shadow: 0 1px 3px rgba(0,0,0,0.2);
}
.alerts-title { font-size: 10px; color: #9ca3af; letter-spacing: .4px; margin-bottom: 7px; }
.alert-item {
  font-size: 11px;
  color: #f59e0b;
  padding: 3px 0;
  border-bottom: 1px solid #4b5563;
  font-family: 'Courier New', monospace;
}
.alert-item:last-child { border-bottom: none; }
.alert-item.high { color: #ef4444; }
.alert-item.vip  { color: #c084fc; }

/* ── Footer ────────────────────────────────────────────────────────────── */
footer {
  text-align: center;
  color: #9ca3af;
  font-size: 10px;
  padding: 14px;
  border-top: 1px solid #4b5563;
}

/* ── Scrollbar ─────────────────────────────────────────────────────────── */
::-webkit-scrollbar { width: 5px; }
::-webkit-scrollbar-track { background: #111827; }
::-webkit-scrollbar-thumb { background: #4b5563; border-radius: 3px; }
</style>
</head>
<body>

<!-- ── Header ─────────────────────────────────────────────────────────── -->
<header>
  <div>
    <h1>Smart Parking &mdash; Live Dashboard</h1>
    <div class="subtitle"> Graduation Project& real data &nbsp;|&nbsp; Auto-refresh via WebSocket</div>
  </div>
  <span class="badge" id="status-badge">CONNECTING</span>
</header>

<!-- ── KPI Cards ──────────────────────────────────────────────────────── -->
<div class="stats">
  <div class="stat-card">
    <div class="val" id="s-free"    style="color:#22c55e">—</div>
    <div class="lbl">FREE SLOTS</div>
  </div>
  <div class="stat-card">
    <div class="val" id="s-occ"     style="color:#ef4444">—</div>
    <div class="lbl">OCCUPIED</div>
  </div>
  <div class="stat-card">
    <div class="val" id="s-pct">—</div>
    <div class="lbl">LOAD %</div>
  </div>
  <div class="stat-card">
    <div class="val" id="s-entries" style="color:#3b82f6">—</div>
    <div class="lbl">TOTAL ENTRIES</div>
  </div>
  <div class="stat-card">
    <div class="val" id="s-rev"     style="color:#f59e0b">—</div>
    <div class="lbl">REVENUE EGP</div>
  </div>
</div>

<!-- ── Occupancy Bar ──────────────────────────────────────────────────── -->
<div class="bar-wrap">
  <div class="bar-meta">
    <span>OCCUPANCY</span>
    <span id="bar-label">— / —</span>
  </div>
  <div class="bar-track">
    <div class="bar-fill" id="bar-fill" style="width:0%"></div>
  </div>
</div>

<!-- ── Floor Grid (populated by JS) ──────────────────────────────────── -->
<div class="floors" id="floors-container"></div>

<!-- ── ML Prediction Bars ─────────────────────────────────────────────── -->
<div class="predict">
  <h3>PREDICTED ENTRIES — NEXT 6 HOURS (ML model)</h3>
  <div class="predict-bars" id="predict-bars">
    <div class="predict-bar" style="height:8px; opacity:.3;">—</div>
  </div>
</div>

<!-- ── Recent Alerts ──────────────────────────────────────────────────── -->
<div class="alerts">
  <div class="alerts-title">RECENT ALERTS</div>
  <div id="alerts-list">
    <div class="alert-item" style="opacity:.4;">Waiting for data...</div>
  </div>
</div>

<footer>Smart Parking System &mdash; Graduation Project &mdash; Real-time via SocketIO</footer>

<!-- ── Client-side logic ───────────────────────────────────────────────── -->
<script>
const socket = io();

// Floor accent colors — must match FLOOR_COLORS in config.py
const FLOOR_COLORS = { 1: '#2563eb', 2: '#7c3aed', 3: '#059669' };

// ── Helper: decide slot CSS class ────────────────────────────────────────
function slotClass(sl) {
  if (sl.status === 'OCCUPIED') {
    return sl.plate && sl.plate.startsWith('VIP') ? 'vip' : 'occupied';
  }
  if (sl.reserved && sl.status === 'FREE') return 'reserved';
  return 'free';
}

// ── Helper: slot icon letter ──────────────────────────────────────────────
function slotIcon(cls) {
  return { free: 'P', occupied: 'C', vip: 'V', reserved: 'R' }[cls] || 'P';
}

// ── Main update — called on every state_update event ─────────────────────
socket.on('state_update', function (d) {

  // KPI values
  document.getElementById('s-free').textContent    = d.free;
  document.getElementById('s-occ').textContent     = d.occupied;
  document.getElementById('s-pct').textContent     = d.pct + '%';
  document.getElementById('s-entries').textContent = d.entries;
  document.getElementById('s-rev').textContent     = d.revenue;

  // Occupancy bar
  const total = d.free + d.occupied;
  document.getElementById('bar-label').textContent = d.occupied + ' / ' + total;
  const fill = document.getElementById('bar-fill');
  fill.style.width      = d.pct + '%';
  fill.style.background = d.pct >= 100 ? '#ef4444' : d.pct >= 67 ? '#f59e0b' : '#22c55e';

  // Status badge
  const badge = document.getElementById('status-badge');
  badge.textContent = d.pct >= 100 ? 'FULL' : d.pct >= 67 ? 'BUSY' : 'OPEN';
  badge.className   = 'badge' + (d.pct >= 100 ? ' full' : d.pct >= 67 ? ' busy' : '');

  // Floor grid
  const fc = document.getElementById('floors-container');
  fc.innerHTML = '';
  for (let f = 1; f <= 3; f++) {
    const fd      = d.floors[f];
    const color   = FLOOR_COLORS[f];
    let slotsHTML = '';
    for (let s = 1; s <= 6; s++) {
      const sl  = fd[s];
      const cls = slotClass(sl);
      const ico = slotIcon(cls);
      const lbl = sl.status === 'OCCUPIED' ? (sl.plate || '') : (cls === 'reserved' ? 'Reserved' : '');
      slotsHTML += `<div class="slot ${cls}">
        <span class="icon">${ico}</span>
        S${s}<br>
        <small>${lbl}</small>
      </div>`;
    }
    fc.insertAdjacentHTML('beforeend', `
      <div class="floor-card">
        <div class="floor-title" style="color:${color}">FLOOR ${f}</div>
        <div class="slots">${slotsHTML}</div>
      </div>`);
  }

  // ML prediction bars
  if (d.predictions && d.predictions.length) {
    const maxV    = Math.max(...d.predictions.map(p => p[1])) || 1;
    const pbars   = d.predictions.map(([h, v]) => {
      const ph    = Math.round((v / maxV) * 52) + 8;
      const color = v / maxV > 0.8 ? '#ef4444' : v / maxV > 0.5 ? '#f59e0b' : '#3b82f6';
      return `<div class="predict-bar" style="height:${ph}px;background:${color}">${String(h).padStart(2,'0')}h</div>`;
    }).join('');
    document.getElementById('predict-bars').innerHTML = pbars;
  }

  // Alerts list
  if (d.alerts && d.alerts.length) {
    const html = d.alerts.map(([msg, ts]) => {
      const cls = msg.includes('VIP') ? 'vip' : msg.includes('HIGH') ? 'high' : '';
      return `<div class="alert-item ${cls}">[${ts}] ${msg}</div>`;
    }).join('');
    document.getElementById('alerts-list').innerHTML = html;
  }
});

// ── Connection status ─────────────────────────────────────────────────────
socket.on('connect',    () => { document.getElementById('status-badge').textContent = 'OPEN'; });
socket.on('disconnect', () => { document.getElementById('status-badge').textContent = 'OFFLINE'; });
</script>

</body>
</html>"""


_REGISTER_HTML = """<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Smart Parking — Welcome</title>
    <style>
        :root {
            --primary: #3b82f6;
            --primary-dark: #2563eb;
            --bg: #111827;
            --card-bg: rgba(31, 41, 55, 0.7);
            --text: #f9fafb;
            --text-muted: #9ca3af;
        }
        body {
            font-family: 'Inter', system-ui, -apple-system, sans-serif;
            background: var(--bg);
            background-image: radial-gradient(circle at top right, #1e3a8a, transparent), 
                              radial-gradient(circle at bottom left, #1e1b4b, transparent);
            color: var(--text);
            margin: 0;
            display: flex;
            align-items: center;
            justify-content: center;
            min-height: 100vh;
            padding: 20px;
        }
        .container {
            background: var(--card-bg);
            backdrop-filter: blur(12px);
            -webkit-backdrop-filter: blur(12px);
            border: 1px solid rgba(255, 255, 255, 0.1);
            border-radius: 24px;
            padding: 40px;
            width: 100%;
            max-width: 400px;
            box-shadow: 0 25px 50px -12px rgba(0, 0, 0, 0.5);
            animation: fadeIn 0.6s ease-out;
        }
        @keyframes fadeIn {
            from { opacity: 0; transform: translateY(20px); }
            to { opacity: 1; transform: translateY(0); }
        }
        h1 { font-size: 24px; font-weight: 800; margin-bottom: 8px; text-align: center; background: linear-gradient(to right, #60a5fa, #a78bfa); -webkit-background-clip: text; -webkit-text-fill-color: transparent; }
        p { color: var(--text-muted); text-align: center; margin-bottom: 32px; font-size: 14px; }
        .form-group { margin-bottom: 20px; }
        label { display: block; font-size: 12px; font-weight: 600; text-transform: uppercase; letter-spacing: 0.05em; color: var(--text-muted); margin-bottom: 8px; margin-left: 4px; }
        input {
            width: 100%;
            background: rgba(0, 0, 0, 0.2);
            border: 1px solid rgba(255, 255, 255, 0.1);
            border-radius: 12px;
            padding: 14px 16px;
            color: white;
            font-size: 16px;
            transition: all 0.3s;
            box-sizing: border-box;
        }
        input:focus {
            outline: none;
            border-color: var(--primary);
            box-shadow: 0 0 0 4px rgba(59, 130, 246, 0.2);
            background: rgba(0, 0, 0, 0.3);
        }
        input::placeholder { color: #4b5563; }
        button {
            width: 100%;
            background: var(--primary);
            color: white;
            border: none;
            border-radius: 12px;
            padding: 16px;
            font-size: 16px;
            font-weight: 700;
            cursor: pointer;
            transition: all 0.3s;
            margin-top: 10px;
            box-shadow: 0 10px 15px -3px rgba(59, 130, 246, 0.3);
        }
        button:hover {
            background: var(--primary-dark);
            transform: translateY(-2px);
            box-shadow: 0 20px 25px -5px rgba(59, 130, 246, 0.4);
        }
        button:active { transform: translateY(0); }
        .plate-badge {
            display: inline-block;
            background: #fbbf24;
            color: #1e1b4b;
            padding: 4px 12px;
            border-radius: 6px;
            font-weight: 800;
            font-family: monospace;
            margin-bottom: 20px;
        }
    </style>
</head>
<body>
    <div class="container">
        <h1>Welcome!</h1>
        <p>Please enter your details to complete your entry and find your parking spot.</p>
        
        <form method="POST">
            {% if plate and plate != 'Unknown' %}
            <div style="text-align: center;">
                <span class="plate-badge">{{ plate }}</span>
                <input type="hidden" name="plate" value="{{ plate }}">
            </div>
            {% else %}
            <div class="form-group">
                <label for="plate">License Plate / رقم اللوحة</label>
                <input type="text" id="plate" name="plate" placeholder="ABC-123" required autofocus>
            </div>
            {% endif %}
            
            <div class="form-group">
                <label for="name">Full Name</label>
                <input type="text" id="name" name="name" placeholder="John Doe" {% if plate and plate != 'Unknown' %}autofocus{% endif %} required>
            </div>
            
            <div class="form-group">
                <label for="phone">Phone Number</label>
                <input type="tel" id="phone" name="phone" placeholder="+20 1XX XXX XXXX" required>
            </div>

            <div class="form-group">
                <label for="email">Email (Optional)</label>
                <input type="email" id="email" name="email" placeholder="example@email.com">
            </div>

            <div class="form-group">
                <label for="vtype">Vehicle Type</label>
                <select id="vtype" name="vtype" style="width: 100%; background: rgba(0, 0, 0, 0.2); border: 1px solid rgba(255, 255, 255, 0.1); border-radius: 12px; padding: 14px 16px; color: white; font-size: 16px; transition: all 0.3s; box-sizing: border-box; appearance: none; outline: none;">
                    <option value="car" style="background: #1f2937;">Car (Standard)</option>
                    <option value="bike" style="background: #1f2937;">Motorcycle</option>
                    <option value="truck" style="background: #1f2937;">Truck / Large</option>
                </select>
            </div>
            
            <button type="submit">Complete Registration</button>
        </form>
    </div>
</body>
</html>"""

_TICKET_HTML = """<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Smart Parking — Your Ticket</title>
    <style>
        :root {
            --primary: #10b981;
            --bg: #111827;
            --card-bg: #ffffff;
            --text: #1f2937;
        }
        body {
            font-family: 'Inter', system-ui, sans-serif;
            background: var(--bg);
            margin: 0;
            display: flex;
            align-items: center;
            justify-content: center;
            min-height: 100vh;
            padding: 20px;
        }
        .ticket {
            background: var(--card-bg);
            border-radius: 32px;
            width: 100%;
            max-width: 380px;
            overflow: hidden;
            box-shadow: 0 25px 50px -12px rgba(0, 0, 0, 0.5);
            position: relative;
            animation: ticketIn 0.8s cubic-bezier(0.16, 1, 0.3, 1);
        }
        @keyframes ticketIn {
            from { opacity: 0; transform: scale(0.9) translateY(40px); }
            to { opacity: 1; transform: scale(1) translateY(0); }
        }
        .header {
            background: #1e3a8a;
            padding: 30px;
            text-align: center;
            color: white;
        }
        .header h2 { margin: 0; font-size: 20px; letter-spacing: 2px; }
        .header p { margin: 5px 0 0; opacity: 0.7; font-size: 12px; text-transform: uppercase; }
        
        .spot-section {
            background: #f8fafc;
            padding: 40px 30px;
            text-align: center;
            border-bottom: 2px dashed #e2e8f0;
        }
        .spot-label { font-size: 12px; font-weight: 600; color: #64748b; text-transform: uppercase; margin-bottom: 10px; }
        .spot-value { font-size: 64px; font-weight: 900; color: #1e3a8a; line-height: 1; }
        .floor-label { font-size: 18px; font-weight: 700; color: #3b82f6; margin-top: 5px; }

        .details { padding: 30px; }
        .row { display: flex; justify-content: space-between; margin-bottom: 15px; }
        .row:last-child { margin-bottom: 0; }
        .lbl { font-size: 12px; font-weight: 600; color: #94a3b8; text-transform: uppercase; }
        .val { font-size: 15px; font-weight: 700; color: #1e293b; }

        .footer {
            padding: 20px 30px 40px;
            text-align: center;
        }
        .barcode {
            height: 40px;
            background: linear-gradient(90deg, #000 2px, transparent 2px, transparent 4px, #000 4px, #000 5px, transparent 5px, transparent 8px, #000 8px, #000 11px, transparent 11px, transparent 12px, #000 12px, #000 13px, transparent 13px, transparent 15px, #000 15px, #000 16px, transparent 16px, transparent 18px, #000 18px, #000 22px, transparent 22px, transparent 24px, #000 24px);
            margin-bottom: 20px;
            opacity: 0.8;
        }
        .success-badge {
            background: #ecfdf5;
            color: #059669;
            padding: 6px 16px;
            border-radius: 20px;
            font-size: 12px;
            font-weight: 700;
            display: inline-block;
            margin-bottom: 10px;
        }
    </style>
</head>
<body>
    <div class="ticket">
        <div class="header">
            <h2>SMART PARKING</h2>
            <p>Official Digital Receipt</p>
        </div>
        
        <div class="spot-section">
            {% if is_new %}
            <div class="success-badge">REGISTRATION COMPLETE</div>
            {% endif %}
            
            {% if is_receipt %}
            <div class="success-badge" style="background:#fef3c7; color:#d97706;">PAYMENT RECEIPT</div>
            <div class="spot-label">Total Amount Paid</div>
            <div class="spot-value" style="font-size: 48px;">{{ fee }} <small style="font-size:16px;">EGP</small></div>
            {% else %}
            <div class="spot-label">Your Parking Slot</div>
            <div class="spot-value">S{{ slot }}</div>
            <div class="floor-label">{{ floor_name }}</div>
            {% endif %}
        </div>

        <div class="details">
            <div class="row">
                <span class="lbl">Plate Number</span>
                <span class="val">{{ plate }}</span>
            </div>
            <div class="row">
                <span class="lbl">Entry Time</span>
                <span class="val">{{ entry }}</span>
            </div>
            {% if is_receipt %}
            <div class="row">
                <span class="lbl">Exit Time</span>
                <span class="val">{{ exit }}</span>
            </div>
            {% endif %}
            <div class="row">
                <span class="lbl">Session ID</span>
                <span class="val">#{{ session_id }}</span>
            </div>
        </div>

        <div class="footer">
            <div class="barcode"></div>
            <p style="font-size: 11px; color: #94a3b8;">Please keep this screen for your records.</p>
        </div>
    </div>
</body>
</html>"""


# ══════════════════════════════════════════════════════════════════════════════
#   STATE DICT SCHEMA
#   The `state_getter` callable passed to start_web_server() must return
#   a dict matching this shape (produced by SmartParkingApp._get_web_state):
#
#   {
#     "free":        int,           total free slots
#     "occupied":    int,           total occupied slots
#     "pct":         int,           occupancy percentage 0-100
#     "entries":     int,           cumulative total entries
#     "revenue":     float,         total revenue EGP
#     "floors": {
#       1: { 1: {"status": "FREE"|"OCCUPIED", "plate": str|None, "reserved": bool}, ... },
#       2: { ... },
#       3: { ... },
#     },
#     "predictions": [(hour, count), ...],   from OccupancyPredictor
#     "alerts":      [(message, timestamp), ...],
#   }
# ══════════════════════════════════════════════════════════════════════════════


def start_web_server(state_getter, port: int = WEB_PORT):
    """
    Start the Flask + SocketIO web dashboard in background daemon threads.

    Parameters
    ----------
    state_getter : callable() -> dict
        Zero-argument function that returns the current parking state dict.
        Called every 1.5 seconds by the push loop.
    port : int
        TCP port for the HTTP server (default: 5000).

    Returns
    -------
    (app, sio) : (Flask, SocketIO) or (None, None)
        Returns (None, None) if flask/flask-socketio are not installed.

    Example
    -------
    >>> app, sio = start_web_server(my_app._get_web_state, port=5000)
    >>> # now open http://localhost:5000 in any browser
    """
    if not FLASK_AVAILABLE:
        print("[web_dashboard] Flask not installed — web dashboard disabled.")
        print("                Run: pip install flask flask-socketio")
        return None, None

    flask_app = Flask(__name__)
    flask_app.config["SECRET_KEY"] = "smart_parking_secret_2024"

    sio = SocketIO(
        flask_app,
        cors_allowed_origins="*",
        async_mode="threading",
        logger=False,
        engineio_logger=False,
    )

    # ── Route: serve the dashboard page ──────────────────────────────────────
    @flask_app.route("/")
    def index():
        return render_template_string(_WEB_HTML)

    # ── Route: simple health-check endpoint ──────────────────────────────────
    @flask_app.route("/health")
    def health():
        return {"status": "ok", "port": port}

    # ──────────────────────────────────────────────────────────────────────────
    #   REST API — Mobile App Integration
    #   All endpoints return JSON.
    #   No direct GUI coupling — uses DB + SocketIO events.
    # ──────────────────────────────────────────────────────────────────────────

    from flask import jsonify, request as _req
    from api_server import notify_occupancy_update

    _wd_db = ParkingDB()
    _wd_engine = DynamicPricingEngine()

    def _wd_calculate_fee(plate, open_sess):
        """Calculate parking fee using dynamic pricing engine."""
        from datetime import datetime
        entry_t = open_sess["entry_time"]
        exit_t = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        is_vip = bool(open_sess.get("is_vip", 0))
        vtype = open_sess.get("vehicle_type", "car")

        total = NUM_FLOORS * NUM_SLOTS
        with _wd_db._lock:
            cur = _wd_db.conn.cursor()
            cur.execute("SELECT COUNT(*) FROM sessions WHERE exit_time IS NULL")
            occ_count = cur.fetchone()[0]
        occ_pct = round((min(occ_count, total) / total) * 100, 1) if total > 0 else 0

        has_pre = _wd_db.has_confirmed_booking(plate)
        result = _wd_engine.calculate_dynamic_fee(
            entry_t, exit_t, plate, is_vip, _wd_db,
            occupancy_pct=occ_pct, has_prebooking=has_pre, vtype=vtype
        )
        return result["final_fee"], result["duration_m"], result["tier"]

    @flask_app.route("/register", methods=["GET", "POST"])
    def register_page():
        plate = _req.args.get("plate", "")
        
        customer = None
        if plate:
            try:
                customer = _wd_db.get_customer(plate.upper())
            except Exception:
                pass

        is_already_real = False
        if customer:
            c_dict = dict(customer)
            if c_dict.get("name") != "New Customer" and c_dict.get("phone"):
                is_already_real = True
            
        if _req.method == "GET" and is_already_real:
            return "Customer already registered. Please proceed to the gate."

        if _req.method == "POST":
            post_plate = _req.form.get("plate", "").strip().upper()
            if post_plate:
                plate = post_plate
                
            if not plate:
                return "Plate is required", 400

            name = _req.form.get("name", "Anonymous")
            phone = _req.form.get("phone", "")
            email = _req.form.get("email", "")
            
            try:
                _wd_db.register_customer(plate.upper(), name, phone, email, is_vip=0)
                
                # Check if already inside
                if _wd_db.get_open_session(plate.upper()):
                    return "Vehicle is already inside."

                # Process entry via DB + AI routing (no GUI coupling)
                from core import ai_route
                building_state = _wd_db.get_building_state()
                result = ai_route(building_state, plate.upper(), 1)
                if result:
                    floor, slot = result
                    is_vip = 1 if plate.upper() in VIP_PLATES else 0
                    session_id = _wd_db.log_entry(plate.upper(), floor, slot, is_vip=is_vip, vtype="car")
                    _wd_db.increment_heatmap(floor, slot)
                    notify_occupancy_update({
                        "event": "entry", "plate": plate.upper(),
                        "floor": floor, "slot": slot, "manual": False
                    })
                    
                    # Open physical gate
                    sio.emit('gate_trigger', {"gate": "entry", "action": "open"})

                    session = _wd_db.get_open_session(plate.upper())
                    if session:
                        return render_template_string("""
                            <script>window.location.href = "/ticket?plate={{plate}}&session_id={{sid}}&floor={{fl}}&slot={{sl}}&entry={{en}}&is_new=1";</script>
                        """, plate=plate.upper(), sid=session["id"], fl=session["floor"],
                            sl=session["slot"], en=session["entry_time"])
            except Exception as e:
                print(f"[web_dashboard] Register error: {e}")

            return render_template_string(_TICKET_HTML, plate=plate.upper(), is_new=True)
            
        return render_template_string(_REGISTER_HTML, plate=plate)

    @flask_app.route("/receipt/<plate>")
    def view_receipt(plate):
        import os
        from flask import send_from_directory
        receipt_dir = os.path.abspath("receipts")
        if not os.path.exists(receipt_dir):
            return "No receipts directory found", 404
        files = [f for f in os.listdir(receipt_dir) if f.startswith(f"receipt_{plate}_") and f.endswith(".pdf")]
        if not files:
            return f"No receipt PDF found for plate {plate}", 404
        files.sort(reverse=True)
        return send_from_directory(receipt_dir, files[0])

    @flask_app.route("/ticket")
    def ticket_page():
        plate = _req.args.get("plate", "Unknown")
        session_id = _req.args.get("session_id", "?")
        floor = _req.args.get("floor", "?")
        slot = _req.args.get("slot", "?")
        entry = _req.args.get("entry", "?")
        
        from config import FLOOR_NAMES
        f_name = FLOOR_NAMES.get(int(floor) if floor.isdigit() else 0, f"Floor {floor}")
        
        return render_template_string(_TICKET_HTML, 
                                      plate=plate, session_id=session_id, 
                                      floor_name=f_name, slot=slot, 
                                      entry=entry, is_new=False)

    @flask_app.route('/upload_entry', methods=['GET', 'POST'])
    def upload_entry_bridge():
        from api_server import handle_esp32_cam
        if _req.method == 'GET':
            return jsonify({"status": "ready", "message": "Send image via POST to this URL"}), 200
        return handle_esp32_cam(_req, "Entry")

    @flask_app.route('/upload_exit', methods=['GET', 'POST'])
    def upload_exit_bridge():
        from api_server import handle_esp32_cam
        if _req.method == 'GET':
            return jsonify({"status": "ready", "message": "Send image via POST to this URL"}), 200
        return handle_esp32_cam(_req, "Exit")

    @flask_app.route("/api/status")
    def api_status():
        try:
            state = state_getter()
            return jsonify({"ok": True, "data": state})
        except Exception as e:
            return jsonify({"ok": False, "error": str(e)}), 500

    @flask_app.route("/api/slots")
    def api_slots():
        try:
            state = state_getter()
            slots_list = []
            for f_num in range(1, NUM_FLOORS + 1):
                for s_num in range(1, NUM_SLOTS + 1):
                    sl = state.get("floors", {}).get(f_num, {}).get(s_num, {})
                    slots_list.append({
                        "floor": f_num, "slot": s_num,
                        "status": sl.get("status", "FREE"),
                        "plate": sl.get("plate"),
                        "reserved": sl.get("reserved", False),
                    })
            return jsonify({"ok": True, "slots": slots_list,
                            "occupied": state.get("occupied", 0),
                            "free": state.get("free", 0),
                            "pct": state.get("pct", 0)})
        except Exception as e:
            return jsonify({"ok": False, "error": str(e)}), 500

    @flask_app.route("/api/pricing")
    def api_pricing():
        try:
            state    = state_getter()
            occ_pct  = state.get("pct", 0)
            t = _wd_engine.get_current_tier(occ_pct)
            tier_info = {
                "label": t["label"], "multiplier": t["multiplier"],
                "current_rate": t["current_rate"], "emoji": t["emoji"],
            }
            return jsonify({
                "ok": True, "occupancy": occ_pct,
                "enabled": _wd_engine.enabled,
                "tier": tier_info,
            })
        except Exception as e:
            return jsonify({"ok": False, "error": str(e)}), 500

    @flask_app.route("/api/enter", methods=["POST"])
    def api_enter():
        """
        POST /api/enter
        Body JSON: {"plate": "ABC-123"}
        Registers vehicle entry via DB + events (no GUI coupling).
        """
        try:
            data  = _req.get_json(force=True) or {}
            plate = str(data.get("plate", "")).strip().upper()
            if not plate:
                return jsonify({"ok": False, "error": "plate is required"}), 400

            if _wd_db.get_open_session(plate):
                return jsonify({"ok": False, "error": f"{plate} is already inside"}), 409

            from core import ai_route
            building_state = _wd_db.get_building_state()
            result = ai_route(building_state, plate, 1)
            if not result:
                return jsonify({"ok": False, "error": "No available slots"}), 503

            floor, slot = result
            is_vip = 1 if plate in VIP_PLATES else 0
            session_id = _wd_db.log_entry(plate, floor, slot, is_vip=is_vip, vtype="car")
            _wd_db.increment_heatmap(floor, slot)

            notify_occupancy_update({
                "event": "entry", "plate": plate,
                "floor": floor, "slot": slot, "manual": False
            })

            return jsonify({"ok": True, "plate": plate,
                            "location": {"floor": floor, "slot": slot},
                            "session_id": session_id})
        except Exception as e:
            return jsonify({"ok": False, "error": str(e)}), 500

    @flask_app.route("/api/exit", methods=["POST"])
    def api_exit():
        """
        POST /api/exit
        Body JSON: {"plate": "ABC-123"}
        Exits vehicle and returns fee (no GUI coupling).
        """
        try:
            data  = _req.get_json(force=True) or {}
            plate = str(data.get("plate", "")).strip().upper()
            if not plate:
                return jsonify({"ok": False, "error": "plate is required"}), 400

            open_sess = _wd_db.get_open_session(plate)
            if not open_sess:
                return jsonify({"ok": False, "error": f"{plate} is not inside"}), 404

            floor = open_sess["floor"]
            slot = open_sess["slot"]
            fee, duration_m, tier = _wd_calculate_fee(plate, open_sess)

            from datetime import datetime
            exit_t = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            _wd_db.log_exit_with_fee(plate, fee, exit_t)

            notify_occupancy_update({
                "event": "exit", "plate": plate,
                "floor": floor, "slot": slot,
                "fee": fee, "duration_m": duration_m, "tier": tier
            })

            return jsonify({"ok": True, "plate": plate,
                            "fee": fee, "duration_m": duration_m, "tier": tier})
        except Exception as e:
            return jsonify({"ok": False, "error": str(e)}), 500

    @flask_app.route("/api/sessions")
    def api_sessions():
        try:
            from datetime import datetime as _dt
            date_str = _req.args.get("date", _dt.now().strftime("%Y-%m-%d"))
            plate_f  = _req.args.get("plate", "").strip().upper() or None
            sessions = _wd_db.get_sessions_by_date(date_str, plate_f)
            rows = [dict(s) for s in sessions]
            return jsonify({"ok": True, "date": date_str, "count": len(rows), "sessions": rows})
        except Exception as e:
            return jsonify({"ok": False, "error": str(e)}), 500

    # ── Push loop: emits state every 1.5 s to all connected browsers ─────────
    def _push_loop():
        while True:
            try:
                state = state_getter()
                if state:
                    sio.emit("state_update", state)
            except Exception as exc:
                # Silently skip if DB is closed or busy
                if "closed" in str(exc).lower():
                    break # Exit thread if DB is closed
            time.sleep(1.5)

    # ── Flask server thread ───────────────────────────────────────────────────
    def _run_flask():
        try:
            print(f"[web_dashboard] Attempting to start server on port {port}...")
            sio.run(
                flask_app,
                host="0.0.0.0",
                port=port,
                use_reloader=False,
                log_output=False,
                allow_unsafe_werkzeug=True,
            )
        except Exception as e:
            print(f"❌ [web_dashboard] SERVER FAILED TO START: {e}")

    threading.Thread(target=_push_loop, daemon=True, name="web-push-loop").start()
    threading.Thread(target=_run_flask,  daemon=True, name="web-flask").start()

    print(f"[web_dashboard] Dashboard running -> http://localhost:{port}")
    print(f"[web_dashboard] REST API endpoints:")
    print(f"                  GET  /api/status")
    print(f"                  GET  /api/slots")
    print(f"                  GET  /api/pricing")
    print(f"                  GET  /api/sessions?date=YYYY-MM-DD&plate=...")
    print(f"                  POST /api/enter  {{\"plate\":\"ABC\"}}")
    print(f"                  POST /api/exit   {{\"plate\":\"ABC\"}}")
    return flask_app, sio

