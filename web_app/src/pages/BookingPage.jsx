import React, { useState, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import { Calendar, Clock, CreditCard } from 'lucide-react';
import { booking, payment } from '../services/api';
import toast from 'react-hot-toast';
import ParkingMap from '../components/ParkingMap';

const BookingPage = () => {
  const navigate = useNavigate();
  const user = JSON.parse(localStorage.getItem('user'));
  
  useEffect(() => {
    if (!user) {
      toast.error('Please sign in to book a spot');
      navigate('/auth');
    }
  }, [user, navigate]);

  const [step, setStep] = useState(1);
  const [formData, setFormData] = useState({
    plateNumber: user?.plate || '',
    date: new Date().toISOString().split('T')[0],
    time: '12:00',
    duration: '1',
    selectedSpot: null
  });
  const [paymentRef, setPaymentRef] = useState(null);

  const handleChange = (e) => setFormData({ ...formData, [e.target.name]: e.target.value });

  const handleNext = (e) => {
    e.preventDefault();
    if (!formData.plateNumber) {
      toast.error('Please enter a license plate number');
      return;
    }
    setStep(2);
  };

  const initiatePayment = async (e) => {
    e.preventDefault();
    try {
      const amount = parseInt(formData.duration) * 15;
      const res = await payment.initiate({ plate: formData.plateNumber, amount, method: 'Credit Card' });
      setPaymentRef(res.data.payment_ref);
      
      // Simulate confirming payment and creating booking
      await payment.verify(res.data.payment_ref);
      
      const arriveTime = `${formData.date} ${formData.time}:00`;
      
      // Calculate depart time
      const departDate = new Date(`${formData.date}T${formData.time}`);
      departDate.setHours(departDate.getHours() + parseInt(formData.duration));
      const departStr = departDate.toISOString().replace('T', ' ').substring(0, 19);

      await booking.create({
        plate: formData.plateNumber.toUpperCase(),
        arrive: arriveTime,
        depart: departStr,
        floor_pref: formData.selectedSpot ? formData.selectedSpot.floor : 1,
        source: 'Web'
      });
      
      toast.success('Booking Confirmed!');
      setStep(3);
    } catch (err) {
      toast.error(err.response?.data?.msg || 'Failed to process booking');
    }
  };

  if (!user) return null;

  return (
    <div className="page-container container animate-fade-in" style={{ maxWidth: '800px' }}>
      <h1 className="text-center" style={{ marginBottom: '40px' }}>Book a Spot</h1>
      
      <div className="glass-card">
        {/* Progress bar */}
        <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: '40px', position: 'relative' }}>
          <div style={{ position: 'absolute', top: '50%', left: '0', right: '0', height: '2px', background: 'var(--border-color)', zIndex: 0 }}></div>
          {[1, 2, 3].map(num => (
            <div key={num} style={{ 
              width: '40px', height: '40px', borderRadius: '50%', 
              background: step >= num ? 'var(--accent-primary)' : 'var(--bg-secondary)',
              color: step >= num ? 'white' : 'var(--text-secondary)',
              display: 'flex', alignItems: 'center', justifyContent: 'center',
              fontWeight: 'bold', zIndex: 1, border: '2px solid var(--bg-primary)'
            }}>
              {num}
            </div>
          ))}
        </div>

        {step === 1 && (
          <form onSubmit={handleNext}>
            <h2 style={{ marginBottom: '20px' }}>Vehicle Details</h2>
            <div className="form-group">
              <label className="form-label">License Plate Number</label>
              <input 
                type="text" name="plateNumber" className="form-input" 
                placeholder="e.g. ABC-1234" value={formData.plateNumber} onChange={handleChange} required
              />
            </div>
            <div className="grid grid-cols-2 gap-4">
              <div className="form-group">
                <label className="form-label">Date</label>
                <div style={{ position: 'relative' }}>
                  <input type="date" name="date" className="form-input" value={formData.date} onChange={handleChange} required />
                  <Calendar size={18} style={{ position: 'absolute', right: '15px', top: '15px', color: 'var(--text-secondary)' }} />
                </div>
              </div>
              <div className="form-group">
                <label className="form-label">Time</label>
                <div style={{ position: 'relative' }}>
                  <input type="time" name="time" className="form-input" value={formData.time} onChange={handleChange} required />
                  <Clock size={18} style={{ position: 'absolute', right: '15px', top: '15px', color: 'var(--text-secondary)' }} />
                </div>
              </div>
            </div>
            <div className="form-group">
              <label className="form-label">Duration (Hours)</label>
              <select name="duration" className="form-input" value={formData.duration} onChange={handleChange}>
                {[1,2,3,4,5,6,12,24].map(h => <option key={h} value={h}>{h} Hour{h>1?'s':''}</option>)}
              </select>
            </div>
            
            <ParkingMap onSelectSpot={(spot) => setFormData({ ...formData, selectedSpot: spot })} />

            <button type="submit" className="btn btn-primary" style={{ width: '100%', marginTop: '30px' }}>
              Continue to Payment
            </button>
          </form>
        )}

        {step === 2 && (
          <form onSubmit={initiatePayment}>
            <h2 style={{ marginBottom: '20px' }}>Payment Method</h2>
            <div style={{ display: 'flex', flexDirection: 'column', gap: '15px', marginBottom: '30px' }}>
              {['Credit Card', 'Fawry', 'Mobile Wallet'].map((method, idx) => (
                <label key={idx} style={{ 
                  display: 'flex', alignItems: 'center', gap: '15px', padding: '20px', 
                  border: '1px solid var(--border-color)', borderRadius: 'var(--radius-sm)',
                  cursor: 'pointer'
                }}>
                  <input type="radio" name="paymentMethod" value={method} defaultChecked={idx===0} />
                  <CreditCard size={24} color={idx===0 ? 'var(--accent-primary)' : 'var(--text-secondary)'} />
                  <span style={{ fontSize: '1.1rem', fontWeight: '500' }}>{method}</span>
                </label>
              ))}
            </div>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '20px', padding: '20px', background: 'rgba(255,255,255,0.05)', borderRadius: 'var(--radius-sm)' }}>
              <span>Total Amount:</span>
              <span style={{ fontSize: '1.5rem', fontWeight: 'bold', color: 'var(--success)' }}>
                {parseInt(formData.duration) * 15} EGP
              </span>
            </div>
            <div style={{ display: 'flex', gap: '15px' }}>
              <button type="button" className="btn btn-secondary" style={{ flex: 1 }} onClick={() => setStep(1)}>Back</button>
              <button type="submit" className="btn btn-primary" style={{ flex: 2 }}>Confirm & Pay</button>
            </div>
          </form>
        )}

        {step === 3 && (
          <div className="text-center" style={{ padding: '40px 20px' }}>
            <div style={{ 
              width: '80px', height: '80px', borderRadius: '50%', background: 'rgba(16, 185, 129, 0.2)', 
              display: 'flex', alignItems: 'center', justifyContent: 'center', margin: '0 auto 20px auto'
            }}>
              <div style={{ width: '40px', height: '40px', borderRadius: '50%', background: 'var(--success)' }}></div>
            </div>
            <h2 style={{ marginBottom: '15px' }}>Booking Successful!</h2>
            <p style={{ color: 'var(--text-secondary)', marginBottom: '30px' }}>
              Your spot has been reserved. A confirmation email and QR code have been sent to you.
            </p>
            <button className="btn btn-primary" onClick={() => navigate('/dashboard')}>View My Bookings</button>
          </div>
        )}
      </div>
    </div>
  );
};

export default BookingPage;
