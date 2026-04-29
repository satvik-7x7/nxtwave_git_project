"use client";
import { useEffect, useState, useRef } from "react";
import { useParams } from "next/navigation";
import { queryPolicy, policyHistory } from "@/lib/api";
import { Send, Loader2, Shield, ShieldAlert, ShieldQuestion, ChevronDown, ChevronUp, Mic, MicOff } from "lucide-react";

interface Message {
  role: "user" | "assistant";
  content: string;
  metadata?: any;
}

export default function PolicyChat() {
  const { id } = useParams<{ id: string }>();
  const [messages, setMessages] = useState<Message[]>([]);
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);
  const [listening, setListening] = useState(false);
  const bottomRef = useRef<HTMLDivElement>(null);
  const recognitionRef = useRef<any>(null);

  useEffect(() => {
    policyHistory(id).then((r) => {
      const msgs = r.data.map((m: any) => ({
        role: m.role, content: m.content, metadata: m.metadata,
      }));
      if (msgs.length > 0) setMessages(msgs);
    }).catch(() => {});
  }, [id]);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, loading]);

  const handleSend = async () => {
    const q = input.trim();
    if (!q || loading) return;
    setInput("");
    setMessages((prev) => [...prev, { role: "user", content: q }]);
    setLoading(true);
    try {
      const res = await queryPolicy(id, q);
      const d = res.data;
      setMessages((prev) => [
        ...prev,
        {
          role: "assistant",
          content: d.reason,
          metadata: {
            decision: d.decision,
            citations: d.citations,
            retrieved_clauses: d.retrieved_clauses,
            validation_verdict: d.validation_verdict,
            is_refusal: d.is_refusal,
            response_time_ms: d.response_time_ms,
          },
        },
      ]);
    } catch (err: any) {
      setMessages((prev) => [
        ...prev,
        {
          role: "assistant",
          content: err.response?.data?.detail || "Something went wrong. Please try again.",
        },
      ]);
    } finally {
      setLoading(false);
    }
  };

  const toggleVoice = () => {
    if (listening) {
      recognitionRef.current?.stop();
      setListening(false);
      return;
    }
    const SR = (window as any).SpeechRecognition || (window as any).webkitSpeechRecognition;
    if (!SR) {
      alert("Voice input not supported in this browser");
      return;
    }
    const recognition = new SR();
    recognition.continuous = false;
    recognition.interimResults = false;
    recognition.lang = "en-US";
    recognition.onresult = (e: any) => {
      setInput(e.results[0][0].transcript);
      setListening(false);
    };
    recognition.onerror = () => setListening(false);
    recognition.onend = () => setListening(false);
    recognitionRef.current = recognition;
    recognition.start();
    setListening(true);
  };

  const examples = [
    "Am I covered for theft?",
    "What is my excess?",
    "Does my policy cover hire cars?",
    "What are the exclusions?",
  ];

  return (
    <div className="flex flex-col h-[calc(100vh-3.5rem)] lg:h-screen">
      <div className="border-b border-gray-200 bg-white px-4 sm:px-6 py-3 sm:py-4 shrink-0">
        <h1 className="text-base sm:text-lg font-semibold text-gray-900">Policy Q&A</h1>
        <p className="text-xs sm:text-sm text-gray-500">Ask questions. Answers are cited from your document.</p>
      </div>

      <div className="flex-1 overflow-y-auto p-4 sm:p-6 space-y-3 sm:space-y-4 overscroll-contain">
        {messages.length === 0 && (
          <div className="text-center py-8 sm:py-12">
            <Shield className="w-10 h-10 sm:w-12 sm:h-12 text-primary-300 mx-auto mb-3 sm:mb-4" />
            <p className="text-gray-500 mb-4 text-sm sm:text-base">Ask any question about your policy</p>
            <div className="flex flex-wrap justify-center gap-2 px-2">
              {examples.map((q) => (
                <button
                  key={q} onClick={() => setInput(q)}
                  className="text-xs sm:text-sm bg-white border border-gray-200 px-3 py-2 rounded-full text-gray-600 hover:border-primary-300 hover:text-primary-600 transition-colors"
                >
                  {q}
                </button>
              ))}
            </div>
          </div>
        )}

        {messages.map((msg, i) => (
          <div key={i} className={`flex ${msg.role === "user" ? "justify-end" : "justify-start"} animate-slide-up`}>
            <div
              className={`max-w-[85%] sm:max-w-[75%] rounded-2xl px-3 sm:px-4 py-2.5 sm:py-3 ${
                msg.role === "user"
                  ? "bg-primary-600 text-white"
                  : "bg-white border border-gray-200 text-gray-800 shadow-sm"
              }`}
            >
              {msg.role === "assistant" && msg.metadata?.decision && (
                <DecisionBadge decision={msg.metadata.decision} isRefusal={msg.metadata.is_refusal} />
              )}
              <p className="text-sm whitespace-pre-wrap leading-relaxed">{msg.content}</p>
              {msg.role === "assistant" && msg.metadata?.retrieved_clauses?.length > 0 && (
                <Citations clauses={msg.metadata.retrieved_clauses} />
              )}
              {msg.role === "assistant" && msg.metadata?.response_time_ms && (
                <p className="text-xs text-gray-400 mt-2">
                  {msg.metadata.validation_verdict === "PASS" ? "✓ Validated" : `⚠ ${msg.metadata.validation_verdict}`}
                  {" · "}{msg.metadata.response_time_ms}ms
                </p>
              )}
            </div>
          </div>
        ))}

        {loading && (
          <div className="flex justify-start animate-fade-in">
            <div className="bg-white border border-gray-200 rounded-2xl px-4 py-3 flex items-center gap-2 shadow-sm">
              <Loader2 className="w-4 h-4 animate-spin text-primary-600" />
              <span className="text-sm text-gray-500">Analyzing your policy...</span>
            </div>
          </div>
        )}
        <div ref={bottomRef} />
      </div>

      <div className="border-t border-gray-200 bg-white p-3 sm:p-4 safe-bottom shrink-0">
        <div className="flex items-center gap-2 max-w-4xl mx-auto">
          <button
            onClick={toggleVoice}
            className={`p-3 rounded-lg transition-colors shrink-0 ${
              listening ? "bg-danger-50 text-danger-600" : "text-gray-400 hover:text-gray-600 hover:bg-gray-50"
            }`}
            aria-label={listening ? "Stop recording" : "Start voice input"}
          >
            {listening ? <MicOff className="w-5 h-5" /> : <Mic className="w-5 h-5" />}
          </button>
          <input
            type="text"
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={(e) => e.key === "Enter" && handleSend()}
            placeholder="Ask about your policy..."
            className="flex-1 px-4 py-3 border border-gray-300 rounded-lg focus:ring-2 focus:ring-primary-500 focus:border-transparent outline-none text-sm"
            disabled={loading}
            inputMode="text"
            autoComplete="off"
          />
          <button
            onClick={handleSend}
            disabled={loading || !input.trim()}
            className="p-3 bg-primary-600 text-white rounded-lg hover:bg-primary-700 disabled:opacity-50 transition-colors shrink-0"
            aria-label="Send"
          >
            <Send className="w-5 h-5" />
          </button>
        </div>
      </div>
    </div>
  );
}

