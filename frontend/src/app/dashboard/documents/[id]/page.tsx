"use client";

import { useParams } from "next/navigation";
import { useQuery } from "@tanstack/react-query";
import {
  getDocument,
  getDocumentDownloadUrl,
  startAudit,
  getAudits,
} from "@/lib/api";
import { formatBytes, formatDate } from "@/lib/utils";
import { toast } from "sonner";
import { useRouter } from "next/navigation";
import Link from "next/link";
import {
  ArrowLeft,
  Download,
  Play,
  FileText,
  Clock,
  CheckCircle2,
  AlertTriangle,
  XCircle,
  Loader2,
  ChevronRight,
} from "lucide-react";
import { cn } from "@/lib/utils";
import { useState } from "react";

export default function DocumentDetailPage() {
  const { id } = useParams<{ id: string }>();
  const router = useRouter();
  const [launching, setLaunching] = useState(false);

  const { data: doc, isLoading } = useQuery({
    queryKey: ["document", id],
    queryFn: () => getDocument(id),
  });

  const { data: auditsData } = useQuery({
    queryKey: ["audits"],
    queryFn: () => getAudits(),
  });

  const documentAudits =
    auditsData?.audits?.filter((a: any) => a.document_id === id) || [];

  const handleDownload = async () => {
    try {
      const { url } = await getDocumentDownloadUrl(id);
      window.open(url, "_blank");
    } catch {
      toast.error("Erreur lors du telechargement");
    }
  };

  const handleStartAudit = async () => {
    setLaunching(true);
    try {
      const audit = await startAudit(id);
      toast.success("Audit lance");
      router.push(`/dashboard/audits/${audit.audit_id}`);
    } catch (err: any) {
      toast.error(err.response?.data?.detail || "Erreur");
      setLaunching(false);
    }
  };

  if (isLoading) {
    return (
      <div className="p-4 sm:p-6 lg:p-8 max-w-4xl mx-auto">
        <div className="h-5 w-32 rounded-lg bg-slate-100 animate-pulse mb-6" />
        <div className="flex items-start gap-4 mb-8">
          <div className="h-14 w-14 rounded-xl bg-slate-100 animate-pulse" />
          <div className="space-y-2 flex-1">
            <div className="h-6 w-64 rounded-lg bg-slate-100 animate-pulse" />
            <div className="h-4 w-48 rounded-lg bg-slate-100 animate-pulse" />
          </div>
        </div>
        <div className="h-48 w-full rounded-2xl bg-slate-100 animate-pulse" />
      </div>
    );
  }

  if (!doc) {
    return (
      <div className="p-4 sm:p-6 lg:p-8 text-center">
        <div className="flex flex-col items-center gap-3 py-20">
          <div className="flex h-14 w-14 items-center justify-center rounded-2xl bg-slate-100">
            <FileText className="h-6 w-6 text-slate-400" />
          </div>
          <p className="text-sm font-medium text-slate-500">
            Document introuvable
          </p>
          <Link
            href="/dashboard"
            className="text-sm text-brand-600 hover:text-brand-700 font-medium"
          >
            Retour au dashboard
          </Link>
        </div>
      </div>
    );
  }

  return (
    <div className="p-4 sm:p-6 lg:p-8 max-w-4xl mx-auto">
      <Link
        href="/dashboard"
        className="inline-flex items-center gap-1.5 text-sm text-slate-400 hover:text-slate-700 mb-4 sm:mb-6 transition-colors group"
      >
        <ArrowLeft className="h-4 w-4 transition-transform group-hover:-translate-x-0.5" />
        Retour au dashboard
      </Link>

      {/* Document header — stack vertical on mobile */}
      <div className="flex flex-col lg:flex-row lg:items-start lg:justify-between gap-4 mb-6 sm:mb-8">
        <div className="flex items-start gap-3 sm:gap-4 min-w-0">
          <div className="flex h-12 w-12 sm:h-14 sm:w-14 shrink-0 items-center justify-center rounded-2xl bg-gradient-to-br from-red-50 to-orange-50 text-red-500 border border-red-100/50">
            <FileText className="h-6 w-6 sm:h-7 sm:w-7" />
          </div>
          <div className="min-w-0 flex-1">
            <h1 className="text-lg sm:text-xl font-bold text-slate-900 break-words">
              {doc.filename}
            </h1>
            <div className="flex flex-wrap items-center gap-x-3 gap-y-1 mt-1.5 text-xs sm:text-sm text-slate-400">
              {doc.file_size && (
                <span className="font-medium text-slate-500">
                  {formatBytes(doc.file_size)}
                </span>
              )}
              {doc.page_count && (
                <span className="flex items-center gap-1">
                  <FileText className="h-3.5 w-3.5" />
                  {doc.page_count} pages
                </span>
              )}
              <span className="flex items-center gap-1">
                <Clock className="h-3.5 w-3.5" />
                {formatDate(doc.created_at)}
              </span>
            </div>
          </div>
        </div>
        <div className="flex flex-col sm:flex-row items-stretch sm:items-center gap-2 lg:shrink-0">
          <button
            onClick={handleDownload}
            className="flex items-center justify-center gap-2 rounded-xl border border-slate-200 px-4 py-2.5 text-sm font-medium text-slate-500 hover:bg-slate-50 hover:border-slate-300 hover:text-slate-700 transition-all duration-200 cursor-pointer active:scale-[0.98]"
          >
            <Download className="h-4 w-4" />
            Telecharger
          </button>
          <button
            onClick={handleStartAudit}
            disabled={launching}
            className="flex items-center justify-center gap-2 rounded-xl bg-gradient-to-r from-brand-600 to-indigo-600 px-5 py-2.5 text-sm font-semibold text-white hover:from-brand-700 hover:to-indigo-700 transition-all shadow-md hover:shadow-glow disabled:opacity-50 active:scale-[0.98]"
          >
            {launching ? (
              <Loader2 className="h-4 w-4 animate-spin" />
            ) : (
              <Play className="h-4 w-4" />
            )}
            Lancer un audit
          </button>
        </div>
      </div>

      {/* Audit history */}
      <div>
        <h2 className="text-sm font-semibold text-slate-900 mb-4 uppercase tracking-wider flex items-center gap-2">
          <Clock className="h-4 w-4 text-slate-400" />
          Historique des audits
        </h2>
        {documentAudits.length === 0 ? (
          <div className="rounded-2xl border border-dashed border-slate-200 bg-white py-14 text-center">
            <div className="flex h-12 w-12 items-center justify-center rounded-2xl bg-slate-100 mx-auto mb-3">
              <FileText className="h-5 w-5 text-slate-400" />
            </div>
            <p className="text-sm font-medium text-slate-500">
              Aucun audit lance sur ce document
            </p>
            <p className="text-xs text-slate-400 mt-1">
              Cliquez sur &quot;Lancer un audit&quot; pour commencer
            </p>
          </div>
        ) : (
          <div className="space-y-2">
            {documentAudits.map((audit: any, i: number) => (
              <AuditHistoryRow key={audit.id} audit={audit} index={i} />
            ))}
          </div>
        )}
      </div>
    </div>
  );
}

