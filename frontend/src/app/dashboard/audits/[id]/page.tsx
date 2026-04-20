"use client";

import { useEffect, useState } from "react";
import { useParams } from "next/navigation";
import { useQuery } from "@tanstack/react-query";
import { getAuditProgress, getAuditReport, getAuditPdfUrl } from "@/lib/api";
import { formatDate } from "@/lib/utils";
import { toast } from "sonner";
import { motion } from "framer-motion";
import {
  ArrowLeft,
  Download,
  FileCheck,
  AlertTriangle,
  XCircle,
  CheckCircle2,
  Loader2,
  Info,
  ChevronDown,
  ChevronRight,
  Zap,
  Shield,
  TrendingUp,
  FileText,
} from "lucide-react";
import { cn } from "@/lib/utils";
import Link from "next/link";

type AuditStatus = "PENDING" | "PROCESSING" | "COMPLETED" | "FAILED";

export default function AuditPage() {
  const { id } = useParams<{ id: string }>();
  const [report, setReport] = useState<any>(null);

  const { data: progress } = useQuery({
    queryKey: ["audit-progress", id],
    queryFn: () => getAuditProgress(id),
    refetchInterval: (query) => {
      const status = query.state.data?.status;
      return status === "COMPLETED" || status === "FAILED" ? false : 2000;
    },
  });

  const status: AuditStatus = progress?.status || "PENDING";

  useEffect(() => {
    if (status === "COMPLETED" && !report) {
      getAuditReport(id).then((data) => setReport(data.report));
    }
  }, [status, id, report]);

  const handleDownloadPdf = async () => {
    try {
      const { url } = await getAuditPdfUrl(id);
      window.open(url, "_blank");
    } catch {
      toast.error("PDF annote non disponible");
    }
  };

  return (
    <div className="p-4 sm:p-6 lg:p-8 max-w-5xl mx-auto">
      {/* Back nav */}
      <Link
        href="/dashboard"
        className="inline-flex items-center gap-1.5 text-sm text-slate-400 hover:text-slate-700 mb-4 sm:mb-6 transition-colors group"
      >
        <ArrowLeft className="h-4 w-4 transition-transform group-hover:-translate-x-0.5" />
        Retour au dashboard
      </Link>

      {/* Header — stacks vertically on mobile */}
      <div className="flex flex-col sm:flex-row sm:items-start sm:justify-between gap-3 mb-6 sm:mb-8">
        <div>
          <h1 className="text-xl sm:text-2xl font-bold text-slate-900">
            Resultats de l&apos;audit
          </h1>
          <p className="mt-1 text-xs sm:text-sm text-slate-400">
            {progress?.started_at && formatDate(progress.started_at)}
          </p>
        </div>
        {status === "COMPLETED" && (
          <button
            onClick={handleDownloadPdf}
            className="flex w-full sm:w-auto items-center justify-center gap-2 rounded-xl bg-gradient-to-r from-brand-600 to-indigo-600 px-5 py-2.5 text-sm font-semibold text-white hover:from-brand-700 hover:to-indigo-700 transition-all shadow-md hover:shadow-glow active:scale-[0.98]"
          >
            <Download className="h-4 w-4" />
            PDF annote
          </button>
        )}
      </div>

      {/* Progress state */}
      {(status === "PENDING" || status === "PROCESSING") && (
        <ProgressCard progress={progress} />
      )}

      {status === "FAILED" && (
        <motion.div
          initial={{ opacity: 0, y: 10 }}
          animate={{ opacity: 1, y: 0 }}
          className="rounded-2xl border border-red-200 bg-gradient-to-br from-red-50 to-orange-50/30 p-6 sm:p-8 text-center"
        >
          <div className="mx-auto mb-4 flex h-14 w-14 items-center justify-center rounded-2xl bg-red-100">
            <XCircle className="h-7 w-7 text-red-500" />
          </div>
          <h3 className="text-lg font-semibold text-red-800">Audit echoue</h3>
          <p className="text-sm text-red-600 mt-2 max-w-md mx-auto">
            {progress?.error_message || "Une erreur est survenue."}
          </p>
        </motion.div>
      )}

      {/* Results */}
      {status === "COMPLETED" && report && <AuditResults report={report} />}
    </div>
  );
}

// ── Progress Card ──

