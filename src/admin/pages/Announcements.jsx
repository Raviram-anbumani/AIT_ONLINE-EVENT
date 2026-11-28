import { Edit3, Megaphone, Send, Trash2 } from 'lucide-react';
import { useState } from 'react';
import { toast } from 'sonner';
import { formatISTTimeString } from '../../utils/dates';
import { useAdminData } from '../context/AdminDataContext';

const ANNOUNCEMENT_TYPES = [
  'General',
  'Important',
  'Competition Update',
  'Deadline Reminder',
  'Winner Announcement',
];

const TYPE_STYLES = {
  General: 'bg-[#F0F1FA] text-[#525573]',
  Important: 'bg-[#FFEBE9] text-[#C8433E]',
  'Competition Update': 'bg-[#EEE9FF] text-[#5741C8]',
  'Deadline Reminder': 'bg-[#FFF5D9] text-[#A26E00]',
  'Winner Announcement': 'bg-[#E5F8F0] text-[#1E8E68]',
};

export default function Announcements() {
  const { announcements, saveAnnouncement, deleteAnnouncement } = useAdminData();

  const [editingId, setEditingId] = useState(null);
  const [title, setTitle] = useState('');
  const [message, setMessage] = useState('');
  const [type, setType] = useState('Competition Update');
  const [scheduledFor, setScheduledFor] = useState('');
  const [deleteTarget, setDeleteTarget] = useState(null);

  const resetForm = () => {
    setEditingId(null);
    setTitle('');
    setMessage('');
    setType('Competition Update');
    setScheduledFor('');
  };

  const handleSave = async (publishStatus) => {
    const res = await saveAnnouncement({
      id: editingId,
      title,
      message,
      type,
      status: publishStatus,
      scheduledFor,
    });
    if (!res.ok) {
      toast.error(res.error);
      return;
    }
    toast.success(
      publishStatus === 'published'
        ? 'Announcement published! Visible in student notifications.'
        : 'Announcement saved as draft.'
    );
    resetForm();
  };

  const handleEditDraft = (ann) => {
    setEditingId(ann.id);
    setTitle(ann.title);
    setMessage(ann.message);
    setType(ann.type);
    setScheduledFor(ann.scheduledFor || '');
  };

  const handleConfirmDelete = async () => {
    if (!deleteTarget) return;
    const res = await deleteAnnouncement(deleteTarget.id);
    if (!res.ok) {
      toast.error(res.error);
      return;
    }
    toast.info('Announcement deleted.');
    setDeleteTarget(null);
  };

  return (
    <div className="space-y-6">
      {/* Create / Edit Announcement Card */}
      <section className="card-surface rounded-3xl p-6 sm:p-7">
        <div className="flex items-center gap-2 border-b border-[#E9E9F2] pb-4">
          <Megaphone className="h-5 w-5 text-[#7357E8]" />
          <div>
            <h2 className="text-base font-extrabold text-[#252640]">
              {editingId ? 'Edit Draft Announcement' : 'Create Student Announcement'}
            </h2>
            <p className="text-xs text-[#777B98]">
              Published announcements appear directly inside the student notification bell &amp; banner
            </p>
          </div>
        </div>

        <div className="mt-5 grid grid-cols-1 gap-4 sm:grid-cols-2 text-xs">
          <div className="sm:col-span-2">
            <label className="mb-1 block font-bold text-[#252640]">Announcement Title</label>
            <input
              type="text"
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              placeholder="e.g. Daily Deadline Reminder — Submit Before 11:59 PM IST"
              className="w-full rounded-xl border border-[#E9E9F2] bg-[#F6F7FC] px-3.5 py-2.5 outline-none focus:border-[#7357E8] focus:bg-white"
            />
          </div>

          <div>
            <label className="mb-1 block font-bold text-[#252640]">Announcement Type</label>
            <select
              value={type}
              onChange={(e) => setType(e.target.value)}
              className="w-full rounded-xl border border-[#E9E9F2] bg-[#F6F7FC] px-3.5 py-2.5 font-bold outline-none focus:border-[#7357E8]"
            >
              {ANNOUNCEMENT_TYPES.map((t) => (
                <option key={t} value={t}>
                  {t}
                </option>
              ))}
            </select>
          </div>

          <div>
            <label className="mb-1 block font-bold text-[#252640]">
              Optional Schedule Date/Time
            </label>
            <input
              type="datetime-local"
              value={scheduledFor}
              onChange={(e) => setScheduledFor(e.target.value)}
              className="w-full rounded-xl border border-[#E9E9F2] bg-[#F6F7FC] px-3.5 py-2.5 outline-none focus:border-[#7357E8]"
            />
          </div>

          <div className="sm:col-span-2">
            <label className="mb-1 block font-bold text-[#252640]">Message</label>
            <textarea
              rows={3}
              value={message}
              onChange={(e) => setMessage(e.target.value)}
              placeholder="Write a clear update for students..."
              className="w-full rounded-xl border border-[#E9E9F2] bg-[#F6F7FC] px-3.5 py-2.5 outline-none focus:border-[#7357E8] focus:bg-white"
            />
          </div>
        </div>

        <div className="mt-4 flex flex-wrap items-center justify-end gap-2.5 text-xs">
          {editingId && (
            <button
              type="button"
              onClick={resetForm}
              className="rounded-xl border border-[#E9E9F2] px-4 py-2 font-bold text-[#525573]"
            >
              Cancel Edit
            </button>
          )}
          <button
            type="button"
            onClick={() => handleSave('draft')}
            className="rounded-xl border border-[#E9E9F2] bg-[#F6F7FC] px-4 py-2.5 font-bold text-[#252640] hover:bg-[#EEE9FF]/50"
          >
            Save Draft
          </button>
          <button
            type="button"
            onClick={() => handleSave('published')}
            className="inline-flex items-center gap-1.5 rounded-xl btn-primary-gradient px-5 py-2.5 font-bold text-white shadow-sm"
          >
            <Send className="h-3.5 w-3.5" />
            Publish Announcement
          </button>
        </div>
      </section>

      {/* Announcements History */}
      <section className="space-y-3">
        <h3 className="text-base font-extrabold text-[#252640]">
          Announcement History ({announcements.length})
        </h3>
        {announcements.map((ann) => (
          <div key={ann.id} className="card-surface rounded-3xl p-5">
            <div className="flex flex-wrap items-start justify-between gap-3">
              <div className="space-y-1.5">
                <div className="flex flex-wrap items-center gap-2">
                  <span
                    className={`rounded-full px-2.5 py-0.5 text-[11px] font-extrabold ${
                      TYPE_STYLES[ann.type] || TYPE_STYLES.General
                    }`}
                  >
                    {ann.type}
                  </span>
                  <span
                    className={`rounded-full px-2.5 py-0.5 text-[11px] font-extrabold uppercase ${
                      ann.status === 'published'
                        ? 'bg-[#E5F8F0] text-[#1E8E68]'
                        : 'bg-[#FFF5D9] text-[#A26E00]'
                    }`}
                  >
                    {ann.status}
                  </span>
                  <span className="text-[11px] font-semibold text-[#777B98]">
                    By {ann.createdBy} •{' '}
                    {ann.publishedAt
                      ? `Published ${formatISTTimeString(ann.publishedAt)} IST`
                      : 'Not yet published'}
                  </span>
                </div>
                <h4 className="text-base font-extrabold text-[#252640]">{ann.title}</h4>
                <p className="text-xs leading-relaxed text-[#525573]">{ann.message}</p>
              </div>

              <div className="flex items-center gap-1.5 text-xs">
                {ann.status !== 'published' && (
                  <>
                    <button
                      type="button"
                      onClick={() => handleEditDraft(ann)}
                      className="inline-flex items-center gap-1 rounded-xl border border-[#E9E9F2] bg-[#F6F7FC] px-3 py-1.5 font-bold text-[#252640]"
                    >
                      <Edit3 className="h-3.5 w-3.5 text-[#7357E8]" /> Edit
                    </button>
                    <button
                      type="button"
                      onClick={async () => {
                        const res = await saveAnnouncement({ ...ann, status: 'published' });
                        if (res.ok) toast.success('Draft published to students!');
                        else toast.error(res.error);
                      }}
                      className="inline-flex items-center gap-1 rounded-xl bg-[#45CDA0] px-3 py-1.5 font-extrabold text-white"
                    >
                      Publish
                    </button>
                  </>
                )}
                <button
                  type="button"
                  onClick={() => setDeleteTarget(ann)}
                  title="Delete announcement"
                  className="rounded-xl border border-[#FFC7C4] bg-[#FFEBE9]/70 p-2 text-[#C8433E] hover:bg-[#FFEBE9]"
                >
                  <Trash2 className="h-3.5 w-3.5" />
                </button>
              </div>
            </div>
          </div>
        ))}
      </section>

      {deleteTarget && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-[#252640]/40 p-4 backdrop-blur-xs">
          <div className="w-full max-w-sm rounded-3xl border border-[#E9E9F2] bg-white p-6 shadow-2xl text-xs">
            <h3 className="text-base font-extrabold text-[#252640]">Delete Announcement?</h3>
            <p className="mt-1.5 text-[#525573]">
              Remove &ldquo;{deleteTarget.title}&rdquo;? This will be logged in Audit Logs.
            </p>
            <div className="mt-4 flex justify-end gap-2">
              <button
                type="button"
                onClick={() => setDeleteTarget(null)}
                className="rounded-xl border border-[#E9E9F2] px-4 py-2 font-bold"
              >
                Cancel
              </button>
              <button
                type="button"
                onClick={handleConfirmDelete}
                className="rounded-xl bg-[#C8433E] px-4 py-2 font-bold text-white"
              >
                Delete
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
