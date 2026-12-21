import React, { useState, useEffect } from 'react';
import toast from 'react-hot-toast';
import { valet } from '../services/api';
import { KeyRound, CarFront, CheckCircle2 } from 'lucide-react';

const ValetPanel = ({ user }) => {
  const [status, setStatus] = useState('none'); // 'none', 'parked', 'retrieving', 'delivered'
  const [notes, setNotes] = useState('');
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    if (!user?.plate) {
      setLoading(false);
      return;
    }
    
    const fetchStatus = async () => {
      try {
        const res = await valet.status(user.plate);
        setStatus(res.data.status);
      } catch (err) {
        console.error('Failed to load valet status');
      } finally {
        setLoading(false);
      }
    };
    
    fetchStatus();
    const interval = setInterval(fetchStatus, 10000);
    return () => clearInterval(interval);
  }, [user]);

  const handleRequest = async () => {
    if (!user?.plate) {
      toast.error('Please set a default license plate in Settings first.');
      return;
    }
    try {
      await valet.request(user.plate, notes);
      toast.success('Valet request sent! We are retrieving your car.');
      setStatus('retrieving');
      setNotes('');
    } catch (err) {
      toast.error('Failed to request valet.');
    }
  };

  if (loading) return <div>Loading...</div>;

  return (
    <div className="animate-fade-in glass-card text-center" style={{ padding: '40px', maxWidth: '600px', margin: '0 auto' }}>
      <h2 style={{ marginBottom: '10px' }}>Valet Service</h2>
      <p style={{ color: 'var(--text-secondary)', marginBottom: '40px' }}>Request your vehicle ahead of time and we'll have it ready for you.</p>

      {status === 'none' || status === 'parked' ? (
        <div>
          <div style={{ background: 'rgba(255,255,255,0.05)', padding: '20px', borderRadius: 'var(--radius-sm)', marginBottom: '30px' }}>
             <KeyRound size={48} color="var(--accent-primary)" style={{ margin: '0 auto 15px auto' }} />
             <h3 style={{ marginBottom: '10px' }}>Your Car is Parked</h3>
             <p style={{ margin: 0, fontSize: '0.9rem', color: 'var(--text-muted)' }}>Ready to leave? Let us know.</p>
          </div>
          <div className="form-group text-left">
            <label className="form-label">Special Notes (Optional)</label>
            <input 
              type="text" className="form-input" placeholder="e.g. Please bring it to the South Exit" 
              value={notes} onChange={(e) => setNotes(e.target.value)}
            />
          </div>
          <button className="btn btn-primary" onClick={handleRequest} style={{ width: '100%', padding: '15px' }}>
            Request Retrieval
          </button>
        </div>
      ) : status === 'retrieving' ? (
        <div className="animate-fade-in" style={{ padding: '20px' }}>
          <div className="live-indicator" style={{ width: '80px', height: '80px', margin: '0 auto 20px auto', background: 'var(--warning)', display: 'flex', alignItems: 'center', justifyContent: 'center' }}>
            <CarFront size={40} color="#fff" />
          </div>
          <h3 style={{ color: 'var(--warning)', marginBottom: '10px' }}>Retrieving Your Vehicle...</h3>
          <p style={{ color: 'var(--text-secondary)' }}>Our valet team is currently fetching your car. Please head to the valet desk.</p>
        </div>
      ) : (
        <div className="animate-fade-in" style={{ padding: '20px' }}>
          <CheckCircle2 size={80} color="var(--success)" style={{ margin: '0 auto 20px auto' }} />
          <h3 style={{ color: 'var(--success)', marginBottom: '10px' }}>Vehicle Delivered</h3>
          <p style={{ color: 'var(--text-secondary)' }}>Have a safe trip! We hope to see you again soon.</p>
          <button className="btn btn-secondary mt-4" onClick={() => setStatus('parked')}>Dismiss</button>
        </div>
      )}
    </div>
  );
};

export default ValetPanel;
