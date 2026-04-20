"use client";

import { AuthGuard } from "@/components/AuthGuard";
import { Sidebar } from "@/components/Sidebar";
import { useAuthStore } from "@/lib/store";
import {
  Building2,
  Users,
  Shield,
  Mail,
  User,
  BadgeCheck,
} from "lucide-react";

export default function SettingsPage() {
  return (
    <AuthGuard>
      <Sidebar />
      <main className="min-h-screen lg:ml-64 pt-14 lg:pt-0 p-4 sm:p-6 lg:p-8">
        <SettingsContent />
      </main>
    </AuthGuard>
  );
}

function SettingsContent() {
  const { user } = useAuthStore();

  return (
    <div className="max-w-2xl mx-auto">
      <div className="mb-6 sm:mb-8">
        <h1 className="text-xl sm:text-2xl font-bold text-slate-900">Parametres</h1>
        <p className="mt-1 text-sm text-slate-500">
          Gerez votre profil et votre organisation.
        </p>
      </div>

      {/* Organization */}
      <section className="rounded-2xl border border-slate-200 bg-white overflow-hidden mb-6 transition-all duration-200 hover:shadow-[0_4px_16px_-4px_rgba(37,99,235,0.06)]">
        <div className="flex items-center gap-3 px-4 sm:px-6 py-4 sm:py-5 border-b border-slate-100 bg-slate-50/50">
          <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-gradient-to-br from-brand-100 to-indigo-100">
            <Building2 className="h-5 w-5 text-brand-600" />
          </div>
          <div>
            <h2 className="text-base font-semibold text-slate-900">
              Organisation
            </h2>
            <p className="text-xs text-slate-400">
              Informations de votre entreprise
            </p>
          </div>
        </div>
        <div className="p-4 sm:p-6">
          <div className="flex items-center gap-3">
            <div className="flex h-11 w-11 sm:h-12 sm:w-12 shrink-0 items-center justify-center rounded-xl bg-brand-50 text-brand-600">
              <Building2 className="h-5 w-5 sm:h-6 sm:w-6" />
            </div>
            <div className="min-w-0">
              <p className="text-sm font-semibold text-slate-900 truncate">
                {user?.organization_name || "—"}
              </p>
              <p className="text-xs text-slate-400 mt-0.5">
                Nom de l&apos;organisation
              </p>
            </div>
          </div>
        </div>
      </section>

      {/* Profile */}
      <section className="rounded-2xl border border-slate-200 bg-white overflow-hidden transition-all duration-200 hover:shadow-[0_4px_16px_-4px_rgba(37,99,235,0.06)]">
        <div className="flex items-center gap-3 px-4 sm:px-6 py-4 sm:py-5 border-b border-slate-100 bg-slate-50/50">
          <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-gradient-to-br from-brand-100 to-indigo-100">
            <Users className="h-5 w-5 text-brand-600" />
          </div>
          <div>
            <h2 className="text-base font-semibold text-slate-900">Profil</h2>
            <p className="text-xs text-slate-400">
              Vos informations personnelles
            </p>
          </div>
        </div>
        <div className="p-4 sm:p-6 space-y-5">
          <ProfileField
            icon={User}
            label="Nom complet"
            value={user?.full_name || "—"}
          />
          <div className="h-px bg-slate-100" />
          <ProfileField
            icon={Mail}
            label="Email"
            value={user?.email || "—"}
          />
          <div className="h-px bg-slate-100" />
          <ProfileField
            icon={BadgeCheck}
            label="Role"
            value={user?.role || "—"}
            capitalize
          />
        </div>
      </section>
    </div>
  );
}

function ProfileField({
  icon: Icon,
  label,
  value,
  capitalize,
}: {
  icon: any;
  label: string;
  value: string;
  capitalize?: boolean;
}) {
  return (
    <div className="flex items-center gap-4">
      <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-slate-50 shrink-0">
        <Icon className="h-4 w-4 text-slate-400" />
      </div>
      <div className="min-w-0 flex-1">
        <p className="text-xs font-medium text-slate-400">{label}</p>
        <p className={`text-sm font-medium text-slate-900 break-words ${capitalize ? "capitalize" : ""}`}>
          {value}
        </p>
      </div>
    </div>
  );
}
