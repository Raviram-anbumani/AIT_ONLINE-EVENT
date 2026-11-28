import { AnimatePresence, motion } from 'framer-motion';
import {
  Bell,
  ChevronDown,
  ChevronLeft,
  ChevronRight,
  Clock,
  FlaskConical,
  LogOut,
  Menu,
  ShieldCheck,
  X,
} from 'lucide-react';
import { Suspense, useEffect, useRef, useState } from 'react';
import { NavLink, Outlet, useLocation, useNavigate } from 'react-router-dom';
import { BrandLogo } from '../../components/common/BrandLogo';
import { PageSkeleton } from '../../components/common/LoadingScreen';
import { StudentAvatar } from '../../components/common/StudentAvatar';
import { SUBMISSION_STATUS } from '../../utils/calendarStatus';
import {
  DEV_TIME_PRESETS,
  formatISTClockOnly,
  getDevSimulatedTimeOverride,
} from '../../utils/dates';
import { getAdminRoleLabel, hasPermission } from '../../utils/permissions';
import { readStorage, STORAGE_KEYS, writeStorage } from '../../utils/storage';
import { useAdminAuth } from '../auth/AdminAuthContext';
import { useAdminData } from '../context/AdminDataContext';
import { ADMIN_NAV_ITEMS, ADMIN_ROUTE_META } from '../components/AdminNavConfig';

function AdminDevTimeWidget() {
  const { now, currentCompDay, windowState, setSimulatedPreset } = useAdminData();
  const [open, setOpen] = useState(false);

  if (!import.meta.env.DEV) return null;
  const activePreset = getDevSimulatedTimeOverride()?.presetId || null;

  return (
    <div className="fixed right-5 bottom-5 z-40">
      <AnimatePresence>
        {open && (
          <motion.div
            initial={{ opacity: 0, y: 12, scale: 0.96 }}
            animate={{ opacity: 1, y: 0, scale: 1 }}
            exit={{ opacity: 0, y: 12, scale: 0.96 }}
            className="mb-3 w-80 overflow-hidden rounded-3xl border border-[#D6CBFF] bg-white shadow-2xl"
          >
            <div className="flex items-center justify-between border-b border-[#E9E9F2] bg-[#EEE9FF]/80 px-4 py-3">
              <div className="flex items-center gap-2">
                <FlaskConical className="h-4 w-4 text-[#5741C8]" />
                <div>
                  <p className="text-xs font-extrabold text-[#5741C8]">DEV TIME SIMULATOR</p>
                  <p className="text-[10px] font-semibold text-[#525573]">
                    Development mode only (Asia/Kolkata)
                  </p>
                </div>
              </div>
              <button
                type="button"
                onClick={() => setOpen(false)}
                className="rounded-lg p-1 text-[#5741C8] hover:bg-white"
              >
                <X className="h-4 w-4" />
              </button>
            </div>
            <div className="space-y-3 p-4 text-xs">
              <div className="rounded-2xl bg-[#F6F7FC] p-3">
                <div className="flex items-center justify-between">
                  <span className="font-bold text-[#777B98]">Current Simulated IST</span>
                  <span className="rounded-full bg-[#EEE9FF] px-2 py-0.5 text-[10px] font-extrabold uppercase text-[#5741C8]">
                    {windowState}
                  </span>
                </div>
                <p className="mt-1 font-extrabold text-[#252640] tabular-nums">
                  Day {currentCompDay} • {formatISTClockOnly(now)} IST
                </p>
              </div>
              <div className="grid grid-cols-2 gap-1.5">
                {DEV_TIME_PRESETS.map((preset) => (
                  <button
                    key={preset.id}
                    type="button"
                    onClick={() => setSimulatedPreset(preset.id)}
                    className={`rounded-xl border px-2.5 py-2 text-left transition ${
                      activePreset === preset.id
                        ? 'border-[#7357E8] bg-[#EEE9FF] text-[#5741C8]'
                        : 'border-[#E9E9F2] bg-white text-[#252640] hover:bg-[#F6F7FC]'
                    }`}
                  >
                    <p className="text-[11px] font-extrabold">{preset.label}</p>
                    <p className="text-[9px] text-[#777B98]">{preset.sublabel}</p>
                  </button>
                ))}
              </div>
              <button
                type="button"
                onClick={() => setSimulatedPreset(null)}
                className="flex w-full items-center justify-center gap-1.5 rounded-xl border border-[#E9E9F2] bg-[#F6F7FC] py-2 text-[11px] font-bold text-[#252640] hover:bg-[#EEE9FF]/50"
              >
                <Clock className="h-3.5 w-3.5 text-[#7357E8]" />
                Reset to Default Anchor
              </button>
            </div>
          </motion.div>
        )}
      </AnimatePresence>

      <button
        type="button"
        onClick={() => setOpen((p) => !p)}
        className="inline-flex items-center gap-2 rounded-full border border-[#D6CBFF] bg-white px-3.5 py-2 text-xs font-extrabold text-[#5741C8] shadow-lg shadow-[#7357E8]/15 transition hover:bg-[#EEE9FF]"
      >
        <FlaskConical className="h-3.5 w-3.5 text-[#7357E8]" />
        <span>Dev Clock</span>
        <span className="rounded-full bg-[#EEE9FF] px-2 py-0.5 text-[10px] tabular-nums">
          {formatISTClockOnly(now)}
        </span>
      </button>
    </div>
  );
}

