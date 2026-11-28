import { AnimatePresence, motion } from 'framer-motion';
import { ChevronDown, LogOut, RotateCcw, Sparkles, UserCircle2, Award, BookOpen } from 'lucide-react';
import { useEffect, useRef, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { toast } from 'sonner';
import { useAuth } from '../../context/AuthContext';
import { useChallenges } from '../../context/ChallengeContext';
import { NotificationDropdown } from '../notifications/NotificationDropdown';
import { StudentAvatar } from './StudentAvatar';

export function StudentIdentityHeader() {
  const { user, logout, resetDemoAll } = useAuth();
  const { stats, reloadFromStorage } = useChallenges();
  const navigate = useNavigate();
  const [dropdownOpen, setDropdownOpen] = useState(false);
  const menuRef = useRef(null);

  useEffect(() => {
    const closeOnClickOutside = (e) => {
      if (menuRef.current && !menuRef.current.contains(e.target)) {
        setDropdownOpen(false);
      }
    };
    document.addEventListener('mousedown', closeOnClickOutside);
    return () => document.removeEventListener('mousedown', closeOnClickOutside);
  }, []);

  const handleResetDemo = () => {
    resetDemoAll();
    reloadFromStorage();
    setDropdownOpen(false);
    toast.success('Demo session reset to Day 12 baseline.');
  };

  return (
    <div className="flex items-center gap-2.5 sm:gap-3">
      <button
        type="button"
        onClick={() => navigate('/leaderboard')}
        className="inline-flex items-center gap-1.5 rounded-xl border border-[#FDE29B] bg-[#FFF5D9] px-3 py-1.5 text-xs font-extrabold text-[#A26E00] transition hover:brightness-97"
        title="View Leaderboard"
      >
        <Sparkles className="h-3.5 w-3.5 text-[#D99B00]" />
        <span className="tabular-nums">{stats.totalPoints} pts</span>
      </button>

      <NotificationDropdown />

      <div ref={menuRef} className="relative">
        <button
          type="button"
          onClick={() => setDropdownOpen((p) => !p)}
          className="flex items-center gap-2.5 rounded-xl border border-[#E9E9F2] bg-white py-1.5 pr-2.5 pl-1.5 transition hover:border-[#7357E8]/40 hover:bg-[#F6F7FC]"
        >
          <StudentAvatar name={user?.name} color={user?.avatarColor} size="sm" />
          <div className="hidden text-left md:block">
            <p className="max-w-[130px] truncate text-xs font-bold text-[#252640]">
              {user?.name}
            </p>
            <p className="text-[10px] font-semibold text-[#777B98]">{user?.regNo}</p>
          </div>
          <ChevronDown className="hidden h-4 w-4 text-[#777B98] sm:block" />
        </button>

        <AnimatePresence>
          {dropdownOpen && (
            <motion.div
              initial={{ opacity: 0, y: 8, scale: 0.97 }}
              animate={{ opacity: 1, y: 0, scale: 1 }}
              exit={{ opacity: 0, y: 6, scale: 0.97 }}
              transition={{ duration: 0.15 }}
              className="absolute right-0 z-40 mt-2 w-60 overflow-hidden rounded-2xl border border-[#E9E9F2] bg-white shadow-xl"
            >
              <div className="border-b border-[#E9E9F2] bg-[#F6F7FC] px-4 py-3">
                <p className="truncate text-sm font-bold text-[#252640]">{user?.name}</p>
                <p className="truncate text-xs text-[#777B98]">
                  {user?.regNo} • {user?.college}
                </p>
              </div>

              <div className="p-1.5">
                <button
                  type="button"
                  onClick={() => {
                    setDropdownOpen(false);
                    navigate('/profile');
                  }}
                  className="flex w-full items-center gap-2.5 rounded-xl px-3 py-2 text-left text-xs font-semibold text-[#252640] hover:bg-[#F0F1FA]"
                >
                  <UserCircle2 className="h-4 w-4 text-[#7357E8]" />
                  My Profile
                </button>
                <button
                  type="button"
                  onClick={() => {
                    setDropdownOpen(false);
                    navigate('/achievements');
                  }}
                  className="flex w-full items-center gap-2.5 rounded-xl px-3 py-2 text-left text-xs font-semibold text-[#252640] hover:bg-[#F0F1FA]"
                >
                  <Award className="h-4 w-4 text-[#45CDA0]" />
                  Achievements
                </button>
                <button
                  type="button"
                  onClick={() => {
                    setDropdownOpen(false);
                    navigate('/rules');
                  }}
                  className="flex w-full items-center gap-2.5 rounded-xl px-3 py-2 text-left text-xs font-semibold text-[#252640] hover:bg-[#F0F1FA]"
                >
                  <BookOpen className="h-4 w-4 text-[#54A9F5]" />
                  Rules &amp; Rewards
                </button>
                <button
                  type="button"
                  onClick={handleResetDemo}
                  className="flex w-full items-center gap-2.5 rounded-xl px-3 py-2 text-left text-xs font-semibold text-[#777B98] hover:bg-[#F0F1FA] hover:text-[#252640]"
                >
                  <RotateCcw className="h-4 w-4" />
                  Reset Demo Progress
                </button>
              </div>

              <div className="border-t border-[#E9E9F2] p-1.5">
                <button
                  type="button"
                  onClick={() => {
                    setDropdownOpen(false);
                    logout();
                  }}
                  className="flex w-full items-center gap-2.5 rounded-xl px-3 py-2 text-left text-xs font-bold text-[#C8433E] hover:bg-[#FFEBE9]"
                >
                  <LogOut className="h-4 w-4" />
                  Sign Out
                </button>
              </div>
            </motion.div>
          )}
        </AnimatePresence>
      </div>
    </div>
  );
}
