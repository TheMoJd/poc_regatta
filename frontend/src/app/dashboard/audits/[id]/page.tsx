"use client";

import { useEffect, useState } from "react";
import { useParams, useRouter } from "next/navigation";
import { useQuery } from "@tanstack/react-query";
import {
  getAuditProgress,
  getAuditReport,
  getAuditPdfUrl,
} from "@/lib/api";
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
} from "lucide-react";
import { cn } from "@/lib/utils";
import Link from "next/link";

type AuditStatus = "PENDING" | "PROCESSING" | "COMPLETED" | "FAILED";

export default function AuditPage() {
  const { id } = useParams<{ id: string }>();
  const router = useRouter();
  const [report, setReport] = useState<any>(null);

  // Polling progress
  const { data: progress } = useQuery({
    queryKey: ["audit-progress", id],
    queryFn: () => getAuditProgress(id),
    refetchInterval: (query) => {
      const status = query.state.data?.status;
      return status === "COMPLETED" || status === "FAILED" ? false : 2000;
    },
  });

  const status: AuditStatus = progress?.status || "PENDING";

  // Charger le rapport quand COMPLETED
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
      toast.error("PDF annoté non disponible");
    }
  };

  return (
    <div className="p-8 max-w-5xl mx-auto">
      {/* Back nav */}
      <Link
        href="/dashboard"
        className="inline-flex items-center gap-1.5 text-sm text-slate-500 hover:text-slate-700 mb-6 transition-colors"
      >
        <ArrowLeft className="h-4 w-4" />
        Retour au dashboard
      </Link>

      {/* Header */}
      <div className="flex items-start justify-between mb-8">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">
            Résultats de l&apos;audit
          </h1>
          <p className="mt-1 text-sm text-slate-500">
            {progress?.started_at && formatDate(progress.started_at)}
          </p>
        </div>
        {status === "COMPLETED" && (
          <button
            onClick={handleDownloadPdf}
            className="flex items-center gap-2 rounded-lg bg-brand-600 px-4 py-2 text-sm font-medium text-white hover:bg-brand-700 transition-colors"
          >
            <Download className="h-4 w-4" />
            PDF annoté
          </button>
        )}
      </div>

      {/* Progress state */}
      {(status === "PENDING" || status === "PROCESSING") && (
        <ProgressCard progress={progress} />
      )}

      {status === "FAILED" && (
        <div className="rounded-2xl border border-red-200 bg-red-50 p-6 text-center">
          <XCircle className="mx-auto h-10 w-10 text-red-400 mb-3" />
          <h3 className="font-semibold text-red-800">Audit échoué</h3>
          <p className="text-sm text-red-600 mt-1">
            {progress?.error_message || "Une erreur est survenue."}
          </p>
        </div>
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
      className="rounded-2xl border border-brand-100 bg-gradient-to-br from-brand-50 to-white p-8 text-center"
    >
      <div className="mx-auto mb-4 flex h-16 w-16 items-center justify-center rounded-2xl bg-brand-100">
        {isProcessing ? (
          <Zap className="h-8 w-8 text-brand-600 animate-pulse" />
        ) : (
          <Loader2 className="h-8 w-8 text-brand-600 animate-spin" />
        )}
      </div>

      <h3 className="text-lg font-semibold text-slate-900">
        {isProcessing ? "Analyse en cours..." : "Préparation de l'audit..."}
      </h3>
      <p className="mt-1 text-sm text-slate-500">
        {isProcessing && total > 0
          ? `Page ${current} sur ${total}`
          : "L'audit va démarrer dans quelques instants"}
      </p>

      {/* Progress bar */}
      <div className="mt-6 mx-auto max-w-md">
        <div className="h-2 overflow-hidden rounded-full bg-brand-100">
          <motion.div
            className="h-full rounded-full bg-gradient-to-r from-brand-500 to-brand-600"
            initial={{ width: 0 }}
            animate={{ width: `${pct}%` }}
            transition={{ duration: 0.5, ease: "easeOut" }}
          />
        </div>
        <p className="mt-2 text-xs text-slate-400">{pct}%</p>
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
      className="space-y-6"
    >
      {/* Summary metrics */}
      <div className="grid grid-cols-2 md:grid-cols-5 gap-3">
        <MetricCard label="Pages" value={summary.total_pages || 0} />
        <MetricCard
          label="Anomalies"
          value={totalAnomalies}
          variant={totalAnomalies > 0 ? "warning" : "success"}
        />
        <MetricCard
          label="Pages OK"
          value={summary.pages_clean || 0}
          variant="success"
        />
        <MetricCard
          label="Pages alertes"
          value={summary.pages_flagged || 0}
          variant={summary.pages_flagged > 0 ? "warning" : "default"}
        />
        <MetricCard
          label="Cross-slide"
          value={summary.cross_slide_anomalies || 0}
          variant={
            summary.cross_slide_anomalies > 0 ? "warning" : "default"
          }
        />
      </div>

      {/* Global banner */}
      {totalAnomalies === 0 ? (
        <div className="flex items-center gap-3 rounded-xl border border-emerald-200 bg-emerald-50 px-5 py-4">
          <CheckCircle2 className="h-5 w-5 text-emerald-500 shrink-0" />
          <p className="text-sm font-medium text-emerald-800">
            Aucune anomalie détectée — Document conforme
          </p>
        </div>
      ) : (
        <div className="flex items-center gap-3 rounded-xl border border-amber-200 bg-amber-50 px-5 py-4">
          <AlertTriangle className="h-5 w-5 text-amber-500 shrink-0" />
          <p className="text-sm font-medium text-amber-800">
            {totalAnomalies} anomalie{totalAnomalies > 1 ? "s" : ""} détectée
            {totalAnomalies > 1 ? "s" : ""}
          </p>
        </div>
      )}

      {/* Cross-slide section */}
      {crossSlide.length > 0 && (
        <div>
          <h3 className="text-sm font-semibold text-slate-900 mb-3 uppercase tracking-wider">
            Cohérence inter-pages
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
        <h3 className="text-sm font-semibold text-slate-900 mb-3 uppercase tracking-wider">
          Résultats par page
        </h3>
        <div className="space-y-2">
          {pages.map((page: any) => (
            <PageResultCard key={page.page_number} page={page} />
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
}: {
  label: string;
  value: number;
  variant?: "default" | "success" | "warning";
}) {
  return (
    <div
      className={cn(
        "rounded-xl border px-4 py-3",
        variant === "success" && "border-emerald-200 bg-emerald-50",
        variant === "warning" && "border-amber-200 bg-amber-50",
        variant === "default" && "border-slate-200 bg-white"
      )}
    >
      <p className="text-xs font-medium text-slate-500">{label}</p>
      <p
        className={cn(
          "text-2xl font-bold mt-0.5",
          variant === "success" && "text-emerald-700",
          variant === "warning" && "text-amber-700",
          variant === "default" && "text-slate-900"
        )}
      >
        {value}
      </p>
    </div>
  );
}

function AnomalyCard({ anomaly }: { anomaly: any }) {
  const isCritical = anomaly.severity === "CRITICAL";
  return (
    <div
      className={cn(
        "rounded-xl border px-5 py-4",
        isCritical
          ? "border-red-200 bg-red-50"
          : "border-amber-200 bg-amber-50"
      )}
    >
      <div className="flex items-start gap-3">
        {isCritical ? (
          <XCircle className="h-5 w-5 text-red-500 shrink-0 mt-0.5" />
        ) : (
          <Info className="h-5 w-5 text-amber-500 shrink-0 mt-0.5" />
        )}
        <div>
          <span
            className={cn(
              "text-xs font-semibold uppercase tracking-wider",
              isCritical ? "text-red-600" : "text-amber-600"
            )}
          >
            {isCritical ? "Erreur" : "À vérifier"}
          </span>
          <p
            className={cn(
              "text-sm mt-0.5",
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

function PageResultCard({ page }: { page: any }) {
  const [open, setOpen] = useState(page.status === "FLAGGED");
  const anomalies = page.anomalies?.filter(
    (a: any) => a.severity !== "SYSTEM_ERROR"
  ) || [];
  const statusConfig = {
    CLEAN: {
      icon: CheckCircle2,
      color: "text-emerald-500",
      bg: "bg-emerald-50",
      label: "OK",
    },
    FLAGGED: {
      icon: AlertTriangle,
      color: "text-amber-500",
      bg: "bg-amber-50",
      label: `${anomalies.length} anomalie${anomalies.length > 1 ? "s" : ""}`,
    },
    UNREADABLE: {
      icon: XCircle,
      color: "text-red-500",
      bg: "bg-red-50",
      label: "Illisible",
    },
  };
  const config = statusConfig[page.status as keyof typeof statusConfig] || statusConfig.CLEAN;
  const Icon = config.icon;

  return (
    <div className="rounded-xl border border-slate-200 bg-white overflow-hidden">
      <button
        onClick={() => setOpen(!open)}
        className="flex w-full items-center gap-3 px-5 py-3.5 text-left hover:bg-slate-50 transition-colors"
      >
        <Icon className={cn("h-5 w-5 shrink-0", config.color)} />
        <span className="text-sm font-medium text-slate-900 flex-1">
          Page {page.page_number}
        </span>
        <span
          className={cn(
            "rounded-full px-2.5 py-0.5 text-xs font-medium",
            config.bg,
            config.color
          )}
        >
          {config.label}
        </span>
        {anomalies.length > 0 &&
          (open ? (
            <ChevronDown className="h-4 w-4 text-slate-400" />
          ) : (
            <ChevronRight className="h-4 w-4 text-slate-400" />
          ))}
      </button>
      {open && anomalies.length > 0 && (
        <div className="border-t border-slate-100 px-5 py-3 space-y-2">
          {anomalies.map((a: any, i: number) => (
            <AnomalyCard key={i} anomaly={a} />
          ))}
        </div>
      )}
    </div>
  );
}
