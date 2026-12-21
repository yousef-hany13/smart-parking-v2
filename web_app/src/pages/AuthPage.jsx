import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { auth } from '../services/api';
import toast from 'react-hot-toast';
import { motion } from 'framer-motion';

const AuthPage = () => {
  const [isLogin, setIsLogin] = useState(true);
  const [formData, setFormData] = useState({
    email: '', password: '', name: '', phone: '', plate: ''
  });
  const navigate = useNavigate();

  const handleChange = (e) => setFormData({ ...formData, [e.target.name]: e.target.value });

  const handleSubmit = async (e) => {
    e.preventDefault();
    try {
      if (isLogin) {
        const res = await auth.login(formData.email, formData.password);
        localStorage.setItem('token', res.data.access_token);
        localStorage.setItem('user', JSON.stringify(res.data.user));
        toast.success('Logged in successfully!');
        navigate('/dashboard');
      } else {
        await auth.signup(formData);
        toast.success('Account created! Please log in.');
        setIsLogin(true);
      }
    } catch (err) {
      toast.error(err.response?.data?.msg || 'An error occurred');
    }
  };

  return (
    <div className="page-container container flex justify-center items-center" style={{ minHeight: '80vh' }}>
      <motion.div 
        initial={{ opacity: 0, y: 20 }}
        animate={{ opacity: 1, y: 0 }}
        className="glass-card" 
        style={{ width: '100%', maxWidth: '400px', padding: '40px' }}
      >
        <h2 className="text-center mb-8">{isLogin ? 'Welcome Back' : 'Create Account'}</h2>
        <form onSubmit={handleSubmit}>
          {!isLogin && (
            <>
              <div className="form-group">
                <label className="form-label">Full Name</label>
                <input type="text" name="name" className="form-input" onChange={handleChange} required />
              </div>
              <div className="form-group">
                <label className="form-label">Phone</label>
                <input type="tel" name="phone" className="form-input" onChange={handleChange} />
              </div>
              <div className="form-group">
                <label className="form-label">License Plate (Optional)</label>
                <input type="text" name="plate" className="form-input" placeholder="e.g. ABC-1234" onChange={handleChange} />
              </div>
            </>
          )}
          <div className="form-group">
            <label className="form-label">Email</label>
            <input type="email" name="email" className="form-input" onChange={handleChange} required />
          </div>
          <div className="form-group">
            <label className="form-label">Password</label>
            <input type="password" name="password" className="form-input" onChange={handleChange} required />
          </div>
          <button type="submit" className="btn btn-primary w-100" style={{ width: '100%', marginTop: '10px' }}>
            {isLogin ? 'Sign In' : 'Sign Up'}
          </button>
        </form>
        <p className="text-center mt-4">
          {isLogin ? "Don't have an account? " : "Already have an account? "}
          <span 
            style={{ color: 'var(--accent-primary)', cursor: 'pointer', fontWeight: 'bold' }} 
            onClick={() => setIsLogin(!isLogin)}
          >
            {isLogin ? 'Sign Up' : 'Log In'}
          </span>
        </p>
      </motion.div>
    </div>
  );
};

export default AuthPage;
