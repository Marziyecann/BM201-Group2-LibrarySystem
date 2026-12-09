import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";

import { hasRole, isStaff, useMe } from "@/auth/auth";
import { ErrorAlert, Pager, SuccessAlert } from "@/components/feedback";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input, Label, Select } from "@/components/ui/input";
import { Table, Td, Th } from "@/components/ui/table";
import { api, type Page } from "@/lib/api";
import type { DebtSummary, Fine } from "@/lib/types";
import { formatCurrency, formatDate, formatDateTime } from "@/lib/utils";

const STATUS_TONE = { ODENMEDI: "danger", ODENDI: "success", IPTAL: "neutral" } as const;

/** C-1..C-4 Ceza ve borc ekrani (/cezalar; asistanin ceza_sorgulama niyeti buraya yonlendirir).
 * Uye: kendi borc ozeti ve cezalari. Personel: uye no ve durum filtresi, tahsilat (C-2);
 * Admin ayrica gerekce yazarak iptal eder (C-4). Yetki asil olarak backend'de kontrol edilir. */
export function FinesPage() {
  const { data: me } = useMe();
  const staff = isStaff(me);
  const admin = hasRole(me, "Admin");
  const qc = useQueryClient();
  // status null: kullanici secim yapana kadar role gore varsayilan (personel: Odenmedi, uye: tumu).
  const [filters, setQuery] = useState<{ status: string | null; type: string; member: string; page: number }>({
    status: null,
    type: "",
    member: "",
    page: 1,
  });
  const query = { ...filters, status: filters.status ?? (staff ? "ODENMEDI" : "") };
  const [notice, setNotice] = useState("");
  const [cancelling, setCancelling] = useState<{ id: number; reason: string } | null>(null);

  const list = useQuery({
    queryKey: ["fines", query],
    queryFn: () => api<Page<Fine>>("/ceza/", { params: query }),
    placeholderData: keepPreviousData,
    enabled: !!me,
  });
  // Uye kendi borcunu gorur; personel yalnizca bir uye secince.
  const debtMember = staff ? query.member : "";
  const debt = useQuery({
    queryKey: ["fines", "borc", debtMember],
    queryFn: () => api<DebtSummary>("/ceza/borc/", { params: { member: debtMember } }),
    enabled: !!me && (!staff || debtMember !== ""),
    retry: false,
  });
  const refresh = () => qc.invalidateQueries({ queryKey: ["fines"] });

  const collect = useMutation({
    mutationFn: (id: number) => api<Fine>(`/ceza/${id}/tahsil/`, { method: "POST" }),
    onSuccess: (fine) => {
      setNotice(`${fine.member_name} · ${fine.book_title}: ${formatCurrency(fine.amount)} tahsil edildi.`);
      refresh();
    },
  });
  const cancel = useMutation({
    mutationFn: ({ id, reason }: { id: number; reason: string }) => api<Fine>(`/ceza/${id}/iptal/`, { method: "POST", body: { reason } }),
    onSuccess: (fine) => {
      setNotice(`${fine.member_name} · ${fine.book_title}: ${formatCurrency(fine.amount)} ceza iptal edildi.`);
      setCancelling(null);
      refresh();
    },
  });

  function submitCancel(e: FormEvent) {
    e.preventDefault();
    if (cancelling) cancel.mutate(cancelling);
  }

  function act(fn: () => void) {
    setNotice("");
    collect.reset();
    cancel.reset();
    fn();
  }

  return (
    <>
      <div className="grid gap-1">
        <h1 className="text-xl font-semibold">{staff ? "Cezalar ve tahsilat" : "Cezalarım ve borcum"}</h1>
        <p className="text-sm text-muted-foreground">
          Gecikme cezası her gün için ödünç başına tavanla sınırlıdır. Borç limite ulaşınca üyelik askıya alınır, borç ödenince otomatik
          açılır.
        </p>
      </div>

      {debt.data && <DebtCard debt={debt.data} />}
      {staff && debtMember !== "" && <ErrorAlert error={debt.error} />}

      <Card>
        <CardContent className="grid gap-4">
          <div className="flex flex-wrap items-end gap-3">
            <Label>
              Durum
              <Select id="fine-status" value={query.status} onChange={(e) => setQuery({ ...query, status: e.target.value, page: 1 })}>
                <option value="">Tümü</option>
                <option value="ODENMEDI">Ödenmedi</option>
                <option value="ODENDI">Ödendi</option>
                <option value="IPTAL">İptal</option>
              </Select>
            </Label>
            {staff && (
              <>
                <Label>
                  Tür
                  <Select id="fine-type" value={query.type} onChange={(e) => setQuery({ ...query, type: e.target.value, page: 1 })}>
                    <option value="">Tümü</option>
                    <option value="GECIKME">Gecikme</option>
                    <option value="KAYIP">Kayıp</option>
                    <option value="HASAR">Hasar</option>
                  </Select>
                </Label>
                <Label>
                  Üye no
                  <Input
                    id="fine-member"
                    inputMode="numeric"
                    className="w-32"
                    value={query.member}
                    onChange={(e) => setQuery({ ...query, member: e.target.value.replace(/\D/g, ""), page: 1 })}
                  />
                </Label>
              </>
            )}
          </div>
          <ErrorAlert error={list.error ?? collect.error ?? cancel.error} />
          {notice && <SuccessAlert>{notice}</SuccessAlert>}

          {cancelling && (
            <form className="flex flex-wrap items-end gap-3 rounded-md border bg-muted/40 p-3" onSubmit={submitCancel}>
              <Label className="min-w-64 flex-1">
                İptal gerekçesi (audit log'a yazılır)
                <Input
                  id="cancel-reason"
                  required
                  autoFocus
                  maxLength={300}
                  value={cancelling.reason}
                  onChange={(e) => setCancelling({ ...cancelling, reason: e.target.value })}
                />
              </Label>
              <Button type="submit" variant="destructive" disabled={cancel.isPending || !cancelling.reason.trim()}>
                İptal et
              </Button>
              <Button type="button" variant="ghost" onClick={() => setCancelling(null)}>
                Vazgeç
              </Button>
            </form>
          )}

          <Table>
            <thead>
              <tr>
                {staff && <Th>Üye</Th>}
                <Th>Kitap</Th>
                <Th>Tür</Th>
                <Th className="text-right">Tutar</Th>
                <Th>Durum</Th>
                <Th>Tarih</Th>
                {staff && <Th />}
              </tr>
            </thead>
            <tbody>
              {(list.data?.results ?? []).map((fine) => (
                <tr key={fine.id}>
                  {staff && (
                    <Td>
                      {fine.member_name} <span className="text-muted-foreground">#{fine.member}</span>
                    </Td>
                  )}
                  <Td>
                    {fine.book_title} <span className="text-muted-foreground">{fine.copy_barcode}</span>
                  </Td>
                  <Td>{fine.type_display}</Td>
                  <Td className="text-right tabular-nums">{formatCurrency(fine.amount)}</Td>
                  <Td>
                    <Badge tone={STATUS_TONE[fine.status]}>{fine.status_display}</Badge>
                    {fine.status === "IPTAL" && fine.cancel_reason && (
                      <p className="mt-1 text-xs text-muted-foreground">Gerekçe: {fine.cancel_reason}</p>
                    )}
                  </Td>
                  <Td className="whitespace-nowrap">
                    {formatDateTime(fine.created_at)}
                    {fine.paid_date && <p className="text-xs text-muted-foreground">Ödendi: {formatDate(fine.paid_date)}</p>}
                  </Td>
                  {staff && (
                    <Td className="whitespace-nowrap text-right">
                      {fine.status === "ODENMEDI" && (
                        <div className="flex justify-end gap-2">
                          <Button size="sm" disabled={collect.isPending} onClick={() => act(() => collect.mutate(fine.id))}>
                            Tahsil et
                          </Button>
                          {admin && (
                            <Button variant="outline" size="sm" onClick={() => act(() => setCancelling({ id: fine.id, reason: "" }))}>
                              İptal
                            </Button>
                          )}
                        </div>
                      )}
                    </Td>
                  )}
                </tr>
              ))}
              {list.data && list.data.results.length === 0 && (
                <tr>
                  <Td colSpan={staff ? 7 : 5} className="py-6 text-center text-muted-foreground">
                    Kayıtlı ceza yok.
                  </Td>
                </tr>
              )}
            </tbody>
          </Table>
          <Pager page={query.page} count={list.data?.count ?? 0} onChange={(page) => setQuery({ ...query, page })} />
        </CardContent>
      </Card>
    </>
  );
}

function DebtCard({ debt }: { debt: DebtSummary }) {
  const total = Number(debt.total);
  const limit = Number(debt.limit);
  const over = total >= limit;
  return (
    <Card>
      <CardHeader>
        <CardTitle>Borç özeti</CardTitle>
      </CardHeader>
      <CardContent className="grid gap-4 sm:grid-cols-4">
        <Stat label="Ödenmemiş cezalar" value={formatCurrency(debt.unpaid_fines)} />
        <Stat label="Biriken gecikme" value={formatCurrency(debt.accrued_late_fees)} hint="İade edilmemiş geciken kitaplar" />
        <Stat label="Toplam borç" value={formatCurrency(debt.total)} strong tone={over ? "text-destructive" : undefined} />
        <Stat label="Borç limiti" value={formatCurrency(debt.limit)} />
        {debt.status === "ASKIDA" && (
          <p role="status" className="rounded-md border border-destructive/30 bg-destructive/8 px-3 py-2 text-sm text-destructive sm:col-span-4">
            Üyelik askıda ({debt.suspension_reason === "BORC" ? "borç limiti" : "kütüphaneci kararı"}).
            {debt.suspension_reason === "BORC" && " Borç limitin altına inince otomatik olarak açılır."}
          </p>
        )}
      </CardContent>
    </Card>
  );
}

function Stat({ label, value, hint, strong, tone }: { label: string; value: string; hint?: string; strong?: boolean; tone?: string }) {
  return (
    <div className="grid gap-0.5">
      <span className="text-xs text-muted-foreground">{label}</span>
      <span className={`tabular-nums ${strong ? "text-lg font-semibold" : "text-base"} ${tone ?? ""}`}>{value}</span>
      {hint && <span className="text-xs text-muted-foreground">{hint}</span>}
    </div>
  );
}
