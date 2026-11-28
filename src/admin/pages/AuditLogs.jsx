import { FileClock, Lock, Search } from 'lucide-react';
import { useMemo, useState } from 'react';
import { formatISTTimeString } from '../../utils/dates';
import { hasPermission, PERMISSIONS } from '../../utils/permissions';
import { useAdminAuth } from '../auth/AdminAuthContext';
import { useAdminData } from '../context/AdminDataContext';

export default function AuditLogs() {
  const { adminUser } = useAdminAuth();
  const { auditLogs, settings } = useAdminData();

  const canView = hasPermission(adminUser, PERMISSIONS.VIEW_AUDIT_LOGS, settings);

  const [search, setSearch] = useState('');
  const [moduleFilter, setModuleFilter] = useState('All');
  const [adminFilter, setAdminFilter] = useState('All');
  const [actionFilter, setActionFilter] = useState('All');
  const [dateFilter, setDateFilter] = useState('');

  const modules = useMemo(
    () => ['All', ...Array.from(new Set(auditLogs.map((l) => l.module))).sort()],
    [auditLogs]
  );
  const admins = useMemo(
    () => ['All', ...Array.from(new Set(auditLogs.map((l) => l.adminName))).sort()],
    [auditLogs]
  );
  const actions = useMemo(
    () => ['All', ...Array.from(new Set(auditLogs.map((l) => l.action))).sort()],
    [auditLogs]
  );

  const filtered = useMemo(() => {
    const q = search.trim().toLowerCase();
    return auditLogs.filter((log) => {
      if (moduleFilter !== 'All' && log.module !== moduleFilter) return false;
      if (adminFilter !== 'All' && log.adminName !== adminFilter) return false;
      if (actionFilter !== 'All' && log.action !== actionFilter) return false;
      if (dateFilter && !log.timestamp.startsWith(dateFilter)) return false;
      if (q) {
        const text = `${log.adminName} ${log.action} ${log.module} ${log.affectedRecord} ${log.description}`.toLowerCase();
        if (!text.includes(q)) return false;
      }
      return true;
    });
  }, [auditLogs, moduleFilter, adminFilter, actionFilter, dateFilter, search]);

  if (!canView) {
    return (
      <div className="card-surface flex flex-col items-center rounded-3xl p-10 text-center">
        <div className="flex h-14 w-14 items-center justify-center rounded-2xl bg-[#FFF5D9] text-[#A26E00]">
          <Lock className="h-7 w-7" />
        </div>
        <h2 className="mt-4 text-lg font-extrabold text-[#252640]">
          Super Admin Access Required
        </h2>
        <p className="mt-1 max-w-md text-xs text-[#777B98]">
          Append-only Audit Logs contain sensitive administrative actions and are restricted to Super Admin accounts.
        </p>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-[#D6CBFF] bg-[#EEE9FF]/60 px-5 py-3.5 text-xs text-[#5741C8]">
        <span className="inline-flex items-center gap-2 font-bold">
          <FileClock className="h-4 w-4" />
          Append-Only Administrative History ({filtered.length} entries) — Records cannot be edited or deleted.
        </span>
      </div>

      {/* Filters */}
      <section className="card-surface rounded-3xl p-5">
        <div className="grid grid-cols-1 gap-3 md:grid-cols-12 text-xs">
          <div className="relative md:col-span-4">
            <Search className="pointer-events-none absolute top-1/2 left-3 h-3.5 w-3.5 -translate-y-1/2 text-[#777B98]" />
            <input
              type="text"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search affected record or description..."
              className="w-full rounded-xl border border-[#E9E9F2] bg-[#F6F7FC] py-2 pr-3 pl-9 outline-none focus:border-[#7357E8]"
            />
          </div>
          <div className="md:col-span-2">
            <select
              aria-label="Filter module"
              value={moduleFilter}
              onChange={(e) => setModuleFilter(e.target.value)}
              className="w-full rounded-xl border border-[#E9E9F2] bg-[#F6F7FC] px-3 py-2 font-bold outline-none"
            >
              {modules.map((m) => (
                <option key={m} value={m}>
                  {m === 'All' ? 'All Modules' : m}
                </option>
              ))}
            </select>
          </div>
          <div className="md:col-span-2">
            <select
              aria-label="Filter action"
              value={actionFilter}
              onChange={(e) => setActionFilter(e.target.value)}
              className="w-full rounded-xl border border-[#E9E9F2] bg-[#F6F7FC] px-3 py-2 font-bold outline-none"
            >
              {actions.map((a) => (
                <option key={a} value={a}>
                  {a === 'All' ? 'All Actions' : a}
                </option>
              ))}
            </select>
          </div>
          <div className="md:col-span-2">
            <select
              aria-label="Filter admin"
              value={adminFilter}
              onChange={(e) => setAdminFilter(e.target.value)}
              className="w-full rounded-xl border border-[#E9E9F2] bg-[#F6F7FC] px-3 py-2 font-bold outline-none"
            >
              {admins.map((ad) => (
                <option key={ad} value={ad}>
                  {ad === 'All' ? 'All Admins' : ad}
                </option>
              ))}
            </select>
          </div>
          <div className="md:col-span-2">
            <input
              type="date"
              aria-label="Filter date"
              value={dateFilter}
              onChange={(e) => setDateFilter(e.target.value)}
              className="w-full rounded-xl border border-[#E9E9F2] bg-[#F6F7FC] px-3 py-2 font-bold outline-none"
            />
          </div>
        </div>
      </section>

      {/* Immutable Audit Table */}
      <section className="card-surface overflow-hidden rounded-3xl">
        <div className="overflow-x-auto">
          <table className="w-full border-collapse text-left text-xs">
            <thead>
              <tr className="border-b border-[#E9E9F2] bg-[#F6F7FC] text-[11px] font-extrabold uppercase text-[#777B98]">
                <th className="px-4 py-3.5">Timestamp (IST)</th>
                <th className="px-4 py-3.5">Admin</th>
                <th className="px-4 py-3.5">Role</th>
                <th className="px-4 py-3.5">Action</th>
                <th className="px-4 py-3.5">Module</th>
                <th className="px-4 py-3.5">Affected Record</th>
                <th className="px-4 py-3.5">Description</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#E9E9F2]">
              {filtered.map((log) => (
                <tr key={log.id} className="hover:bg-[#F6F7FC]/75">
                  <td className="px-4 py-3.5 whitespace-nowrap font-semibold text-[#525573]">
                    {formatISTTimeString(log.timestamp)}
                  </td>
                  <td className="px-4 py-3.5 font-bold text-[#252640]">{log.adminName}</td>
                  <td className="px-4 py-3.5">
                    <span className="rounded-full bg-[#EEE9FF] px-2 py-0.5 text-[10px] font-extrabold text-[#5741C8]">
                      {log.adminRole}
                    </span>
                  </td>
                  <td className="px-4 py-3.5">
                    <span className="rounded-lg bg-[#F0F1FA] px-2 py-0.5 text-[10px] font-extrabold text-[#252640]">
                      {log.action}
                    </span>
                  </td>
                  <td className="px-4 py-3.5 font-semibold text-[#525573]">{log.module}</td>
                  <td className="px-4 py-3.5 font-bold text-[#252640]">{log.affectedRecord}</td>
                  <td className="px-4 py-3.5 text-[#525573]">{log.description}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
    </div>
  );
}
