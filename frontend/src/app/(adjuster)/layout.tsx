"use client";
import AppShell from "@/components/layout/AppShell";
import { useAuthGuard } from "@/lib/hooks/useAuthGuard";
import { Loader2 } from "lucide-react";

export default function AdjusterLayout({ children }: { children: React.ReactNode }) {
  const { loading, ready } = useAuthGuard("adjuster");

  if (loading || !ready) {
    return (
      <div className="min-h-screen flex items-center justify-center">
        <Loader2 className="w-6 h-6 animate-spin text-primary-600" />
      </div>
    );
  }

  return <AppShell>{children}</AppShell>;
}
