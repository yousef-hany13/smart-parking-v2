import React, { useState, useEffect, useMemo } from 'react';
import { useNavigate } from 'react-router-dom';
import { 
  User, LogOut, FileText, Settings, Star, Car, 
  BarChart3, Activity, Zap, TrendingUp 
} from 'lucide-react';
import { booking, customer, parking, sessions } from '../services/api';
import toast from 'react-hot-toast';
import { QRCodeSVG } from 'qrcode.react';
import SettingsPanel from '../components/SettingsPanel';
import ValetPanel from '../components/ValetPanel';
import { io } from 'socket.io-client';
import { 
  AreaChart, Area, XAxis, YAxis, CartesianGrid, Tooltip, 
  ResponsiveContainer
} from 'recharts';

const DashboardPage = () => {
  const navigate = useNavigate();
  const [user, setUser] = useState(JSON.parse(localStorage.getItem('user')));
  const [bookings, setBookings] = useState([]);
  const [profile, setProfile] = useState(null);
  const [occupancy, setOccupancy] = useState(null);
  const [stats, setStats] = useState(null);
  const [activeTab, setActiveTab] = useState('bookings');
  const [history, setHistory] = useState([]);

  // ── Real-time SocketIO ────────────────────────────────────────────────────
  useEffect(() => {
    const newSocket = io(`http://${window.location.hostname}:5003`);

    newSocket.on('occupancy_update', (data) => {
      fetchOccupancy();
      if (data.event === 'entry') {
        toast.success(`🚗 Car entered: ${data.plate}`, { position: 'bottom-right' });
      } else if (data.event === 'exit') {
        toast(`🚪 Car exited: ${data.plate}`, { position: 'bottom-right' });
      }
    });

    newSocket.on('new_booking', (data) => {
      toast.success(`📅 New ${data.source} booking: ${data.plate}`, { position: 'bottom-right' });
      // Refresh this user's bookings if it's their plate
      if (user?.plate && user.plate === data.plate) {
        booking.list(user.plate).then(r => setBookings(r.data)).catch(() => {});
      }
      fetchStats();
    });

    return () => newSocket.close();
  }, [user]);

  // ── Data fetchers ─────────────────────────────────────────────────────────
  const fetchOccupancy = async () => {
    try {
      const res = await parking.getPricing();
      setOccupancy(res.data);
    } catch (err) {
      console.error('Failed to load occupancy', err);
    }
  };

  const fetchStats = async () => {
    try {
      const res = await parking.getStats();
      setStats(res.data);
    } catch (err) {
      console.error('Failed to load stats', err);
    }
  };

  useEffect(() => {
    if (!user) { navigate('/auth'); return; }

    const fetchAll = async () => {
      try {
        if (user.plate) {
          const [profileRes, bookingRes, historyRes] = await Promise.all([
            customer.profile(user.plate),
            booking.list(user.plate),
            sessions.history(user.plate),
          ]);
          setProfile(profileRes.data);
          setBookings(bookingRes.data);
          setHistory(historyRes.data);
        }
        fetchOccupancy();
        fetchStats();
      } catch (err) {
        console.error('Dashboard load error:', err);
      }
    };
    fetchAll();

    const interval = setInterval(() => {
      fetchOccupancy();
      fetchStats();
    }, 30000);
    return () => clearInterval(interval);
  }, [user, navigate]);

  // ── Handlers ──────────────────────────────────────────────────────────────
  const handleLogout = () => {
    localStorage.removeItem('token');
    localStorage.removeItem('user');
    navigate('/');
  };

  const handleUserUpdate = (updatedUser) => {
    setUser(updatedUser);
    localStorage.setItem('user', JSON.stringify(updatedUser));
  };

  const handleCancelBooking = async (bk) => {
    const bookingDT = new Date(bk.arrive_time.replace(' ', 'T'));
    const hoursLeft = (bookingDT - new Date()) / (1000 * 60 * 60);

    if (hoursLeft < 12) {
      toast.error(`Cannot cancel within 12 hours of booking time!`, {
        duration: 5000,
        style: { background: '#7f1d1d', color: '#fca5a5' }
      });
      return;
    }

    if (!window.confirm('Are you sure you want to cancel this booking?')) return;

    try {
      await booking.cancel(bk.id);
      toast.success('Booking cancelled successfully.');
      const res = await booking.list(user.plate);
      setBookings(res.data);
    } catch (err) {
      toast.error(err.response?.data?.msg || 'Failed to cancel booking.');
    }
  };

  // ── Chart data from real stats ────────────────────────────────────────────
  const chartData = useMemo(() => {
    if (!stats?.weekly_revenue || Object.keys(stats.weekly_revenue).length === 0) {
      // Fallback placeholder
      return ['Mon','Tue','Wed','Thu','Fri','Sat','Sun'].map(d => ({ name: d, revenue: 0 }));
    }
    return Object.entries(stats.weekly_revenue).map(([date, rev]) => ({
      name: new Date(date + 'T00:00:00').toLocaleDateString('en', { weekday: 'short' }),
      revenue: rev,
    }));
  }, [stats]);

  if (!user) return null;

  // ── JSX ───────────────────────────────────────────────────────────────────
  return (
    <div className="page-container container animate-fade-in" style={{ display: 'block' }}>
      <div style={{ display: 'grid', gridTemplateColumns: '260px 1fr', gap: '30px', alignItems: 'start' }}>
        
        {/* ── Sidebar ──────────────────────────────────────────────────── */}
        <div className="glass-card" style={{ padding: '30px 20px', display: 'flex', flexDirection: 'column', gap: '20px', position: 'sticky', top: '100px' }}>
          <div className="text-center" style={{ marginBottom: '20px' }}>
            <div style={{ width: '90px', height: '90px', borderRadius: '50%', background: 'linear-gradient(135deg, var(--bg-secondary), var(--bg-primary))', margin: '0 auto 15px auto', display: 'flex', alignItems: 'center', justifyContent: 'center', border: '2px solid var(--border-color)', boxShadow: '0 8px 16px rgba(0,0,0,0.2)' }}>
              <User size={45} color="var(--accent-primary)" />
            </div>
            <h3 style={{ margin: '0 0 5px 0', fontSize: '1.2rem' }}>{user.name}</h3>
            <p style={{ fontSize: '0.85rem', margin: 0, color: 'var(--text-secondary)' }}>{user.email}</p>
            {user.plate && (
              <div style={{ marginTop: '10px', display: 'inline-block', padding: '4px 12px', background: 'rgba(59,130,246,0.1)', border: '1px solid var(--accent-primary)', borderRadius: '6px', fontSize: '0.85rem', fontWeight: 'bold', color: 'var(--accent-primary)' }}>
                {user.plate}
              </div>
            )}
          </div>

          <div style={{ display: 'flex', gap: '10px', background: 'rgba(255,255,255,0.03)', padding: '12px', borderRadius: '12px', border: '1px solid var(--border-color)' }}>
            <div className="text-center" style={{ flex: 1 }}>
              <p style={{ margin: 0, fontSize: '0.75rem', color: 'var(--text-secondary)', textTransform: 'uppercase', letterSpacing: '0.5px' }}>Points</p>
              <p style={{ margin: 0, fontWeight: 'bold', color: 'var(--warning)', fontSize: '1.1rem' }}>{profile?.points || 0}</p>
            </div>
            <div style={{ width: '1px', background: 'var(--border-color)' }}></div>
            <div className="text-center" style={{ flex: 1 }}>
              <p style={{ margin: 0, fontSize: '0.75rem', color: 'var(--text-secondary)', textTransform: 'uppercase', letterSpacing: '0.5px' }}>Visits</p>
              <p style={{ margin: 0, fontWeight: 'bold', fontSize: '1.1rem' }}>{profile?.visits || 0}</p>
            </div>
          </div>

          <nav style={{ display: 'flex', flexDirection: 'column', gap: '8px', marginTop: '10px' }}>
            {[
              { id: 'bookings',  label: 'My Bookings',      icon: FileText },
              { id: 'history',   label: 'Parking History',  icon: BarChart3 },
              { id: 'valet',     label: 'Valet Service',     icon: Car },
              { id: 'analytics', label: 'System Analytics',  icon: Activity },
              { id: 'settings',  label: 'Settings',          icon: Settings },
            ].map(item => (
              <button 
                key={item.id}
                className={`btn ${activeTab === item.id ? 'btn-primary' : 'btn-secondary'}`}
                onClick={() => setActiveTab(item.id)}
                style={{ justifyContent: 'flex-start', border: 'none', background: activeTab === item.id ? 'var(--accent-primary)' : 'transparent', color: activeTab === item.id ? 'white' : 'var(--text-secondary)', padding: '12px 16px' }}
              >
                <item.icon size={18} /> {item.label}
              </button>
            ))}
            <button onClick={handleLogout} className="btn btn-secondary" style={{ justifyContent: 'flex-start', border: 'none', color: 'var(--danger)', marginTop: '20px', padding: '12px 16px' }}>
              <LogOut size={18} /> Sign Out
            </button>
          </nav>
        </div>

        {/* ── Main Content ─────────────────────────────────────────────── */}
        <div style={{ minHeight: '80vh' }}>

          {/* Live Occupancy Widget */}
          {occupancy && (
            <div className="glass-card animate-slide-up" style={{ padding: '20px 30px', marginBottom: '30px', background: 'linear-gradient(90deg, rgba(59,130,246,0.05), rgba(16,185,129,0.05))', border: '1px solid var(--border-color)', display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: '20px' }}>
                <div style={{ position: 'relative', width: '60px', height: '60px' }}>
                  <svg viewBox="0 0 36 36" style={{ width: '100%', height: '100%', transform: 'rotate(-90deg)' }}>
                    <path d="M18 2.0845 a 15.9155 15.9155 0 0 1 0 31.831 a 15.9155 15.9155 0 0 1 0 -31.831" fill="none" stroke="var(--bg-secondary)" strokeWidth="3" />
                    <path d="M18 2.0845 a 15.9155 15.9155 0 0 1 0 31.831 a 15.9155 15.9155 0 0 1 0 -31.831" fill="none" stroke="var(--accent-primary)" strokeWidth="3" strokeDasharray={`${occupancy.occupancy_pct}, 100`} />
                  </svg>
                  <div style={{ position: 'absolute', top: '50%', left: '50%', transform: 'translate(-50%,-50%)', fontSize: '0.8rem', fontWeight: 'bold' }}>
                    {Math.round(occupancy.occupancy_pct)}%
                  </div>
                </div>
                <div>
                  <h4 style={{ margin: 0, fontSize: '1.1rem' }}>Live Lot Occupancy</h4>
                  <p style={{ margin: 0, fontSize: '0.85rem', color: 'var(--text-secondary)' }}>{occupancy.available_spots} spots available right now</p>
                </div>
              </div>
              <div className="text-right">
                <div style={{ display: 'flex', alignItems: 'center', gap: '8px', color: occupancy.rate > 5 ? 'var(--warning)' : 'var(--success)', fontWeight: 'bold', fontSize: '1.2rem' }}>
                  <Zap size={18} fill="currentColor" /> {occupancy.rate} EGP/h
                </div>
                <p style={{ margin: 0, fontSize: '0.8rem', color: 'var(--text-secondary)', textTransform: 'uppercase' }}>{occupancy.tier} PRICING ACTIVE</p>
              </div>
            </div>
          )}

          {/* ── Bookings Tab ─────────────────────────────────────────── */}
          {activeTab === 'bookings' && (
            <div className="animate-fade-in">
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '25px' }}>
                <h2 style={{ margin: 0 }}>My Reservations</h2>
                <button className="btn btn-primary" onClick={() => navigate('/book')}>+ New Booking</button>
              </div>

              {bookings.length === 0 ? (
                <div className="glass-card text-center" style={{ padding: '60px 40px' }}>
                  <div style={{ width: '60px', height: '60px', borderRadius: '50%', background: 'var(--bg-secondary)', margin: '0 auto 20px auto', display: 'flex', alignItems: 'center', justifyContent: 'center' }}>
                    <FileText size={30} color="var(--text-secondary)" />
                  </div>
                  <p style={{ color: 'var(--text-secondary)', marginBottom: '25px', fontSize: '1.1rem' }}>You don't have any active bookings.</p>
                  <button className="btn btn-primary" onClick={() => navigate('/book')}>Secure a Spot Now</button>
                </div>
              ) : (
                <div style={{ display: 'flex', flexDirection: 'column', gap: '20px' }}>
                  {bookings.map((bk) => {
                    const bookingDT = new Date(bk.arrive_time.replace(' ', 'T'));
                    const hoursLeft = (bookingDT - new Date()) / (1000 * 60 * 60);
                    const canCancel = !isNaN(hoursLeft) && hoursLeft >= 12;

                    return (
                      <div key={bk.id} className="glass-card hover-lift" style={{ padding: '0', overflow: 'hidden', border: '1px solid var(--border-color)' }}>
                        <div style={{ padding: '25px 30px', display: 'flex', justifyContent: 'space-between', alignItems: 'center', background: 'rgba(255,255,255,0.02)' }}>
                          <div style={{ flex: 1 }}>
                            <div style={{ display: 'flex', alignItems: 'center', gap: '10px', marginBottom: '15px' }}>
                              <span style={{ padding: '4px 12px', background: bk.confirmed ? 'rgba(16,185,129,0.2)' : 'rgba(59,130,246,0.2)', color: bk.confirmed ? 'var(--success)' : 'var(--accent-primary)', borderRadius: '20px', fontSize: '0.75rem', fontWeight: '800', border: `1px solid ${bk.confirmed ? 'var(--success)' : 'var(--accent-primary)'}` }}>
                                {bk.confirmed ? '• CONFIRMED' : '• RESERVED'}
                              </span>
                              <span style={{ fontSize: '0.85rem', color: 'var(--text-secondary)' }}>ID: #{String(bk.id).padStart(5, '0')}</span>
                              {bk.source && <span style={{ fontSize: '0.75rem', background: 'rgba(255,255,255,0.05)', padding: '2px 8px', borderRadius: '4px', color: 'var(--text-secondary)' }}>{bk.source}</span>}
                            </div>
                            <h3 style={{ margin: '0 0 12px 0', fontSize: '1.4rem' }}>Floor {bk.floor} <span style={{ color: 'var(--text-secondary)', fontWeight: 'normal' }}>/</span> Slot {bk.slot}</h3>
                            <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '20px' }}>
                              <div>
                                <p style={{ margin: 0, fontSize: '0.75rem', color: 'var(--text-secondary)', textTransform: 'uppercase' }}>Arrival</p>
                                <p style={{ margin: 0, fontWeight: '500' }}>{bk.arrive_time}</p>
                              </div>
                              <div>
                                <p style={{ margin: 0, fontSize: '0.75rem', color: 'var(--text-secondary)', textTransform: 'uppercase' }}>Departure</p>
                                <p style={{ margin: 0, fontWeight: '500' }}>{bk.depart_time}</p>
                              </div>
                            </div>
                          </div>
                          <div style={{ textAlign: 'center', background: '#fff', padding: '12px', borderRadius: '12px', boxShadow: '0 4px 12px rgba(0,0,0,0.1)' }}>
                            <QRCodeSVG value={`BOOKING|ID:${bk.id}|PLATE:${bk.plate}`} size={90} />
                            <p style={{ fontSize: '0.65rem', color: '#000', margin: '5px 0 0 0', fontWeight: '900' }}>ENTRY PASS</p>
                          </div>
                        </div>
                        <div style={{ padding: '15px 30px', display: 'flex', justifyContent: 'space-between', alignItems: 'center', background: 'rgba(255,255,255,0.03)', borderTop: '1px solid var(--border-color)' }}>
                          <div style={{ display: 'flex', alignItems: 'center', gap: '15px' }}>
                            <Car size={18} color="var(--text-secondary)" />
                            <span style={{ fontWeight: '600' }}>{bk.plate}</span>
                          </div>
                          <div style={{ display: 'flex', gap: '12px' }}>
                            <button
                              className="btn btn-secondary"
                              onClick={() => handleCancelBooking(bk)}
                              disabled={!canCancel}
                              style={{ padding: '8px 16px', fontSize: '0.85rem', color: canCancel ? 'var(--danger)' : 'var(--text-muted)', opacity: canCancel ? 1 : 0.5 }}
                            >
                              Cancel
                            </button>
                            <button className="btn btn-primary" onClick={() => navigate('/garage')} style={{ padding: '8px 20px', fontSize: '0.85rem' }}>
                              Locate Spot
                            </button>
                          </div>
                        </div>
                      </div>
                    );
                  })}
                </div>
              )}
            </div>
          )}

          {/* ── History Tab ─────────────────────────────────────────── */}
          {activeTab === 'history' && (
            <div className="animate-fade-in">
              <h2 style={{ marginBottom: '25px' }}>Parking History</h2>
              {history.length === 0 ? (
                <div className="glass-card text-center" style={{ padding: '60px 40px' }}>
                  <p style={{ color: 'var(--text-secondary)' }}>No parking history available yet.</p>
                </div>
              ) : (
                <div style={{ display: 'grid', gap: '15px' }}>
                  {history.map((h, i) => (
                    <div key={i} className="glass-card" style={{ display: 'grid', gridTemplateColumns: '1fr 1fr 1fr', gap: '20px', alignItems: 'center' }}>
                      <div>
                        <p style={{ margin: 0, fontSize: '0.8rem', color: 'var(--text-secondary)' }}>Slot</p>
                        <p style={{ margin: 0, fontWeight: 'bold' }}>F{h.floor} / S{h.slot}</p>
                      </div>
                      <div>
                        <p style={{ margin: 0, fontSize: '0.8rem', color: 'var(--text-secondary)' }}>Duration</p>
                        <p style={{ margin: 0, fontWeight: 'bold' }}>{h.duration_min} mins</p>
                        <p style={{ margin: 0, fontSize: '0.75rem', color: 'var(--text-secondary)' }}>{h.entry_time}</p>
                      </div>
                      <div className="text-right">
                        <p style={{ margin: 0, fontSize: '0.8rem', color: 'var(--text-secondary)' }}>Fee</p>
                        <p style={{ margin: 0, fontWeight: 'bold', color: 'var(--success)', fontSize: '1.2rem' }}>{h.fee} EGP</p>
                        {h.is_vip === 1 && <span style={{ fontSize: '0.7rem', background: 'var(--warning)', color: '#000', padding: '2px 6px', borderRadius: '4px', fontWeight: 'bold' }}>VIP</span>}
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>
          )}


          {/* ── Analytics Tab ────────────────────────────────────────── */}
          {activeTab === 'analytics' && (
            <div className="animate-fade-in">
              <h2 style={{ marginBottom: '30px' }}>System Insights</h2>

              <div style={{ display: 'grid', gridTemplateColumns: 'repeat(3, 1fr)', gap: '20px', marginBottom: '30px' }}>
                <div className="glass-card" style={{ padding: '25px' }}>
                  <TrendingUp size={24} color="var(--success)" style={{ marginBottom: '15px' }} />
                  <h4 style={{ margin: 0, color: 'var(--text-secondary)', fontSize: '0.9rem' }}>Today's Entries</h4>
                  <p style={{ margin: '5px 0 0 0', fontSize: '1.8rem', fontWeight: 'bold' }}>{stats?.today_entries ?? '—'}</p>
                  <p style={{ margin: '5px 0 0 0', fontSize: '0.8rem', color: 'var(--success)' }}>Live from database</p>
                </div>
                <div className="glass-card" style={{ padding: '25px' }}>
                  <Activity size={24} color="var(--accent-primary)" style={{ marginBottom: '15px' }} />
                  <h4 style={{ margin: 0, color: 'var(--text-secondary)', fontSize: '0.9rem' }}>Avg. Duration</h4>
                  <p style={{ margin: '5px 0 0 0', fontSize: '1.8rem', fontWeight: 'bold' }}>{stats ? `${Math.round(stats.avg_duration_min)} min` : '—'}</p>
                  <p style={{ margin: '5px 0 0 0', fontSize: '0.8rem', color: 'var(--text-secondary)' }}>Per parking session</p>
                </div>
                <div className="glass-card" style={{ padding: '25px' }}>
                  <Star size={24} color="var(--warning)" style={{ marginBottom: '15px' }} />
                  <h4 style={{ margin: 0, color: 'var(--text-secondary)', fontSize: '0.9rem' }}>Today's Revenue</h4>
                  <p style={{ margin: '5px 0 0 0', fontSize: '1.8rem', fontWeight: 'bold' }}>{stats ? `${stats.today_revenue} EGP` : '—'}</p>
                  <p style={{ margin: '5px 0 0 0', fontSize: '0.8rem', color: 'var(--warning)' }}>Real-time from DB</p>
                </div>
              </div>

              <div className="glass-card" style={{ padding: '30px', marginBottom: '30px' }}>
                <h3 style={{ marginBottom: '25px', display: 'flex', alignItems: 'center', gap: '10px' }}>
                  <Activity size={20} color="var(--accent-primary)" /> Weekly Revenue (EGP)
                </h3>
                <div style={{ width: '100%', height: '300px' }}>
                  <ResponsiveContainer>
                    <AreaChart data={chartData}>
                      <defs>
                        <linearGradient id="colorRevenue" x1="0" y1="0" x2="0" y2="1">
                          <stop offset="5%" stopColor="var(--accent-primary)" stopOpacity={0.3} />
                          <stop offset="95%" stopColor="var(--accent-primary)" stopOpacity={0} />
                        </linearGradient>
                      </defs>
                      <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.05)" vertical={false} />
                      <XAxis dataKey="name" axisLine={false} tickLine={false} tick={{ fill: 'var(--text-secondary)', fontSize: 12 }} dy={10} />
                      <YAxis axisLine={false} tickLine={false} tick={{ fill: 'var(--text-secondary)', fontSize: 12 }} />
                      <Tooltip contentStyle={{ background: 'var(--bg-secondary)', border: '1px solid var(--border-color)', borderRadius: '8px' }} formatter={(v) => [`${v} EGP`, 'Revenue']} />
                      <Area type="monotone" dataKey="revenue" stroke="var(--accent-primary)" fillOpacity={1} fill="url(#colorRevenue)" strokeWidth={3} />
                    </AreaChart>
                  </ResponsiveContainer>
                </div>
              </div>

              {/* Current capacity */}
              {stats && (
                <div className="glass-card" style={{ padding: '25px' }}>
                  <h3 style={{ marginBottom: '15px' }}>Capacity Overview</h3>
                  <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: '10px' }}>
                    <span>Current Occupancy</span>
                    <span style={{ fontWeight: 'bold' }}>{stats.current_occupied} / {stats.total_capacity}</span>
                  </div>
                  <div style={{ background: 'var(--bg-secondary)', borderRadius: '10px', height: '12px', overflow: 'hidden' }}>
                    <div style={{ height: '100%', width: `${(stats.current_occupied / stats.total_capacity) * 100}%`, background: 'linear-gradient(90deg, var(--accent-primary), var(--success))', transition: 'width 0.5s ease', borderRadius: '10px' }} />
                  </div>
                  <div style={{ display: 'flex', justifyContent: 'space-between', marginTop: '10px', fontSize: '0.85rem', color: 'var(--text-secondary)' }}>
                    <span>{stats.total_capacity - stats.current_occupied} spots free</span>
                    <span>Total sessions: {stats.total_entries}</span>
                  </div>
                </div>
              )}
            </div>
          )}

          {activeTab === 'valet' && <ValetPanel user={user} />}
          {activeTab === 'settings' && <SettingsPanel user={user} onUpdate={handleUserUpdate} />}
        </div>
      </div>
    </div>
  );
};

export default DashboardPage;
