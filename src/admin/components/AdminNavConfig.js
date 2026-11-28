import {
  CalendarRange,
  ClipboardCheck,
  FileClock,
  LayoutDashboard,
  Megaphone,
  PlusCircle,
  Settings,
  SlidersHorizontal,
  Trophy,
  Users,
} from 'lucide-react';
import { PERMISSIONS } from '../../utils/permissions';

export const ADMIN_NAV_ITEMS = [
  {
    label: 'Overview',
    path: '/admin/dashboard',
    icon: LayoutDashboard,
    permission: PERMISSIONS.VIEW_DASHBOARD,
  },
  {
    label: 'Problem Management',
    path: '/admin/problems',
    icon: CalendarRange,
    permission: PERMISSIONS.MANAGE_PROBLEMS,
  },
  {
    label: 'Submissions',
    path: '/admin/submissions',
    icon: ClipboardCheck,
    permission: PERMISSIONS.REVIEW_SUBMISSIONS,
  },
  {
    label: 'Students',
    path: '/admin/students',
    icon: Users,
    permission: PERMISSIONS.VIEW_STUDENTS,
  },
  {
    label: 'Leaderboard',
    path: '/admin/leaderboard',
    icon: Trophy,
    permission: PERMISSIONS.VIEW_LEADERBOARD,
  },
  {
    label: 'Scoring Rules',
    path: '/admin/scoring',
    icon: SlidersHorizontal,
    permission: PERMISSIONS.VIEW_DASHBOARD, // Viewable by both; editable by Super Admin
  },
  {
    label: 'Point Adjustments',
    path: '/admin/adjustments',
    icon: PlusCircle,
    permission: PERMISSIONS.PERFORM_POINT_ADJUSTMENTS,
  },
  {
    label: 'Announcements',
    path: '/admin/announcements',
    icon: Megaphone,
    permission: PERMISSIONS.MANAGE_ANNOUNCEMENTS,
  },
  {
    label: 'Event Settings',
    path: '/admin/settings',
    icon: Settings,
    permission: PERMISSIONS.VIEW_DASHBOARD, // Viewable; edit gated to Super Admin
  },
  {
    label: 'Audit Logs',
    path: '/admin/audit-logs',
    icon: FileClock,
    permission: PERMISSIONS.VIEW_AUDIT_LOGS,
  },
];

export const ADMIN_ROUTE_META = {
  '/admin/dashboard': { title: 'Admin Overview', breadcrumb: 'Overview' },
  '/admin/problems': { title: 'Problem Management', breadcrumb: '30-Day Schedule' },
  '/admin/submissions': { title: 'Submission Management', breadcrumb: 'Verification Queue' },
  '/admin/students': { title: 'Student Management', breadcrumb: 'Participant Directory' },
  '/admin/leaderboard': { title: 'Leaderboard Management', breadcrumb: 'Standings & Export' },
  '/admin/scoring': { title: 'Scoring Configuration', breadcrumb: 'Rules & Time Bonus' },
  '/admin/adjustments': { title: 'Point Adjustments', breadcrumb: 'Exceptional Corrections' },
  '/admin/announcements': { title: 'Announcements', breadcrumb: 'Club Broadcasts' },
  '/admin/settings': { title: 'Competition Settings', breadcrumb: 'Event Lifecycle' },
  '/admin/audit-logs': { title: 'Audit Logs', breadcrumb: 'Administrative Trail' },
};