function ProgressCard({ progress }: { progress: any }) {
  const pct = progress?.progress || 0;
  const current = progress?.current_page || 0;
  const total = progress?.total_pages || 0;
  const isProcessing = progress?.status === "PROCESSING";

  return (
    <motion.div
      initial={{ opacity: 0, y: 10 }}
      animate={{ opacity: 1, y: 0 }}
      className="rounded-2xl border border-brand-100 bg-gradient-to-br from-brand-50 via-white to-indigo-50/30 p-6 sm:p-10 text-center relative overflow-hidden"
    >
      {/* Background decoration */}
      <div className="absolute top-0 right-0 w-64 h-64 bg-gradient-to-bl from-brand-100/30 to-transparent rounded-full -translate-y-1/2 translate-x-1/2 pointer-events-none" />
      <div className="absolute bottom-0 left-0 w-48 h-48 bg-gradient-to-tr from-indigo-100/30 to-transparent rounded-full translate-y-1/2 -translate-x-1/2 pointer-events-none" />

      <div className="relative z-10">
        <div className="mx-auto mb-4 sm:mb-5 flex h-16 w-16 sm:h-20 sm:w-20 items-center justify-center rounded-3xl bg-gradient-to-br from-brand-100 to-indigo-100 shadow-sm">
          {isProcessing ? (
            <Zap className="h-8 w-8 sm:h-9 sm:w-9 text-brand-600 animate-pulse" />
          ) : (
            <Loader2 className="h-8 w-8 sm:h-9 sm:w-9 text-brand-600 animate-spin" />
          )}
        </div>

        <h3 className="text-lg sm:text-xl font-bold text-slate-900">
          {isProcessing ? "Analyse en cours..." : "Preparation de l'audit..."}
        </h3>
        <p className="mt-2 text-sm text-slate-500 px-2">
          {isProcessing && total > 0
            ? `Page ${current} sur ${total}`
            : "L'audit va demarrer dans quelques instants"}
        </p>

        {/* Progress bar */}
        <div className="mt-8 mx-auto max-w-sm">
          <div className="h-2.5 overflow-hidden rounded-full bg-brand-100">
            <motion.div
              className="h-full rounded-full bg-gradient-to-r from-brand-500 via-brand-600 to-indigo-500"
              initial={{ width: 0 }}
              animate={{ width: `${pct}%` }}
              transition={{ duration: 0.5, ease: "easeOut" }}
            />
          </div>
          <div className="flex items-center justify-between mt-3">
            <p className="text-xs text-slate-400">Progression</p>
            <p className="text-sm font-bold text-brand-600 tabular-nums">{pct}%</p>
          </div>
        </div>
      </div>
    </motion.div>
  );
}

// ── Audit Results ──