export function AdminLayout() {
  const { adminUser, logout } = useAdminAuth();
  const { settings, submissions } = useAdminData();
  const location = useLocation();
  const navigate = useNavigate();

  const [collapsed, setCollapsed] = useState(() =>
    Boolean(readStorage(STORAGE_KEYS.ADMIN_SIDEBAR_COLLAPSED, false))
  );
  const [mobileOpen, setMobileOpen] = useState(false);
  const [profileOpen, setProfileOpen] = useState(false);
  const menuRef = useRef(null);

  useEffect(() => {
    const close = (e) => {
      if (menuRef.current && !menuRef.current.contains(e.target)) {
        setProfileOpen(false);
      }
    };
    document.addEventListener('mousedown', close);
    return () => document.removeEventListener('mousedown', close);
  }, []);

  const toggleCollapse = () => {
    setCollapsed((prev) => {
      const next = !prev;
      writeStorage(STORAGE_KEYS.ADMIN_SIDEBAR_COLLAPSED, next);
      return next;
    });
  };

  const pendingCount = submissions.filter((s) => s.status === SUBMISSION_STATUS.PENDING).length;
  const visibleNav = ADMIN_NAV_ITEMS.filter((item) =>
    hasPermission(adminUser, item.permission, settings)
  );
  const meta = ADMIN_ROUTE_META[location.pathname] || {
    title: 'Admin Console',
    breadcrumb: 'Decade Dash',
  };

  const eventStatusBadge = {
    setup: 'bg-[#F0F1FA] text-[#777B98] border-[#E9E9F2]',
    upcoming: 'bg-[#FFF5D9] text-[#A26E00] border-[#FDE29B]',
    active: 'bg-[#E5F8F0] text-[#1E8E68] border-[#B9EBD7]',
    completed: 'bg-[#EEE9FF] text-[#5741C8] border-[#D6CBFF]',
  }[settings.eventStatus] || 'bg-[#E5F8F0] text-[#1E8E68] border-[#B9EBD7]';

  return (
    <div className="flex min-h-screen w-full bg-[#F6F7FC] text-[#252640]">
      {/* Desktop Sidebar */}
      <aside
        className={`hidden lg:flex lg:flex-col lg:shrink-0 border-r border-[#E9E9F2] bg-white transition-all duration-200 ${
          collapsed ? 'w-[84px]' : 'w-[272px]'
        }`}
      >
        <div className="flex h-18 items-center justify-between border-b border-[#E9E9F2] px-4">
          <NavLink to="/admin/dashboard" className="focus:outline-none">
            <BrandLogo compact={collapsed} />
          </NavLink>
          <button
            type="button"
            onClick={toggleCollapse}
            aria-label={collapsed ? 'Expand admin sidebar' : 'Collapse admin sidebar'}
            className="flex h-8 w-8 items-center justify-center rounded-xl border border-[#E9E9F2] bg-[#F6F7FC] text-[#777B98] hover:text-[#7357E8]"
          >
            {collapsed ? <ChevronRight className="h-4 w-4" /> : <ChevronLeft className="h-4 w-4" />}
          </button>
        </div>

        <div className="px-4 pt-4 pb-2">
          <div
            className={`flex items-center gap-2 rounded-xl bg-[#252640] px-3 py-2 text-xs font-bold text-white ${
              collapsed ? 'justify-center px-0' : ''
            }`}
          >
            <ShieldCheck className="h-3.5 w-3.5 shrink-0 text-[#FFD166]" />
            {!collapsed && <span>Admin Console</span>}
          </div>
        </div>

        <nav className="flex-1 space-y-1 overflow-y-auto px-3 py-2" aria-label="Admin navigation">
          {visibleNav.map((item) => {
            const Icon = item.icon;
            return (
              <NavLink
                key={item.path}
                to={item.path}
                title={collapsed ? item.label : undefined}
                className={({ isActive }) =>
                  `group flex items-center justify-between rounded-xl px-3 py-2.5 text-sm font-semibold transition ${
                    collapsed ? 'justify-center px-2' : ''
                  } ${
                    isActive
                      ? 'bg-[#7357E8] text-white shadow-md shadow-[#7357E8]/25'
                      : 'text-[#777B98] hover:bg-[#F0F1FA] hover:text-[#252640]'
                  }`
                }
              >
                {({ isActive }) => (
                  <>
                    <span className="flex min-w-0 items-center gap-3">
                      <Icon
                        className={`h-4.5 w-4.5 shrink-0 ${
                          isActive ? 'text-white' : 'text-[#777B98] group-hover:text-[#7357E8]'
                        }`}
                      />
                      {!collapsed && <span className="truncate">{item.label}</span>}
                    </span>
                    {!collapsed && item.path === '/admin/submissions' && pendingCount > 0 && (
                      <span
                        className={`rounded-full px-2 py-0.5 text-[10px] font-extrabold ${
                          isActive
                            ? 'bg-white text-[#5741C8]'
                            : 'bg-[#FFF5D9] text-[#A26E00]'
                        }`}
                      >
                        {pendingCount}
                      </span>
                    )}
                  </>
                )}
              </NavLink>
            );
          })}
        </nav>

        <div className="border-t border-[#E9E9F2] p-3 space-y-2.5">
          <div
            className={`flex items-center gap-2.5 rounded-2xl border border-[#E9E9F2] bg-[#F6F7FC] p-2.5 ${
              collapsed ? 'justify-center' : ''
            }`}
          >
            <StudentAvatar name={adminUser?.name} color={adminUser?.avatarColor} size="sm" />
            {!collapsed && (
              <div className="min-w-0 flex-1">
                <p className="truncate text-xs font-bold text-[#252640]">{adminUser?.name}</p>
                <p className="truncate text-[10px] font-extrabold uppercase text-[#7357E8]">
                  {getAdminRoleLabel(adminUser?.role)}
                </p>
              </div>
            )}
          </div>
          <button
            type="button"
            onClick={() => {
              logout();
              navigate('/admin/login');
            }}
            className={`flex w-full items-center justify-center gap-2 rounded-xl border border-[#FFC7C4] bg-[#FFEBE9]/70 py-2 text-xs font-bold text-[#C8433E] transition hover:bg-[#FFEBE9] ${
              collapsed ? 'px-0' : 'px-3'
            }`}
          >
            <LogOut className="h-4 w-4" />
            {!collapsed && <span>Logout</span>}
          </button>
        </div>
      </aside>

      {/* Mobile Drawer */}
      <AnimatePresence>
        {mobileOpen && (
          <div className="fixed inset-0 z-50 lg:hidden">
            <motion.div
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              exit={{ opacity: 0 }}
              onClick={() => setMobileOpen(false)}
              className="fixed inset-0 bg-[#252640]/35 backdrop-blur-xs"
            />
            <motion.aside
              initial={{ x: '-100%' }}
              animate={{ x: 0 }}
              exit={{ x: '-100%' }}
              transition={{ type: 'spring', stiffness: 320, damping: 32 }}
              className="relative flex h-full w-76 max-w-[85vw] flex-col bg-white shadow-2xl"
            >
              <div className="flex h-16 items-center justify-between border-b border-[#E9E9F2] px-4">
                <BrandLogo size="sm" />
                <button
                  type="button"
                  onClick={() => setMobileOpen(false)}
                  className="rounded-xl p-1.5 text-[#777B98] hover:bg-[#F0F1FA]"
                >
                  <X className="h-5 w-5" />
                </button>
              </div>
              <div className="px-4 pt-4">
                <div className="flex items-center gap-2 rounded-xl bg-[#252640] px-3 py-2 text-xs font-bold text-white">
                  <ShieldCheck className="h-3.5 w-3.5 text-[#FFD166]" />
                  <span>Admin Console</span>
                </div>
              </div>
              <nav className="flex-1 space-y-1 overflow-y-auto px-3 py-3">
                {visibleNav.map((item) => {
                  const Icon = item.icon;
                  return (
                    <NavLink
                      key={item.path}
                      to={item.path}
                      onClick={() => setMobileOpen(false)}
                      className={({ isActive }) =>
                        `flex items-center justify-between rounded-xl px-3.5 py-2.5 text-sm font-semibold transition ${
                          isActive
                            ? 'bg-[#7357E8] text-white'
                            : 'text-[#777B98] hover:bg-[#F0F1FA] hover:text-[#252640]'
                        }`
                      }
                    >
                      <span className="flex items-center gap-3">
                        <Icon className="h-4.5 w-4.5" />
                        <span>{item.label}</span>
                      </span>
                    </NavLink>
                  );
                })}
              </nav>
              <div className="border-t border-[#E9E9F2] p-4 space-y-3">
                <div className="flex items-center gap-2.5">
                  <StudentAvatar name={adminUser?.name} color={adminUser?.avatarColor} size="sm" />
                  <div className="min-w-0 flex-1">
                    <p className="truncate text-xs font-bold">{adminUser?.name}</p>
                    <p className="text-[10px] font-bold text-[#7357E8]">
                      {getAdminRoleLabel(adminUser?.role)}
                    </p>
                  </div>
                </div>
                <button
                  type="button"
                  onClick={() => {
                    setMobileOpen(false);
                    logout();
                    navigate('/admin/login');
                  }}
                  className="flex w-full items-center justify-center gap-2 rounded-xl bg-[#FFEBE9] py-2 text-xs font-bold text-[#C8433E]"
                >
                  <LogOut className="h-4 w-4" /> Logout
                </button>
              </div>
            </motion.aside>
          </div>
        )}
      </AnimatePresence>

      {/* Main Content */}
      <div className="flex min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-30 flex h-18 items-center justify-between border-b border-[#E9E9F2] bg-white/90 px-4 backdrop-blur-md sm:px-6 lg:px-8">
          <div className="flex min-w-0 items-center gap-3">
            <button
              type="button"
              onClick={() => setMobileOpen(true)}
              aria-label="Open admin menu"
              className="flex h-10 w-10 items-center justify-center rounded-xl border border-[#E9E9F2] bg-white lg:hidden"
            >
              <Menu className="h-5 w-5" />
            </button>
            <div className="min-w-0">
              <div className="flex items-center gap-1.5 text-[11px] font-semibold text-[#777B98]">
                <span>Admin Console</span>
                <span>/</span>
                <span className="truncate text-[#7357E8]">{meta.breadcrumb}</span>
              </div>
              <h1 className="truncate text-lg font-extrabold tracking-tight text-[#252640] sm:text-xl">
                {meta.title}
              </h1>
            </div>
          </div>

          <div className="flex items-center gap-2.5 sm:gap-3">
            <span
              className={`hidden sm:inline-flex items-center gap-1.5 rounded-full border px-3 py-1 text-xs font-bold capitalize ${eventStatusBadge}`}
            >
              <span className="h-2 w-2 rounded-full bg-current" />
              Event: {settings.eventStatus}
            </span>

            <button
              type="button"
              onClick={() => navigate('/admin/submissions')}
              title="Pending submission queue"
              className="relative flex h-10 w-10 items-center justify-center rounded-xl border border-[#E9E9F2] bg-white hover:border-[#7357E8]/40"
            >
              <Bell className="h-4.5 w-4.5 text-[#5741C8]" />
              {pendingCount > 0 && (
                <span className="absolute -top-1 -right-1 flex h-5 min-w-5 items-center justify-center rounded-full bg-[#FF8B86] px-1 text-[10px] font-extrabold text-white">
                  {pendingCount}
                </span>
              )}
            </button>

            <div ref={menuRef} className="relative">
              <button
                type="button"
                onClick={() => setProfileOpen((p) => !p)}
                className="flex items-center gap-2.5 rounded-xl border border-[#E9E9F2] bg-white py-1.5 pr-2.5 pl-1.5 transition hover:border-[#7357E8]/40"
              >
                <StudentAvatar name={adminUser?.name} color={adminUser?.avatarColor} size="sm" />
                <div className="hidden text-left md:block">
                  <p className="max-w-[130px] truncate text-xs font-bold text-[#252640]">
                    {adminUser?.name}
                  </p>
                  <p className="text-[10px] font-bold text-[#7357E8]">
                    {getAdminRoleLabel(adminUser?.role)}
                  </p>
                </div>
                <ChevronDown className="hidden h-4 w-4 text-[#777B98] sm:block" />
              </button>

              <AnimatePresence>
                {profileOpen && (
                  <motion.div
                    initial={{ opacity: 0, y: 8, scale: 0.97 }}
                    animate={{ opacity: 1, y: 0, scale: 1 }}
                    exit={{ opacity: 0, y: 6, scale: 0.97 }}
                    className="absolute right-0 z-40 mt-2 w-60 overflow-hidden rounded-2xl border border-[#E9E9F2] bg-white shadow-xl"
                  >
                    <div className="border-b border-[#E9E9F2] bg-[#F6F7FC] px-4 py-3">
                      <p className="truncate text-sm font-bold text-[#252640]">{adminUser?.name}</p>
                      <p className="truncate text-xs text-[#777B98]">{adminUser?.email}</p>
                      <span className="mt-1.5 inline-block rounded-full bg-[#EEE9FF] px-2.5 py-0.5 text-[10px] font-extrabold text-[#5741C8]">
                        {getAdminRoleLabel(adminUser?.role)} • {adminUser?.title}
                      </span>
                    </div>
                    <div className="p-1.5">
                      <button
                        type="button"
                        onClick={() => {
                          setProfileOpen(false);
                          logout();
                          navigate('/admin/login');
                        }}
                        className="flex w-full items-center gap-2 rounded-xl px-3 py-2 text-left text-xs font-bold text-[#C8433E] hover:bg-[#FFEBE9]"
                      >
                        <LogOut className="h-4 w-4" />
                        Sign Out of Admin Console
                      </button>
                    </div>
                  </motion.div>
                )}
              </AnimatePresence>
            </div>
          </div>
        </header>

        <main className="mx-auto w-full max-w-[1400px] flex-1 px-4 py-6 sm:px-6 lg:px-8">
          <Suspense fallback={<PageSkeleton />}>
            <motion.div
              key={location.pathname}
              initial={{ opacity: 0, y: 8 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ duration: 0.2 }}
            >
              <Outlet />
            </motion.div>
          </Suspense>
        </main>
      </div>

      <AdminDevTimeWidget />
    </div>
  );
}
