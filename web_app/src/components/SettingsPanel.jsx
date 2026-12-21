import React, { useState } from 'react';
import toast from 'react-hot-toast';
import { customer, auth } from '../services/api';

const SettingsPanel = ({ user, onUpdate }) => {
  const [formData, setFormData] = useState({
    name: user?.name || '',
    phone: user?.phone || '',
    plate: user?.plate || '',
  });

  const [passData, setPassData] = useState({
    oldPassword: '',
    newPassword: '',
    confirmPassword: ''
  });

  const handleProfileUpdate = async (e) => {
    e.preventDefault();
    try {
      const res = await customer.update(formData);
      onUpdate(res.data.user);
      toast.success('Profile updated successfully!');
    } catch (err) {
      toast.error('Failed to update profile');
    }
  };

  const handlePasswordChange = async (e) => {
    e.preventDefault();
    if (passData.newPassword !== passData.confirmPassword) {
      toast.error("Passwords don't match");
      return;
    }
    try {
      await auth.changePassword(passData.oldPassword, passData.newPassword);
      toast.success('Password changed successfully!');
      setPassData({ oldPassword: '', newPassword: '', confirmPassword: '' });
    } catch (err) {
      toast.error(err.response?.data?.msg || 'Failed to change password');
    }
  };

  return (
    <div className="animate-fade-in" style={{ display: 'flex', flexDirection: 'column', gap: '30px' }}>
      <div className="glass-card">
        <h3 style={{ marginBottom: '20px' }}>Personal Information</h3>
        <form onSubmit={handleProfileUpdate}>
          <div className="grid grid-cols-2 gap-4">
            <div className="form-group">
              <label className="form-label">Full Name</label>
              <input type="text" className="form-input" value={formData.name} onChange={(e) => setFormData({...formData, name: e.target.value})} />
            </div>
            <div className="form-group">
              <label className="form-label">Phone Number</label>
              <input type="text" className="form-input" value={formData.phone} onChange={(e) => setFormData({...formData, phone: e.target.value})} />
            </div>
          </div>
          <div className="form-group" style={{ maxWidth: '50%' }}>
            <label className="form-label">Default License Plate</label>
            <input type="text" className="form-input" value={formData.plate} onChange={(e) => setFormData({...formData, plate: e.target.value})} />
            <p style={{ fontSize: '0.8rem', color: 'var(--text-muted)', marginTop: '5px' }}>Used automatically for bookings and valet requests.</p>
          </div>
          <button type="submit" className="btn btn-primary">Save Changes</button>
        </form>
      </div>

      <div className="glass-card">
        <h3 style={{ marginBottom: '20px', color: 'var(--warning)' }}>Security Settings</h3>
        <form onSubmit={handlePasswordChange}>
          <div className="form-group" style={{ maxWidth: '50%' }}>
            <label className="form-label">Current Password</label>
            <input type="password" className="form-input" value={passData.oldPassword} onChange={(e) => setPassData({...passData, oldPassword: e.target.value})} required />
          </div>
          <div className="grid grid-cols-2 gap-4">
            <div className="form-group">
              <label className="form-label">New Password</label>
              <input type="password" className="form-input" value={passData.newPassword} onChange={(e) => setPassData({...passData, newPassword: e.target.value})} required />
            </div>
            <div className="form-group">
              <label className="form-label">Confirm New Password</label>
              <input type="password" className="form-input" value={passData.confirmPassword} onChange={(e) => setPassData({...passData, confirmPassword: e.target.value})} required />
            </div>
          </div>
          <button type="submit" className="btn btn-secondary">Update Password</button>
        </form>
      </div>
    </div>
  );
};

export default SettingsPanel;
