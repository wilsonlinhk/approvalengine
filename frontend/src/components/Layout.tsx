import { Link, Outlet, useLocation } from "react-router-dom";
import { NotificationBell } from "./NotificationBell";
import { useAuthStore } from "../stores/authStore";

const nav = [
  { to: "/", label: "Dashboard" },
  { to: "/estimates/new", label: "New Estimate" },
  { to: "/purchase-requests/new", label: "New PR" },
  { to: "/approvals", label: "Pending Approvals" },
  { to: "/admin", label: "Admin" },
];

export function Layout() {
  const location = useLocation();
  const { userId, roles, setUser } = useAuthStore();

  return (
    <div className="min-h-screen bg-gray-50">
      <header className="border-b border-gray-200 bg-white">
        <div className="mx-auto flex max-w-6xl items-center justify-between px-4 py-3">
          <div className="flex items-center gap-8">
            <Link to="/" className="text-lg font-bold text-brand-700">
              IAE
            </Link>
            <nav className="flex gap-4">
              {nav.map((item) => (
                <Link
                  key={item.to}
                  to={item.to}
                  className={`text-sm font-medium ${
                    location.pathname === item.to
                      ? "text-brand-600"
                      : "text-gray-600 hover:text-gray-900"
                  }`}
                >
                  {item.label}
                </Link>
              ))}
            </nav>
          </div>
          <div className="flex items-center gap-4">
            <NotificationBell />
            <div className="flex items-center gap-2 text-sm">
              <select
                value={userId}
                onChange={(e) => {
                  const presets: Record<string, string[]> = {
                    "demo-user": ["employee", "admin", "manager", "finance", "director", "procurement"],
                    "initiator-1": ["employee"],
                    "manager-1": ["manager"],
                    "finance-1": ["finance"],
                    "procurement-1": ["procurement"],
                  };
                  const id = e.target.value;
                  setUser(id, presets[id] || ["employee"]);
                }}
                className="rounded border border-gray-300 px-2 py-1 text-xs"
              >
                <option value="demo-user">demo-user (all roles)</option>
                <option value="initiator-1">initiator-1</option>
                <option value="manager-1">manager-1</option>
                <option value="finance-1">finance-1</option>
                <option value="procurement-1">procurement-1</option>
              </select>
              <span className="text-xs text-gray-500">{roles.join(", ")}</span>
            </div>
          </div>
        </div>
      </header>
      <main className="mx-auto max-w-6xl px-4 py-6">
        <Outlet />
      </main>
    </div>
  );
}
