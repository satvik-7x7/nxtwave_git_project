"use client";
import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { useAuthStore } from "@/lib/store/authStore";
import { listPolicies, listClaims } from "@/lib/api";
import { FileText, AlertTriangle, Upload, Plus, CheckCircle } from "lucide-react";

export default function CustomerHome() {
  const user = useAuthStore((s) => s.user);
  const router = useRouter();
  const [policies, setPolicies] = useState<any[]>([]);
  const [claims, setClaims] = useState<any[]>([]);

  useEffect(() => {
    listPolicies().then((r) => setPolicies(r.data)).catch(() => {});
    listClaims().then((r) => setClaims(r.data)).catch(() => {});
  }, []);

  const openClaims = claims.filter((c) => !["approved", "denied"].includes(c.status));
  const resolvedClaims = claims.filter((c) => ["approved", "denied"].includes(c.status));

  return (
    <div className="p-4 sm:p-6 lg:p-8 max-w-6xl">
      <div className="mb-6 sm:mb-8">
        <h1 className="text-xl sm:text-2xl font-bold text-gray-900">Welcome, {user?.username}</h1>
        <p className="text-gray-500 text-sm sm:text-base mt-1">Manage your insurance policies and claims</p>
      </div>

      <div className="grid grid-cols-2 lg:grid-cols-3 gap-3 sm:gap-4 mb-6 sm:mb-8">
        <StatCard icon={FileText} label="Policies" value={policies.length} color="text-primary-600" bg="bg-primary-50" />
        <StatCard icon={AlertTriangle} label="Open" value={openClaims.length} color="text-yellow-600" bg="bg-yellow-50" />
        <StatCard icon={CheckCircle} label="Resolved" value={resolvedClaims.length} color="text-green-600" bg="bg-green-50" />
      </div>

      <div className="grid lg:grid-cols-2 gap-4 sm:gap-6">
        <Card>
          <CardHeader
            title="Recent Policies"
            action={{
              icon: Upload,
              label: "Upload",
              onClick: () => router.push("/policies"),
            }}
          />
          {policies.length === 0 ? (
            <p className="text-gray-400 text-sm py-4">No policies yet. Upload a PDF to get started.</p>
          ) : (
            <div className="space-y-2">
              {policies.slice(0, 5).map((p) => (
                <button
                  key={p.policy_id}
                  onClick={() => router.push(`/policies/${p.policy_id}`)}
                  className="w-full text-left flex items-center justify-between p-3 rounded-lg hover:bg-gray-50 transition-colors"
                >
                  <div className="min-w-0 flex-1">
                    <p className="text-sm font-medium text-gray-900 truncate">{p.filename}</p>
                    <p className="text-xs text-gray-500">{p.num_clauses} clauses</p>
                  </div>
                  <span className="text-xs bg-primary-50 text-primary-700 px-2 py-1 rounded-full capitalize shrink-0">
                    {p.policy_type}
                  </span>
                </button>
              ))}
            </div>
          )}
        </Card>

        <Card>
          <CardHeader
            title="Recent Claims"
            action={{
              icon: Plus,
              label: "File",
              onClick: () => router.push("/claims/new"),
            }}
          />
          {claims.length === 0 ? (
            <p className="text-gray-400 text-sm py-4">No claims filed yet.</p>
          ) : (
            <div className="space-y-2">
              {claims.slice(0, 5).map((c) => (
                <button
                  key={c.claim_id}
                  onClick={() => router.push(`/claims/${c.claim_id}`)}
                  className="w-full text-left flex items-center justify-between p-3 rounded-lg hover:bg-gray-50 transition-colors"
                >
                  <div className="min-w-0 flex-1">
                    <p className="text-sm font-medium text-gray-900 truncate">{c.claim_id}</p>
                    <p className="text-xs text-gray-500 capitalize">{c.claim_type} · {c.created_at?.split("T")[0]}</p>
                  </div>
                  <StatusBadge status={c.status} />
                </button>
              ))}
            </div>
          )}
        </Card>
      </div>
    </div>
  );
}

function StatCard({ icon: Icon, label, value, color, bg }: any) {
  return (
    <div className="bg-white rounded-xl p-4 shadow-sm border border-gray-100">
      <div className="flex items-center gap-2 mb-2">
        <div className={`w-8 h-8 ${bg} rounded-lg flex items-center justify-center shrink-0`}>
          <Icon className={`w-4 h-4 ${color}`} />
        </div>
        <span className="text-xs sm:text-sm font-medium text-gray-500">{label}</span>
      </div>
      <p className="text-2xl sm:text-3xl font-bold text-gray-900">{value}</p>
    </div>
  );
}

function Card({ children }: { children: React.ReactNode }) {
  return <div className="bg-white rounded-xl shadow-sm border border-gray-100 p-4 sm:p-6">{children}</div>;
}

function CardHeader({ title, action }: { title: string; action?: { icon: any; label: string; onClick: () => void } }) {
  const Icon = action?.icon;
  return (
    <div className="flex items-center justify-between mb-4">
      <h2 className="text-base sm:text-lg font-semibold text-gray-900">{title}</h2>
      {action && Icon && (
        <button onClick={action.onClick} className="text-sm text-primary-600 hover:underline inline-flex items-center gap-1 font-medium">
          <Icon className="w-4 h-4" /> {action.label}
        </button>
      )}
    </div>
  );
}

function StatusBadge({ status }: { status: string }) {
  const styles: Record<string, string> = {
    submitted: "bg-blue-50 text-blue-700",
    under_review: "bg-yellow-50 text-yellow-700",
    approved: "bg-green-50 text-green-700",
    denied: "bg-red-50 text-red-700",
    info_requested: "bg-purple-50 text-purple-700",
    draft: "bg-gray-50 text-gray-600",
  };
  return (
    <span className={`text-xs px-2 py-1 rounded-full font-medium shrink-0 ${styles[status] || styles.draft}`}>
      {status.replace("_", " ")}
    </span>
  );
}
