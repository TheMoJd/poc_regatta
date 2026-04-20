"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import Link from "next/link";
import { register, login } from "@/lib/api";
import { toast } from "sonner";
import {
  Shield,
  ArrowRight,
  Loader2,
  Eye,
  EyeOff,
  Lock,
  Mail,
  User,
  Building2,
  Zap,
  CheckCircle2,
} from "lucide-react";

export default function RegisterPage() {
  const router = useRouter();
  const [form, setForm] = useState({
    full_name: "",
    email: "",
    password: "",
    organization_name: "",
  });
  const [showPassword, setShowPassword] = useState(false);
  const [loading, setLoading] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoading(true);
    try {
      await register(form);
      await login(form.email, form.password);
      toast.success("Compte cree avec succes");
      router.push("/dashboard");
    } catch (err: any) {
      toast.error(
        err.response?.data?.detail || "Erreur lors de l'inscription"
      );
    } finally {
      setLoading(false);
    }
  };

  const update =
    (field: string) => (e: React.ChangeEvent<HTMLInputElement>) =>
      setForm({ ...form, [field]: e.target.value });

  return (
    <div className="flex min-h-screen">
      {/* Left panel — animated gradient */}
      <div className="hidden lg:flex lg:w-1/2 relative auth-gradient text-white">
        <div className="auth-shapes">
          <div className="shape shape-1" />
          <div className="shape shape-2" />
          <div className="shape shape-3" />
        </div>

        <div className="relative z-10 flex flex-col justify-between p-12 w-full">
          {/* Logo */}
          <div className="flex items-center gap-3">
            <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-white/10 backdrop-blur-sm border border-white/10">
              <Shield className="h-5 w-5" />
            </div>
            <span className="text-xl font-bold tracking-tight">Redline AI</span>
          </div>

          {/* Hero content */}
          <div className="max-w-lg">
            <h1 className="text-5xl font-extrabold leading-[1.1] tracking-tight">
              Demarrez votre
              <br />
              <span className="bg-gradient-to-r from-blue-200 via-blue-100 to-violet-200 bg-clip-text text-transparent">
                audit en 2 minutes
              </span>
            </h1>
            <p className="mt-5 text-lg text-blue-200/80 leading-relaxed max-w-md">
              Creez votre espace, uploadez vos documents financiers et laissez
              l&apos;IA analyser vos donnees.
            </p>

            {/* Stats cards */}
            <div className="mt-10 grid grid-cols-3 gap-4">
              {[
                { value: "3", label: "Agents IA", sub: "en parallele" },
                { value: "<60s", label: "Par audit", sub: "temps moyen" },
                { value: "99.2%", label: "Precision", sub: "taux detecte" },
              ].map((stat) => (
                <div
                  key={stat.label}
                  className="rounded-xl bg-white/[0.07] backdrop-blur-sm border border-white/10 p-4"
                >
                  <div className="text-2xl font-bold text-white">
                    {stat.value}
                  </div>
                  <div className="text-sm text-blue-200 mt-0.5">
                    {stat.label}
                  </div>
                  <div className="text-xs text-blue-400/60 mt-0.5">
                    {stat.sub}
                  </div>
                </div>
              ))}
            </div>

            {/* Feature list */}
            <div className="mt-8 space-y-3">
              {[
                "Detection automatique des erreurs de calcul",
                "Analyse semantique des incoherences",
                "Verification inter-pages des donnees",
              ].map((feature) => (
                <div
                  key={feature}
                  className="flex items-center gap-2.5 text-sm text-blue-200/80"
                >
                  <CheckCircle2 className="h-4 w-4 text-blue-300 shrink-0" />
                  {feature}
                </div>
              ))}
            </div>
          </div>

          {/* Footer */}
          <p className="text-sm text-blue-400/60">
            &copy; {new Date().getFullYear()} Redline AI. Tous droits reserves.
          </p>
        </div>
      </div>

      {/* Right panel — form */}
      <div className="flex w-full lg:w-1/2 items-center justify-center p-4 sm:p-6 lg:p-8 bg-slate-50/50 dot-pattern">
        <div className="w-full max-w-[420px] animate-fade-in py-6 sm:py-0">
          {/* Mobile logo */}
          <div className="lg:hidden flex items-center gap-3 mb-6 sm:mb-10">
            <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-gradient-to-br from-brand-600 to-indigo-600 text-white shadow-glow">
              <Shield className="h-5 w-5" />
            </div>
            <span className="text-xl font-bold text-slate-900">Redline AI</span>
          </div>

          {/* Card */}
          <div className="rounded-2xl bg-white border border-slate-200/80 shadow-soft p-6 sm:p-8">
            <h2 className="text-2xl font-bold text-slate-900">
              Creer un compte
            </h2>
            <p className="mt-2 text-sm text-slate-500">
              Commencez votre essai gratuit en quelques secondes.
            </p>

            <form onSubmit={handleSubmit} className="mt-8 space-y-4">
              {/* Full name */}
              <div>
                <label className="block text-sm font-medium text-slate-700 mb-1.5">
                  Nom complet
                </label>
                <div className="relative">
                  <User className="absolute left-3.5 top-1/2 -translate-y-1/2 h-4 w-4 text-slate-400" />
                  <input
                    type="text"
                    value={form.full_name}
                    onChange={update("full_name")}
                    required
                    className="w-full rounded-xl border border-slate-200 bg-slate-50/50 pl-10 pr-4 py-3 text-sm text-slate-900 placeholder-slate-400 outline-none transition-all focus:border-brand-500 focus:ring-2 focus:ring-brand-500/20 focus:bg-white"
                    placeholder="Jean Dupont"
                  />
                </div>
              </div>

              {/* Email */}
              <div>
                <label className="block text-sm font-medium text-slate-700 mb-1.5">
                  Email professionnel
                </label>
                <div className="relative">
                  <Mail className="absolute left-3.5 top-1/2 -translate-y-1/2 h-4 w-4 text-slate-400" />
                  <input
                    type="email"
                    value={form.email}
                    onChange={update("email")}
                    required
                    className="w-full rounded-xl border border-slate-200 bg-slate-50/50 pl-10 pr-4 py-3 text-sm text-slate-900 placeholder-slate-400 outline-none transition-all focus:border-brand-500 focus:ring-2 focus:ring-brand-500/20 focus:bg-white"
                    placeholder="vous@entreprise.com"
                  />
                </div>
              </div>

              {/* Password */}
              <div>
                <label className="block text-sm font-medium text-slate-700 mb-1.5">
                  Mot de passe
                </label>
                <div className="relative">
                  <Lock className="absolute left-3.5 top-1/2 -translate-y-1/2 h-4 w-4 text-slate-400" />
                  <input
                    type={showPassword ? "text" : "password"}
                    value={form.password}
                    onChange={update("password")}
                    required
                    className="w-full rounded-xl border border-slate-200 bg-slate-50/50 pl-10 pr-11 py-3 text-sm text-slate-900 placeholder-slate-400 outline-none transition-all focus:border-brand-500 focus:ring-2 focus:ring-brand-500/20 focus:bg-white"
                    placeholder="••••••••"
                  />
                  <button
                    type="button"
                    onClick={() => setShowPassword(!showPassword)}
                    className="absolute right-3.5 top-1/2 -translate-y-1/2 text-slate-400 hover:text-slate-600 transition-colors"
                    tabIndex={-1}
                  >
                    {showPassword ? (
                      <EyeOff className="h-4 w-4" />
                    ) : (
                      <Eye className="h-4 w-4" />
                    )}
                  </button>
                </div>
              </div>

              {/* Organization */}
              <div>
                <label className="block text-sm font-medium text-slate-700 mb-1.5">
                  Nom de l&apos;organisation
                </label>
                <div className="relative">
                  <Building2 className="absolute left-3.5 top-1/2 -translate-y-1/2 h-4 w-4 text-slate-400" />
                  <input
                    type="text"
                    value={form.organization_name}
                    onChange={update("organization_name")}
                    required
                    className="w-full rounded-xl border border-slate-200 bg-slate-50/50 pl-10 pr-4 py-3 text-sm text-slate-900 placeholder-slate-400 outline-none transition-all focus:border-brand-500 focus:ring-2 focus:ring-brand-500/20 focus:bg-white"
                    placeholder="Votre entreprise"
                  />
                </div>
              </div>

              {/* Submit */}
              <button
                type="submit"
                disabled={loading}
                className="flex w-full items-center justify-center gap-2 rounded-xl bg-gradient-to-r from-brand-600 to-indigo-600 px-4 py-3 text-sm font-semibold text-white transition-all hover:from-brand-700 hover:to-indigo-700 focus:ring-2 focus:ring-brand-500/20 disabled:opacity-50 shadow-md hover:shadow-glow active:scale-[0.98]"
              >
                {loading ? (
                  <Loader2 className="h-4 w-4 animate-spin" />
                ) : (
                  <>
                    Creer mon compte
                    <ArrowRight className="h-4 w-4" />
                  </>
                )}
              </button>
            </form>
          </div>

          <p className="mt-6 text-center text-sm text-slate-500">
            Deja un compte ?{" "}
            <Link
              href="/login"
              className="font-semibold text-brand-600 hover:text-brand-700 transition-colors"
            >
              Se connecter
            </Link>
          </p>
        </div>
      </div>
    </div>
  );
}
