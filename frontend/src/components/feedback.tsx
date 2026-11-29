import { useState, type ReactNode } from "react";

import { Button } from "@/components/ui/button";
import { errorMessage } from "@/lib/api";

export function ErrorAlert({ error }: { error: unknown }) {
  if (!error) return null;
  return (
    <p role="alert" className="rounded-md border border-destructive/30 bg-destructive/8 px-3 py-2 text-sm text-destructive">
      {errorMessage(error) || "Beklenmeyen bir hata oluştu."}
    </p>
  );
}

export function SuccessAlert({ children }: { children: ReactNode }) {
  return <p className="rounded-md border border-success/30 bg-success/8 px-3 py-2 text-sm text-success">{children}</p>;
}

/** Gecici parola yalnizca bir kez gosterilir; kutuphaneci kisiye elden verir (oneri raporu 9). */
export function TemporaryPassword({ username, password, onClose }: { username: string; password: string; onClose: () => void }) {
  const [copied, setCopied] = useState(false);
  return (
    <div className="grid gap-3 rounded-md border border-warning/40 bg-warning/10 p-4 text-sm">
      <p>
        <b>{username}</b> hesabı açıldı. Geçici parola yalnızca şimdi gösteriliyor; kişiye elden verin.
      </p>
      <div className="flex flex-wrap items-center gap-3">
        <code className="rounded bg-card px-3 py-1.5 font-mono text-base tracking-wider">{password}</code>
        <Button
          variant="outline"
          size="sm"
          onClick={() => navigator.clipboard?.writeText(password).then(() => setCopied(true), () => setCopied(false))}
        >
          {copied ? "Kopyalandı" : "Kopyala"}
        </Button>
        <Button variant="ghost" size="sm" onClick={onClose}>
          Kapat
        </Button>
      </div>
    </div>
  );
}

export function Pager({ page, count, pageSize = 20, onChange }: { page: number; count: number; pageSize?: number; onChange: (page: number) => void }) {
  const pages = Math.max(1, Math.ceil(count / pageSize));
  return (
    <div className="flex items-center justify-between gap-3 pt-3 text-sm text-muted-foreground">
      <span>{count} kayıt</span>
      <div className="flex items-center gap-2">
        <Button variant="outline" size="sm" disabled={page <= 1} onClick={() => onChange(page - 1)}>
          Önceki
        </Button>
        <span>
          {page} / {pages}
        </span>
        <Button variant="outline" size="sm" disabled={page >= pages} onClick={() => onChange(page + 1)}>
          Sonraki
        </Button>
      </div>
    </div>
  );
}
