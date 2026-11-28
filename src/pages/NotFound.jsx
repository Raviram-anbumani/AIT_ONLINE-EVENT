import { ArrowLeft, Compass } from 'lucide-react';
import { Link } from 'react-router-dom';
import { BrandLogo } from '../components/common/BrandLogo';

export default function NotFound() {
  return (
    <div className="flex min-h-screen flex-col items-center justify-center bg-[#F6F7FC] px-4 text-center">
      <BrandLogo size="lg" />
      <div className="mt-8 w-full max-w-md rounded-3xl border border-[#E9E9F2] bg-white p-8 shadow-lg">
        <div className="mx-auto flex h-14 w-14 items-center justify-center rounded-2xl bg-[#EEE9FF] text-[#7357E8]">
          <Compass className="h-7 w-7" />
        </div>
        <h1 className="mt-4 text-3xl font-extrabold text-[#252640]">404 — Page Not Found</h1>
        <p className="mt-2 text-sm text-[#777B98]">
          Looks like this route took a wrong turn. Head back to your December 2026 challenge hub.
        </p>
        <Link
          to="/dashboard"
          className="mt-6 inline-flex items-center gap-2 rounded-xl btn-primary-gradient px-5 py-3 text-sm font-bold text-white shadow-md shadow-[#7357E8]/25 transition hover:opacity-95"
        >
          <ArrowLeft className="h-4 w-4" />
          Back to Dashboard
        </Link>
      </div>
    </div>
  );
}
