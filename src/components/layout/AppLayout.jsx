import { motion } from 'framer-motion';
import { Suspense, useState } from 'react';
import { Outlet, useLocation } from 'react-router-dom';
import { readStorage, STORAGE_KEYS, writeStorage } from '../../utils/storage';
import { BadgeUnlockModal } from '../achievements/BadgeUnlockModal';
import { PageSkeleton } from '../common/LoadingScreen';
import { XpNotificationToast } from '../common/XpNotificationToast';
import { MobileBottomNav, MobileDrawer } from '../navigation/MobileNav';
import { Sidebar } from '../navigation/Sidebar';
import { TopHeader } from './TopHeader';

export function AppLayout() {
  const location = useLocation();
  const [sidebarCollapsed, setSidebarCollapsed] = useState(() =>
    Boolean(readStorage(STORAGE_KEYS.SIDEBAR_COLLAPSED, false))
  );
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);

  const handleToggleCollapse = () => {
    setSidebarCollapsed((prev) => {
      const next = !prev;
      writeStorage(STORAGE_KEYS.SIDEBAR_COLLAPSED, next);
      return next;
    });
  };

  return (
    <div className="flex min-h-screen w-full bg-[#F6F7FC] text-[#252640]">
      <Sidebar collapsed={sidebarCollapsed} onToggleCollapse={handleToggleCollapse} />
      <MobileDrawer open={mobileMenuOpen} onClose={() => setMobileMenuOpen(false)} />

      <div className="flex min-w-0 flex-1 flex-col">
        <TopHeader onOpenMobileMenu={() => setMobileMenuOpen(true)} />

        <main className="mx-auto w-full max-w-[1360px] flex-1 px-4 pt-6 pb-24 sm:px-6 lg:px-8 lg:pb-10">
          <Suspense fallback={<PageSkeleton />}>
            <motion.div
              key={location.pathname}
              initial={{ opacity: 0, y: 10 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ duration: 0.22, ease: 'easeOut' }}
            >
              <Outlet />
            </motion.div>
          </Suspense>
        </main>
      </div>

      <MobileBottomNav onOpenMore={() => setMobileMenuOpen(true)} />
      <XpNotificationToast />
      <BadgeUnlockModal />
    </div>
  );
}
