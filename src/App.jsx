import { MotionConfig } from 'framer-motion';
import { lazy, Suspense } from 'react';
import {
  createBrowserRouter,
  Navigate,
  Route,
  RouterProvider,
  Routes,
  useLocation,
} from 'react-router-dom';
import { Toaster } from 'sonner';
import { AdminAuthProvider, useAdminAuth } from './admin/auth/AdminAuthContext';
import { AdminDataProvider } from './admin/context/AdminDataContext';
import { AdminLayout } from './admin/layouts/AdminLayout';
import { ErrorBoundary } from './components/common/ErrorBoundary';
import { LoadingScreen, PageSkeleton } from './components/common/LoadingScreen';
import { AppLayout } from './components/layout/AppLayout';
import { AuthProvider, useAuth } from './context/AuthContext';
import { ChallengeProvider } from './context/ChallengeContext';
import { NotificationProvider } from './context/NotificationContext';

// Student Pages
const Login = lazy(() => import('./pages/Login'));
const Register = lazy(() => import('./pages/Register'));
const Dashboard = lazy(() => import('./pages/Dashboard'));
const TodaysQuest = lazy(() => import('./pages/TodaysQuest'));
const CodingArena = lazy(() => import('./pages/CodingArena'));
const ChallengeCalendar = lazy(() => import('./pages/ChallengeCalendar'));
const AllProblems = lazy(() => import('./pages/AllProblems'));
const Leaderboard = lazy(() => import('./pages/Leaderboard'));
const Achievements = lazy(() => import('./pages/Achievements'));
const Profile = lazy(() => import('./pages/Profile'));
const Rules = lazy(() => import('./pages/Rules'));
const NotFound = lazy(() => import('./pages/NotFound'));

// Admin Pages (Strictly isolated under /admin/*)
const AdminLogin = lazy(() => import('./admin/pages/AdminLogin'));
const AdminDashboard = lazy(() => import('./admin/pages/AdminDashboard'));
const ProblemManagement = lazy(() => import('./admin/pages/ProblemManagement'));
const SubmissionManagement = lazy(() => import('./admin/pages/SubmissionManagement'));
const StudentManagement = lazy(() => import('./admin/pages/StudentManagement'));
const LeaderboardManagement = lazy(() => import('./admin/pages/LeaderboardManagement'));
const ScoringConfiguration = lazy(() => import('./admin/pages/ScoringConfiguration'));
const PointAdjustments = lazy(() => import('./admin/pages/PointAdjustments'));
const Announcements = lazy(() => import('./admin/pages/Announcements'));
const CompetitionSettings = lazy(() => import('./admin/pages/CompetitionSettings'));
const AuditLogs = lazy(() => import('./admin/pages/AuditLogs'));
const AdminNotFound = lazy(() => import('./admin/pages/AdminNotFound'));

function ProtectedStudentRoute({ children }) {
  const { isAuthenticated } = useAuth();
  if (!isAuthenticated) {
    return <Navigate to="/login" replace />;
  }
  return children;
}

function GuestStudentRoute({ children }) {
  const { isAuthenticated } = useAuth();
  if (isAuthenticated) {
    return <Navigate to="/dashboard" replace />;
  }
  return children;
}

function ProtectedAdminRoute({ children }) {
  const { isAdminAuthenticated } = useAdminAuth();
  if (!isAdminAuthenticated) {
    return <Navigate to="/admin/login" replace />;
  }
  return children;
}

function GuestAdminRoute({ children }) {
  const { isAdminAuthenticated } = useAdminAuth();
  if (isAdminAuthenticated) {
    return <Navigate to="/admin/dashboard" replace />;
  }
  return children;
}

