"use client";

import { useQuery, useQueryClient } from "@tanstack/react-query";
import { getDocuments, deleteDocument } from "@/lib/api";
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
  AlertTriangle,
} from "lucide-react";
import { useState } from "react";

export default function DashboardPage() {
  const { user } = useAuthStore();
  const queryClient = useQueryClient();

  const { data, isLoading } = useQuery({
    queryKey: ["documents"],
    queryFn: () => getDocuments(),
  });

  const handleDelete = async (id: string, name: string) => {
    if (!confirm(`Supprimer "${name}" ?`)) return;
    try {
      await deleteDocument(id);
      toast.success("Document supprimé");
      queryClient.invalidateQueries({ queryKey: ["documents"] });
    } catch {
      toast.error("Erreur lors de la suppression");
    }
  };

  return (
    <div className="p-8">
      {/* Header */}
      <div className="mb-8">
        <h1 className="text-2xl font-bold text-slate-900">
          Bonjour, {user?.full_name?.split(" ")[0]} 👋
        </h1>
        <p className="mt-1 text-slate-500">
          Uploadez un document pour lancer un audit automatisé.
        </p>
      </div>

      {/* Upload zone */}
      <UploadDropzone
        onUploadComplete={() =>
          queryClient.invalidateQueries({ queryKey: ["documents"] })
        }
      />

      {/* Document list */}
      <div className="mt-10">
        <h2 className="text-lg font-semibold text-slate-900 mb-4">
          Documents récents
        </h2>

        {isLoading ? (
          <div className="space-y-3">
            {[1, 2, 3].map((i) => (
              <div key={i} className="skeleton h-16 w-full rounded-xl" />
            ))}
          </div>
        ) : !data?.documents?.length ? (
          <div className="flex flex-col items-center justify-center rounded-2xl border border-dashed border-slate-200 py-16 text-center">
            <div className="flex h-12 w-12 items-center justify-center rounded-xl bg-slate-100 text-slate-400 mb-3">
              <FileText className="h-6 w-6" />
            </div>
            <p className="text-sm font-medium text-slate-600">
              Aucun document
            </p>
            <p className="text-xs text-slate-400 mt-1">
              Uploadez votre premier PDF pour commencer
            </p>
          </div>
        ) : (
          <div className="space-y-2">
            {data.documents.map((doc: any) => (
              <DocumentRow
                key={doc.id}
                doc={doc}
                onDelete={() => handleDelete(doc.id, doc.filename)}
              />
            ))}
          </div>
        )}
      </div>
    </div>
  );
}

function DocumentRow({
  doc,
  onDelete,
}: {
  doc: any;
  onDelete: () => void;
}) {
  const [menuOpen, setMenuOpen] = useState(false);

  return (
    <div className="group flex items-center gap-4 rounded-xl border border-slate-100 bg-white px-5 py-4 transition-all hover:border-slate-200 hover:shadow-sm">
      {/* Icon */}
      <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-lg bg-red-50 text-red-500">
        <FileText className="h-5 w-5" />
      </div>

      {/* Info */}
      <div className="flex-1 min-w-0">
        <Link
          href={`/dashboard/documents/${doc.id}`}
          className="text-sm font-medium text-slate-900 hover:text-brand-600 transition-colors truncate block"
        >
          {doc.filename}
        </Link>
        <div className="flex items-center gap-3 mt-0.5 text-xs text-slate-400">
          {doc.file_size && <span>{formatBytes(doc.file_size)}</span>}
          <span className="flex items-center gap-1">
            <Clock className="h-3 w-3" />
            {formatDate(doc.created_at)}
          </span>
          {doc.page_count && <span>{doc.page_count} pages</span>}
        </div>
      </div>

      {/* Audit count */}
      <div className="flex items-center gap-1.5 text-xs text-slate-500">
        <BarChart3 className="h-3.5 w-3.5" />
        {doc.audit_count} audit{doc.audit_count !== 1 ? "s" : ""}
      </div>

      {/* Actions */}
      <div className="relative">
        <button
          onClick={() => setMenuOpen(!menuOpen)}
          className="rounded-lg p-1.5 text-slate-300 hover:bg-slate-50 hover:text-slate-500 transition-colors opacity-0 group-hover:opacity-100"
        >
          <MoreVertical className="h-4 w-4" />
        </button>
        {menuOpen && (
          <>
            <div className="fixed inset-0 z-10" onClick={() => setMenuOpen(false)} />
            <div className="absolute right-0 top-full z-20 mt-1 w-40 rounded-lg border border-slate-200 bg-white py-1 shadow-lg">
              <button
                onClick={() => {
                  setMenuOpen(false);
                  onDelete();
                }}
                className="flex w-full items-center gap-2 px-3 py-2 text-sm text-red-600 hover:bg-red-50"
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
