import { Menu } from 'lucide-react';
import { useLocation } from 'react-router-dom';
import { StudentIdentityHeader } from '../common/StudentIdentityHeader';
import { ROUTE_META } from '../navigation/navConfig';

export function TopHeader({ onOpenMobileMenu }) {
  const location = useLocation();
  const meta = ROUTE_META[location.pathname] || {
    title: 'Decade Dash',
    breadcrumb: 'December 2026',
  };

  return (
    <header className="sticky top-0 z-30 flex h-18 items-center justify-between border-b border-[#E9E9F2] bg-white/90 px-4 backdrop-blur-md sm:px-6 lg:px-8">
      <div className="flex min-w-0 items-center gap-3">
        <button
          type="button"
          onClick={onOpenMobileMenu}
          aria-label="Open navigation menu"
          className="flex h-10 w-10 items-center justify-center rounded-xl border border-[#E9E9F2] bg-white text-[#252640] lg:hidden"
        >
          <Menu className="h-5 w-5" />
        </button>

        <div className="min-w-0">
          <div className="flex items-center gap-1.5 text-[11px] font-semibold text-[#777B98]">
            <span>Decade Dash</span>
            <span>/</span>
            <span className="truncate text-[#7357E8]">{meta.breadcrumb}</span>
          </div>
          <h1 className="truncate text-lg font-extrabold tracking-tight text-[#252640] sm:text-xl">
            {meta.title}
          </h1>
        </div>
      </div>

      <StudentIdentityHeader />
    </header>
  );
}
