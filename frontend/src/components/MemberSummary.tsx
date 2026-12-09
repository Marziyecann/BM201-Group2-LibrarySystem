import type { ReactNode } from "react";

import { Badge } from "@/components/ui/badge";
import { Table, Td, Th } from "@/components/ui/table";
import type { Fine, MemberSummary } from "@/lib/types";
import { cn, formatDate, formatCurrency } from "@/lib/utils";

function Stat({ label, value, hint, danger }: { label: string; value: ReactNode; hint?: string; danger?: boolean }) {
  return (
    <div className="grid gap-0.5 rounded-md border bg-card px-4 py-3">
      <span className="text-xs text-muted-foreground">{label}</span>
      <span className={cn("text-lg font-semibold tabular-nums", danger && "text-destructive")}>{value}</span>
      {hint && <span className="text-xs text-muted-foreground">{hint}</span>}
    </div>
  );
}

/** U-4 / U-5 / O-5: odunc sayilari, borc ve odunc engelleri. Degerler backend'deki kurallardan gelir. */
export function MemberSummaryCards({ summary }: { summary: MemberSummary }) {
  const { loans, debt } = summary;
  const overLimit = Number(debt.total) >= Number(debt.limit);
  return (
    // @container: kutu sayisi sayfanin degil kartin genisligine gore (hizli islem ekraninda yarim kart).
    <div className="@container grid gap-3">
      <div className="grid grid-cols-2 gap-3 @2xl:grid-cols-4">
        <Stat label="Aktif ödünç" value={`${loans.active} / ${loans.max_active}`} />
        <Stat label="Geciken" value={loans.overdue} danger={loans.overdue > 0} />
        <Stat
          label="Borç"
          value={formatCurrency(debt.total)}
          danger={overLimit}
          hint={`Ceza ${formatCurrency(debt.unpaid_fines)} + biriken ${formatCurrency(debt.accrued_late_fees)} · limit ${formatCurrency(debt.limit)}`}
        />
        <Stat label="Toplam ödünç" value={loans.total} hint={`${loans.returned} iade · ${loans.lost} kayıp`} />
      </div>
      {summary.can_borrow ? (
        <p className="text-sm">
          <Badge tone="success">Ödünç alabilir</Badge>
        </p>
      ) : (
        <div className="grid gap-1 rounded-md border border-warning/40 bg-warning/10 px-3 py-2 text-sm" role="status">
          <b>Şu an ödünç alamaz:</b>
          <ul className="list-disc pl-5">
            {summary.blockers.map((b) => (
              <li key={b}>{b}</li>
            ))}
          </ul>
        </div>
      )}
    </div>
  );
}

const FINE_TONE = { ODENMEDI: "danger", ODENDI: "success", IPTAL: "neutral" } as const;

/** U-4 / U-5 ceza gecmisi (salt okunur). Tahsilat ve iptal ceza modulunun ekranindadir (C-2, C-4). */
export function FineTable({ fines }: { fines: Fine[] }) {
  if (!fines.length) return <p className="py-6 text-center text-sm text-muted-foreground">Ceza kaydı yok.</p>;
  return (
    <Table>
      <thead>
        <tr>
          <Th>Tarih</Th>
          <Th>Kitap</Th>
          <Th>Tür</Th>
          <Th className="text-right">Tutar</Th>
          <Th>Durum</Th>
          <Th>Not</Th>
        </tr>
      </thead>
      <tbody>
        {fines.map((f) => (
          <tr key={f.id}>
            <Td className="tabular-nums">{formatDate(f.created_at)}</Td>
            <Td className="max-w-64 truncate" title={f.book_title}>
              {f.book_title} <span className="font-mono text-xs text-muted-foreground">{f.copy_barcode}</span>
            </Td>
            <Td>{f.type_display}</Td>
            <Td className="text-right tabular-nums">{formatCurrency(f.amount)}</Td>
            <Td>
              <Badge tone={FINE_TONE[f.status]}>{f.status_display}</Badge>
            </Td>
            <Td className="text-muted-foreground">{f.paid_date ? `Ödendi: ${formatDate(f.paid_date)}` : f.cancel_reason || "—"}</Td>
          </tr>
        ))}
      </tbody>
    </Table>
  );
}
