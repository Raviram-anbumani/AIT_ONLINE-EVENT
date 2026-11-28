import {
  Award,
  BookOpen,
  CalendarDays,
  Flame,
  LayoutDashboard,
  ListChecks,
  Trophy,
  UserCircle2,
} from 'lucide-react';

export const NAV_ITEMS = [
  { label: 'Overview', path: '/dashboard', icon: LayoutDashboard, mobileQuick: true },
  { label: "Today's Quest", path: '/today', icon: Flame, mobileQuick: true },
  { label: 'Challenge Calendar', path: '/calendar', icon: CalendarDays, mobileQuick: true },
  { label: 'All Problems', path: '/problems', icon: ListChecks, mobileQuick: false },
  { label: 'Leaderboard', path: '/leaderboard', icon: Trophy, mobileQuick: true },
  { label: 'Achievements', path: '/achievements', icon: Award, mobileQuick: false },
  { label: 'My Profile', path: '/profile', icon: UserCircle2, mobileQuick: false },
  { label: 'Rules & Rewards', path: '/rules', icon: BookOpen, mobileQuick: false },
];

export const ROUTE_META = {
  '/dashboard': { title: 'Overview', breadcrumb: 'Student Dashboard' },
  '/today': { title: "Today's Quest", breadcrumb: 'Daily Mission' },
  '/calendar': { title: 'Challenge Calendar', breadcrumb: 'December 2026 Map' },
  '/problems': { title: 'All Problems', breadcrumb: '30-Day Archive' },
  '/leaderboard': { title: 'Leaderboard', breadcrumb: 'Live Rankings' },
  '/achievements': { title: 'Achievements', breadcrumb: 'Badges & Milestones' },
  '/profile': { title: 'My Profile', breadcrumb: 'Account & Stats' },
  '/rules': { title: 'Rules & Rewards', breadcrumb: 'Competition Guide' },
};
