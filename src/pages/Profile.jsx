import {
  Building2,
  CheckCircle2,
  Code2,
  Flame,
  GraduationCap,
  IdCard,
  Mail,
  Medal,
  RotateCcw,
  Save,
  Sparkles,
  User,
} from 'lucide-react';
import { useState } from 'react';
import { toast } from 'sonner';
import { StudentAvatar } from '../components/common/StudentAvatar';
import { useAuth } from '../context/AuthContext';
import { useChallenges } from '../context/ChallengeContext';

const DEPARTMENTS = [
  'Information Technology',
  'Computer Science',
  'AI & Data Science',
  'Electronics & Comm.',
  'Electrical & Electronics',
  'Mechanical Engineering',
];

const YEARS = ['First Year', 'Second Year', 'Third Year', 'Final Year'];

export default function Profile() {
  const { user, updateProfile, resetDemoAll } = useAuth();
  const { stats, currentRank, reloadFromStorage } = useChallenges();

  const [form, setForm] = useState(() => ({
    name: user?.name || '',
    college: user?.college || 'SVCE',
    department: user?.department || 'Information Technology',
    year: user?.year || 'Third Year',
    leetcodeUsername: user?.leetcodeUsername || '',
  }));

  const handleSave = async (e) => {
    e.preventDefault();
    if (form.name.trim().length < 2) {
      toast.error('Please enter a valid full name.');
      return;
    }
    if (form.leetcodeUsername.trim().length < 2 || /\s/.test(form.leetcodeUsername.trim())) {
      toast.error('Enter a valid LeetCode username without spaces.');
      return;
    }

    const result = await updateProfile(form);
    if (result.ok) {
      toast.success('Profile settings saved!');
    } else {
      toast.error(result.error || 'Could not update profile.');
    }
  };

  const handleResetDemo = async () => {
    const res = await resetDemoAll();
    if (res?.user) {
      setForm({
        name: res.user.name || '',
        college: res.user.college || 'SVCE',
        department: res.user.department || 'Information Technology',
        year: res.user.year || 'Third Year',
        leetcodeUsername: res.user.leetcodeUsername || '',
      });
    }
    reloadFromStorage();
    toast.success('Session refreshed.');
  };

  return (
    <div className="space-y-6">
      {/* Top Identity Header Card */}
      <section className="card-surface overflow-hidden rounded-3xl">
        <div className="hero-gradient h-28 sm:h-32" />
        <div className="px-6 pb-6 sm:px-8 sm:pb-8">
          <div className="-mt-10 flex flex-col justify-between gap-4 sm:flex-row sm:items-end">
            <div className="flex items-end gap-4">
              <div className="rounded-full bg-white p-1.5 shadow-md">
                <StudentAvatar name={user?.name} color={user?.avatarColor} size="xl" />
              </div>
              <div className="pb-1">
                <h2 className="text-2xl font-extrabold text-[#252640]">{user?.name}</h2>
                <p className="text-xs font-semibold text-[#777B98]">
                  {user?.regNo} • {user?.department} • {user?.year}
                </p>
              </div>
            </div>

            <div className="flex flex-wrap items-center gap-2">
              <span className="inline-flex items-center gap-1.5 rounded-xl bg-[#EEE9FF] px-3 py-1.5 text-xs font-extrabold text-[#5741C8]">
                <Building2 className="h-3.5 w-3.5" />
                {user?.college}
              </span>
              <span className="inline-flex items-center gap-1.5 rounded-xl bg-[#F6F7FC] px-3 py-1.5 text-xs font-bold text-[#252640] border border-[#E9E9F2]">
                <Code2 className="h-3.5 w-3.5 text-[#7357E8]" />@{user?.leetcodeUsername}
              </span>
            </div>
          </div>

          {/* 4 Key Stats */}
          <div className="mt-6 grid grid-cols-2 gap-3 sm:grid-cols-4">
            <div className="rounded-2xl border border-[#DCD3FF] bg-[#EEE9FF]/65 p-4">
              <div className="flex items-center gap-2 text-xs font-bold text-[#5741C8]">
                <Sparkles className="h-4 w-4" />
                Total Points
              </div>
              <p className="mt-1.5 text-2xl font-extrabold text-[#252640] tabular-nums">
                {stats.totalPoints}
              </p>
            </div>
            <div className="rounded-2xl border border-[#C5E3FC] bg-[#E8F4FE]/75 p-4">
              <div className="flex items-center gap-2 text-xs font-bold text-[#2F84D6]">
                <Medal className="h-4 w-4" />
                Current Rank
              </div>
              <p className="mt-1.5 text-2xl font-extrabold text-[#252640] tabular-nums">
                #{currentRank}
              </p>
            </div>
            <div className="rounded-2xl border border-[#B9EBD7] bg-[#E5F8F0]/75 p-4">
              <div className="flex items-center gap-2 text-xs font-bold text-[#1E8E68]">
                <CheckCircle2 className="h-4 w-4" />
                Problems Solved
              </div>
              <p className="mt-1.5 text-2xl font-extrabold text-[#252640] tabular-nums">
                {stats.solvedCount}
              </p>
            </div>
            <div className="rounded-2xl border border-[#FDE29B] bg-[#FFF5D9]/80 p-4">
              <div className="flex items-center gap-2 text-xs font-bold text-[#A26E00]">
                <Flame className="h-4 w-4" />
                Current Streak
              </div>
              <p className="mt-1.5 text-2xl font-extrabold text-[#252640] tabular-nums">
                {stats.currentStreak} days
              </p>
            </div>
          </div>
        </div>
      </section>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
        {/* Editable Account Settings */}
        <section className="card-surface rounded-3xl p-6 sm:p-7 lg:col-span-8">
          <h3 className="text-lg font-extrabold text-[#252640]">Account Settings</h3>
          <p className="mt-0.5 text-xs text-[#777B98]">
            Update your safe student profile details. Registration number and institutional email are locked.
          </p>

          <form onSubmit={handleSave} className="mt-5 grid grid-cols-1 gap-4 sm:grid-cols-2">
            <div>
              <label htmlFor="prof-name" className="mb-1.5 block text-xs font-bold text-[#252640]">
                Full Name
              </label>
              <div className="relative">
                <User className="pointer-events-none absolute top-1/2 left-3.5 h-4 w-4 -translate-y-1/2 text-[#777B98]" />
                <input
                  id="prof-name"
                  type="text"
                  value={form.name}
                  onChange={(e) => setForm((p) => ({ ...p, name: e.target.value }))}
                  className="w-full rounded-xl border border-[#E9E9F2] bg-[#F6F7FC] py-2.5 pr-4 pl-10 text-sm outline-none focus:border-[#7357E8] focus:bg-white"
                />
              </div>
            </div>

            <div>
              <label htmlFor="prof-reg" className="mb-1.5 block text-xs font-bold text-[#777B98]">
                Registration Number (Read-only)
              </label>
              <div className="relative">
                <IdCard className="pointer-events-none absolute top-1/2 left-3.5 h-4 w-4 -translate-y-1/2 text-[#777B98]" />
                <input
                  id="prof-reg"
                  type="text"
                  value={user?.regNo || ''}
                  disabled
                  className="w-full cursor-not-allowed rounded-xl border border-[#E9E9F2] bg-[#F0F1FA] py-2.5 pr-4 pl-10 text-sm font-semibold text-[#777B98]"
                />
              </div>
            </div>

            <div>
              <label htmlFor="prof-email" className="mb-1.5 block text-xs font-bold text-[#777B98]">
                College Email (Read-only)
              </label>
              <div className="relative">
                <Mail className="pointer-events-none absolute top-1/2 left-3.5 h-4 w-4 -translate-y-1/2 text-[#777B98]" />
                <input
                  id="prof-email"
                  type="text"
                  value={user?.email || ''}
                  disabled
                  className="w-full cursor-not-allowed rounded-xl border border-[#E9E9F2] bg-[#F0F1FA] py-2.5 pr-4 pl-10 text-sm text-[#777B98]"
                />
              </div>
            </div>

            <div>
              <label htmlFor="prof-college" className="mb-1.5 block text-xs font-bold text-[#252640]">
                College
              </label>
              <div className="relative">
                <Building2 className="pointer-events-none absolute top-1/2 left-3.5 h-4 w-4 -translate-y-1/2 text-[#777B98]" />
                <input
                  id="prof-college"
                  type="text"
                  value={form.college}
                  onChange={(e) => setForm((p) => ({ ...p, college: e.target.value }))}
                  className="w-full rounded-xl border border-[#E9E9F2] bg-[#F6F7FC] py-2.5 pr-4 pl-10 text-sm outline-none focus:border-[#7357E8] focus:bg-white"
                />
              </div>
            </div>

            <div>
              <label htmlFor="prof-dept" className="mb-1.5 block text-xs font-bold text-[#252640]">
                Department
              </label>
              <select
                id="prof-dept"
                value={form.department}
                onChange={(e) => setForm((p) => ({ ...p, department: e.target.value }))}
                className="w-full rounded-xl border border-[#E9E9F2] bg-[#F6F7FC] px-3.5 py-2.5 text-sm outline-none focus:border-[#7357E8] focus:bg-white"
              >
                {DEPARTMENTS.map((dept) => (
                  <option key={dept} value={dept}>
                    {dept}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label htmlFor="prof-year" className="mb-1.5 block text-xs font-bold text-[#252640]">
                Academic Year
              </label>
              <div className="relative">
                <GraduationCap className="pointer-events-none absolute top-1/2 left-3.5 h-4 w-4 -translate-y-1/2 text-[#777B98]" />
                <select
                  id="prof-year"
                  value={form.year}
                  onChange={(e) => setForm((p) => ({ ...p, year: e.target.value }))}
                  className="w-full rounded-xl border border-[#E9E9F2] bg-[#F6F7FC] py-2.5 pr-4 pl-10 text-sm outline-none focus:border-[#7357E8] focus:bg-white"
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
              <label htmlFor="prof-lc" className="mb-1.5 block text-xs font-bold text-[#252640]">
                LeetCode Username
              </label>
              <div className="relative">
                <Code2 className="pointer-events-none absolute top-1/2 left-3.5 h-4 w-4 -translate-y-1/2 text-[#777B98]" />
                <input
                  id="prof-lc"
                  type="text"
                  value={form.leetcodeUsername}
                  onChange={(e) => setForm((p) => ({ ...p, leetcodeUsername: e.target.value }))}
                  className="w-full rounded-xl border border-[#E9E9F2] bg-[#F6F7FC] py-2.5 pr-4 pl-10 text-sm outline-none focus:border-[#7357E8] focus:bg-white"
                />
              </div>
            </div>

            <div className="sm:col-span-2 pt-2">
              <button
                type="submit"
                className="inline-flex items-center gap-2 rounded-xl btn-primary-gradient px-5 py-2.5 text-sm font-bold text-white shadow-md shadow-[#7357E8]/25 transition hover:opacity-95"
              >
                <Save className="h-4 w-4" />
                Save Profile Changes
              </button>
            </div>
          </form>
        </section>

        {/* Points Breakdown & Demo Reset */}
        <section className="space-y-6 lg:col-span-4">
          <div className="card-surface rounded-3xl p-6">
            <h3 className="text-base font-extrabold text-[#252640]">Automated Points Breakdown</h3>
            <p className="mt-0.5 text-xs text-[#777B98]">Calculated strictly from verified activity</p>

            <div className="mt-4 space-y-2.5 text-xs">
              <div className="flex items-center justify-between rounded-xl bg-[#F6F7FC] px-3.5 py-2.5">
                <span className="font-semibold text-[#525573]">Problem Difficulty Points</span>
                <span className="font-extrabold text-[#252640]">+{stats.problemPoints} pts</span>
              </div>
              <div className="flex items-center justify-between rounded-xl bg-[#F6F7FC] px-3.5 py-2.5">
                <span className="font-semibold text-[#525573]">Daily Login Points</span>
                <span className="font-extrabold text-[#1E8E68]">+{stats.loginPoints} pts</span>
              </div>
              <div className="flex items-center justify-between rounded-xl bg-[#F6F7FC] px-3.5 py-2.5">
                <span className="font-semibold text-[#525573]">Solving-Time Bonus</span>
                <span className="font-extrabold text-[#2F84D6]">+{stats.timeBonusPoints} pts</span>
              </div>
              <div className="flex items-center justify-between rounded-xl bg-[#F6F7FC] px-3.5 py-2.5">
                <span className="font-semibold text-[#525573]">Streak Milestones (Once each)</span>
                <span className="font-extrabold text-[#A26E00]">+{stats.streakBonus} pts</span>
              </div>
              <div className="flex items-center justify-between rounded-xl bg-[#F6F7FC] px-3.5 py-2.5">
                <span className="font-semibold text-[#525573]">All 30 Completion Bonus</span>
                <span className="font-extrabold text-[#1E8E68]">+{stats.completionBonus} pts</span>
              </div>
              <div className="flex items-center justify-between rounded-xl border border-[#D6CBFF] bg-[#EEE9FF]/70 px-3.5 py-3">
                <span className="font-extrabold text-[#5741C8]">Total Score</span>
                <span className="text-base font-extrabold text-[#5741C8]">
                  {stats.totalPoints} pts
                </span>
              </div>
            </div>
          </div>

          <div className="card-surface rounded-3xl p-6">
            <h3 className="text-base font-extrabold text-[#252640]">Demo Session Controls</h3>
            <p className="mt-1 text-xs leading-relaxed text-[#777B98]">
              Restore the LocalStorage sandbox back to the default Raviram Anbumani Day 12 demo
              state.
            </p>
            <button
              type="button"
              onClick={handleResetDemo}
              className="mt-4 flex w-full items-center justify-center gap-2 rounded-xl border border-[#E9E9F2] bg-[#F6F7FC] px-4 py-2.5 text-xs font-bold text-[#252640] transition hover:bg-[#EEE9FF]/60"
            >
              <RotateCcw className="h-4 w-4 text-[#7357E8]" />
              Reset Demo Data
            </button>
          </div>
        </section>
      </div>
    </div>
  );
}
