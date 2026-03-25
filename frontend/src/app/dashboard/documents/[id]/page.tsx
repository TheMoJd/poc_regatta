"use client";

import { useParams } from "next/navigation";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { getDocument, getDocumentDownloadUrl, startAudit, getAudits } from "@/lib/api";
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

  const documentAudits = auditsData?.audits?.filter(
    (a: any) => a.document_id === id
  ) || [];

  const handleDownload = async () => {
    try {
      const { url } = await getDocumentDownloadUrl(id);
      window.open(url, "_blank");
    } catch {
      toast.error("Erreur lors du téléchargement");
    }
  };

  const handleStartAudit = async () => {
    setLaunching(true);
    try {
      const audit = await startAudit(id);
      toast.success("Audit lancé");
      router.push(`/dashboard/audits/${audit.audit_id}`);
    } catch (err: any) {
      toast.error(err.response?.data?.detail || "Erreur");
      setLaunching(false);
    }
  };

  if (isLoading) {
    return (
      <div className="p-8">
        <div className="skeleton h-8 w-64 mb-4" />
        <div className="skeleton h-4 w-48 mb-8" />
        <div className="skeleton h-40 w-full rounded-2xl" />
      </div>
    );
  }

  if (!doc) {
    return (
      <div className="p-8 text-center text-slate-500">
        Document introuvable
      </div>
    );
  }

  return (
    <div className="p-8 max-w-4xl mx-auto">
      <Link
        href="/dashboard"
        className="inline-flex items-center gap-1.5 text-sm text-slate-500 hover:text-slate-700 mb-6 transition-colors"
      >
        <ArrowLeft className="h-4 w-4" />
        Retour au dashboard
      </Link>

      {/* Document header */}
      <div className="flex items-start justify-between mb-8">
        <div className="flex items-start gap-4">
          <div className="flex h-12 w-12 items-center justify-center rounded-xl bg-red-50 text-red-500">
            <FileText className="h-6 w-6" />
          </div>
          <div>
            <h1 className="text-xl font-bold text-slate-900">{doc.filename}</h1>
            <div className="flex items-center gap-3 mt-1 text-sm text-slate-500">
              {doc.file_size && <span>{formatBytes(doc.file_size)}</span>}
              {doc.page_count && <span>· {doc.page_count} pages</span>}
              <span>· {formatDate(doc.created_at)}</span>
            </div>
          </div>
        </div>
        <div className="flex items-center gap-2">
          <button
            onClick={handleDownload}
            className="flex items-center gap-2 rounded-lg border border-slate-200 px-3 py-2 text-sm text-slate-600 hover:bg-slate-50 transition-colors"
          >
            <Download className="h-4 w-4" />
            Télécharger
          </button>
          <button
            onClick={handleStartAudit}
            disabled={launching}
            className="flex items-center gap-2 rounded-lg bg-brand-600 px-4 py-2 text-sm font-medium text-white hover:bg-brand-700 transition-colors disabled:opacity-50"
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
        <h2 className="text-sm font-semibold text-slate-900 mb-3 uppercase tracking-wider">
          Historique des audits
        </h2>
        {documentAudits.length === 0 ? (
          <div className="rounded-2xl border border-dashed border-slate-200 py-12 text-center">
            <p className="text-sm text-slate-500">
              Aucun audit lancé sur ce document
            </p>
          </div>
        ) : (
          <div className="space-y-2">
            {documentAudits.map((audit: any) => (
              <AuditHistoryRow key={audit.id} audit={audit} />
            ))}
          </div>
        )}
      </div>
    </div>
  );
}

function AuditHistoryRow({ audit }: { audit: any }) {
  const statusConfig: Record<string, any> = {
    COMPLETED: { icon: CheckCircle2, color: "text-emerald-500", label: "Terminé" },
    PROCESSING: { icon: Loader2, color: "text-brand-500 animate-spin", label: "En cours" },
    PENDING: { icon: Clock, color: "text-slate-400", label: "En attente" },
    FAILED: { icon: XCircle, color: "text-red-500", label: "Échoué" },
  };
  const config = statusConfig[audit.status] || statusConfig.PENDING;
  const Icon = config.icon;

  return (
    <Link
      href={`/dashboard/audits/${audit.id}`}
      className="flex items-center gap-4 rounded-xl border border-slate-100 bg-white px-5 py-4 hover:border-slate-200 hover:shadow-sm transition-all"
    >
      <Icon className={cn("h-5 w-5 shrink-0", config.color)} />
      <div className="flex-1">
        <p className="text-sm font-medium text-slate-900">{config.label}</p>
        <p className="text-xs text-slate-400">{formatDate(audit.started_at)}</p>
      </div>
      {audit.anomaly_count > 0 && (
        <span className="flex items-center gap-1 text-xs font-medium text-amber-600 bg-amber-50 rounded-full px-2.5 py-0.5">
          <AlertTriangle className="h-3 w-3" />
          {audit.anomaly_count}
        </span>
      )}
    </Link>
  );
}
