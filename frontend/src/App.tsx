import type { ReactNode } from 'react';
import { Navigate, Route, Routes } from 'react-router-dom';
import { UserLayout } from './components/layout/UserLayout';
import { AdminLayout } from './components/layout/AdminLayout';
import { LandingPage } from './pages/LandingPage';
import { AuthPage } from './pages/AuthPage';
import { CreateSkillPage } from './pages/user/CreateSkillPage';
import { MySkillsPage } from './pages/user/MySkillsPage';
import { SkillDetailPage } from './pages/user/SkillDetailPage';
import { TemplatesGalleryPage } from './pages/user/TemplatesGalleryPage';
import { UserSettingsPage } from './pages/user/UserSettingsPage';
import { AdminOverviewPage } from './pages/admin/AdminOverviewPage';
import { AdminUsersPage } from './pages/admin/AdminUsersPage';
import { AdminAnalyticsPage } from './pages/admin/AdminAnalyticsPage';
import { AdminSkillsModerationPage } from './pages/admin/AdminSkillsModerationPage';
import { AdminTemplatesPage } from './pages/admin/AdminTemplatesPage';
import { AdminLogsPage } from './pages/admin/AdminLogsPage';
import { AdminSettingsSystemPage } from './pages/admin/AdminSettingsSystemPage';
import { useAuth } from './context/AuthContext';

function ProtectedRoute({ children }: { children: ReactNode }) {
  const { isAuthenticated, loading } = useAuth();
  if (loading) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-[#fafafa] dark:bg-[#060913] text-sm text-slate-500">
        Loading your workspace...
      </div>
    );
  }
  if (!isAuthenticated) {
    return <Navigate to="/auth" replace />;
  }
  return <>{children}</>;
}

function AdminOnlyRoute({ children }: { children: ReactNode }) {
  const { isAdmin, loading } = useAuth();
  if (loading) return null;
  if (!isAdmin) {
    return <Navigate to="/app" replace />;
  }
  return <>{children}</>;
}

export function App() {
  return (
    <Routes>
      <Route path="/" element={<LandingPage />} />
      <Route path="/auth" element={<AuthPage />} />

      {/* End-User Skill Studio */}
      <Route
        path="/app"
        element={
          <ProtectedRoute>
            <UserLayout />
          </ProtectedRoute>
        }
      >
        <Route index element={<CreateSkillPage />} />
        <Route path="skills" element={<MySkillsPage />} />
        <Route path="skills/:skillId" element={<SkillDetailPage />} />
        <Route path="templates" element={<TemplatesGalleryPage />} />
        <Route path="settings" element={<UserSettingsPage />} />
      </Route>

      {/* Dedicated Admin Panel */}
      <Route
        path="/admin"
        element={
          <ProtectedRoute>
            <AdminOnlyRoute>
              <AdminLayout />
            </AdminOnlyRoute>
          </ProtectedRoute>
        }
      >
        <Route index element={<AdminOverviewPage />} />
        <Route path="users" element={<AdminUsersPage />} />
        <Route path="analytics" element={<AdminAnalyticsPage />} />
        <Route path="skills" element={<AdminSkillsModerationPage />} />
        <Route path="templates" element={<AdminTemplatesPage />} />
        <Route path="logs" element={<AdminLogsPage />} />
        <Route path="settings" element={<AdminSettingsSystemPage />} />
      </Route>

      {/* Legacy route redirect */}
      <Route path="/dashboard/*" element={<Navigate to="/app" replace />} />
      <Route path="/dashboard" element={<Navigate to="/app" replace />} />
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}

export default App;
