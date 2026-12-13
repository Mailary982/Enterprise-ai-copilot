import { useEffect, useState } from "react";
import {
  Bot,
  FileText,
  LayoutDashboard,
  LogOut,
  MessageSquare,
  Settings,
} from "lucide-react";
import { NavLink, Outlet, useNavigate } from "react-router-dom";

import { apiJson, clearAccessToken } from "../../api/client";

interface CurrentUser {
  user_id: string;
  tenant_id: string;
  email: string;
  role: string;
  is_admin: boolean;
}

function AppLayout() {
  const navigate = useNavigate();
  const [user, setUser] = useState<CurrentUser | null>(null);

  useEffect(() => {
    let active = true;
    apiJson<CurrentUser>("/auth/me")
      .then((data) => {
        if (active) {
          setUser(data);
        }
      })
      .catch(() => {
        // Ignore if session check fails; ProtectedRoute/apiFetch handles 401.
      });
    return () => {
      active = false;
    };
  }, []);

  const handleLogout = () => {
    clearAccessToken();
    navigate("/login");
  };

  const navigation = [
    {
      name: "Chat",
      path: "/chat",
      icon: MessageSquare,
    },
    {
      name: "Documents",
      path: "/documents",
      icon: FileText,
    },
    {
      name: "Dashboard",
      path: "/dashboard",
      icon: LayoutDashboard,
    },
  ];

  const displayEmail = user?.email ?? "Authenticated User";
  const displayRole = user?.role
    ? user.role.charAt(0).toUpperCase() + user.role.slice(1)
    : "Member";
  const avatarInitial = displayEmail.charAt(0).toUpperCase();

  return (
    <div className="flex min-h-screen bg-[#0b0f14] text-gray-100">
      {/* Sidebar */}
      <aside className="flex w-64 flex-col border-r border-gray-800 bg-[#0f141b]">
        <div className="flex h-16 items-center gap-3 border-b border-gray-800 px-5">
          <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-indigo-600">
            <Bot size={21} />
          </div>

          <div>
            <h1 className="text-sm font-semibold">Enterprise AI</h1>
            <p className="text-xs text-gray-500">Copilot</p>
          </div>
        </div>

        <nav className="flex-1 space-y-1 p-3">
          {navigation.map((item) => {
            const Icon = item.icon;

            return (
              <NavLink
                key={item.path}
                to={item.path}
                className={({ isActive }) =>
                  `flex w-full items-center gap-3 rounded-lg px-3 py-2.5 text-sm font-medium transition ${
                    isActive
                      ? "bg-gray-800 text-gray-100"
                      : "text-gray-400 hover:bg-gray-800 hover:text-gray-100"
                  }`
                }
              >
                <Icon size={18} />
                {item.name}
              </NavLink>
            );
          })}
        </nav>

        <div className="space-y-1 border-t border-gray-800 p-3">
          <NavLink
            to="/settings"
            className={({ isActive }) =>
              `flex w-full items-center gap-3 rounded-lg px-3 py-2.5 text-sm transition ${
                isActive
                  ? "bg-gray-800 text-gray-100"
                  : "text-gray-400 hover:bg-gray-800 hover:text-gray-100"
              }`
            }
          >
            <Settings size={18} />
            Settings
          </NavLink>

          <button
            type="button"
            onClick={handleLogout}
            className="flex w-full items-center gap-3 rounded-lg px-3 py-2.5 text-sm text-gray-400 transition hover:bg-gray-800 hover:text-red-400"
          >
            <LogOut size={18} />
            Sign out
          </button>
        </div>
      </aside>

      {/* Main */}
      <main className="flex min-w-0 flex-1 flex-col">
        <header className="flex h-16 items-center justify-between border-b border-gray-800 px-6">
          <div>
            <h2 className="text-sm font-semibold">AI Copilot</h2>
            <p className="text-xs text-gray-500">
              Enterprise knowledge & operations assistant
            </p>
          </div>

          <div className="flex items-center gap-3">
            <div className="text-right">
              <p className="text-sm font-medium">{displayEmail}</p>
              <p className="text-xs text-gray-500">{displayRole}</p>
            </div>

            <div className="flex h-9 w-9 items-center justify-center rounded-full bg-indigo-600/30 text-sm font-semibold text-indigo-300">
              {avatarInitial}
            </div>
          </div>
        </header>

        <Outlet />
      </main>
    </div>
  );
}

export default AppLayout;
