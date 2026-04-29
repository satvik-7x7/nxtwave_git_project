"use client";
import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { listClaims } from "@/lib/api";
import { Plus, AlertTriangle } from "lucide-react";

const STATUS_STYLES: Record<string, string> = {
  submitted: "bg-blue-50 text-blue-700",
  under_review: "bg-yellow-50 text-yellow-700",
  approved: "bg-green-50 text-green-700",
  denied: "bg-red-50 text-red-700",
  info_requested: "bg-purple-50 text-purple-700",
};

export default function ClaimsPage() {
  const router = useRouter();
  const [claims, setClaims] = useState<any[]>([]);

  useEffect(() => {
    listClaims().then((r) => setClaims(r.data)).catch(() => {});
  }, []);

  return (
    <div className="p-4 sm:p-6 lg:p-8 max-w-5xl">
      <div className="flex items-center justify-between mb-4 sm:mb-6">
        <h1 className="text-xl sm:text-2xl font-bold text-gray-900">My Claims</h1>
        <button
          onClick={() => router.push("/claims/new")}
          className="flex items-center gap-2 bg-primary-600 text-white px-4 sm:px-5 py-2.5 rounded-lg font-medium hover:bg-primary-700 transition-colors text-sm"
        >
          <Plus className="w-4 h-4" />
          <span className="hidden sm:inline">File New Claim</span>
          <span className="sm:hidden">File</span>
        </button>
      </div>

      {claims.length === 0 ? (
        <div className="text-center py-12 sm:py-16 bg-white rounded-xl border border-gray-100">
          <AlertTriangle className="w-10 h-10 sm:w-12 sm:h-12 text-gray-300 mx-auto mb-4" />
          <p className="text-gray-500 text-sm">No claims filed yet.</p>
        </div>
      ) : (
        <>
          {/* Desktop table */}
          <div className="hidden sm:block bg-white rounded-xl shadow-sm border border-gray-100 overflow-hidden">
            <table className="w-full">
              <thead className="bg-gray-50">
                <tr>
                  <th className="text-left px-6 py-3 text-xs font-medium text-gray-500 uppercase">Claim ID</th>
                  <th className="text-left px-6 py-3 text-xs font-medium text-gray-500 uppercase">Type</th>
                  <th className="text-left px-6 py-3 text-xs font-medium text-gray-500 uppercase">Amount</th>
                  <th className="text-left px-6 py-3 text-xs font-medium text-gray-500 uppercase">Status</th>
                  <th className="text-left px-6 py-3 text-xs font-medium text-gray-500 uppercase">Date</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-gray-100">
                {claims.map((c) => (
                  <tr
                    key={c.claim_id}
                    onClick={() => router.push(`/claims/${c.claim_id}`)}
                    className="hover:bg-gray-50 cursor-pointer transition-colors"
                  >
                    <td className="px-6 py-4 text-sm font-medium text-primary-600">{c.claim_id}</td>
                    <td className="px-6 py-4 text-sm text-gray-600 capitalize">{c.claim_type}</td>
                    <td className="px-6 py-4 text-sm text-gray-900">
                      {c.claim_amount ? `$${c.claim_amount.toLocaleString()}` : "-"}
                    </td>
                    <td className="px-6 py-4">
                      <span className={`text-xs px-2.5 py-1 rounded-full font-medium ${STATUS_STYLES[c.status] || "bg-gray-50 text-gray-600"}`}>
                        {c.status.replace("_", " ")}
                      </span>
                    </td>
                    <td className="px-6 py-4 text-sm text-gray-500">{c.created_at?.split("T")[0]}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          {/* Mobile cards */}
          <div className="sm:hidden space-y-3">
            {claims.map((c) => (
              <button
                key={c.claim_id}
                onClick={() => router.push(`/claims/${c.claim_id}`)}
                className="w-full text-left bg-white rounded-xl p-4 shadow-sm border border-gray-100 active:scale-[0.99] transition-transform"
              >
                <div className="flex items-start justify-between mb-2">
                  <p className="font-medium text-primary-600">{c.claim_id}</p>
                  <span className={`text-xs px-2 py-1 rounded-full font-medium shrink-0 ${STATUS_STYLES[c.status] || "bg-gray-50 text-gray-600"}`}>
                    {c.status.replace("_", " ")}
                  </span>
                </div>
                <div className="flex items-center justify-between text-xs text-gray-500">
                  <span className="capitalize">{c.claim_type}</span>
                  <span>{c.created_at?.split("T")[0]}</span>
                </div>
                {c.claim_amount && (
                  <p className="text-sm text-gray-900 font-medium mt-2">${c.claim_amount.toLocaleString()}</p>
                )}
              </button>
            ))}
          </div>
        </>
      )}
    </div>
  );
}
