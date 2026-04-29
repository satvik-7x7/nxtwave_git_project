"use client";
import { useEffect } from "react";
import { useRouter } from "next/navigation";
import Link from "next/link";
import { useAuthStore } from "@/lib/store/authStore";
import { Shield, FileText, Users, ArrowRight, Lock, Zap, CheckCircle } from "lucide-react";

export default function Landing() {
  const router = useRouter();
  const { user, initialized, fetchUser } = useAuthStore();

  useEffect(() => {
    if (!initialized) fetchUser();
  }, [initialized, fetchUser]);

  useEffect(() => {
    if (user) {
      router.replace(user.role === "adjuster" ? "/adjuster/queue" : "/home");
    }
  }, [user, router]);

  return (
    <div className="min-h-screen bg-gradient-to-br from-primary-900 via-primary-800 to-primary-700">
      <header className="px-4 sm:px-8 py-4 flex items-center justify-between safe-top">
        <div className="flex items-center gap-2">
          <Shield className="w-7 h-7 text-white" />
          <span className="text-xl font-bold text-white">InsureAI</span>
        </div>
        <div className="flex items-center gap-2 sm:gap-3">
          <Link href="/signin" className="text-white hover:text-primary-200 text-sm font-medium px-3 py-2">
            Sign In
          </Link>
          <Link href="/signup" className="bg-white text-primary-700 hover:bg-primary-50 text-sm font-semibold px-4 py-2 rounded-lg">
            Sign Up
          </Link>
        </div>
      </header>

      <main className="px-4 sm:px-8 py-8 sm:py-16">
        <div className="max-w-5xl mx-auto text-center mb-12 sm:mb-16">
          <h1 className="text-3xl sm:text-5xl md:text-6xl font-bold text-white mb-4 sm:mb-6">
            AI Insurance Assistant
          </h1>
          <p className="text-base sm:text-xl text-primary-200 max-w-2xl mx-auto mb-6 sm:mb-8">
            Upload your policy, ask questions in plain English, file claims with guided AI assistance — all with zero hallucination.
          </p>
          <div className="flex flex-col sm:flex-row gap-3 justify-center">
            <Link href="/signup" className="bg-white text-primary-700 font-semibold px-6 py-3 rounded-lg hover:bg-primary-50 transition-colors inline-flex items-center justify-center gap-2">
              Get Started <ArrowRight className="w-4 h-4" />
            </Link>
            <Link href="/signin" className="bg-white/10 border border-white/20 text-white font-semibold px-6 py-3 rounded-lg hover:bg-white/20 transition-colors">
              Sign In
            </Link>
          </div>
        </div>

        <div className="grid md:grid-cols-2 gap-4 sm:gap-6 max-w-4xl mx-auto mb-12 sm:mb-16">
          <Link href="/signup" className="bg-white rounded-2xl p-6 sm:p-8 text-left hover:shadow-2xl transition-all hover:-translate-y-1 group">
            <FileText className="w-10 h-10 text-primary-600 mb-4" />
            <h2 className="text-xl sm:text-2xl font-bold text-gray-900 mb-2">Customer Portal</h2>
            <p className="text-gray-600 text-sm sm:text-base mb-4">
              Upload your insurance policy PDF, ask coverage questions, file claims.
            </p>
            <span className="text-primary-600 font-semibold text-sm inline-flex items-center gap-2 group-hover:gap-3 transition-all">
              Sign Up <ArrowRight className="w-4 h-4" />
            </span>
          </Link>

          <Link href="/signup?role=adjuster" className="bg-white/10 backdrop-blur-sm border border-white/20 rounded-2xl p-6 sm:p-8 text-left hover:bg-white/20 transition-all hover:-translate-y-1 group">
            <Users className="w-10 h-10 text-white mb-4" />
            <h2 className="text-xl sm:text-2xl font-bold text-white mb-2">Adjuster Portal</h2>
            <p className="text-primary-200 text-sm sm:text-base mb-4">
              Review claims with AI recommendations. Approve, deny with full audit trail.
            </p>
            <span className="text-white font-semibold text-sm inline-flex items-center gap-2 group-hover:gap-3 transition-all">
              Sign Up <ArrowRight className="w-4 h-4" />
            </span>
          </Link>
        </div>

        <div className="grid sm:grid-cols-3 gap-6 max-w-4xl mx-auto">
          {[
            { icon: Lock, title: "Zero Hallucination", desc: "Dual AI Generator + Validator rejects any answer not backed by your policy text" },
            { icon: Users, title: "Human-in-the-Loop", desc: "AI recommends, humans decide. Full audit trail on every decision" },
            { icon: Zap, title: "Multi-Domain", desc: "Life, home, auto, and health insurance — one platform" },
          ].map((f) => {
            const Icon = f.icon;
            return (
              <div key={f.title} className="text-center">
                <div className="w-12 h-12 bg-white/10 rounded-xl flex items-center justify-center mx-auto mb-3">
                  <Icon className="w-6 h-6 text-white" />
                </div>
                <h3 className="font-semibold text-white mb-1">{f.title}</h3>
                <p className="text-sm text-primary-200">{f.desc}</p>
              </div>
            );
          })}
        </div>
      </main>

      <footer className="px-4 sm:px-8 py-8 border-t border-white/10 text-center safe-bottom">
        <div className="flex flex-wrap justify-center gap-4 text-sm text-primary-200">
          <Link href="/privacy" className="hover:text-white">Privacy</Link>
          <Link href="/terms" className="hover:text-white">Terms</Link>
          <span>&copy; {new Date().getFullYear()} InsureAI</span>
        </div>
      </footer>
    </div>
  );
}
