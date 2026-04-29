"use client";
import { useEffect } from "react";
import { useRouter } from "next/navigation";
import { useAuthStore } from "@/lib/store/authStore";

export function useAuthGuard(requiredRole?: "customer" | "adjuster") {
  const router = useRouter();
  const { user, initialized, loading, fetchUser } = useAuthStore();

  useEffect(() => {
    if (!initialized && !loading) {
      fetchUser();
    }
  }, [initialized, loading, fetchUser]);

  useEffect(() => {
    if (!initialized) return;

    if (!user) {
      router.replace("/signin");
      return;
    }

    if (requiredRole && user.role !== requiredRole) {
      router.replace(user.role === "adjuster" ? "/adjuster/queue" : "/home");
    }
  }, [user, initialized, requiredRole, router]);

  return { user, loading: loading || !initialized, ready: initialized && !!user };
}
