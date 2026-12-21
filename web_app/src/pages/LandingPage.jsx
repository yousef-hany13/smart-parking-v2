import React, { useState, useEffect } from 'react';
import { Link } from 'react-router-dom';
import { ArrowRight, ShieldCheck, Map, CreditCard, Clock } from 'lucide-react';
import { parking } from '../services/api';

const LandingPage = () => {
  const [availableSpots, setAvailableSpots] = useState(0);
  const [totalSpots, setTotalSpots] = useState(100);

  useEffect(() => {
    const fetchAvailability = async () => {
      try {
        const { data } = await parking.getPricing();
        setAvailableSpots(data.available_spots);
        setTotalSpots(data.total_spots);
      } catch (error) {
        console.error("Failed to fetch availability:", error);
      }
    };

    fetchAvailability();
    const interval = setInterval(fetchAvailability, 10000);
    return () => clearInterval(interval);
  }, []);

  return (
    <div className="page-container">
      {/* Hero Section */}
      <section className="container" style={{ marginTop: '40px', marginBottom: '80px' }}>
        <div className="grid grid-cols-2 gap-4 items-center animate-fade-in">
          <div>
            <div style={{ display: 'flex', alignItems: 'center', gap: '10px', marginBottom: '20px' }}>
              <div className="live-indicator"></div>
              <span style={{ color: 'var(--success)', fontWeight: '600' }}>Live System</span>
            </div>
            <h1 style={{ fontSize: '4rem', marginBottom: '20px', letterSpacing: '-0.02em' }}>
              Next-Gen <br />
              <span style={{ color: 'var(--accent-primary)' }}>Smart Parking</span>
            </h1>
            <p style={{ fontSize: '1.2rem', color: 'var(--text-secondary)', marginBottom: '40px', maxWidth: '80%' }}>
              Find, book, and pay for your parking spot in seconds. Enjoy a seamless experience with our real-time tracking system.
            </p>
            <div style={{ display: 'flex', gap: '20px' }}>
              <Link to="/book" className="btn btn-primary" style={{ padding: '16px 32px', fontSize: '1.1rem' }}>
                Book Now <ArrowRight size={20} />
              </Link>
              <Link to="/dashboard" className="btn btn-secondary" style={{ padding: '16px 32px', fontSize: '1.1rem' }}>
                View Dashboard
              </Link>
            </div>
          </div>
          <div className="glass-card" style={{ textAlign: 'center', padding: '60px 40px' }}>
            <h2 style={{ fontSize: '2rem', marginBottom: '20px' }}>Available Spots</h2>
            <div style={{ 
              fontSize: '8rem', 
              fontWeight: '700', 
              color: availableSpots > 20 ? 'var(--success)' : 'var(--warning)',
              lineHeight: '1',
              marginBottom: '20px'
            }}>
              {availableSpots}
            </div>
            <p style={{ color: 'var(--text-secondary)', fontSize: '1.2rem' }}>out of {totalSpots} total spaces</p>
            <div style={{ marginTop: '40px', background: 'rgba(255,255,255,0.05)', padding: '20px', borderRadius: 'var(--radius-sm)' }}>
              <p style={{ margin: 0, display: 'flex', alignItems: 'center', justifyContent: 'center', gap: '10px' }}>
                <Clock size={20} color="var(--accent-primary)"/> 
                Updating in real-time
              </p>
            </div>
          </div>
        </div>
      </section>

      {/* Features Section */}
      <section className="container">
        <h2 className="text-center" style={{ fontSize: '2.5rem', marginBottom: '60px' }}>Why Choose Us</h2>
        <div className="grid grid-cols-3 gap-4">
          <div className="glass-card" style={{ padding: '40px 30px' }}>
            <Map size={48} color="var(--accent-primary)" style={{ marginBottom: '20px' }} />
            <h3 style={{ fontSize: '1.5rem', marginBottom: '15px' }}>Real-time Availability</h3>
            <p>Check spot availability before you even leave your house. No more circling around looking for space.</p>
          </div>
          <div className="glass-card" style={{ padding: '40px 30px' }}>
            <CreditCard size={48} color="var(--accent-primary)" style={{ marginBottom: '20px' }} />
            <h3 style={{ fontSize: '1.5rem', marginBottom: '15px' }}>Easy Payments</h3>
            <p>Pay securely via Credit Card, Fawry, or Mobile Wallets directly from the platform.</p>
          </div>
          <div className="glass-card" style={{ padding: '40px 30px' }}>
            <ShieldCheck size={48} color="var(--accent-primary)" style={{ marginBottom: '20px' }} />
            <h3 style={{ fontSize: '1.5rem', marginBottom: '15px' }}>Secure Facility</h3>
            <p>24/7 monitoring, automated entry/exit systems, and dedicated valet services available.</p>
          </div>
        </div>
      </section>
    </div>
  );
};

export default LandingPage;
