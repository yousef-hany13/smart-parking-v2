import React, { useState, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import { ArrowLeft, Box } from 'lucide-react';
import { parking } from '../services/api';
import toast from 'react-hot-toast';

const VirtualGarage = () => {
  const navigate = useNavigate();
  const [floors, setFloors] = useState([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    const fetchStatus = async () => {
      try {
        const res = await parking.getStatus();
        // Transform API data to component format
        const transformed = res.data.map(f => {
          const spots = [];
          for (let s = 1; s <= f.total_slots; s++) {
            const slotKey = String(s);
            spots.push({
              id: s,
              occupied: f.occupied_slots[slotKey] !== undefined,
              reserved: f.reserved_slots?.includes(s) || f.reserved_slots?.includes(slotKey),
              plate: f.occupied_slots[slotKey] || null
            });
          }
          return {
            id: f.floor,
            name: `Floor ${f.floor}`,
            spots
          };
        });
        setFloors(transformed);
      } catch (err) {
        toast.error('Failed to load live garage state');
      } finally {
        setLoading(false);
      }
    };
    fetchStatus();
    const interval = setInterval(fetchStatus, 10000);
    return () => clearInterval(interval);
  }, []);

  if (loading) return <div className="page-container container text-center">Loading 3D View...</div>;

  return (
    <div className="page-container container animate-fade-in">
      <div style={{ marginBottom: '30px', display: 'flex', alignItems: 'center', gap: '20px' }}>
        <button onClick={() => navigate(-1)} className="btn btn-secondary" style={{ padding: '8px' }}>
          <ArrowLeft size={20} />
        </button>
        <h1 style={{ margin: 0 }}>3D Virtual Garage</h1>
      </div>

      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(300px, 1fr))', gap: '30px' }}>
        {floors.map(floor => (
          <div key={floor.id} className="glass-card" style={{ padding: '30px' }}>
            <h2 style={{ marginBottom: '20px', fontSize: '1.5rem', color: 'var(--accent-primary)' }}>{floor.name}</h2>
            
            {/* 3D Representation Wrapper */}
            <div style={{ 
              perspective: '1000px',
              height: '250px',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
              background: 'rgba(0,0,0,0.2)',
              borderRadius: '12px',
              overflow: 'hidden'
            }}>
              <div style={{ 
                transform: 'rotateX(45deg) rotateZ(-30deg)',
                transformStyle: 'preserve-3d',
                width: '80%',
                display: 'grid',
                gridTemplateColumns: 'repeat(3, 1fr)',
                gap: '15px'
              }}>
                {floor.spots.map(spot => (
                  <div key={spot.id} style={{ 
                    height: '60px', 
                    background: spot.occupied 
                      ? 'rgba(239, 68, 68, 0.4)' 
                      : spot.reserved 
                        ? 'rgba(251, 191, 36, 0.3)' 
                        : 'rgba(34, 197, 94, 0.2)',
                    border: `2px solid ${spot.occupied ? 'var(--danger)' : spot.reserved ? 'var(--warning)' : 'var(--success)'}`,
                    borderRadius: '6px',
                    position: 'relative',
                    transformStyle: 'preserve-3d',
                    display: 'flex',
                    alignItems: 'center',
                    justifyContent: 'center',
                    transition: 'all 0.3s ease'
                  }}>
                    {/* The 3D Car Placeholder */}
                    {spot.occupied && (
                      <div style={{ 
                        width: '40px',
                        height: '25px',
                        background: 'var(--accent-primary)',
                        transform: 'translateZ(10px)',
                        boxShadow: '0 0 15px rgba(59, 130, 246, 0.5)',
                        borderRadius: '4px',
                        display: 'flex',
                        alignItems: 'center',
                        justifyContent: 'center'
                      }}>
                        <span style={{ fontSize: '0.4rem', color: 'white', fontWeight: 'bold' }}>{spot.plate}</span>
                      </div>
                    )}
                    {spot.reserved && !spot.occupied && (
                      <span style={{ fontSize: '0.6rem', color: 'var(--warning)', fontWeight: 'bold' }}>RSVD</span>
                    )}
                    <span style={{ 
                      position: 'absolute', 
                      bottom: '-20px', 
                      fontSize: '0.7rem', 
                      color: 'var(--text-secondary)' 
                    }}>S{spot.id}</span>
                  </div>
                ))}
              </div>
            </div>
            
            <div style={{ marginTop: '40px', display: 'flex', justifyContent: 'space-between', fontSize: '0.9rem' }}>
              <span>Total: {floor.spots.length}</span>
              <span style={{ color: 'var(--success)' }}>Free: {floor.spots.filter(s => !s.occupied).length}</span>
            </div>
          </div>
        ))}
      </div>

      <div className="glass-card" style={{ marginTop: '30px', padding: '20px' }}>
        <p style={{ margin: 0, color: 'var(--text-secondary)' }}>
          <Box size={16} style={{ display: 'inline', verticalAlign: 'text-top', marginRight: '8px' }} />
          This 3D view is synchronized with the real-time sensors of the Smart Parking system.
        </p>
      </div>
    </div>
  );
};

export default VirtualGarage;
