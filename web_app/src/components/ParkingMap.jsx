import React, { useState, useEffect } from 'react';
import { parking } from '../services/api';
import toast from 'react-hot-toast';

const ParkingMap = ({ onSelectSpot }) => {
  const [status, setStatus] = useState([]);
  const [loading, setLoading] = useState(true);
  const [selected, setSelected] = useState(null);

  useEffect(() => {
    const fetchStatus = async () => {
      try {
        const res = await parking.getStatus();
        setStatus(res.data);
      } catch (err) {
        toast.error('Failed to load parking map');
      } finally {
        setLoading(false);
      }
    };
    fetchStatus();
    const interval = setInterval(fetchStatus, 10000);
    return () => clearInterval(interval);
  }, []);

  const handleSelect = (floor, slot) => {
    setSelected({ floor, slot });
    if (onSelectSpot) onSelectSpot({ floor, slot });
  };

  if (loading) return <div className="text-center" style={{ padding: '20px' }}>Loading Map...</div>;

  return (
    <div style={{ marginTop: '20px' }}>
      <h3 style={{ marginBottom: '15px' }}>Select a Parking Spot (Optional)</h3>
      <div style={{ display: 'flex', gap: '20px', flexDirection: 'column' }}>
        {status.map((floorData) => (
          <div key={floorData.floor} className="glass-card" style={{ padding: '15px' }}>
            <h4 style={{ marginBottom: '10px' }}>Floor {floorData.floor}</h4>
            <div style={{ display: 'flex', gap: '10px', flexWrap: 'wrap' }}>
              {Array.from({ length: floorData.total_slots || 0 }, (_, i) => i + 1).map((slot) => {
                const slotKey = String(slot);
                const isOccupied = floorData.occupied_slots[slotKey] !== undefined;
                const isReserved = floorData.reserved_slots?.includes(slot) || floorData.reserved_slots?.includes(slotKey);
                const isSelected = selected?.floor === floorData.floor && selected?.slot === slot;
                
                const getSlotColor = () => {
                  if (isOccupied) return 'var(--danger)';
                  if (isReserved) return 'var(--warning)';
                  if (isSelected) return 'var(--accent-glow)';
                  return 'var(--bg-secondary)';
                };

                return (
                  <button
                    key={slot}
                    disabled={isOccupied || isReserved}
                    onClick={() => handleSelect(floorData.floor, slot)}
                    style={{
                      width: '40px',
                      height: '60px',
                      borderRadius: '4px',
                      border: isSelected ? '2px solid var(--accent-primary)' : '1px solid var(--border-color)',
                      background: getSlotColor(),
                      color: (isOccupied || isReserved) ? '#fff' : 'var(--text-primary)',
                      cursor: (isOccupied || isReserved) ? 'not-allowed' : 'pointer',
                      display: 'flex',
                      alignItems: 'center',
                      justifyContent: 'center',
                      fontWeight: 'bold',
                      opacity: (isOccupied || isReserved) ? 0.6 : 1,
                      transition: 'all 0.2s'
                    }}
                  >
                    {slot}
                  </button>
                );
              })}
            </div>
          </div>
        ))}
      </div>
      <div style={{ display: 'flex', gap: '15px', marginTop: '15px', justifyContent: 'center' }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: '5px' }}>
          <div style={{ width: '15px', height: '15px', background: 'var(--bg-secondary)', border: '1px solid var(--border-color)' }}></div> Available
        </div>
        <div style={{ display: 'flex', alignItems: 'center', gap: '5px' }}>
          <div style={{ width: '15px', height: '15px', background: 'var(--danger)' }}></div> Occupied
        </div>
        <div style={{ display: 'flex', alignItems: 'center', gap: '5px' }}>
          <div style={{ width: '15px', height: '15px', background: 'var(--warning)' }}></div> Reserved
        </div>
        <div style={{ display: 'flex', alignItems: 'center', gap: '5px' }}>
          <div style={{ width: '15px', height: '15px', background: 'var(--accent-glow)', border: '2px solid var(--accent-primary)' }}></div> Selected
        </div>
      </div>
    </div>
  );
};

export default ParkingMap;
