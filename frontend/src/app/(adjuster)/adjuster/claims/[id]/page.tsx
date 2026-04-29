"use client";
import { useEffect, useState } from "react";
import { useParams, useRouter } from "next/navigation";
import { getAdjusterClaim, submitDecision } from "@/lib/api";
import { CheckCircle, XCircle, HelpCircle, ArrowUp, Loader2, Clock } from "lucide-react";

export default function AdjusterClaimReview() {
  const { id } = useParams<{ id: string }>();
  const router = useRouter();
  const [data, setData] = useState<any>(null);
  const [decision, setDecision] = useState("");
  const [notes, setNotes] = useState("");
  const [settlement, setSettlement] = useState("");
  const [submitting, setSubmitting] = useState(false);

  useEffect(() => {
    getAdjusterClaim(id).then((r) => setData(r.data)).catch(() => {});
  }, [id]);

  const handleDecision = async () => {
    if (!decision) return;
    setSubmitting(true);
    try {
      await submitDecision(id, {
        decision,
        notes: notes || undefined,
        settlement_amount: settlement ? parseFloat(settlement) : undefined,
      });
      router.push("/adjuster/queue");
    } catch {
      setSubmitting(false);
    }
  };

  if (!data) {
    return (
      <div className="flex items-center justify-center min-h-[50vh]">
        <Clock className="w-6 h-6 text-gray-400 animate-pulse" />
      </div>
    );
  }

  const claim = data.claim;
  const events = data.events;
  const ai = claim.ai_recommendation;

  return (
    <div className="p-4 sm:p-6 lg:p-8 max-w-6xl mx-auto">
      <div className="mb-6">
        <h1 className="text-xl sm:text-2xl font-bold text-gray-900">Review: {claim.claim_id}</h1>
        <p className="text-gray-500 text-sm capitalize">{claim.claim_type} · {claim.created_at?.split("T")[0]}</p>
      </div>

      <div className="grid lg:grid-cols-3 gap-4 sm:gap-6">
        <div className="lg:col-span-2 space-y-4 sm:space-y-6">
          <div className="bg-white rounded-xl shadow-sm border border-gray-100 p-4 sm:p-6">
            <h2 className="text-base sm:text-lg font-semibold text-gray-900 mb-4">Claim Information</h2>
            <div className="grid grid-cols-2 gap-4">
              <Info label="Type" value={claim.claim_type} />
              <Info
                label="Amount"
                value={claim.claim_amount ? `$${claim.claim_amount.toLocaleString()}` : "Not specified"}
              />
              <Info label="Incident Date" value={claim.incident_date || "Not specified"} />
              <Info label="Location" value={claim.location || "Not specified"} />
            </div>
            <div className="mt-4">
              <p className="text-sm font-medium text-gray-500 mb-1">Description</p>
              <p className="text-sm text-gray-900 bg-gray-50 rounded-lg p-3 whitespace-pre-wrap">
                {claim.incident_description}
              </p>
            </div>
          </div>

          <div className="bg-white rounded-xl shadow-sm border border-gray-100 p-4 sm:p-6">
            <h2 className="text-base sm:text-lg font-semibold text-gray-900 mb-4">Event Timeline</h2>
            <div className="space-y-3">
              {events.map((e: any, i: number) => (
                <div key={i} className="flex gap-3 items-start">
                  <div className="w-2 h-2 bg-primary-500 rounded-full mt-2 shrink-0" />
                  <div>
                    <p className="text-sm font-medium text-gray-900 capitalize">{e.event_type.replace("_", " ")}</p>
                    <p className="text-xs text-gray-500">{e.created_at?.replace("T", " ").split(".")[0]}</p>
                  </div>
                </div>
              ))}
            </div>
          </div>
        </div>

        <div className="space-y-4 sm:space-y-6">
          {ai && (
            <div className="bg-white rounded-xl shadow-sm border border-gray-100 p-4 sm:p-6">
              <h2 className="text-base sm:text-lg font-semibold text-gray-900 mb-4">AI Recommendation</h2>
              <div className="space-y-3">
                <div>
                  <p className="text-sm text-gray-500">Risk Score</p>
                  <div className="flex items-center gap-2 mt-1">
                    <div className="flex-1 bg-gray-200 rounded-full h-3">
                      <div
                        className={`h-3 rounded-full ${
                          ai.risk_score < 0.4 ? "bg-green-500" : ai.risk_score < 0.7 ? "bg-yellow-500" : "bg-red-500"
                        }`}
                        style={{ width: `${ai.risk_score * 100}%` }}
                      />
                    </div>
                    <span className="text-sm font-bold">{(ai.risk_score * 100).toFixed(0)}%</span>
                  </div>
                </div>
                <Info label="Recommendation" value={ai.recommendation} />
                <Info label="Confidence" value={`${(ai.confidence * 100).toFixed(0)}%`} />
                <div>
                  <p className="text-sm text-gray-500 mb-1">Reasoning</p>
                  <p className="text-xs text-gray-700 bg-gray-50 rounded p-2">{ai.reasoning}</p>
                </div>
                <p className="text-xs text-orange-600 font-medium mt-2">{ai.note}</p>
              </div>
            </div>
          )}

          {!claim.adjuster_decision ? (
            <div className="bg-white rounded-xl shadow-sm border-2 border-primary-100 p-4 sm:p-6">
              <h2 className="text-base sm:text-lg font-semibold text-gray-900 mb-4">Your Decision</h2>
              <div className="grid grid-cols-2 gap-2 mb-4">
                {[
                  { value: "approved", label: "Approve", icon: CheckCircle, color: "border-green-500 bg-green-50 text-green-700" },
                  { value: "denied", label: "Deny", icon: XCircle, color: "border-red-500 bg-red-50 text-red-700" },
                  { value: "info_requested", label: "Need Info", icon: HelpCircle, color: "border-purple-500 bg-purple-50 text-purple-700" },
                  { value: "escalated", label: "Escalate", icon: ArrowUp, color: "border-yellow-500 bg-yellow-50 text-yellow-700" },
                ].map((d) => {
                  const Icon = d.icon;
                  return (
                    <button
                      key={d.value}
                      onClick={() => setDecision(d.value)}
                      className={`p-3 rounded-lg border-2 text-sm font-medium flex flex-col items-center gap-1 transition-all ${
                        decision === d.value ? d.color : "border-gray-200 text-gray-500 hover:border-gray-300"
                      }`}
                    >
                      <Icon className="w-5 h-5" />
                      {d.label}
                    </button>
                  );
                })}
              </div>

              {decision === "approved" && (
                <div className="mb-3">
                  <label className="block text-sm font-medium text-gray-700 mb-1">Settlement ($)</label>
                  <input
                    type="number" inputMode="decimal" value={settlement}
                    onChange={(e) => setSettlement(e.target.value)}
                    min="0" step="0.01"
                    className="w-full px-3 py-2.5 border rounded-lg text-sm focus:ring-2 focus:ring-primary-500 outline-none"
                  />
                </div>
              )}

              <div className="mb-4">
                <label className="block text-sm font-medium text-gray-700 mb-1">Notes</label>
                <textarea
                  value={notes} onChange={(e) => setNotes(e.target.value)} rows={3}
                  placeholder="Add your notes..." maxLength={5000}
                  className="w-full px-3 py-2.5 border rounded-lg text-sm focus:ring-2 focus:ring-primary-500 outline-none resize-none"
                />
              </div>

              <button
                onClick={handleDecision} disabled={!decision || submitting}
                className="w-full bg-primary-600 text-white py-3 rounded-lg font-semibold hover:bg-primary-700 disabled:opacity-50 transition-colors flex items-center justify-center gap-2"
              >
                {submitting ? <Loader2 className="w-4 h-4 animate-spin" /> : null}
                Submit Decision
              </button>
            </div>
          ) : (
            <div className="bg-green-50 rounded-xl border border-green-200 p-4 sm:p-6">
              <h2 className="text-base sm:text-lg font-semibold text-green-800 mb-2">Decision Made</h2>
              <p className="text-sm text-green-700 capitalize">{claim.adjuster_decision.decision}</p>
              {claim.adjuster_notes && (
                <p className="text-sm text-green-600 mt-2 whitespace-pre-wrap">{claim.adjuster_notes}</p>
              )}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}

function Info({ label, value }: { label: string; value: string }) {
  return (
    <div>
      <p className="text-sm text-gray-500">{label}</p>
      <p className="text-sm font-medium text-gray-900 capitalize break-words">{value}</p>
    </div>
  );
}
