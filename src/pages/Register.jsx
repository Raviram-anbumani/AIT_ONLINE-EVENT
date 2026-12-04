import { motion } from 'framer-motion';
import {
  ArrowRight,
  Building2,
  Code2,
  Eye,
  EyeOff,
  GraduationCap,
  IdCard,
  Lock,
  Mail,
  Sparkles,
  User,
} from 'lucide-react';
import { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { toast } from 'sonner';
import { BrandLogo } from '../components/common/BrandLogo';
import { useAuth } from '../context/AuthContext';

const DEPARTMENTS = [
  'Information Technology',
  'Computer Science',
  'AI & Data Science',
  'Electronics & Comm.',
  'Electrical & Electronics',
  'Mechanical Engineering',
];

const YEARS = ['First Year', 'Second Year', 'Third Year', 'Final Year'];

export default function Register() {
  const { register } = useAuth();
  const navigate = useNavigate();

  const [form, setForm] = useState({
    name: '',
    regNo: '',
    email: '',
    department: 'Information Technology',
    year: 'Third Year',
    leetcodeUsername: '',
    password: '',
    confirmPassword: '',
  });
  const [showPassword, setShowPassword] = useState(false);
  const [showConfirm, setShowConfirm] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState('');

  const updateField = (field, value) => {
    setForm((prev) => ({ ...prev, [field]: value }));
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (submitting) return;
    setError('');

    if (form.name.trim().length < 2) {
      setError('Please enter your full name.');
      return;
    }
    if (!/^[A-Za-z0-9]{5,20}$/.test(form.regNo.trim())) {
      setError('Enter a valid SVCE register number (5–20 alphanumeric characters).');
      return;
    }
    if (!/^[^\s@]+@svce\.ac\.in$/i.test(form.email.trim())) {
      setError('Please enter your official @svce.ac.in college email address.');
      return;
    }
    if (form.leetcodeUsername.trim() && /\s/.test(form.leetcodeUsername.trim())) {
      setError('Coding handle cannot contain spaces.');
      return;
    }
    if (form.password.length < 8) {
      setError('Password must be at least 8 characters long.');
      return;
    }
    if (form.password !== form.confirmPassword) {
      setError('Passwords do not match.');
      return;
    }

    setSubmitting(true);
    const result = await register({ ...form, college: 'SVCE' });
    setSubmitting(false);
    if (!result.ok) {
      setError(result.error);
      return;
    }

    toast.success('Welcome to Decade Dash! Your student profile is ready.');
    navigate('/dashboard');
  };

  return (
    <div className="relative flex min-h-screen items-center justify-center overflow-hidden bg-[#F6F7FC] px-4 py-10">
      <div className="pointer-events-none absolute -top-24 -right-24 h-80 w-80 rounded-full bg-[#EEE9FF] opacity-80 blur-3xl" />
      <div className="pointer-events-none absolute -bottom-24 -left-24 h-80 w-80 rounded-full bg-[#FFF5D9] opacity-80 blur-3xl" />

      <motion.div
        initial={{ opacity: 0, y: 12 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.25 }}
        className="relative z-10 w-full max-w-2xl rounded-3xl border border-[#E9E9F2] bg-white p-7 shadow-xl shadow-[#7357E8]/10 sm:p-10"
      >
        <div className="flex flex-wrap items-center justify-between gap-4 border-b border-[#E9E9F2] pb-5">
          <BrandLogo size="md" showTagline />
          <span className="inline-flex items-center gap-1.5 rounded-full bg-[#EEE9FF] px-3 py-1 text-xs font-bold text-[#5741C8]">
            <Sparkles className="h-3.5 w-3.5" />
            December 2026 Registration
          </span>
        </div>

        <div className="mt-5">
          <h1 className="text-2xl font-extrabold text-[#252640]">Create Student Account</h1>
          <p className="mt-1 text-sm text-[#777B98]">
            Exclusively for SVCE students. Register with your @svce.ac.in college email.
          </p>
        </div>

        {error && (
          <div className="mt-4 rounded-xl border border-[#FFC7C4] bg-[#FFEBE9] px-4 py-3 text-xs font-semibold text-[#C8433E]">
            {error}
          </div>
        )}

        <form onSubmit={handleSubmit} className="mt-5 grid grid-cols-1 gap-4 sm:grid-cols-2">
          <div>
            <label htmlFor="reg-name" className="mb-1.5 block text-xs font-bold text-[#252640]">
              Full Name
            </label>
            <div className="relative">
              <User className="pointer-events-none absolute top-1/2 left-3.5 h-4 w-4 -translate-y-1/2 text-[#777B98]" />
              <input
                id="reg-name"
                type="text"
                value={form.name}
                onChange={(e) => updateField('name', e.target.value)}
                placeholder="Enter your full name"
                className="w-full rounded-xl border border-[#E9E9F2] bg-[#F6F7FC] py-2.5 pr-4 pl-10 text-sm outline-none transition focus:border-[#7357E8] focus:bg-white focus:ring-3 focus:ring-[#EEE9FF]"
              />
            </div>
          </div>

          <div>
            <label htmlFor="reg-no" className="mb-1.5 block text-xs font-bold text-[#252640]">
              Register Number
            </label>
            <div className="relative">
              <IdCard className="pointer-events-none absolute top-1/2 left-3.5 h-4 w-4 -translate-y-1/2 text-[#777B98]" />
              <input
                id="reg-no"
                type="text"
                value={form.regNo}
                onChange={(e) => updateField('regNo', e.target.value)}
                placeholder="e.g. 2127240801073"
                className="w-full rounded-xl border border-[#E9E9F2] bg-[#F6F7FC] py-2.5 pr-4 pl-10 text-sm uppercase outline-none transition focus:border-[#7357E8] focus:bg-white focus:ring-3 focus:ring-[#EEE9FF]"
              />
            </div>
          </div>

          <div className="sm:col-span-2">
            <label htmlFor="reg-email" className="mb-1.5 block text-xs font-bold text-[#252640]">
              College Email Address
            </label>
            <div className="relative">
              <Mail className="pointer-events-none absolute top-1/2 left-3.5 h-4 w-4 -translate-y-1/2 text-[#777B98]" />
              <input
                id="reg-email"
                type="email"
                value={form.email}
                onChange={(e) => updateField('email', e.target.value)}
                placeholder="2024it0098@svce.ac.in"
                className="w-full rounded-xl border border-[#E9E9F2] bg-[#F6F7FC] py-2.5 pr-4 pl-10 text-sm outline-none transition focus:border-[#7357E8] focus:bg-white focus:ring-3 focus:ring-[#EEE9FF]"
              />
            </div>
          </div>

          <div>
            <label htmlFor="reg-dept" className="mb-1.5 block text-xs font-bold text-[#252640]">
              Department
            </label>
            <div className="relative">
              <Building2 className="pointer-events-none absolute top-1/2 left-3.5 h-4 w-4 -translate-y-1/2 text-[#777B98]" />
              <select
                id="reg-dept"
                value={form.department}
                onChange={(e) => updateField('department', e.target.value)}
                className="w-full rounded-xl border border-[#E9E9F2] bg-[#F6F7FC] py-2.5 pr-4 pl-10 text-sm outline-none transition focus:border-[#7357E8] focus:bg-white focus:ring-3 focus:ring-[#EEE9FF]"
              >
                {DEPARTMENTS.map((dept) => (
                  <option key={dept} value={dept}>
                    {dept}
                  </option>
                ))}
              </select>
            </div>
          </div>

          <div>
            <label htmlFor="reg-year" className="mb-1.5 block text-xs font-bold text-[#252640]">
              Academic Year
            </label>
            <div className="relative">
              <GraduationCap className="pointer-events-none absolute top-1/2 left-3.5 h-4 w-4 -translate-y-1/2 text-[#777B98]" />
              <select
                id="reg-year"
                value={form.year}
                onChange={(e) => updateField('year', e.target.value)}
                className="w-full rounded-xl border border-[#E9E9F2] bg-[#F6F7FC] py-2.5 pr-4 pl-10 text-sm outline-none transition focus:border-[#7357E8] focus:bg-white focus:ring-3 focus:ring-[#EEE9FF]"
              >
                {YEARS.map((yr) => (
                  <option key={yr} value={yr}>
                    {yr}
                  </option>
                ))}
              </select>
            </div>
          </div>

          <div className="sm:col-span-2">
            <label htmlFor="reg-lc" className="mb-1.5 block text-xs font-bold text-[#252640]">
              Coding Handle / Nickname <span className="font-medium text-[#777B98]">(Optional)</span>
            </label>
            <div className="relative">
              <Code2 className="pointer-events-none absolute top-1/2 left-3.5 h-4 w-4 -translate-y-1/2 text-[#777B98]" />
              <input
                id="reg-lc"
                type="text"
                value={form.leetcodeUsername}
                onChange={(e) => updateField('leetcodeUsername', e.target.value)}
                placeholder="e.g. coder_handle"
                className="w-full rounded-xl border border-[#E9E9F2] bg-[#F6F7FC] py-2.5 pr-4 pl-10 text-sm outline-none transition focus:border-[#7357E8] focus:bg-white focus:ring-3 focus:ring-[#EEE9FF]"
              />
            </div>
          </div>

          <div>
            <label htmlFor="reg-pass" className="mb-1.5 block text-xs font-bold text-[#252640]">
              Password
            </label>
            <div className="relative">
              <Lock className="pointer-events-none absolute top-1/2 left-3.5 h-4 w-4 -translate-y-1/2 text-[#777B98]" />
              <input
                id="reg-pass"
                type={showPassword ? 'text' : 'password'}
                value={form.password}
                onChange={(e) => updateField('password', e.target.value)}
                placeholder="Min 6 characters"
                className="w-full rounded-xl border border-[#E9E9F2] bg-[#F6F7FC] py-2.5 pr-11 pl-10 text-sm outline-none transition focus:border-[#7357E8] focus:bg-white focus:ring-3 focus:ring-[#EEE9FF]"
              />
              <button
                type="button"
                onClick={() => setShowPassword((p) => !p)}
                aria-label="Toggle password visibility"
                className="absolute top-1/2 right-3 -translate-y-1/2 rounded-lg p-1 text-[#777B98]"
              >
                {showPassword ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
              </button>
            </div>
          </div>

          <div>
            <label htmlFor="reg-confirm" className="mb-1.5 block text-xs font-bold text-[#252640]">
              Confirm Password
            </label>
            <div className="relative">
              <Lock className="pointer-events-none absolute top-1/2 left-3.5 h-4 w-4 -translate-y-1/2 text-[#777B98]" />
              <input
                id="reg-confirm"
                type={showConfirm ? 'text' : 'password'}
                value={form.confirmPassword}
                onChange={(e) => updateField('confirmPassword', e.target.value)}
                placeholder="Re-enter password"
                className="w-full rounded-xl border border-[#E9E9F2] bg-[#F6F7FC] py-2.5 pr-11 pl-10 text-sm outline-none transition focus:border-[#7357E8] focus:bg-white focus:ring-3 focus:ring-[#EEE9FF]"
              />
              <button
                type="button"
                onClick={() => setShowConfirm((p) => !p)}
                aria-label="Toggle confirm password visibility"
                className="absolute top-1/2 right-3 -translate-y-1/2 rounded-lg p-1 text-[#777B98]"
              >
                {showConfirm ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
              </button>
            </div>
          </div>

          <div className="sm:col-span-2 pt-2">
            <button
              type="submit"
              disabled={submitting}
              className="flex w-full items-center justify-center gap-2 rounded-xl btn-primary-gradient px-5 py-3 text-sm font-bold text-white shadow-md shadow-[#7357E8]/25 transition hover:opacity-95 disabled:opacity-60"
            >
              <span>{submitting ? 'Creating Account...' : 'Join Decade Dash'}</span>
              <ArrowRight className="h-4 w-4" />
            </button>
          </div>
        </form>

        <p className="mt-5 text-center text-xs font-medium text-[#777B98]">
          Already registered?{' '}
          <Link to="/login" className="font-bold text-[#7357E8] hover:underline">
            Sign in instead
          </Link>
        </p>
      </motion.div>
    </div>
  );
}
