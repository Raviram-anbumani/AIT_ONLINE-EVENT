import { motion } from 'framer-motion';
import { ArrowRight, Eye, EyeOff, Lock, Mail, ShieldAlert, Sparkles, Trophy } from 'lucide-react';
import { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { toast } from 'sonner';
import { BrandLogo } from '../components/common/BrandLogo';
import { useAuth } from '../context/AuthContext';
import { DEMO_AUTH_HINT } from '../services/authService';

export default function Login() {
  const { login, loginDemo } = useAuth();
  const navigate = useNavigate();

  const [identifier, setIdentifier] = useState(DEMO_AUTH_HINT.regNo);
  const [password, setPassword] = useState(DEMO_AUTH_HINT.password);
  const [remember, setRemember] = useState(true);
  const [showPassword, setShowPassword] = useState(false);
  const [error, setError] = useState('');

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError('');
    if (!identifier.trim() || !password) {
      setError('Please enter your college email / registration number and password.');
      return;
    }

    const result = await login({ identifier, password, remember });
    if (!result.ok) {
      setError(result.error);
      return;
    }

    toast.success(`Welcome back, ${result.user.name.split(' ')[0]}!`);
    navigate('/dashboard');
  };

  const handleDemoLogin = async () => {
    const result = await loginDemo();
    if (result.ok) {
      toast.success('Signed in as demo student Raviram Anbumani.');
      navigate('/dashboard');
    } else if (result.error) {
      setError(result.error);
    }
  };

  return (
    <div className="relative flex min-h-screen items-center justify-center overflow-hidden bg-[#F6F7FC] px-4 py-10">
      {/* Subtle ambient pastel shapes */}
      <div className="pointer-events-none absolute -top-24 -left-24 h-80 w-80 rounded-full bg-[#EEE9FF] opacity-80 blur-3xl" />
      <div className="pointer-events-none absolute -bottom-24 -right-24 h-80 w-80 rounded-full bg-[#E5F8F0] opacity-80 blur-3xl" />

      <div className="relative z-10 grid w-full max-w-5xl grid-cols-1 overflow-hidden rounded-3xl border border-[#E9E9F2] bg-white shadow-xl shadow-[#7357E8]/10 lg:grid-cols-12">
        {/* Left Brand Showcase */}
        <div className="hero-gradient relative flex flex-col justify-between p-8 sm:p-10 lg:col-span-5">
          <div>
            <BrandLogo size="lg" showTagline />
            <div className="mt-6 inline-flex items-center gap-2 rounded-full bg-white/80 px-3 py-1.5 text-xs font-bold text-[#5741C8] shadow-xs">
              <Sparkles className="h-3.5 w-3.5 text-[#7357E8]" />
              December 2026 Coding Event
            </div>
            <h2 className="mt-5 text-2xl font-extrabold leading-snug text-[#252640] sm:text-3xl">
              Show up every day. Climb the December leaderboard.
            </h2>
            <p className="mt-3 text-sm leading-relaxed text-[#525573]">
              Solve one curated LeetCode challenge each day throughout December 2026, build
              unstoppable streaks, unlock badges, and compete with your campus peers.
            </p>
          </div>

          <div className="mt-8 rounded-2xl border border-white/70 bg-white/75 p-4 backdrop-blur-xs">
            <div className="flex items-center gap-3">
              <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-[#FFF5D9] text-[#A26E00]">
                <Trophy className="h-5 w-5" />
              </div>
              <div>
                <p className="text-xs font-extrabold text-[#252640]">
                  Winners Announced Jan 2027
                </p>
                <p className="text-[11px] font-medium text-[#777B98]">
                  30 daily challenges • Streak bonuses up to +100 pts
                </p>
              </div>
            </div>
          </div>
        </div>

        {/* Right Form Panel */}
        <motion.div
          initial={{ opacity: 0, x: 12 }}
          animate={{ opacity: 1, x: 0 }}
          transition={{ duration: 0.25 }}
          className="p-7 sm:p-10 lg:col-span-7"
        >
          <div className="flex items-center justify-between gap-2">
            <div>
              <h1 className="text-2xl font-extrabold text-[#252640]">Student Sign In</h1>
              <p className="mt-1 text-sm text-[#777B98]">
                Access your Dec&amp;Dash daily quests and progress.
              </p>
            </div>
          </div>

          {/* Demo Auth Notice */}
          <div className="mt-5 rounded-2xl border border-[#D6CBFF] bg-[#EEE9FF]/65 p-3.5">
            <div className="flex items-start gap-2.5">
              <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0 text-[#5741C8]" />
              <div className="text-xs text-[#252640]">
                <p className="font-bold text-[#5741C8]">Frontend Demo Mode (LocalStorage)</p>
                <p className="mt-0.5 text-[#525573]">
                  Demo account: <span className="font-bold">{DEMO_AUTH_HINT.regNo}</span> or{' '}
                  <span className="font-bold">{DEMO_AUTH_HINT.identifier}</span> • Password:{' '}
                  <span className="font-bold">{DEMO_AUTH_HINT.password}</span>
                </p>
              </div>
            </div>
          </div>

          {error && (
            <div className="mt-4 rounded-xl border border-[#FFC7C4] bg-[#FFEBE9] px-4 py-3 text-xs font-semibold text-[#C8433E]">
              {error}
            </div>
          )}

          <form onSubmit={handleSubmit} className="mt-5 space-y-4">
            <div>
              <label
                htmlFor="login-identifier"
                className="mb-1.5 block text-xs font-bold text-[#252640]"
              >
                College Email or Registration Number
              </label>
              <div className="relative">
                <Mail className="pointer-events-none absolute top-1/2 left-3.5 h-4 w-4 -translate-y-1/2 text-[#777B98]" />
                <input
                  id="login-identifier"
                  type="text"
                  value={identifier}
                  onChange={(e) => setIdentifier(e.target.value)}
                  placeholder="23BITXXX or student@svce.ac.in"
                  className="w-full rounded-xl border border-[#E9E9F2] bg-[#F6F7FC] py-2.5 pr-4 pl-10 text-sm text-[#252640] outline-none transition focus:border-[#7357E8] focus:bg-white focus:ring-3 focus:ring-[#EEE9FF]"
                />
              </div>
            </div>

            <div>
              <label
                htmlFor="login-password"
                className="mb-1.5 block text-xs font-bold text-[#252640]"
              >
                Password
              </label>
              <div className="relative">
                <Lock className="pointer-events-none absolute top-1/2 left-3.5 h-4 w-4 -translate-y-1/2 text-[#777B98]" />
                <input
                  id="login-password"
                  type={showPassword ? 'text' : 'password'}
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder="Enter your password"
                  className="w-full rounded-xl border border-[#E9E9F2] bg-[#F6F7FC] py-2.5 pr-11 pl-10 text-sm text-[#252640] outline-none transition focus:border-[#7357E8] focus:bg-white focus:ring-3 focus:ring-[#EEE9FF]"
                />
                <button
                  type="button"
                  onClick={() => setShowPassword((prev) => !prev)}
                  aria-label={showPassword ? 'Hide password' : 'Show password'}
                  className="absolute top-1/2 right-3 -translate-y-1/2 rounded-lg p-1 text-[#777B98] hover:text-[#252640]"
                >
                  {showPassword ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
                </button>
              </div>
            </div>

            <div className="flex items-center justify-between">
              <label className="inline-flex cursor-pointer items-center gap-2 text-xs font-semibold text-[#777B98]">
                <input
                  type="checkbox"
                  checked={remember}
                  onChange={(e) => setRemember(e.target.checked)}
                  className="h-4 w-4 rounded border-[#E9E9F2] accent-[#7357E8]"
                />
                Remember me on this device
              </label>
              <span className="text-xs font-medium text-[#777B98]">
                FastAPI auth ready
              </span>
            </div>

            <button
              type="submit"
              className="flex w-full items-center justify-center gap-2 rounded-xl btn-primary-gradient px-5 py-3 text-sm font-bold text-white shadow-md shadow-[#7357E8]/25 transition hover:opacity-95"
            >
              <span>Sign In to Dashboard</span>
              <ArrowRight className="h-4 w-4" />
            </button>
          </form>

          <div className="mt-4">
            <button
              type="button"
              onClick={handleDemoLogin}
              className="flex w-full items-center justify-center gap-2 rounded-xl border border-[#D6CBFF] bg-[#EEE9FF]/70 px-5 py-2.5 text-sm font-bold text-[#5741C8] transition hover:bg-[#EEE9FF]"
            >
              <Sparkles className="h-4 w-4" />
              <span>Quick Demo Login (Raviram Anbumani)</span>
            </button>
          </div>

          <p className="mt-6 text-center text-xs font-medium text-[#777B98]">
            New to Dec&amp;Dash December 2026?{' '}
            <Link to="/register" className="font-bold text-[#7357E8] hover:underline">
              Create student account
            </Link>
          </p>
        </motion.div>
      </div>
    </div>
  );
}
