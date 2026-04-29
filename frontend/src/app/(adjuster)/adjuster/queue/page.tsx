"use client";
import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { getAdjusterQueue, getAdjusterStats } from "@/lib/api";
import { BarChart3, Clock, CheckCircle, XCircle, AlertTriangle } from "lucide-react";

export default function AdjusterQueue() {
  const router = useRouter();
  const [queue, setQueue] = useState<any[]>([]);
  const [stats, setStats] = useState<any>(null);

  useEffect(() => {
    getAdjusterQueue().then((r) => setQueue(r.data)).catch(() => {});
    getAdjusterStats().then((r) => setStats(r.data)).catch(() => {});
  }, []);

  const riskColor = (score: number) =>
    score < 0.4 ? "text-green-600" : score < 0.7 ? "text-yellow-600" : "text-red-600";

  return (
    <div className="p-4 sm:p-6 lg:p-8">
      <h1 className="text-xl sm:text-2xl font-bold text-gray-900 mb-1">Adjuster Dashboard</h1>
      <p className="text-gray-500 text-sm mb-6 sm:mb-8">Review claims with AI recommendations</p>

      {stats && (
        <div className="grid grid-cols-2 lg:grid-cols-4 gap-3 sm:gap-4 mb-6 sm:mb-8">
          <StatCard icon={BarChart3} label="Total Claims" value={stats.total_claims} color="text-primary-600" bg="bg-primary-50" />
          <StatCard icon={Clock} label="Under Review" value={stats.by_status?.under_review || 0} color="text-yellow-600" bg="bg-yellow-50" />
          <StatCard icon={CheckCircle} label="Approved" value={stats.by_status?.approved || 0} color="text-green-600" bg="bg-green-50" />
          <StatCard icon={XCircle} label="Denied" value={stats.by_status?.denied || 0} color="text-red-600" bg="bg-red-50" />
        </div>
      )}

      <div className="bg-white rounded-xl shadow-sm border border-gray-100 overflow-hidden">
        <div className="px-4 sm:px-6 py-3 sm:py-4 border-b border-gray-100">
          <h2 className="text-base sm:text-lg font-semibold text-gray-900">Claims Queue</h2>
        </div>
        {queue.length === 0 ? (
          <div className="text-center py-12">
            <AlertTriangle className="w-10 h-10 text-gray-300 mx-auto mb-3" />
            <p className="text-gray-500 text-sm">No claims pending review</p>
          </div>
        ) : (
          <>
            {/* Desktop */}
            <div className="hidden lg:block overflow-x-auto">
              <table className="w-full">
                <thead className="bg-gray-50">
                  <tr>
                    <th className="text-left px-6 py-3 text-xs font-medium text-gray-500 uppercase">Claim ID</th>
                    <th className="text-left px-6 py-3 text-xs font-medium text-gray-500 uppercase">Customer</th>
                    <th className="text-left px-6 py-3 text-xs font-medium text-gray-500 uppercase">Type</th>
                    <th className="text-left px-6 py-3 text-xs font-medium text-gray-500 uppercase">Amount</th>
                    <th className="text-left px-6 py-3 text-xs font-medium text-gray-500 uppercase">AI Risk</th>
                    <th className="text-left px-6 py-3 text-xs font-medium text-gray-500 uppercase">AI Rec</th>
                    <th className="text-left px-6 py-3 text-xs font-medium text-gray-500 uppercase">Status</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-gray-100">
                  {queue.map((c) => {
                    const ai = c.ai_recommendation;
                    return (
                      <tr
                        key={c.claim_id}
                        onClick={() => router.push(`/adjuster/claims/${c.claim_id}`)}
                        className="hover:bg-gray-50 cursor-pointer transition-colors"
                      >
                        <td className="px-6 py-4 text-sm font-medium text-primary-600">{c.claim_id}</td>
                        <td className="px-6 py-4 text-sm text-gray-900">{c.customer_name}</td>
                        <td className="px-6 py-4 text-sm text-gray-600 capitalize">{c.claim_type}</td>
                        <td className="px-6 py-4 text-sm text-gray-900">
                          {c.claim_amount ? `$${c.claim_amount.toLocaleString()}` : "-"}
                        </td>
                        <td className="px-6 py-4 text-sm font-semibold">
                          {ai ? <span className={riskColor(ai.risk_score)}>{(ai.risk_score * 100).toFixed(0)}%</span> : "-"}
                        </td>
                        <td className="px-6 py-4 text-sm capitalize">{ai?.recommendation || "-"}</td>
                        <td className="px-6 py-4">
                          <span className="text-xs bg-yellow-50 text-yellow-700 px-2.5 py-1 rounded-full font-medium">
                            {c.status.replace("_", " ")}
                          </span>
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>

            {/* Mobile cards */}
            <div className="lg:hidden divide-y divide-gray-100">
              {queue.map((c) => {
                const ai = c.ai_recommendation;
                return (
                  <button
                    key={c.claim_id}
                    onClick={() => router.push(`/adjuster/claims/${c.claim_id}`)}
                    className="w-full text-left p-4 active:bg-gray-50 transition-colors"
                  >
                    <div className="flex items-start justify-between mb-2">
                      <div>
                        <p className="font-medium text-primary-600 text-sm">{c.claim_id}</p>
                        <p className="text-xs text-gray-500">{c.customer_name}</p>
                      </div>
                      {ai && (
                        <div className={`text-sm font-bold ${riskColor(ai.risk_score)}`}>
                          {(ai.risk_score * 100).toFixed(0)}%
                        </div>
                      )}
                    </div>
                    <div className="flex items-center justify-between text-xs">
                      <span className="text-gray-500 capitalize">{c.claim_type}</span>
                      <span className="text-gray-900 font-medium">
                        {c.claim_amount ? `$${c.claim_amount.toLocaleString()}` : "-"}
                      </span>
                    </div>
                    {ai && (
                      <p className="text-xs text-gray-500 mt-1 capitalize">AI: {ai.recommendation}</p>
                    )}
                  </button>
                );
              })}
            </div>
          </>
        )}
      </div>
    </div>
  );
}

function StatCard({ icon: Icon, label, value, color, bg }: any) {
  return (
    <div className="bg-white rounded-xl p-4 shadow-sm border border-gray-100">
      <div className="flex items-center gap-2 mb-2">
        <div className={`w-8 h-8 rounded-lg ${bg} flex items-center justify-center shrink-0`}>
          <Icon className={`w-4 h-4 ${color}`} />
        </div>
        <span className="text-xs font-medium text-gray-500 truncate">{label}</span>
      </div>
      <p className="text-xl sm:text-2xl font-bold text-gray-900">{value}</p>
    </div>
  );
}