function StudentRoutes() {
  const { isBootLoading, isAuthenticated } = useAuth();

  if (isBootLoading) {
    return <LoadingScreen />;
  }

  return (
    <Suspense
      fallback={
        <div className="min-h-screen bg-[#F6F7FC] p-6 sm:p-10">
          <PageSkeleton />
        </div>
      }
    >
      <Routes>
        <Route
          path="/"
          element={<Navigate to={isAuthenticated ? '/dashboard' : '/login'} replace />}
        />
        <Route
          path="/login"
          element={
            <GuestStudentRoute>
              <Login />
            </GuestStudentRoute>
          }
        />
        <Route
          path="/register"
          element={
            <GuestStudentRoute>
              <Register />
            </GuestStudentRoute>
          }
        />

        <Route
          path="/today/arena"
          element={
            <ProtectedStudentRoute>
              <CodingArena />
            </ProtectedStudentRoute>
          }
        />
        <Route
          path="/arena/:challengeId"
          element={
            <ProtectedStudentRoute>
              <CodingArena />
            </ProtectedStudentRoute>
          }
        />

        <Route
          element={
            <ProtectedStudentRoute>
              <AppLayout />
            </ProtectedStudentRoute>
          }
        >
          <Route path="/dashboard" element={<Dashboard />} />
          <Route path="/today" element={<TodaysQuest />} />
          <Route path="/calendar" element={<ChallengeCalendar />} />
          <Route path="/problems" element={<AllProblems />} />
          <Route path="/leaderboard" element={<Leaderboard />} />
          <Route path="/achievements" element={<Achievements />} />
          <Route path="/profile" element={<Profile />} />
          <Route path="/rules" element={<Rules />} />

          {/* Optional /student/* canonical aliases preserving existing routes */}
          <Route path="/student/dashboard" element={<Navigate to="/dashboard" replace />} />
          <Route path="/student/today" element={<Navigate to="/today" replace />} />
          <Route path="/student/calendar" element={<Navigate to="/calendar" replace />} />
          <Route path="/student/problems" element={<Navigate to="/problems" replace />} />
          <Route path="/student/leaderboard" element={<Navigate to="/leaderboard" replace />} />
          <Route path="/student/achievements" element={<Navigate to="/achievements" replace />} />
          <Route path="/student/profile" element={<Navigate to="/profile" replace />} />
          <Route path="/student/rules" element={<Navigate to="/rules" replace />} />
        </Route>

        <Route path="*" element={<NotFound />} />
      </Routes>
    </Suspense>
  );
}

function AdminRoutes() {
  const { isAdminAuthenticated, isAdminBootLoading } = useAdminAuth();

  if (isAdminBootLoading) {
    return <LoadingScreen />;
  }

  return (
    <Suspense
      fallback={
        <div className="min-h-screen bg-[#F6F7FC] p-6 sm:p-10">
          <PageSkeleton />
        </div>
      }
    >
      <Routes>
        <Route
          path="/admin"
          element={
            <Navigate to={isAdminAuthenticated ? '/admin/dashboard' : '/admin/login'} replace />
          }
        />
        <Route
          path="/admin/login"
          element={
            <GuestAdminRoute>
              <AdminLogin />
            </GuestAdminRoute>
          }
        />
        <Route
          element={
            <ProtectedAdminRoute>
              <AdminLayout />
            </ProtectedAdminRoute>
          }
        >
          <Route path="/admin/dashboard" element={<AdminDashboard />} />
          <Route path="/admin/problems" element={<ProblemManagement />} />
          <Route path="/admin/submissions" element={<SubmissionManagement />} />
          <Route path="/admin/students" element={<StudentManagement />} />
          <Route path="/admin/leaderboard" element={<LeaderboardManagement />} />
          <Route path="/admin/scoring" element={<ScoringConfiguration />} />
          <Route path="/admin/adjustments" element={<PointAdjustments />} />
          <Route path="/admin/announcements" element={<Announcements />} />
          <Route path="/admin/settings" element={<CompetitionSettings />} />
          <Route path="/admin/audit-logs" element={<AuditLogs />} />
        </Route>

        <Route path="/admin/*" element={<AdminNotFound />} />
      </Routes>
    </Suspense>
  );
}

function AppShellRouter() {
  const location = useLocation();
  const isAdminRoute =
    location.pathname === '/admin' || location.pathname.startsWith('/admin/');

  if (isAdminRoute) {
    return (
      <AdminAuthProvider>
        <AdminDataProvider>
          <AdminRoutes />
        </AdminDataProvider>
      </AdminAuthProvider>
    );
  }

  return (
    <AuthProvider>
      <NotificationProvider>
        <ChallengeProvider>
          <StudentRoutes />
        </ChallengeProvider>
      </NotificationProvider>
    </AuthProvider>
  );
}

function AppRouterRoot() {
  return (
    <>
      <AppShellRouter />
      <Toaster position="bottom-right" richColors closeButton />
    </>
  );
}

const appRouter = createBrowserRouter([
  {
    path: '*',
    element: <AppRouterRoot />,
  },
]);

export default function App() {
  return (
    <MotionConfig reducedMotion="user">
      <ErrorBoundary title="Application Error">
        <RouterProvider router={appRouter} />
      </ErrorBoundary>
    </MotionConfig>
  );
}
