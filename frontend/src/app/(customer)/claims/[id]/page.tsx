"use client";
import { useEffect, useState } from "react";
import { useParams } from "next/navigation";
import { getClaim } from "@/lib/api";
import { Clock, CheckCircle, XCircle, AlertCircle, Info } from "lucide-react";

export default function ClaimDetailPage() {
  const { id } = useParams<{ id: string }>();
  const [data, setData] = useState<any>(null);

  useEffect(() => {
    getClaim(id).then((r) => setData(r.data)).catch(() => {});
  }, [id]);

  if (!data) {
    return (
      <div className="flex items-center justify-center min-h-[50vh]">
        <Clock className="w-6 h-6 text-gray-400 animate-pulse" />
      </div>
    );
  }

  const claim = data.claim;
  const events = data.events;
  const aiRec = claim.ai_recommendation;

  const statusConfig: Record<string, { icon: any; color: string; bg: string }> = {
    submitted: { icon: Clock, color: "text-blue-700", bg: "bg-blue-50" },
    under_review: { icon: AlertCircle, color: "text-yellow-700", bg: "bg-yellow-50" },
    approved: { icon: CheckCircle, color: "text-green-700", bg: "bg-green-50" },
    denied: { icon: XCircle, color: "text-red-700", bg: "bg-red-50" },
    info_requested: { icon: Info, color: "text-purple-700", bg: "bg-purple-50" },
  };
  const sc = statusConfig[claim.status] || statusConfig.submitted;
  const StatusIcon = sc.icon;

  return (
    <div className="p-4 sm:p-6 lg:p-8 max-w-4xl mx-auto">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between mb-6 gap-3">
        <div>
          <h1 className="text-xl sm:text-2xl font-bold text-gray-900">{claim.claim_id}</h1>
          <p className="text-gray-500 text-sm capitalize">{claim.claim_type} insurance claim</p>
        </div>
        <div className={`inline-flex items-center gap-2 px-4 py-2 rounded-full ${sc.bg} ${sc.color} font-semibold text-sm self-start`}>
          <StatusIcon className="w-4 h-4" />
          {claim.status.replace("_", " ")}
        </div>
      </div>

      <div className="grid md:grid-cols-2 gap-4 sm:gap-6">
        <div className="bg-white rounded-xl shadow-sm border border-gray-100 p-4 sm:p-6">
          <h2 className="text-base sm:text-lg font-semibold text-gray-900 mb-4">Claim Details</h2>
          <div className="space-y-3">
            <Detail label="Incident Date" value={claim.incident_date || "Not specified"} />
            <Detail label="Location" value={claim.location || "Not specified"} />
            <Detail
              label="Amount"
              value={claim.claim_amount ? `$${claim.claim_amount.toLocaleString()}` : "Not specified"}
            />
            <div>
              <p className="text-sm font-medium text-gray-500 mb-1">Description</p>
              <p className="text-sm text-gray-900 whitespace-pre-wrap">{claim.incident_description}</p>
            </div>
          </div>
        </div>

        {aiRec && (
          <div className="bg-white rounded-xl shadow-sm border border-gray-100 p-4 sm:p-6">
            <h2 className="text-base sm:text-lg font-semibold text-gray-900 mb-4">AI Assessment</h2>
            <div className="space-y-3">
              <div>
                <span className="text-sm text-gray-500">Risk Score</span>
                <div className="flex items-center gap-2 mt-1">
                  <div className="flex-1 bg-gray-200 rounded-full h-2">
                    <div
                      className={`h-2 rounded-full ${
                        aiRec.risk_score < 0.4 ? "bg-green-500" : aiRec.risk_score < 0.7 ? "bg-yellow-500" : "bg-red-500"
                      }`}
                      style={{ width: `${aiRec.risk_score * 100}%` }}
                    />
                  </div>
                  <span className="text-sm font-semibold">{(aiRec.risk_score * 100).toFixed(0)}%</span>
                </div>
              </div>
              <Detail label="Recommendation" value={aiRec.recommendation} />
              <Detail label="Confidence" value={`${(aiRec.confidence * 100).toFixed(0)}%`} />
              <div>
                <p className="text-sm font-medium text-gray-500 mb-1">Reasoning</p>
                <p className="text-sm text-gray-700">{aiRec.reasoning}</p>
              </div>
              <p className="text-xs text-gray-400 italic">{aiRec.note}</p>
            </div>
          </div>
        )}

        {claim.adjuster_decision && (
          <div className="bg-white rounded-xl shadow-sm border border-gray-100 p-4 sm:p-6">
            <h2 className="text-base sm:text-lg font-semibold text-gray-900 mb-4">Adjuster Decision</h2>
            <div className="space-y-3">
              <Detail label="Decision" value={claim.adjuster_decision.decision} />
              <Detail label="By" value={claim.adjuster_decision.adjuster_name} />
              {claim.adjuster_decision.settlement_amount && (
                <Detail label="Settlement" value={`$${claim.adjuster_decision.settlement_amount.toLocaleString()}`} />
              )}
              {claim.adjuster_notes && (
                <div>
                  <p className="text-sm font-medium text-gray-500 mb-1">Notes</p>
                  <p className="text-sm text-gray-900 whitespace-pre-wrap">{claim.adjuster_notes}</p>
                </div>
              )}
            </div>
          </div>
        )}

        <div className="bg-white rounded-xl shadow-sm border border-gray-100 p-4 sm:p-6">
          <h2 className="text-base sm:text-lg font-semibold text-gray-900 mb-4">Timeline</h2>
          <div className="space-y-4">
            {events.map((e: any, i: number) => (
              <div key={i} className="flex gap-3">
                <div className="flex flex-col items-center">
                  <div className="w-2.5 h-2.5 bg-primary-500 rounded-full mt-1.5 shrink-0" />
                  {i < events.length - 1 && <div className="w-0.5 flex-1 bg-gray-200 mt-1" />}
                </div>
                <div className="pb-4 min-w-0 flex-1">
                  <p className="text-sm font-medium text-gray-900 capitalize">{e.event_type.replace("_", " ")}</p>
                  <p className="text-xs text-gray-500">{e.created_at?.replace("T", " ").split(".")[0]}</p>
                </div>
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}

function Detail({ label, value }: { label: string; value: string }) {
  return (
    <div className="flex justify-between gap-2">
      <span className="text-sm font-medium text-gray-500 shrink-0">{label}</span>
      <span className="text-sm text-gray-900 capitalize text-right break-words">{value}</span>
    </div>
  );
}