function AuditHistoryRow({ audit, index }: { audit: any; index: number }) {
  const statusConfig: Record<string, any> = {
    COMPLETED: {
      icon: CheckCircle2,
      color: "text-emerald-500",
      bg: "bg-emerald-100",
      label: "Termine",
    },
    PROCESSING: {
      icon: Loader2,
      color: "text-brand-500 animate-spin",
      bg: "bg-brand-100",
      label: "En cours",
    },
    PENDING: {
      icon: Clock,
      color: "text-slate-400",
      bg: "bg-slate-100",
      label: "En attente",
    },
    FAILED: {
      icon: XCircle,
      color: "text-red-500",
      bg: "bg-red-100",
      label: "Echoue",
    },
  };
  const config = statusConfig[audit.status] || statusConfig.PENDING;
  const Icon = config.icon;

  return (
    <Link
      href={`/dashboard/audits/${audit.id}`}
      className="flex items-center gap-4 rounded-xl border border-slate-100 bg-white px-5 py-4 hover:border-slate-200 hover:shadow-[0_4px_16px_-4px_rgba(37,99,235,0.08)] transition-all duration-200 group animate-fade-in-up active:scale-[0.995] cursor-pointer"
      style={{
        animationDelay: `${index * 0.05}s`,
        animationFillMode: "both",
      }}
    >
      <div
        className={cn(
          "flex h-9 w-9 items-center justify-center rounded-xl shrink-0",
          config.bg
        )}
      >
        <Icon className={cn("h-4.5 w-4.5", config.color)} />
      </div>
      <div className="flex-1">
        <p className="text-sm font-semibold text-slate-900">{config.label}</p>
        <p className="text-xs text-slate-400 mt-0.5">
          {formatDate(audit.started_at)}
        </p>
      </div>
      {audit.anomaly_count > 0 && (
        <span className="flex items-center gap-1.5 text-xs font-semibold text-amber-700 bg-amber-50 border border-amber-200/50 rounded-full px-3 py-1">
          <AlertTriangle className="h-3 w-3" />
          {audit.anomaly_count}
        </span>
      )}
      <ChevronRight className="h-4 w-4 text-slate-300 group-hover:text-brand-500 transition-colors" />
    </Link>
  );
}
