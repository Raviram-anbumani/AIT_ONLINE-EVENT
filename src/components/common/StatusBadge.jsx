import {
  AlertTriangle,
  CheckCircle2,
  Clock,
  Code2,
  Flame,
  Lock,
  ShieldAlert,
  Sparkles,
  TimerOff,
  XCircle,
} from 'lucide-react';
import { ARENA_STATUS_META } from '../../utils/arenaConstants';
import { SUBMISSION_STATUS } from '../../utils/calendarStatus';

const DIFFICULTY_STYLES = {
  Easy: 'bg-[#E5F8F0] text-[#1E8E68] border-[#B9EBD7]',
  Medium: 'bg-[#FFF5D9] text-[#A26E00] border-[#FDE29B]',
  Hard: 'bg-[#FFEBE9] text-[#C8433E] border-[#FFC7C4]',
};

const ARENA_STATUS_ICONS = {
  NOT_STARTED: Flame,
  INSTRUCTIONS_PENDING: ShieldAlert,
  IN_PROGRESS: Code2,
  PENDING_ADMIN_VERIFICATION: Clock,
  REJECTED_RETRY_AVAILABLE: XCircle,
  COMPLETED_ACCEPTED: CheckCircle2,
  ATTEMPTS_EXHAUSTED: AlertTriangle,
  WINDOW_CLOSED: TimerOff,
};

const STATUS_META = {
  [SUBMISSION_STATUS.ACCEPTED]: {
    label: 'Accepted',
    classes: 'bg-[#E5F8F0] text-[#1E8E68] border-[#B9EBD7]',
    icon: CheckCircle2,
  },
  [SUBMISSION_STATUS.PENDING]: {
    label: 'Pending Verification',
    classes: 'bg-[#FFF5D9] text-[#A26E00] border-[#FDE29B]',
    icon: Clock,
  },
  [SUBMISSION_STATUS.REJECTED]: {
    label: 'Rejected',
    classes: 'bg-[#FFEBE9] text-[#C8433E] border-[#FFC7C4]',
    icon: XCircle,
  },
  [SUBMISSION_STATUS.SUPERSEDED]: {
    label: 'Superseded',
    classes: 'bg-[#F0F1FA] text-[#525573] border-[#D4D6EA]',
    icon: Clock,
  },
  [SUBMISSION_STATUS.MISSED]: {
    label: 'Missed',
    classes: 'bg-[#FFEBE9] text-[#C8433E] border-[#FFC7C4]',
    icon: XCircle,
  },
  [SUBMISSION_STATUS.MISSING]: {
    label: 'Unassigned',
    classes: 'bg-[#FFF5D9] text-[#A26E00] border-[#FDE29B]',
    icon: AlertTriangle,
  },
  [SUBMISSION_STATUS.CLOSED]: {
    label: 'Submission Window Closed',
    classes: 'bg-[#FFEBE9] text-[#C8433E] border-[#FFC7C4]',
    icon: TimerOff,
  },
  [SUBMISSION_STATUS.NOT_SUBMITTED]: {
    label: 'Open • Not Submitted',
    classes: 'bg-[#EEE9FF] text-[#5741C8] border-[#D6CBFF]',
    icon: Flame,
  },
  [SUBMISSION_STATUS.LOCKED]: {
    label: 'Locked',
    classes: 'bg-[#F0F1FA] text-[#777B98] border-[#E9E9F2]',
    icon: Lock,
  },
  [SUBMISSION_STATUS.FINALE]: {
    label: 'Event Finale',
    classes: 'bg-[#EEE9FF] text-[#5741C8] border-[#D6CBFF]',
    icon: Sparkles,
  },
};

export function DifficultyBadge({ difficulty, size = 'md' }) {
  const classes = DIFFICULTY_STYLES[difficulty] || DIFFICULTY_STYLES.Medium;
  const padding = size === 'sm' ? 'px-2 py-0.5 text-[11px]' : 'px-2.5 py-1 text-xs';
  return (
    <span className={`inline-flex items-center rounded-full border font-semibold ${classes} ${padding}`}>
      {difficulty}
    </span>
  );
}

export function StatusBadge({ status, size = 'md' }) {
  const meta = STATUS_META[status] || STATUS_META[SUBMISSION_STATUS.NOT_SUBMITTED];
  const Icon = meta.icon;
  const padding = size === 'sm' ? 'px-2 py-0.5 text-[11px] gap-1' : 'px-3 py-1 text-xs gap-1.5';
  return (
    <span
      className={`inline-flex items-center rounded-full border font-semibold ${meta.classes} ${padding}`}
    >
      <Icon className={size === 'sm' ? 'h-3 w-3' : 'h-3.5 w-3.5'} />
      <span>{meta.label}</span>
    </span>
  );
}

export function ArenaStatusBadge({ arenaStatus, size = 'md' }) {
  const key = arenaStatus || 'NOT_STARTED';
  const meta = ARENA_STATUS_META[key] || ARENA_STATUS_META.NOT_STARTED;
  const Icon = ARENA_STATUS_ICONS[key] || Flame;
  const padding = size === 'sm' ? 'px-2 py-0.5 text-[11px] gap-1' : 'px-3 py-1 text-xs gap-1.5';
  return (
    <span
      className={`inline-flex items-center rounded-full border font-semibold ${meta.classes} ${padding}`}
    >
      <Icon className={size === 'sm' ? 'h-3 w-3' : 'h-3.5 w-3.5'} />
      <span>{meta.label}</span>
    </span>
  );
}
