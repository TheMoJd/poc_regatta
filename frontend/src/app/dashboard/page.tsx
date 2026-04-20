"use client";

import { useQuery, useQueryClient } from "@tanstack/react-query";
import { getDocuments, getAudits, deleteDocument } from "@/lib/api";
import { useAuthStore } from "@/lib/store";
import { UploadDropzone } from "@/components/UploadDropzone";
import { formatBytes, formatDate } from "@/lib/utils";
import { toast } from "sonner";
import Link from "next/link";
import {
  FileText,
  MoreVertical,
  Trash2,
  BarChart3,
  Clock,
  FileCheck,
  AlertTriangle,
  Search,
  ChevronRight,
} from "lucide-react";
import { useState } from "react";
import { cn } from "@/lib/utils";

export default function DashboardPage() {
  const { user } = useAuthStore();
  const queryClient = useQueryClient();
  const [search, setSearch] = useState("");

  const { data, isLoading } = useQuery({
    queryKey: ["documents"],
    queryFn: () => getDocuments(),
  });

  const { data: auditsData } = useQuery({
    queryKey: ["audits"],
    queryFn: () => getAudits(),
  });

  const handleDelete = async (id: string, name: string) => {
    if (!confirm(`Supprimer "${name}" ?`)) return;
    try {
      await deleteDocument(id);
      toast.success("Document supprime");
      queryClient.invalidateQueries({ queryKey: ["documents"] });
    } catch {
      toast.error("Erreur lors de la suppression");
    }
  };

  const documents = data?.documents || [];
  const audits = auditsData?.audits || [];
  const totalDocs = documents.length;
  const totalAudits = audits.length;
  const completedAudits = audits.filter(
    (a: any) => a.status === "COMPLETED"
  ).length;
  const totalAnomalies = audits.reduce(
    (sum: number, a: any) => sum + (a.anomaly_count || 0),
    0
  );

  const filteredDocs = documents.filter((doc: any) =>
    doc.filename?.toLowerCase().includes(search.toLowerCase())
  );

  return (
    <div className="p-4 sm:p-6 lg:p-8 max-w-6xl mx-auto">
      {/* Header */}
      <div className="mb-6 sm:mb-8">
        <h1 className="text-xl sm:text-2xl font-bold text-slate-900">
          Bonjour, {user?.full_name?.split(" ")[0]}
        </h1>
        <p className="mt-1 text-sm sm:text-base text-slate-500">
          Uploadez un document pour lancer un audit automatise.
        </p>
      </div>

      {/* Stats overview — colored shadows (Enterprise SaaS pattern) */}
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-3 sm:gap-4 mb-6 sm:mb-8">
        <StatCard
          icon={FileText}
          label="Documents"
          value={totalDocs}
          color="blue"
        />
        <StatCard
          icon={BarChart3}
          label="Audits lances"
          value={totalAudits}
          color="indigo"
        />
        <StatCard
          icon={FileCheck}
          label="Audits termines"
          value={completedAudits}
          color="emerald"
        />
        <StatCard
          icon={AlertTriangle}
          label="Anomalies"
          value={totalAnomalies}
          color="amber"
        />
      </div>

      {/* Upload zone */}
      <UploadDropzone
        onUploadComplete={() =>
          queryClient.invalidateQueries({ queryKey: ["documents"] })
        }
      />

      {/* Section divider — visual hierarchy */}
      <div className="mt-8 sm:mt-10 mb-4 flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
        <div className="flex items-center gap-3">
          <div className="h-8 w-1 rounded-full bg-gradient-to-b from-brand-500 to-indigo-500" />
          <h2 className="text-base sm:text-lg font-semibold text-slate-900">
            Documents recents
          </h2>
        </div>

        {/* Search bar */}
        {documents.length > 0 && (
          <div className="relative w-full sm:w-auto">
            <Search className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-slate-400" />
            <input
              type="text"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Rechercher..."
              className="w-full sm:w-56 rounded-xl border border-slate-200 bg-white pl-9 pr-4 py-2 text-sm text-slate-700 placeholder-slate-400 outline-none transition-all duration-200 focus:border-brand-500 focus:ring-2 focus:ring-brand-500/20 sm:focus:w-72"
            />
          </div>
        )}
      </div>

      {isLoading ? (
        <div className="space-y-3">
          {[1, 2, 3].map((i) => (
            <div
              key={i}
              className="h-[72px] w-full rounded-xl bg-slate-100 animate-pulse"
              style={{ animationDelay: `${i * 0.1}s` }}
            />
          ))}
        </div>
      ) : !filteredDocs.length ? (
        <div className="flex flex-col items-center justify-center rounded-2xl border border-dashed border-slate-200 bg-white py-16 text-center">
          <div className="flex h-14 w-14 items-center justify-center rounded-2xl bg-slate-100 text-slate-400 mb-4">
            <FileText className="h-6 w-6" />
          </div>
          <p className="text-sm font-semibold text-slate-600">
            {search ? "Aucun resultat" : "Aucun document"}
          </p>
          <p className="text-xs text-slate-400 mt-1">
            {search
              ? "Essayez avec un autre terme de recherche"
              : "Uploadez votre premier PDF pour commencer"}
          </p>
        </div>
      ) : (
        <div className="space-y-2">
          {filteredDocs.map((doc: any, i: number) => (
            <DocumentRow
              key={doc.id}
              doc={doc}
              index={i}
              onDelete={() => handleDelete(doc.id, doc.filename)}
            />
          ))}
        </div>
      )}
    </div>
  );
}

