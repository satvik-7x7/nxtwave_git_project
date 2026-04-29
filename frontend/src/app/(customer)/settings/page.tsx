"use client";
import { useAuthStore } from "@/lib/store/authStore";
import { useRouter } from "next/navigation";
import { User, LogOut, Shield } from "lucide-react";

export default function SettingsPage() {
  const { user, logout } = useAuthStore();
  const router = useRouter();

  const handleLogout = async () => {
    await logout();
    router.push("/signin");
  };

  if (!user) return null;

  return (
    <div className="p-4 sm:p-6 lg:p-8 max-w-2xl">
      <h1 className="text-xl sm:text-2xl font-bold text-gray-900 mb-6">Settings</h1>

      <div className="bg-white rounded-xl shadow-sm border border-gray-100 p-4 sm:p-6 mb-4">
        <h2 className="text-base sm:text-lg font-semibold text-gray-900 mb-4 flex items-center gap-2">
          <User className="w-5 h-5 text-primary-600" /> Account
        </h2>
        <div className="space-y-3">
          <Row label="Username" value={user.username} />
          <Row label="Email" value={user.email || "Not set"} />
          <Row label="Role" value={user.role} />
        </div>
      </div>

      <div className="bg-white rounded-xl shadow-sm border border-gray-100 p-4 sm:p-6 mb-4">
        <h2 className="text-base sm:text-lg font-semibold text-gray-900 mb-4 flex items-center gap-2">
          <Shield className="w-5 h-5 text-primary-600" /> Security
        </h2>
        <div className="text-sm text-gray-600 space-y-2">
          <p>Your session uses secure httpOnly cookies with automatic token rotation.</p>
          <p>Access tokens expire every 15 minutes for your safety.</p>
        </div>
      </div>

      <button
        onClick={handleLogout}
        className="w-full bg-white border border-red-200 text-red-600 rounded-xl p-4 font-medium hover:bg-red-50 transition-colors flex items-center justify-center gap-2"
      >
        <LogOut className="w-5 h-5" /> Sign Out
      </button>
    </div>
  );
}

function Row({ label, value }: { label: string; value: string }) {
  return (
    <div className="flex items-center justify-between py-2">
      <span className="text-sm text-gray-500">{label}</span>
      <span className="text-sm font-medium text-gray-900 capitalize">{value}</span>
    </div>
  );
}