function DecisionBadge({ decision, isRefusal }: { decision: string; isRefusal: boolean }) {
  const config: Record<string, { icon: any; bg: string; text: string }> = {
    COVERED: { icon: Shield, bg: "bg-green-50", text: "text-green-700" },
    NOT_COVERED: { icon: ShieldAlert, bg: "bg-red-50", text: "text-red-700" },
    UNKNOWN: { icon: ShieldQuestion, bg: "bg-yellow-50", text: "text-yellow-700" },
    INSUFFICIENT_EVIDENCE: { icon: ShieldAlert, bg: "bg-orange-50", text: "text-orange-700" },
  };
  const c = config[decision] || config.UNKNOWN;
  const Icon = c.icon;
  return (
    <div className={`inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-semibold mb-2 ${c.bg} ${c.text}`}>
      <Icon className="w-3.5 h-3.5" />
      {decision.replace("_", " ")}
      {isRefusal && " (Validator Rejected)"}
    </div>
  );
}

function Citations({ clauses }: { clauses: any[] }) {
  const [open, setOpen] = useState(false);
  return (
    <div className="mt-3 border-t border-gray-100 pt-2">
      <button
        onClick={() => setOpen(!open)}
        className="text-xs text-primary-600 flex items-center gap-1 hover:underline"
      >
        {open ? <ChevronUp className="w-3 h-3" /> : <ChevronDown className="w-3 h-3" />}
        {clauses.length} source clause{clauses.length > 1 ? "s" : ""}
      </button>
      {open && (
        <div className="mt-2 space-y-2">
          {clauses.map((c, i) => (
            <div key={i} className="bg-gray-50 rounded-lg p-3 text-xs">
              <p className="font-semibold text-gray-600 mb-1">
                Clause {c.clause_id} (Page {c.page})
                {c.relevance_score != null && (
                  <span className="text-gray-400 ml-2">{(c.relevance_score * 100).toFixed(0)}% match</span>
                )}
              </p>
              <p className="text-gray-500 line-clamp-3">{c.text}</p>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
