"use client";

import { useCallback, useState } from "react";
import { useDropzone } from "react-dropzone";
import { uploadDocument, startAudit } from "@/lib/api";
import { toast } from "sonner";
import { useRouter } from "next/navigation";
import { cn } from "@/lib/utils";
import { Upload, FileText, Loader2, Sparkles } from "lucide-react";
import { motion, AnimatePresence } from "framer-motion";

type UploadState = "idle" | "uploading" | "auditing";

export function UploadDropzone({ onUploadComplete }: { onUploadComplete?: () => void }) {
  const router = useRouter();
  const [state, setState] = useState<UploadState>("idle");
  const [fileName, setFileName] = useState("");

  const onDrop = useCallback(
    async (acceptedFiles: File[]) => {
      const file = acceptedFiles[0];
      if (!file) return;

      setFileName(file.name);

      try {
        // Phase 1 — Upload
        setState("uploading");
        const doc = await uploadDocument(file);
        toast.success(`${file.name} uploadé`);

        // Phase 2 — Lancer l'audit
        setState("auditing");
        const audit = await startAudit(doc.id);
        toast.success("Audit lancé");

        onUploadComplete?.();
        router.push(`/dashboard/audits/${audit.audit_id}`);
      } catch (err: any) {
        toast.error(err.response?.data?.detail || "Erreur lors de l'upload");
        setState("idle");
      }
    },
    [router, onUploadComplete]
  );

  const { getRootProps, getInputProps, isDragActive } = useDropzone({
    onDrop,
    accept: { "application/pdf": [".pdf"] },
    maxFiles: 1,
    disabled: state !== "idle",
  });

  return (
    <div
      {...getRootProps()}
      className={cn(
        "relative flex flex-col items-center justify-center rounded-2xl border-2 border-dashed p-10 transition-all cursor-pointer group",
        isDragActive
          ? "border-brand-500 bg-brand-50"
          : "border-slate-200 bg-white hover:border-brand-300 hover:bg-brand-50/30",
        state !== "idle" && "pointer-events-none"
      )}
    >
      <input {...getInputProps()} />

      <AnimatePresence mode="wait">
        {state === "idle" ? (
          <motion.div
            key="idle"
            initial={{ opacity: 0, y: 5 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: -5 }}
            className="flex flex-col items-center text-center"
          >
            <div
              className={cn(
                "mb-4 flex h-14 w-14 items-center justify-center rounded-2xl transition-colors",
                isDragActive
                  ? "bg-brand-100 text-brand-600"
                  : "bg-slate-100 text-slate-400 group-hover:bg-brand-100 group-hover:text-brand-600"
              )}
            >
              <Upload className="h-6 w-6" />
            </div>
            <p className="text-sm font-medium text-slate-700">
              {isDragActive ? "Déposez votre PDF ici" : "Glissez-déposez un PDF"}
            </p>
            <p className="mt-1 text-xs text-slate-400">
              ou cliquez pour sélectionner — PDF uniquement, max 50 MB
            </p>
          </motion.div>
        ) : (
          <motion.div
            key="processing"
            initial={{ opacity: 0, y: 5 }}
            animate={{ opacity: 1, y: 0 }}
            className="flex flex-col items-center text-center"
          >
            <div className="mb-4 flex h-14 w-14 items-center justify-center rounded-2xl bg-brand-100 text-brand-600">
              {state === "uploading" ? (
                <Loader2 className="h-6 w-6 animate-spin" />
              ) : (
                <Sparkles className="h-6 w-6 animate-pulse" />
              )}
            </div>
            <div className="flex items-center gap-2 text-sm font-medium text-slate-700">
              <FileText className="h-4 w-4 text-slate-400" />
              {fileName}
            </div>
            <p className="mt-1 text-xs text-brand-600">
              {state === "uploading"
                ? "Upload en cours..."
                : "Lancement de l'audit..."}
            </p>
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
}
