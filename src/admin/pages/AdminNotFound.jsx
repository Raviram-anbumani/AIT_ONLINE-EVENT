import { ArrowLeft, ShieldAlert } from 'lucide-react';
import { Link } from 'react-router-dom';
import { BrandLogo } from '../../components/common/BrandLogo';
import { useAdminAuth } from '../auth/AdminAuthContext';

export default function AdminNotFound() {
  const { isAdminAuthenticated } = useAdminAuth();

  return (
    <div className="flex min-h-screen flex-col items-center justify-center bg-[#F6F7FC] px-4 text-center">
      <BrandLogo size="lg" />
      <div className="mt-8 w-full max-w-md rounded-3xl border border-[#E9E9F2] bg-white p-8 shadow-lg">
        <div className="mx-auto flex h-14 w-14 items-center justify-center rounded-2xl bg-[#EEE9FF] text-[#7357E8]">
          <ShieldAlert className="h-7 w-7" />
        </div>
        <h1 className="mt-4 text-2xl font-extrabold text-[#252640]">Admin Route Not Found</h1>
        <p className="mt-2 text-sm text-[#777B98]">
          The requested admin console route does not exist.
        </p>
        <Link
          to={isAdminAuthenticated ? '/admin/dashboard' : '/admin/login'}
          className="mt-6 inline-flex items-center gap-2 rounded-xl btn-primary-gradient px-5 py-3 text-sm font-bold text-white shadow-md shadow-[#7357E8]/25"
        >
          <ArrowLeft className="h-4 w-4" />
          {isAdminAuthenticated ? 'Back to Admin Dashboard' : 'Go to Admin Sign In'}
        </Link>
      </div>
    </div>
  );
}