function AuditResults({ report }: { report: any }) {
  const summary = report.summary || {};
  const pages = report.pages || [];
  const crossSlide = report.cross_slide_anomalies || [];
  const totalAnomalies = summary.total_anomalies || 0;

  return (
    <motion.div
      initial={{ opacity: 0 }}
      animate={{ opacity: 1 }}
      transition={{ delay: 0.1 }}
      className="space-y-6"
    >
      {/* Summary metrics */}
      <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-5 gap-2.5 sm:gap-3">
        <MetricCard
          label="Pages analysees"
          value={summary.total_pages || 0}
          icon={FileText}
        />
        <MetricCard
          label="Anomalies"
          value={totalAnomalies}
          variant={totalAnomalies > 0 ? "warning" : "success"}
          icon={AlertTriangle}
        />
        <MetricCard
          label="Pages OK"
          value={summary.pages_clean || 0}
          variant="success"
          icon={CheckCircle2}
        />
        <MetricCard
          label="Pages alertes"
          value={summary.pages_flagged || 0}
          variant={summary.pages_flagged > 0 ? "warning" : "default"}
          icon={Shield}
        />
        <MetricCard
          label="Cross-slide"
          value={summary.cross_slide_anomalies || 0}
          variant={summary.cross_slide_anomalies > 0 ? "warning" : "default"}
          icon={TrendingUp}
        />
      </div>

      {/* Global banner */}
      {totalAnomalies === 0 ? (
        <motion.div
          initial={{ opacity: 0, y: 5 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ delay: 0.2 }}
          className="flex items-center gap-3 rounded-2xl border border-emerald-200 bg-gradient-to-r from-emerald-50 to-green-50/50 px-4 sm:px-6 py-4 sm:py-5"
        >
          <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-emerald-100">
            <CheckCircle2 className="h-5 w-5 text-emerald-600" />
          </div>
          <div>
            <p className="text-sm font-semibold text-emerald-800">
              Aucune anomalie detectee
            </p>
            <p className="text-xs text-emerald-600 mt-0.5">
              Document conforme — toutes les verifications ont ete passees avec
              succes
            </p>
          </div>
        </motion.div>
      ) : (
        <motion.div
          initial={{ opacity: 0, y: 5 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ delay: 0.2 }}
          className="flex items-center gap-3 rounded-2xl border border-amber-200 bg-gradient-to-r from-amber-50 to-orange-50/50 px-4 sm:px-6 py-4 sm:py-5"
        >
          <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-amber-100">
            <AlertTriangle className="h-5 w-5 text-amber-600" />
          </div>
          <div>
            <p className="text-sm font-semibold text-amber-800">
              {totalAnomalies} anomalie{totalAnomalies > 1 ? "s" : ""} detectee
              {totalAnomalies > 1 ? "s" : ""}
            </p>
            <p className="text-xs text-amber-600 mt-0.5">
              Verifiez les elements signales dans le rapport ci-dessous
            </p>
          </div>
        </motion.div>
      )}

      {/* Cross-slide section */}
      {crossSlide.length > 0 && (
        <div>
          <h3 className="text-sm font-semibold text-slate-900 mb-3 uppercase tracking-wider flex items-center gap-2">
            <TrendingUp className="h-4 w-4 text-slate-400" />
            Coherence inter-pages
          </h3>
          <div className="space-y-2">
            {crossSlide.map((a: any, i: number) => (
              <AnomalyCard key={i} anomaly={a} />
            ))}
          </div>
        </div>
      )}

      {/* Page-by-page results */}
      <div>
        <h3 className="text-sm font-semibold text-slate-900 mb-3 uppercase tracking-wider flex items-center gap-2">
          <FileText className="h-4 w-4 text-slate-400" />
          Resultats par page
        </h3>
        <div className="space-y-2">
          {pages.map((page: any, i: number) => (
            <PageResultCard key={page.page_number} page={page} index={i} />
          ))}
        </div>
      </div>
    </motion.div>
  );
}

// ── Components ──

function MetricCard({
  label,
  value,
  variant = "default",
  icon: Icon,
}: {
  label: string;
  value: number;
  variant?: "default" | "success" | "warning";
  icon: any;
}) {
  return (
    <motion.div
      initial={{ opacity: 0, y: 10 }}
      animate={{ opacity: 1, y: 0 }}
      className={cn(
        "rounded-2xl border border-t-2 p-3 sm:p-4 transition-all duration-200 hover:-translate-y-0.5",
        variant === "success" &&
          "border-emerald-100 border-t-emerald-500 bg-white hover:shadow-[0_4px_20px_-4px_rgba(16,185,129,0.12)]",
        variant === "warning" &&
          "border-amber-100 border-t-amber-500 bg-white hover:shadow-[0_4px_20px_-4px_rgba(245,158,11,0.12)]",
        variant === "default" &&
          "border-slate-100 border-t-slate-400 bg-white hover:shadow-[0_4px_20px_-4px_rgba(100,116,139,0.1)]"
      )}
    >
      <div className="flex items-center justify-between mb-1.5 sm:mb-2">
        <p className="text-[11px] sm:text-xs font-medium text-slate-500 truncate">
          {label}
        </p>
        <Icon
          className={cn(
            "h-3.5 w-3.5 sm:h-4 sm:w-4 shrink-0",
            variant === "success" && "text-emerald-400",
            variant === "warning" && "text-amber-400",
            variant === "default" && "text-slate-300"
          )}
        />
      </div>
      <p
        className={cn(
          "text-2xl sm:text-3xl font-bold tabular-nums",
          variant === "success" && "text-emerald-700",
          variant === "warning" && "text-amber-700",
          variant === "default" && "text-slate-900"
        )}
      >
        {value}
      </p>
    </motion.div>
  );
}

