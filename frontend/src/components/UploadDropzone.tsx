"use client";

import { useCallback, useState } from "react";
import { useDropzone } from "react-dropzone";
import { uploadDocument, startAudit } from "@/lib/api";
import { toast } from "sonner";
import { useRouter } from "next/navigation";
import { cn } from "@/lib/utils";
import { Upload, FileText, Loader2, Sparkles, CloudUpload } from "lucide-react";
import { motion, AnimatePresence } from "framer-motion";

type UploadState = "idle" | "uploading" | "auditing";

export function UploadDropzone({
  onUploadComplete,
}: {
  onUploadComplete?: () => void;
}) {
  const router = useRouter();
  const [state, setState] = useState<UploadState>("idle");
  const [fileName, setFileName] = useState("");

  const onDrop = useCallback(
    async (acceptedFiles: File[]) => {
      const file = acceptedFiles[0];
      if (!file) return;

      setFileName(file.name);

      try {
        setState("uploading");
        const doc = await uploadDocument(file);
        toast.success(`${file.name} uploade`);

        setState("auditing");
        const audit = await startAudit(doc.id);
        toast.success("Audit lance");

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
        "relative flex flex-col items-center justify-center rounded-2xl border-2 border-dashed p-6 sm:p-10 transition-all duration-300 cursor-pointer group overflow-hidden",
        isDragActive
          ? "border-brand-400 bg-brand-50/80 shadow-glow scale-[1.01]"
          : "border-slate-200 bg-white hover:border-brand-300 hover:bg-brand-50/20 hover:shadow-soft",
        state !== "idle" && "pointer-events-none border-brand-200 bg-brand-50/30"
      )}
    >
      <input {...getInputProps()} />

      {/* Background glow on drag */}
      {isDragActive && (
        <div className="absolute inset-0 bg-gradient-to-br from-brand-500/5 via-transparent to-indigo-500/5 pointer-events-none" />
      )}

      <AnimatePresence mode="wait">
        {state === "idle" ? (
          <motion.div
            key="idle"
            initial={{ opacity: 0, y: 8 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: -8 }}
            transition={{ duration: 0.2 }}
            className="flex flex-col items-center text-center relative z-10"
          >
            <div
              className={cn(
                "mb-4 flex h-16 w-16 items-center justify-center rounded-2xl transition-all duration-300",
                isDragActive
                  ? "bg-brand-100 text-brand-600 scale-110 shadow-glow"
                  : "bg-slate-100 text-slate-400 group-hover:bg-brand-100 group-hover:text-brand-600 group-hover:shadow-sm"
              )}
            >
              <CloudUpload className="h-7 w-7" />
            </div>
            <p className="text-sm font-semibold text-slate-700">
              {isDragActive
                ? "Deposez votre PDF ici"
                : "Glissez-deposez un PDF"}
            </p>
            <p className="mt-1.5 text-xs text-slate-400 px-2">
              ou{" "}
              <span className="text-brand-600 font-medium">
                cliquez pour selectionner
              </span>
              <span className="hidden sm:inline"> — PDF uniquement, max 50 MB</span>
              <span className="sm:hidden block mt-0.5 text-slate-300">
                PDF uniquement, max 50 MB
              </span>
            </p>
          </motion.div>
        ) : (
          <motion.div
            key="processing"
            initial={{ opacity: 0, y: 8 }}
            animate={{ opacity: 1, y: 0 }}
            className="flex flex-col items-center text-center relative z-10"
          >
            <div className="mb-4 flex h-16 w-16 items-center justify-center rounded-2xl bg-gradient-to-br from-brand-100 to-indigo-100 text-brand-600">
              {state === "uploading" ? (
                <Loader2 className="h-7 w-7 animate-spin" />
              ) : (
                <Sparkles className="h-7 w-7 animate-pulse" />
              )}
            </div>
            <div className="flex items-center gap-2 text-sm font-semibold text-slate-700">
              <FileText className="h-4 w-4 text-slate-400" />
              {fileName}
            </div>
            <p className="mt-1.5 text-xs font-medium text-brand-600">
              {state === "uploading"
                ? "Upload en cours..."
                : "Lancement de l'audit..."}
            </p>

            {/* Progress dots */}
            <div className="flex items-center gap-1.5 mt-4">
              {[0, 1, 2].map((i) => (
                <div
                  key={i}
                  className="h-1.5 w-1.5 rounded-full bg-brand-400 animate-bounce"
                  style={{ animationDelay: `${i * 0.15}s` }}
                />
              ))}
            </div>
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
}
