import { motion } from 'framer-motion';
import {
  AlertCircle,
  ArrowRight,
  Eye,
  EyeOff,
  HelpCircle,
  Lock,
  Mail,
  ShieldCheck,
  Terminal,
} from 'lucide-react';
import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { toast } from 'sonner';
import { BrandLogo } from '../../components/common/BrandLogo';
import { useAdminAuth } from '../auth/AdminAuthContext';

export default function AdminLogin() {
  const { login } = useAdminAuth();
  const navigate = useNavigate();

  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [remember, setRemember] = useState(false);
  const [showPassword, setShowPassword] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState('');
  const [showForgotInfo, setShowForgotInfo] = useState(false);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError('');

    if (!email.trim() || !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email.trim())) {
      setError('Please enter a valid administrator email address.');
      return;
    }
    if (!password) {
      setError('Please enter your administrator password.');
      return;
    }

    setSubmitting(true);
    const result = await login({ email, password, remember });
    setSubmitting(false);
    if (!result.ok) {
      setError(result.error);
      return;
    }
    toast.success(`Signed in as ${result.admin.name}`);
    navigate('/admin/dashboard', { replace: true });
  };

  return (
    <div className="relative flex min-h-screen items-center justify-center overflow-hidden bg-[#F6F7FC] px-4 py-10">
      <div className="pointer-events-none absolute -top-24 -left-24 h-80 w-80 rounded-full bg-[#EEE9FF] opacity-80 blur-3xl" />
      <div className="pointer-events-none absolute -bottom-24 -right-24 h-80 w-80 rounded-full bg-[#E5F8F0] opacity-75 blur-3xl" />

      <div className="relative z-10 grid w-full max-w-5xl grid-cols-1 overflow-hidden rounded-3xl border border-[#E9E9F2] bg-white shadow-xl shadow-[#7357E8]/10 lg:grid-cols-12">
        {/* Left Brand & Organizer Overview */}
        <div className="hero-gradient flex flex-col justify-between p-8 sm:p-10 lg:col-span-5">
          <div>
            <BrandLogo size="lg" />
            <div className="mt-6 inline-flex items-center gap-2 rounded-full bg-[#252640] px-3 py-1.5 text-xs font-bold text-white shadow-xs">
              <ShieldCheck className="h-3.5 w-3.5 text-[#FFD166]" />
              Club Organizer Console
            </div>

            <h1 className="mt-5 text-2xl font-extrabold leading-snug text-[#252640] sm:text-3xl">
              Welcome Back, Admin
            </h1>
            <p className="mt-3 text-sm leading-relaxed text-[#525573]">
              Manage the competition. Track participation. Keep the challenge moving.
            </p>
          </div>

          <div className="mt-8 space-y-3">
            <div className="rounded-2xl border border-white/75 bg-white/80 p-4 backdrop-blur-xs">
              <div className="flex items-center gap-3">
                <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-[#EEE9FF] text-[#5741C8]">
                  <Terminal className="h-5 w-5" />
                </div>
                <div>
                  <p className="text-xs font-extrabold text-[#252640]">
                    Operations &amp; Schedule Control
                  </p>
                  <p className="text-[11px] font-medium text-[#777B98]">
                    Schedule all 30 problems, review submissions, and monitor standings.
                  </p>
                </div>
              </div>
            </div>

            <p className="text-xs font-bold text-[#5741C8]">
              30 Days. 30 Problems. Endless Progress.
            </p>
          </div>
        </div>

        {/* Right Secure Sign-In Card */}
        <motion.div
          initial={{ opacity: 0, x: 10 }}
          animate={{ opacity: 1, x: 0 }}
          transition={{ duration: 0.22 }}
          className="p-7 sm:p-10 lg:col-span-7"
        >
          <div>
            <h2 className="text-2xl font-extrabold text-[#252640]">Administrator Sign In</h2>
            <p className="mt-1 text-sm text-[#777B98]">
              Authorized coding club organizers only. Session is isolated from student accounts.
            </p>
          </div>

          {error && (
            <div className="mt-5 flex items-start gap-2.5 rounded-xl border border-[#FFC7C4] bg-[#FFEBE9] px-4 py-3 text-xs font-semibold text-[#C8433E]">
              <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
              <span>{error}</span>
            </div>
          )}

          {showForgotInfo && (
            <div className="mt-5 flex items-start gap-2.5 rounded-xl border border-[#D6CBFF] bg-[#EEE9FF]/70 px-4 py-3 text-xs text-[#5741C8]">
              <HelpCircle className="mt-0.5 h-4 w-4 shrink-0" />
              <div>
                <p className="font-bold">Administrator Password Recovery</p>
                <p className="mt-0.5 text-[#525573]">
                  Contact your club Super Admin or use the backend CLI to reset or provision
                  administrator accounts.
                </p>
              </div>
            </div>
          )}

          <form onSubmit={handleSubmit} className="mt-6 space-y-4">
            <div>
              <label
                htmlFor="admin-email"
                className="mb-1.5 block text-xs font-bold text-[#252640]"
              >
                Admin Email Address
              </label>
              <div className="relative">
                <Mail className="pointer-events-none absolute top-1/2 left-3.5 h-4 w-4 -translate-y-1/2 text-[#777B98]" />
                <input
                  id="admin-email"
                  type="email"
                  autoComplete="username"
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  placeholder="organizer@decanddash.in"
                  className="w-full rounded-xl border border-[#E9E9F2] bg-[#F6F7FC] py-2.5 pr-4 pl-10 text-sm text-[#252640] outline-none transition focus:border-[#7357E8] focus:bg-white focus:ring-3 focus:ring-[#EEE9FF]"
                />
              </div>
            </div>

            <div>
              <label
                htmlFor="admin-password"
                className="mb-1.5 block text-xs font-bold text-[#252640]"
              >
                Password
              </label>
              <div className="relative">
                <Lock className="pointer-events-none absolute top-1/2 left-3.5 h-4 w-4 -translate-y-1/2 text-[#777B98]" />
                <input
                  id="admin-password"
                  type={showPassword ? 'text' : 'password'}
                  autoComplete="current-password"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder="Enter administrator password"
                  className="w-full rounded-xl border border-[#E9E9F2] bg-[#F6F7FC] py-2.5 pr-11 pl-10 text-sm text-[#252640] outline-none transition focus:border-[#7357E8] focus:bg-white focus:ring-3 focus:ring-[#EEE9FF]"
                />
                <button
                  type="button"
                  onClick={() => setShowPassword((p) => !p)}
                  aria-label={showPassword ? 'Hide password' : 'Show password'}
                  className="absolute top-1/2 right-3 -translate-y-1/2 rounded-lg p-1 text-[#777B98] hover:text-[#252640]"
                >
                  {showPassword ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
                </button>
              </div>
            </div>

            <div className="flex flex-wrap items-center justify-between gap-2">
              <label className="inline-flex cursor-pointer items-center gap-2 text-xs font-semibold text-[#777B98]">
                <input
                  type="checkbox"
                  checked={remember}
                  onChange={(e) => setRemember(e.target.checked)}
                  className="h-4 w-4 rounded border-[#E9E9F2] accent-[#7357E8]"
                />
                Remember session (30 days)
              </label>
              <button
                type="button"
                onClick={() => setShowForgotInfo((p) => !p)}
                className="text-xs font-bold text-[#7357E8] hover:underline"
              >
                Forgot password?
              </button>
            </div>

            <button
              type="submit"
              disabled={submitting}
              className="flex w-full items-center justify-center gap-2 rounded-xl btn-primary-gradient px-5 py-3 text-sm font-bold text-white shadow-md shadow-[#7357E8]/25 transition hover:opacity-95 disabled:opacity-60"
            >
              <span>{submitting ? 'Verifying Credentials...' : 'Sign In to Admin Console'}</span>
              <ArrowRight className="h-4 w-4" />
            </button>
          </form>

          <p className="mt-6 border-t border-[#E9E9F2] pt-4 text-[11px] text-[#777B98]">
            Authenticated via isolated FastAPI Admin JWT sessions with role-based access control.
          </p>
        </motion.div>
      </div>
    </div>
  );
}
