import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { Link } from "react-router";

import { ErrorAlert, Pager, SuccessAlert } from "@/components/feedback";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Table, Td, Th } from "@/components/ui/table";
import { api, type Page } from "@/lib/api";
import type { OverdueLoan, ReturnResult } from "@/lib/types";
import { formatDate, formatCurrency } from "@/lib/utils";

/** Iade yanitini tek cumleye cevirir: gecikme cezasi yazildi mi, nusha rezervasyona ayrildi mi. */
export function returnNotice(loan: ReturnResult) {
  const parts = [`${loan.book_title} (${loan.copy_barcode}) ${loan.member_name} adlı üyeden iade alındı.`];
  if (loan.late_fee) parts.push(`Gecikme cezası yazıldı: ${formatCurrency(loan.late_fee)}.`);
  parts.push(
    loan.reserved_for
      ? `Nüsha rezervasyon sırasındaki ${loan.reserved_for.member_name} (#${loan.reserved_for.member}) için ayrıldı; rafa koymayın.`
      : "Nüsha müsait; rafa konabilir.",
  );
  return parts.join(" ");
}

/** O-4: Iade edilmemis ve son teslim tarihi gecmis oduncler, en cok geciken once. */
export function OverduePage() {
  const qc = useQueryClient();
  const [page, setPage] = useState(1);
  const [notice, setNotice] = useState("");
  const list = useQuery({
    queryKey: ["loans", "overdue", page],
    queryFn: () => api<Page<OverdueLoan>>("/odunc/loans/overdue/", { params: { page } }),
    placeholderData: keepPreviousData,
  });
  const giveBack = useMutation({
    mutationFn: (id: number) => api<ReturnResult>(`/odunc/loans/${id}/return/`, { method: "POST" }),
    onSuccess: (loan) => {
      setNotice(returnNotice(loan));
      qc.invalidateQueries({ queryKey: ["loans"] });
    },
  });
  const rows = list.data?.results ?? [];

  return (
    <>
      <div className="grid gap-1">
        <h1 className="text-xl font-semibold">Geciken ödünçler</h1>
        <p className="text-sm text-muted-foreground">
          Son teslim tarihi geçmiş ve iade edilmemiş ödünçler. Ceza her gün birikir ve ödünç başına bir tavanla sınırlıdır (güncel tutarlar: <Link className="text-primary underline" to="/kurallar">Kurallar</Link>); iade alınınca ceza kaydı yazılır.
        </p>
      </div>
      <Card>
        <CardContent className="grid gap-4">
          <ErrorAlert error={list.error ?? giveBack.error} />
          {notice && <SuccessAlert>{notice}</SuccessAlert>}
          {!rows.length && !list.isPending ? (
            <p className="py-6 text-center text-sm text-muted-foreground">Geciken ödünç yok.</p>
          ) : (
            <Table>
              <thead>
                <tr>
                  <Th>Barkod</Th>
                  <Th>Kitap</Th>
                  <Th>Üye</Th>
                  <Th>İletişim</Th>
                  <Th>Son teslim</Th>
                  <Th className="text-right">Gecikme</Th>
                  <Th className="text-right">Biriken ceza</Th>
                  <Th className="text-right">İşlem</Th>
                </tr>
              </thead>
              <tbody>
                {rows.map((loan) => (
                  <tr key={loan.id}>
                    <Td className="font-mono text-xs">{loan.copy_barcode}</Td>
                    <Td className="max-w-64 truncate" title={loan.book_title}>
                      {loan.book_title}
                    </Td>
                    <Td>
                      <Link className="text-primary underline" to={`/uyeler/${loan.member}`}>
                        {loan.member_name}
                      </Link>{" "}
                      <span className="text-muted-foreground">#{loan.member}</span>
                    </Td>
                    <Td className="text-xs text-muted-foreground">
                      {loan.member_phone || "—"}
                      <br />
                      {loan.member_email}
                    </Td>
                    <Td className="tabular-nums">{formatDate(loan.due_date)}</Td>
                    <Td className="text-right font-medium text-destructive tabular-nums">{loan.days_overdue} gün</Td>
                    <Td className="text-right tabular-nums">{formatCurrency(loan.accrued_fee)}</Td>
                    <Td>
                      <div className="flex justify-end">
                        <Button size="sm" disabled={giveBack.isPending} onClick={() => giveBack.mutate(loan.id)}>
                          İade al
                        </Button>
                      </div>
                    </Td>
                  </tr>
                ))}
              </tbody>
            </Table>
          )}
          <Pager page={page} count={list.data?.count ?? 0} onChange={setPage} />
        </CardContent>
      </Card>
    </>
  );
}