// ── Stat Card — colored shadows + gradient top border ──

function StatCard({
  icon: Icon,
  label,
  value,
  color,
}: {
  icon: any;
  label: string;
  value: number;
  color: "blue" | "indigo" | "emerald" | "amber";
}) {
  const styles = {
    blue: {
      iconBg: "bg-blue-100",
      iconColor: "text-blue-600",
      valueColor: "text-blue-700",
      border: "border-t-blue-500",
      shadow: "hover:shadow-[0_4px_20px_-4px_rgba(37,99,235,0.15)]",
    },
    indigo: {
      iconBg: "bg-indigo-100",
      iconColor: "text-indigo-600",
      valueColor: "text-indigo-700",
      border: "border-t-indigo-500",
      shadow: "hover:shadow-[0_4px_20px_-4px_rgba(79,70,229,0.15)]",
    },
    emerald: {
      iconBg: "bg-emerald-100",
      iconColor: "text-emerald-600",
      valueColor: "text-emerald-700",
      border: "border-t-emerald-500",
      shadow: "hover:shadow-[0_4px_20px_-4px_rgba(16,185,129,0.15)]",
    },
    amber: {
      iconBg: "bg-amber-100",
      iconColor: "text-amber-600",
      valueColor: "text-amber-700",
      border: "border-t-amber-500",
      shadow: "hover:shadow-[0_4px_20px_-4px_rgba(245,158,11,0.15)]",
    },
  };
  const s = styles[color];

  return (
    <div
      className={cn(
        "rounded-2xl border border-slate-100 border-t-2 bg-white p-4 sm:p-5 transition-all duration-200 hover:-translate-y-0.5",
        s.border,
        s.shadow
      )}
    >
      <div className="flex items-center justify-between">
        <div
          className={cn(
            "flex h-9 w-9 sm:h-10 sm:w-10 items-center justify-center rounded-xl",
            s.iconBg
          )}
        >
          <Icon className={cn("h-4 w-4 sm:h-5 sm:w-5", s.iconColor)} />
        </div>
      </div>
      <p
        className={cn(
          "text-2xl sm:text-3xl font-bold mt-2 sm:mt-3 tabular-nums animate-count-up",
          s.valueColor
        )}
      >
        {value}
      </p>
      <p className="text-xs sm:text-sm text-slate-500 mt-0.5">{label}</p>
    </div>
  );
}

// ── Document Row — scale feedback + colored accent ──

