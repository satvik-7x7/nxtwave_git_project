"use client";
import { useEffect, useState, useCallback } from "react";
import { useRouter } from "next/navigation";
import { listPolicies, uploadPolicy, deletePolicy } from "@/lib/api";
import { Upload, FileText, Trash2, MessageSquare, Loader2 } from "lucide-react";

export default function PoliciesPage() {
  const router = useRouter();
  const [policies, setPolicies] = useState<any[]>([]);
  const [uploading, setUploading] = useState(false);
  const [dragOver, setDragOver] = useState(false);
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");

  const refresh = useCallback(() => {
    listPolicies().then((r) => setPolicies(r.data)).catch(() => {});
  }, []);

  useEffect(() => { refresh(); }, [refresh]);

  const handleUpload = async (file: File) => {
    setError(""); setMessage("");
    if (!file.name.toLowerCase().endsWith(".pdf")) {
      setError("Only PDF files are accepted");
      return;
    }
    if (file.size > 20 * 1024 * 1024) {
      setError("File too large (max 20MB)");
      return;
    }
    setUploading(true);
    try {
      const res = await uploadPolicy(file);
      setMessage(res.data.message);
      refresh();
    } catch (err: any) {
      setError(err.response?.data?.detail || "Upload failed");
    } finally {
      setUploading(false);
    }
  };

  const handleDelete = async (id: string) => {
    if (!confirm("Delete this policy? This will also remove all associated Q&A history.")) return;
    await deletePolicy(id);
    refresh();
  };

  return (
    <div className="p-4 sm:p-6 lg:p-8 max-w-5xl">
      <h1 className="text-xl sm:text-2xl font-bold text-gray-900 mb-4 sm:mb-6">My Policies</h1>

      <div
        onDragOver={(e) => { e.preventDefault(); setDragOver(true); }}
        onDragLeave={() => setDragOver(false)}
        onDrop={(e) => {
          e.preventDefault(); setDragOver(false);
          if (e.dataTransfer.files[0]) handleUpload(e.dataTransfer.files[0]);
        }}
        className={`border-2 border-dashed rounded-xl p-6 sm:p-8 text-center mb-4 sm:mb-6 transition-colors ${
          dragOver ? "border-primary-500 bg-primary-50" : "border-gray-300 bg-white"
        }`}
      >
        {uploading ? (
          <div className="flex items-center justify-center gap-3">
            <Loader2 className="w-6 h-6 text-primary-600 animate-spin" />
            <span className="text-gray-600">Processing PDF...</span>
          </div>
        ) : (
          <>
            <Upload className="w-10 h-10 text-gray-400 mx-auto mb-3" />
            <p className="text-gray-600 mb-3 text-sm sm:text-base">
              <span className="hidden sm:inline">Drag & drop your insurance policy PDF, or </span>
              <span className="sm:hidden">Tap to upload your policy PDF</span>
            </p>
            <label className="inline-block cursor-pointer bg-primary-600 text-white px-6 py-3 rounded-lg font-medium hover:bg-primary-700 transition-colors">
              Browse Files
              <input
                type="file" accept="application/pdf,.pdf" className="hidden"
                onChange={(e) => { if (e.target.files?.[0]) handleUpload(e.target.files[0]); }}
              />
            </label>
            <p className="text-xs text-gray-400 mt-2">Max 20MB</p>
          </>
        )}
      </div>

      {message && (
        <div className="bg-blue-50 text-blue-700 px-4 py-3 rounded-lg mb-4 text-sm">{message}</div>
      )}
      {error && (
        <div className="bg-danger-50 text-danger-600 px-4 py-3 rounded-lg mb-4 text-sm">{error}</div>
      )}

      <div className="space-y-3">
        {policies.map((p) => (
          <div key={p.policy_id} className="bg-white rounded-xl p-4 sm:p-5 shadow-sm border border-gray-100">
            <div className="flex items-center gap-3 sm:gap-4">
              <div className="w-10 h-10 sm:w-12 sm:h-12 bg-primary-50 rounded-lg flex items-center justify-center shrink-0">
                <FileText className="w-5 h-5 sm:w-6 sm:h-6 text-primary-600" />
              </div>
              <div className="flex-1 min-w-0">
                <p className="font-medium text-gray-900 text-sm sm:text-base truncate">{p.filename}</p>
                <p className="text-xs text-gray-500 mt-0.5">
                  {p.num_clauses} clauses · <span className="capitalize">{p.policy_type}</span>
                </p>
              </div>
              <div className="flex items-center gap-1 sm:gap-2 shrink-0">
                <button
                  onClick={() => router.push(`/policies/${p.policy_id}`)}
                  className="flex items-center gap-1.5 sm:gap-2 px-3 sm:px-4 py-2 bg-primary-600 text-white rounded-lg text-xs sm:text-sm font-medium hover:bg-primary-700 transition-colors"
                >
                  <MessageSquare className="w-4 h-4" />
                  <span className="hidden sm:inline">Ask Questions</span>
                  <span className="sm:hidden">Ask</span>
                </button>
                <button
                  onClick={() => handleDelete(p.policy_id)}
                  className="p-2 text-gray-400 hover:text-danger-600 transition-colors"
                  aria-label="Delete policy"
                >
                  <Trash2 className="w-5 h-5" />
                </button>
              </div>
            </div>
          </div>
        ))}
        {policies.length === 0 && !uploading && (
          <p className="text-center text-gray-400 py-8 text-sm">No policies uploaded yet.</p>
        )}
      </div>
    </div>
  );
}
