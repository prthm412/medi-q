import { BrowserRouter, Routes, Route, Navigate } from "react-router-dom";
import { AuthProvider, useAuth } from "@/context/AuthContext";
import { ProtectedRoute } from "@/components/ProtectedRoute";
import { Login } from "@/pages/Login";
import { Signup } from "@/pages/Signup";
import { PatientPortal } from "./pages/PatientPortal";
import { DoctorPortal } from "@/pages/DoctorPortal";
import { AdminDashboard } from "@/pages/AdminDashboard";
import { Navbar } from "@/components/navbar";
import { EMBED_ROLE } from "./config";
import { Demo } from "@/pages/Demo";

function RoleRedirect() {
  const { user } = useAuth();
  if (user?.role === "patient") return <Navigate to="/patient" replace />;
  if (user?.role === "doctor") return <Navigate to="/doctor" replace />;
  if (user?.role === "admin") return <Navigate to="/admin" replace />;
  return null;
}

function App() {
  return (
    <BrowserRouter>
      <AuthProvider>
        {!EMBED_ROLE && <Navbar />}
        <main className={EMBED_ROLE ? "px-2 pb-3" : "px-4 pb-6 md:px-6"}>
        <Routes>
          <Route path="/login" element={<Login />} />
          <Route path="/signup" element={<Signup />} />
          <Route path="/demo" element={<Demo />} />
          <Route
            path="/"
            element={
              <ProtectedRoute>
                <RoleRedirect />
              </ProtectedRoute>
            }
          />
          <Route
            path="/patient"
            element={
              <ProtectedRoute allowedRoles={["patient"]}>
                <PatientPortal />
              </ProtectedRoute>
            }
          />
          <Route
            path="/doctor"
            element={
              <ProtectedRoute allowedRoles={["doctor"]}>
                <DoctorPortal />
              </ProtectedRoute>
            }
          />
          <Route
            path="/admin"
            element={
              <ProtectedRoute allowedRoles={["admin"]}>
                <AdminDashboard />
              </ProtectedRoute>
            }
          />
        </Routes>
        </main>
      </AuthProvider>
    </BrowserRouter>
  );
}

export default App;