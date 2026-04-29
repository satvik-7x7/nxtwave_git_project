"use client";
import { useState, useEffect } from "react";
import { useRouter } from "next/navigation";
import { fileClaim, listPolicies } from "@/lib/api";
import { ArrowLeft, ArrowRight, Check, Loader2 } from "lucide-react";

const TYPES = [
  { value: "auto", label: "Auto Insurance", emoji: "🚗" },
  { value: "home", label: "Home Insurance", emoji: "🏠" },
  { value: "health", label: "Health Insurance", emoji: "🏥" },
  { value: "life", label: "Life Insurance", emoji: "💛" },
];

export default function NewClaimPage() {
  const router = useRouter();
  const [step, setStep] = useState(1);
  const [loading, setLoading] = useState(false);
  const [policies, setPolicies] = useState<any[]>([]);
  const [form, setForm] = useState({
    claim_type: "",
    policy_id: "",
    incident_date: "",
    incident_description: "",
    claim_amount: "",
    location: "",
  });
  const [error, setError] = useState("");

  useEffect(() => {
    listPolicies().then((r) => setPolicies(r.data)).catch(() => {});
  }, []);

  const update = (key: string, value: string) => setForm((f) => ({ ...f, [key]: value }));

  const canAdvance =
    (step === 1 && form.claim_type) ||
    (step === 2 && form.incident_description.length >= 10) ||
    step === 3 ||
    step === 4;

  const handleSubmit = async () => {
    setLoading(true);
    setError("");
    try {
      const payload: any = {
        claim_type: form.claim_type,
        incident_description: form.incident_description,
      };
      if (form.policy_id) payload.policy_id = form.policy_id;
      if (form.incident_date) payload.incident_date = form.incident_date;
      if (form.claim_amount) payload.claim_amount = parseFloat(form.claim_amount);
      if (form.location) payload.location = form.location;

      const res = await fileClaim(payload);
      router.push(`/claims/${res.data.claim_id}`);
    } catch (err: any) {
      setError(err.response?.data?.detail || "Failed to file claim");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="p-4 sm:p-6 lg:p-8 max-w-2xl mx-auto">
      <h1 className="text-xl sm:text-2xl font-bold text-gray-900 mb-2">File a New Claim</h1>
      <p className="text-gray-500 text-sm mb-6 sm:mb-8">Complete all steps to submit.</p>

      <div className="flex items-center gap-1 sm:gap-2 mb-6 sm:mb-8">
        {[1, 2, 3, 4].map((s) => (
          <div key={s} className="flex items-center gap-1 sm:gap-2 flex-1">
            <div className={`w-8 h-8 rounded-full flex items-center justify-center text-sm font-semibold shrink-0 ${
              s < step ? "bg-accent-500 text-white" : s === step ? "bg-primary-600 text-white" : "bg-gray-200 text-gray-500"
            }`}>
              {s < step ? <Check className="w-4 h-4" /> : s}
            </div>
            {s < 4 && <div className={`flex-1 h-0.5 ${s < step ? "bg-accent-500" : "bg-gray-200"}`} />}
          </div>
        ))}
      </div>

      {error && <div className="bg-red-50 text-red-700 px-4 py-2.5 rounded-lg mb-4 text-sm">{error}</div>}

      <div className="bg-white rounded-xl shadow-sm border border-gray-100 p-4 sm:p-6">
        {step === 1 && (
          <div>
            <h2 className="text-base sm:text-lg font-semibold mb-4">What type of claim?</h2>
            <div className="grid grid-cols-2 gap-3">
              {TYPES.map((t) => (
                <button
                  key={t.value}
                  onClick={() => update("claim_type", t.value)}
                  className={`p-4 rounded-xl border-2 text-left transition-colors ${
                    form.claim_type === t.value ? "border-primary-500 bg-primary-50" : "border-gray-200 hover:border-gray-300"
                  }`}
                >
                  <span className="text-2xl">{t.emoji}</span>
                  <p className="font-medium text-gray-900 text-sm mt-1">{t.label}</p>
                </button>
              ))}
            </div>
          </div>
        )}

        {step === 2 && (
          <div className="space-y-4">
            <h2 className="text-base sm:text-lg font-semibold">Incident Details</h2>
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-1">When did it happen?</label>
              <input
                type="date" value={form.incident_date}
                onChange={(e) => update("incident_date", e.target.value)}
                max={new Date().toISOString().split("T")[0]}
                className="w-full px-4 py-3 border rounded-lg focus:ring-2 focus:ring-primary-500 outline-none"
              />
            </div>
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-1">Where did it happen?</label>
              <input
                type="text" value={form.location}
                onChange={(e) => update("location", e.target.value)}
                placeholder="City, State or address" maxLength={500}
                className="w-full px-4 py-3 border rounded-lg focus:ring-2 focus:ring-primary-500 outline-none"
              />
            </div>
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-1">
                What happened? <span className="text-gray-400">(at least 10 characters)</span>
              </label>
              <textarea
                value={form.incident_description}
                onChange={(e) => update("incident_description", e.target.value)}
                rows={4} placeholder="Describe the incident in detail..." maxLength={5000}
                className="w-full px-4 py-3 border rounded-lg focus:ring-2 focus:ring-primary-500 outline-none resize-none"
              />
            </div>
          </div>
        )}

        {step === 3 && (
          <div className="space-y-4">
            <h2 className="text-base sm:text-lg font-semibold">Damage & Policy</h2>
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-1">Estimated damage/loss amount ($)</label>
              <input
                type="number" inputMode="decimal" value={form.claim_amount}
                onChange={(e) => update("claim_amount", e.target.value)}
                placeholder="0.00" min="0" step="0.01"
                className="w-full px-4 py-3 border rounded-lg focus:ring-2 focus:ring-primary-500 outline-none"
              />
            </div>
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-1">Link to policy (optional)</label>
              <select
                value={form.policy_id} onChange={(e) => update("policy_id", e.target.value)}
                className="w-full px-4 py-3 border rounded-lg focus:ring-2 focus:ring-primary-500 outline-none bg-white"
              >
                <option value="">No policy linked</option>
                {policies.map((p) => (
                  <option key={p.policy_id} value={p.policy_id}>{p.filename}</option>
                ))}
              </select>
            </div>
          </div>
        )}

        {step === 4 && (
          <div>
            <h2 className="text-base sm:text-lg font-semibold mb-4">Review & Submit</h2>
            <div className="space-y-3 bg-gray-50 rounded-lg p-4">
              <Row label="Type" value={form.claim_type} />
              <Row label="Date" value={form.incident_date || "Not specified"} />
              <Row label="Location" value={form.location || "Not specified"} />
              <Row label="Description" value={form.incident_description} />
              <Row
                label="Amount"
                value={form.claim_amount ? `$${parseFloat(form.claim_amount).toLocaleString()}` : "Not specified"}
              />
              <Row
                label="Policy"
                value={policies.find((p) => p.policy_id === form.policy_id)?.filename || "None linked"}
              />
            </div>
          </div>
        )}

        <div className="flex justify-between mt-6 pt-4 border-t border-gray-100 gap-3">
          <button
            onClick={() => setStep((s) => Math.max(1, s - 1))}
            disabled={step === 1}
            className="flex items-center gap-2 px-4 py-2.5 text-gray-600 hover:text-gray-900 disabled:opacity-30 transition-colors text-sm"
          >
            <ArrowLeft className="w-4 h-4" /> Back
          </button>
          {step < 4 ? (
            <button
              onClick={() => setStep((s) => s + 1)}
              disabled={!canAdvance}
              className="flex items-center gap-2 px-6 py-2.5 bg-primary-600 text-white rounded-lg font-medium hover:bg-primary-700 disabled:opacity-50 transition-colors text-sm"
            >
              Next <ArrowRight className="w-4 h-4" />
            </button>
          ) : (
            <button
              onClick={handleSubmit}
              disabled={loading}
              className="flex items-center gap-2 px-6 py-2.5 bg-accent-600 text-white rounded-lg font-medium hover:bg-accent-500 disabled:opacity-50 transition-colors text-sm"
            >
              {loading ? <Loader2 className="w-4 h-4 animate-spin" /> : <Check className="w-4 h-4" />}
              Submit Claim
            </button>
          )}
        </div>
      </div>
    </div>
  );
}

function Row({ label, value }: { label: string; value: string }) {
  return (
    <div className="flex flex-col sm:flex-row gap-1 sm:gap-2">
      <span className="text-xs sm:text-sm font-medium text-gray-500 sm:w-24 shrink-0">{label}</span>
      <span className="text-sm text-gray-900 flex-1 break-words">{value}</span>
    </div>
  );
}
