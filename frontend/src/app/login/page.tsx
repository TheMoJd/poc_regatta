"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import Link from "next/link";
import { login } from "@/lib/api";
import { toast } from "sonner";
import {
  Shield,
  ArrowRight,
  Loader2,
  Eye,
  EyeOff,
  Lock,
  Mail,
  ShieldCheck,
  Zap,
  BarChart3,
} from "lucide-react";

export default function LoginPage() {
  const router = useRouter();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [loading, setLoading] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoading(true);
    try {
      await login(email, password);
      router.push("/dashboard");
    } catch (err: any) {
      toast.error(
        err.response?.data?.detail || "Email ou mot de passe incorrect"
      );
    } finally {
      setLoading(false);
    }
  };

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
            <div className="inline-flex items-center gap-2 rounded-full bg-white/10 backdrop-blur-sm border border-white/10 px-4 py-1.5 text-sm text-blue-200 mb-6">
              <Zap className="h-3.5 w-3.5" />
              Audit IA de nouvelle generation
            </div>
            <h1 className="text-5xl font-extrabold leading-[1.1] tracking-tight">
              Audit financier
              <br />
              <span className="bg-gradient-to-r from-blue-200 via-blue-100 to-violet-200 bg-clip-text text-transparent">
                automatise par IA
              </span>
            </h1>
            <p className="mt-5 text-lg text-blue-200/80 leading-relaxed max-w-md">
              Detectez les erreurs de calcul, les incoherences semantiques et les
              anomalies inter-pages en quelques secondes.
            </p>

            {/* Trust indicators */}
            <div className="mt-10 flex items-center gap-6">
              {[
                { icon: ShieldCheck, text: "Donnees chiffrees" },
                { icon: Zap, text: "Resultats en <60s" },
                { icon: BarChart3, text: "3 agents IA" },
              ].map((item) => (
                <div
                  key={item.text}
                  className="flex items-center gap-2 text-sm text-blue-300/80"
                >
                  <item.icon className="h-4 w-4 text-blue-300" />
                  {item.text}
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
        <div className="w-full max-w-[420px] animate-fade-in">
          {/* Mobile logo */}
          <div className="lg:hidden flex items-center gap-3 mb-6 sm:mb-10">
            <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-gradient-to-br from-brand-600 to-indigo-600 text-white shadow-glow">
              <Shield className="h-5 w-5" />
            </div>
            <span className="text-xl font-bold text-slate-900">Redline AI</span>
          </div>

          {/* Card */}
          <div className="rounded-2xl bg-white border border-slate-200/80 shadow-soft p-6 sm:p-8">
            <h2 className="text-2xl font-bold text-slate-900">Connexion</h2>
            <p className="mt-2 text-sm text-slate-500">
              Connectez-vous pour acceder a votre espace d&apos;audit.
            </p>

            <form onSubmit={handleSubmit} className="mt-8 space-y-5">
              {/* Email */}
              <div>
                <label className="block text-sm font-medium text-slate-700 mb-1.5">
                  Email
                </label>
                <div className="relative">
                  <Mail className="absolute left-3.5 top-1/2 -translate-y-1/2 h-4 w-4 text-slate-400" />
                  <input
                    type="email"
                    value={email}
                    onChange={(e) => setEmail(e.target.value)}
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
                    value={password}
                    onChange={(e) => setPassword(e.target.value)}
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
                    Se connecter
                    <ArrowRight className="h-4 w-4" />
                  </>
                )}
              </button>
            </form>
          </div>

          <p className="mt-6 text-center text-sm text-slate-500">
            Pas encore de compte ?{" "}
            <Link
              href="/register"
              className="font-semibold text-brand-600 hover:text-brand-700 transition-colors"
            >
              Creer un compte
            </Link>
          </p>
        </div>
      </div>
    </div>
  );
}
