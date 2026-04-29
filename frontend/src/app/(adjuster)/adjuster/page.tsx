"use client";
import { useEffect } from "react";
import { useRouter } from "next/navigation";

export default function AdjusterIndex() {
  const router = useRouter();
  useEffect(() => { router.replace("/adjuster/queue"); }, [router]);
  return null;
}
