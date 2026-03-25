"use client";

import { AuthGuard } from "@/components/AuthGuard";
import { Sidebar } from "@/components/Sidebar";
import { useAuthStore } from "@/lib/store";
import { Shield, Users, Building2 } from "lucide-react";

export default function SettingsPage() {
  return (
    <AuthGuard>
      <Sidebar />
      <main className="ml-64 min-h-screen p-8">
        <SettingsContent />
      </main>
    </AuthGuard>
  );
}

function SettingsContent() {
  const { user } = useAuthStore();

  return (
    <div className="max-w-2xl">
      <h1 className="text-2xl font-bold text-slate-900 mb-8">Paramètres</h1>

      {/* Organization */}
      <section className="rounded-2xl border border-slate-200 bg-white p-6 mb-6">
        <div className="flex items-center gap-3 mb-4">
          <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-brand-100 text-brand-600">
            <Building2 className="h-5 w-5" />
          </div>
          <h2 className="text-lg font-semibold text-slate-900">Organisation</h2>
        </div>
        <div className="space-y-3">
          <div>
            <label className="text-xs font-medium text-slate-500">Nom</label>
            <p className="text-sm text-slate-900">
              {user?.organization_name || "—"}
            </p>
          </div>
        </div>
      </section>

      {/* Profile */}
      <section className="rounded-2xl border border-slate-200 bg-white p-6">
        <div className="flex items-center gap-3 mb-4">
          <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-brand-100 text-brand-600">
            <Users className="h-5 w-5" />
          </div>
          <h2 className="text-lg font-semibold text-slate-900">Profil</h2>
        </div>
        <div className="space-y-3">
          <div>
            <label className="text-xs font-medium text-slate-500">Nom</label>
            <p className="text-sm text-slate-900">{user?.full_name || "—"}</p>
          </div>
          <div>
            <label className="text-xs font-medium text-slate-500">Email</label>
            <p className="text-sm text-slate-900">{user?.email || "—"}</p>
          </div>
          <div>
            <label className="text-xs font-medium text-slate-500">Rôle</label>
            <p className="text-sm text-slate-900 capitalize">
              {user?.role || "—"}
            </p>
          </div>
        </div>
      </section>
    </div>
  );
}