function AnomalyCard({ anomaly }: { anomaly: any }) {
  const isCritical = anomaly.severity === "CRITICAL";
  return (
    <div
      className={cn(
        "rounded-xl border px-4 sm:px-5 py-3 sm:py-4 transition-all",
        isCritical
          ? "border-red-200 bg-gradient-to-r from-red-50 to-rose-50/50"
          : "border-amber-200 bg-gradient-to-r from-amber-50 to-orange-50/50"
      )}
    >
      <div className="flex items-start gap-3">
        <div
          className={cn(
            "flex h-8 w-8 shrink-0 items-center justify-center rounded-lg mt-0.5",
            isCritical ? "bg-red-100" : "bg-amber-100"
          )}
        >
          {isCritical ? (
            <XCircle className="h-4 w-4 text-red-500" />
          ) : (
            <Info className="h-4 w-4 text-amber-500" />
          )}
        </div>
        <div>
          <span
            className={cn(
              "text-xs font-bold uppercase tracking-wider",
              isCritical ? "text-red-600" : "text-amber-600"
            )}
          >
            {isCritical ? "Erreur critique" : "A verifier"}
          </span>
          <p
            className={cn(
              "text-sm mt-1 leading-relaxed",
              isCritical ? "text-red-800" : "text-amber-800"
            )}
          >
            {anomaly.description}
          </p>
        </div>
      </div>
    </div>
  );
}

function PageResultCard({ page, index }: { page: any; index: number }) {
  const [open, setOpen] = useState(page.status === "FLAGGED");
  const anomalies =
    page.anomalies?.filter((a: any) => a.severity !== "SYSTEM_ERROR") || [];
  const statusConfig = {
    CLEAN: {
      icon: CheckCircle2,
      color: "text-emerald-500",
      bg: "bg-emerald-50",
      badgeBg: "bg-emerald-100",
      label: "OK",
    },
    FLAGGED: {
      icon: AlertTriangle,
      color: "text-amber-500",
      bg: "bg-amber-50",
      badgeBg: "bg-amber-100",
      label: `${anomalies.length} anomalie${anomalies.length > 1 ? "s" : ""}`,
    },
    UNREADABLE: {
      icon: XCircle,
      color: "text-red-500",
      bg: "bg-red-50",
      badgeBg: "bg-red-100",
      label: "Illisible",
    },
  };
  const config =
    statusConfig[page.status as keyof typeof statusConfig] ||
    statusConfig.CLEAN;
  const Icon = config.icon;

  return (
    <motion.div
      initial={{ opacity: 0, y: 5 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ delay: index * 0.03 }}
      className="rounded-xl border border-slate-200 bg-white overflow-hidden transition-all duration-200 hover:shadow-[0_4px_16px_-4px_rgba(37,99,235,0.08)] active:scale-[0.995]"
    >
      <button
        onClick={() => setOpen(!open)}
        className="flex w-full items-center gap-3 px-4 sm:px-5 py-3 sm:py-4 text-left hover:bg-slate-50/50 transition-colors cursor-pointer"
      >
        <div
          className={cn(
            "flex h-8 w-8 items-center justify-center rounded-lg shrink-0",
            config.badgeBg
          )}
        >
          <Icon className={cn("h-4 w-4", config.color)} />
        </div>
        <span className="text-sm font-semibold text-slate-900 flex-1 min-w-0 truncate">
          Page {page.page_number}
        </span>
        <span
          className={cn(
            "rounded-full px-2.5 sm:px-3 py-1 text-xs font-medium shrink-0",
            config.bg,
            config.color
          )}
        >
          {config.label}
        </span>
        {anomalies.length > 0 && (
          <div className="text-slate-400 transition-transform duration-200">
            {open ? (
              <ChevronDown className="h-4 w-4" />
            ) : (
              <ChevronRight className="h-4 w-4" />
            )}
          </div>
        )}
      </button>
      {open && anomalies.length > 0 && (
        <motion.div
          initial={{ opacity: 0, height: 0 }}
          animate={{ opacity: 1, height: "auto" }}
          className="border-t border-slate-100 px-4 sm:px-5 py-3 sm:py-4 space-y-2 bg-slate-50/30"
        >
          {anomalies.map((a: any, i: number) => (
            <AnomalyCard key={i} anomaly={a} />
          ))}
        </motion.div>
      )}
    </motion.div>
  );
}
