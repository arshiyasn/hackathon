import { Suspense, lazy } from 'react';
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';
import { AuthProvider } from './context/AuthContext';
import { LanguageProvider } from './context/LanguageContext';
import { ToastProvider } from './context/ToastContext';
import { ProtectedRoute } from './components/layout/ProtectedRoute';
import { LoadingState } from './components/common/States';

const LandingPage = lazy(() =>
  import('./pages/public/LandingPage').then((m) => ({ default: m.LandingPage }))
);
const PublicMapPage = lazy(() =>
  import('./pages/public/PublicMapPage').then((m) => ({ default: m.PublicMapPage }))
);
const TrackComplaintPage = lazy(() =>
  import('./pages/public/TrackComplaintPage').then((m) => ({ default: m.TrackComplaintPage }))
);
const AuthPage = lazy(() =>
  import('./pages/auth/AuthPage').then((m) => ({ default: m.AuthPage }))
);
const CitizenDashboardPage = lazy(() =>
  import('./pages/citizen/CitizenDashboardPage').then((m) => ({ default: m.CitizenDashboardPage }))
);
const ReportComplaintPage = lazy(() =>
  import('./pages/citizen/ReportComplaintPage').then((m) => ({ default: m.ReportComplaintPage }))
);
const MyComplaintsPage = lazy(() =>
  import('./pages/citizen/MyComplaintsPage').then((m) => ({ default: m.MyComplaintsPage }))
);
const ComplaintDetailPage = lazy(() =>
  import('./pages/citizen/ComplaintDetailPage').then((m) => ({ default: m.ComplaintDetailPage }))
);
const ProfilePage = lazy(() =>
  import('./pages/citizen/ProfilePage').then((m) => ({ default: m.ProfilePage }))
);
const FeedbackPage = lazy(() =>
  import('./pages/citizen/FeedbackPage').then((m) => ({ default: m.FeedbackPage }))
);
const AdminDashboardPage = lazy(() =>
  import('./pages/admin/AdminDashboardPage').then((m) => ({ default: m.AdminDashboardPage }))
);
const SuperAdminDashboardPage = lazy(() =>
  import('./pages/admin/SuperAdminDashboardPage').then((m) => ({ default: m.SuperAdminDashboardPage }))
);
const OfficerDashboardPage = lazy(() =>
  import('./pages/admin/OfficerDashboardPage').then((m) => ({ default: m.OfficerDashboardPage }))
);

function RouteFallback() {
  return (
    <div className="min-h-screen flex items-center justify-center bg-civic-bg">
      <LoadingState message="Loading CivicFix AI..." />
    </div>
  );
}

export default function App() {
  return (
    <BrowserRouter>
      <LanguageProvider>
        <AuthProvider>
          <ToastProvider>
            <Suspense fallback={<RouteFallback />}>
              <Routes>
              {/* Public routes (zero map/coordinate exposure) */}
              <Route path="/" element={<LandingPage />} />
              <Route path="/track" element={<TrackComplaintPage />} />
              <Route path="/login" element={<AuthPage defaultTab="login" />} />
              <Route path="/register" element={<AuthPage defaultTab="register" />} />

              {/* Restricted Complaint Map — Admin & Officer ONLY */}
              <Route
                path="/map"
                element={
                  <ProtectedRoute allowedRoles={['admin', 'super_admin', 'officer']}>
                    <PublicMapPage />
                  </ProtectedRoute>
                }
              />

              {/* Authenticated Citizen / Shared routes */}
              <Route
                path="/dashboard"
                element={
                  <ProtectedRoute allowedRoles={['citizen', 'admin', 'super_admin', 'officer']}>
                    <CitizenDashboardPage />
                  </ProtectedRoute>
                }
              />
              <Route
                path="/report"
                element={
                  <ProtectedRoute allowedRoles={['citizen', 'admin', 'super_admin', 'officer']}>
                    <ReportComplaintPage />
                  </ProtectedRoute>
                }
              />
              <Route
                path="/my-complaints"
                element={
                  <ProtectedRoute allowedRoles={['citizen', 'admin', 'super_admin', 'officer']}>
                    <MyComplaintsPage />
                  </ProtectedRoute>
                }
              />
              <Route
                path="/complaints/:identifier"
                element={
                  <ProtectedRoute allowedRoles={['citizen', 'admin', 'super_admin', 'officer']}>
                    <ComplaintDetailPage />
                  </ProtectedRoute>
                }
              />
              <Route
                path="/feedback"
                element={
                  <ProtectedRoute allowedRoles={['citizen', 'admin', 'super_admin', 'officer']}>
                    <FeedbackPage />
                  </ProtectedRoute>
                }
              />
              <Route
                path="/profile"
                element={
                  <ProtectedRoute allowedRoles={['citizen', 'admin', 'super_admin', 'officer']}>
                    <ProfilePage />
                  </ProtectedRoute>
                }
              />

              {/* Admin route */}
              <Route
                path="/admin"
                element={
                  <ProtectedRoute allowedRoles={['admin', 'super_admin']}>
                    <AdminDashboardPage />
                  </ProtectedRoute>
                }
              />

              {/* Super Admin route */}
              <Route
                path="/super-admin"
                element={
                  <ProtectedRoute allowedRoles={['super_admin']}>
                    <SuperAdminDashboardPage />
                  </ProtectedRoute>
                }
              />

              {/* Officer route (also accessible to admin for oversight) */}
              <Route
                path="/officer"
                element={
                  <ProtectedRoute allowedRoles={['officer', 'admin', 'super_admin']}>
                    <OfficerDashboardPage />
                  </ProtectedRoute>
                }
              />

              {/* Fallback */}
              <Route path="*" element={<Navigate to="/" replace />} />
              </Routes>
            </Suspense>
          </ToastProvider>
        </AuthProvider>
      </LanguageProvider>
    </BrowserRouter>
  );
}
