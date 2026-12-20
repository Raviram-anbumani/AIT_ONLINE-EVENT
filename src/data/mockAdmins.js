/**
 * Centralized Admin demo accounts for Dec&Dash Admin Console.
 * Credentials are defined ONLY here (never displayed inside the Admin Login UI).
 * Replace with FastAPI authentication in Phase 2.
 */

import { ADMIN_ROLES } from '../utils/permissions';

export const DEMO_ADMIN_ACCOUNTS = [
  {
    id: 'adm-super-1',
    name: 'Arjun Balasubramanian',
    email: 'superadmin@decanddash.in',
    password: 'AdminMaster#2026',
    role: ADMIN_ROLES.SUPER_ADMIN,
    title: 'Lead Event Organizer',
    department: 'Information Technology. (B.Tech.)',
    avatarColor: '#5741C8',
  },
  {
    id: 'adm-club-1',
    name: 'Nandini Srinivasan',
    email: 'clubadmin@decanddash.in',
    password: 'ClubLead#2026',
    role: ADMIN_ROLES.ADMIN,
    title: 'Review Coordinator',
    department: 'Computer Science and Engineering. (B.E.)',
    avatarColor: '#7357E8',
  },
];
