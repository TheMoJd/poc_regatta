"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { getMe } from "@/lib/api";
import { useAuthStore } from "@/lib/store";
import { Shield } from "lucide-react";

export function AuthGuard({ children }: { children: React.ReactNode }) {
  const router = useRouter();
  const { setUser, isAuthenticated } = useAuthStore();
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    const token = localStorage.getItem("access_token");
    if (!token) {
      router.replace("/login");
      return;
    }

    getMe()
      .then((user) => {
        setUser(user);
        setLoading(false);
      })
      .catch(() => {
        router.replace("/login");
      });
  }, [router, setUser]);

  if (loading || !isAuthenticated) {
    return (
      <div className="flex h-screen items-center justify-center bg-slate-50">
        <div className="flex flex-col items-center gap-5 animate-fade-in">
          {/* Logo with glow */}
          <div className="relative">
            <div className="absolute inset-0 rounded-2xl bg-brand-500/20 blur-xl animate-pulse" />
            <div className="relative flex h-14 w-14 items-center justify-center rounded-2xl bg-gradient-to-br from-brand-600 to-indigo-600 text-white shadow-glow">
              <Shield className="h-7 w-7" />
            </div>
          </div>

          {/* Loading bar */}
          <div className="h-1 w-40 overflow-hidden rounded-full bg-slate-200">
            <div
              className="h-full rounded-full bg-gradient-to-r from-brand-500 to-indigo-500"
              style={{
                animation: "loadingBar 1.5s ease-in-out infinite",
              }}
            />
          </div>

          <p className="text-sm text-slate-400 font-medium">Chargement...</p>

          <style jsx>{`
            @keyframes loadingBar {
              0% {
                width: 0%;
                margin-left: 0%;
              }
              50% {
                width: 60%;
                margin-left: 20%;
              }
              100% {
                width: 0%;
                margin-left: 100%;
              }
            }
          `}</style>
        </div>
      </div>
    );
  }

  return <>{children}</>;
}
