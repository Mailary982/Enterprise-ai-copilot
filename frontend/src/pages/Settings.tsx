import { useEffect, useState } from "react";

import { apiJson } from "../api/client";

interface UserSessionInfo {
  user_id: string;
  tenant_id: string;
  email: string;
  role: string;
  is_admin: boolean;
}

function Settings() {
  const [user, setUser] = useState<UserSessionInfo | null>(null);
  const [health, setHealth] = useState<string>("checking...");

  useEffect(() => {
    apiJson<UserSessionInfo>("/auth/me")
      .then(setUser)
      .catch(() => setUser(null));

    apiJson<{ status: string }>("/health/ready")
      .then((res) => setHealth(res.status))
      .catch(() => setHealth("unavailable"));
  }, []);

  return (
    <section className="flex-1 p-8 text-gray-100">
      <div className="mx-auto max-w-3xl space-y-6">
        <div>
          <h1 className="text-2xl font-semibold">Workspace & Session Settings</h1>
          <p className="mt-1 text-sm text-gray-500">
            Active tenant isolation boundary, RBAC role, and system readiness.
          </p>
        </div>

        <div className="rounded-xl border border-gray-800 bg-[#0f141b] p-6 space-y-4 text-sm">
          <div className="flex justify-between">
            <span className="text-gray-400">Signed-in Email</span>
            <span className="font-medium">{user?.email ?? "—"}</span>
          </div>
          <div className="flex justify-between">
            <span className="text-gray-400">Tenant ID</span>
            <span className="font-mono text-xs text-indigo-300">
              {user?.tenant_id ?? "—"}
            </span>
          </div>
          <div className="flex justify-between">
            <span className="text-gray-400">RBAC Role</span>
            <span className="rounded bg-indigo-950/60 px-2.5 py-0.5 text-xs font-medium uppercase text-indigo-300">
              {user?.role ?? "—"}
            </span>
          </div>
          <div className="flex justify-between">
            <span className="text-gray-400">Readiness Probe</span>
            <span className="text-emerald-400">{health}</span>
          </div>
        </div>
      </div>
    </section>
  );
}

export default Settings;
