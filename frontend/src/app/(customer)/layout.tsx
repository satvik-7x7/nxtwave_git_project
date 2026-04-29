"use client";
import AppShell from "@/components/layout/AppShell";
import InstallPWA from "@/components/InstallPWA";
import { useAuthGuard } from "@/lib/hooks/useAuthGuard";
import { Loader2 } from "lucide-react";

export default function CustomerLayout({ children }: { children: React.ReactNode }) {
  const { loading, ready } = useAuthGuard("customer");

  if (loading || !ready) {
    return (
      <div className="min-h-screen flex items-center justify-center">
        <Loader2 className="w-6 h-6 animate-spin text-primary-600" />
      </div>
    );
  }

  return (
    <>
      <AppShell>{children}</AppShell>
      <InstallPWA />
    </>
  );
}
