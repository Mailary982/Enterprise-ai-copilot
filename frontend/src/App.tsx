import {
  BrowserRouter,
  Navigate,
  Route,
  Routes,
} from "react-router-dom";

import AppLayout from "./components/layout/AppLayout";

import Login from "./pages/Login";
import ChatPage from "./pages/ChatPage";
import Documents from "./pages/Documents";
import Dashboard from "./pages/Dashboard";
import Settings from "./pages/Settings";


function ProtectedRoute() {
  const token = localStorage.getItem("access_token");

  if (!token) {
    return <Navigate to="/login" replace />;
  }

  return <AppLayout />;
}


function App() {
  return (
    <BrowserRouter>
      <Routes>

        {/* Public route */}
        <Route
          path="/login"
          element={<Login />}
        />

        {/* Protected application routes */}
        <Route element={<ProtectedRoute />}>

          <Route
            path="/chat"
            element={<ChatPage />}
          />

          <Route
            path="/documents"
            element={<Documents />}
          />

          <Route
            path="/dashboard"
            element={<Dashboard />}
          />

          <Route
            path="/settings"
            element={<Settings />}
          />

        </Route>

        {/* Root */}
        <Route
          path="/"
          element={
            <Navigate
              to="/chat"
              replace
            />
          }
        />

        {/* Unknown routes */}
        <Route
          path="*"
          element={
            <Navigate
              to="/chat"
              replace
            />
          }
        />

      </Routes>
    </BrowserRouter>
  );
}

export default App;