function DocumentRow({
  doc,
  index,
  onDelete,
}: {
  doc: any;
  index: number;
  onDelete: () => void;
}) {
  const [menuOpen, setMenuOpen] = useState(false);
  const hasAnomalies = (doc.anomaly_count || 0) > 0;

  return (
    <div
      className={cn(
        "group flex items-center gap-3 sm:gap-4 rounded-xl border bg-white px-3 sm:px-5 py-3 sm:py-4 transition-all duration-200 animate-fade-in-up",
        "hover:shadow-[0_4px_16px_-4px_rgba(37,99,235,0.08)] active:scale-[0.995]",
        hasAnomalies
          ? "border-amber-100 hover:border-amber-200"
          : "border-slate-100 hover:border-slate-200"
      )}
      style={{ animationDelay: `${index * 0.04}s`, animationFillMode: "both" }}
    >
      {/* Icon */}
      <div className="flex h-10 w-10 sm:h-11 sm:w-11 shrink-0 items-center justify-center rounded-xl bg-gradient-to-br from-red-50 to-orange-50 text-red-500 border border-red-100/50">
        <FileText className="h-4 w-4 sm:h-5 sm:w-5" />
      </div>

      {/* Info */}
      <div className="flex-1 min-w-0">
        <Link
          href={`/dashboard/documents/${doc.id}`}
          className="text-sm font-semibold text-slate-900 hover:text-brand-600 transition-colors truncate block"
        >
          {doc.filename}
        </Link>
        <div className="flex flex-wrap items-center gap-x-2 sm:gap-x-3 gap-y-0.5 mt-0.5 text-xs text-slate-400">
          {doc.file_size && (
            <span className="font-medium">{formatBytes(doc.file_size)}</span>
          )}
          <span className="flex items-center gap-1">
            <Clock className="h-3 w-3" />
            {formatDate(doc.created_at)}
          </span>
          {doc.page_count && (
            <span className="text-slate-300 hidden sm:inline">
              {doc.page_count} page{doc.page_count > 1 ? "s" : ""}
            </span>
          )}
        </div>
      </div>

      {/* Audit count badge — hidden on xs, icon-only on sm, full on md+ */}
      <div
        className={cn(
          "hidden sm:flex items-center gap-1.5 rounded-full px-2.5 md:px-3 py-1 text-xs font-medium tabular-nums shrink-0",
          doc.audit_count > 0
            ? "bg-brand-50 text-brand-700"
            : "bg-slate-50 text-slate-400"
        )}
      >
        <BarChart3 className="h-3.5 w-3.5" />
        <span className="hidden md:inline">
          {doc.audit_count} audit{doc.audit_count !== 1 ? "s" : ""}
        </span>
        <span className="md:hidden">{doc.audit_count}</span>
      </div>

      {/* Link arrow — always visible on mobile */}
      <Link
        href={`/dashboard/documents/${doc.id}`}
        className="rounded-lg p-1.5 text-slate-400 hover:text-brand-600 hover:bg-brand-50 transition-all lg:opacity-0 lg:group-hover:opacity-100 shrink-0"
        aria-label={`Voir ${doc.filename}`}
      >
        <ChevronRight className="h-4 w-4" />
      </Link>

      {/* Actions */}
      <div className="relative shrink-0">
        <button
          onClick={(e) => {
            e.stopPropagation();
            setMenuOpen(!menuOpen);
          }}
          className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-50 hover:text-slate-600 transition-all lg:opacity-0 lg:group-hover:opacity-100 cursor-pointer"
          aria-label="Actions"
        >
          <MoreVertical className="h-4 w-4" />
        </button>
        {menuOpen && (
          <>
            <div
              className="fixed inset-0 z-10"
              onClick={() => setMenuOpen(false)}
            />
            <div className="absolute right-0 top-full z-20 mt-1 w-44 rounded-xl border border-slate-200 bg-white py-1.5 shadow-medium">
              <button
                onClick={() => {
                  setMenuOpen(false);
                  onDelete();
                }}
                className="flex w-full items-center gap-2.5 px-4 py-2 text-sm text-red-600 hover:bg-red-50 transition-colors cursor-pointer"
              >
                <Trash2 className="h-4 w-4" />
                Supprimer
              </button>
            </div>
          </>
        )}
      </div>
    </div>
  );
}
