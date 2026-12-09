import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { Bar, BarChart, CartesianGrid, Cell, Pie, PieChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";

import { ErrorAlert } from "@/components/feedback";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input, Label, Select } from "@/components/ui/input";
import { Table, Td, Th } from "@/components/ui/table";
import { api } from "@/lib/api";
import type { DashboardReport, OverdueFinesReport, PopularReport } from "@/lib/types";
import { buildExportUrl, formatCurrency, formatDate } from "@/lib/utils";

type Tab = "dashboard" | "populer" | "geciken";

const PIE_COLORS = ["#16a34a", "#2563eb", "#d97706", "#dc2626", "#ea580c", "#64748b"];

function StatCard({ label, value, sub }: { label: string; value: string | number; sub?: string }) {
  return (
    <Card>
      <CardContent className="grid gap-1">
        <span className="text-xs font-medium text-muted-foreground">{label}</span>
        <span className="text-2xl font-semibold tabular-nums">{value}</span>
        {sub && <span className="text-xs text-muted-foreground">{sub}</span>}
      </CardContent>
    </Card>
  );
}

function ExportLinks({ reportType, params }: { reportType: string; params?: Record<string, string | number> }) {
  return (
    <div className="flex gap-2">
      <a
        href={buildExportUrl(`/rapor/export/${reportType}/csv/`, params)}
        className="inline-flex h-8 items-center rounded-md border bg-card px-3 text-xs font-medium hover:bg-muted"
      >
        CSV indir
      </a>
      <a
        href={buildExportUrl(`/rapor/export/${reportType}/pdf/`, params)}
        className="inline-flex h-8 items-center rounded-md border bg-card px-3 text-xs font-medium hover:bg-muted"
      >
        PDF indir
      </a>
    </div>
  );
}

/** RP-1 dashboard, RP-2 populer kitap/kategori, RP-3 geciken/ceza raporu, RP-4/RP-5 CSV ve PDF disa aktarma. */
export function ReportsPage() {
  const [tab, setTab] = useState<Tab>("dashboard");
  const [popParams, setPopParams] = useState({ days: "", limit: "10" });
  const [fineParams, setFineParams] = useState({ date_from: "", date_to: "" });

  const dashboard = useQuery({
    queryKey: ["rapor-dashboard"],
    queryFn: () => api<DashboardReport>("/rapor/dashboard/"),
    enabled: tab === "dashboard",
  });

  const popular = useQuery({
    queryKey: ["rapor-populer", popParams],
    queryFn: () => api<PopularReport>("/rapor/populer/", { params: popParams }),
    enabled: tab === "populer",
  });

  const overdue = useQuery({
    queryKey: ["rapor-geciken", fineParams],
    queryFn: () => api<OverdueFinesReport>("/rapor/geciken-ve-cezalar/", { params: fineParams }),
    enabled: tab === "geciken",
  });

  return (
    <>
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h1 className="text-xl font-semibold">Raporlar ve Dashboard</h1>
        <div className="flex flex-wrap gap-2" role="tablist">
          <Button variant={tab === "dashboard" ? "default" : "outline"} size="sm" onClick={() => setTab("dashboard")}>
            Dashboard
          </Button>
          <Button variant={tab === "populer" ? "default" : "outline"} size="sm" onClick={() => setTab("populer")}>
            Popüler Kitap ve Kategoriler
          </Button>
          <Button variant={tab === "geciken" ? "default" : "outline"} size="sm" onClick={() => setTab("geciken")}>
            Gecikenler ve Cezalar
          </Button>
        </div>
      </div>

      {tab === "dashboard" && (
        <div className="grid gap-6">
          <div className="flex justify-end">
            <ExportLinks reportType="dashboard" />
          </div>
          <ErrorAlert error={dashboard.error} />
          {dashboard.data && (
            <>
              <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
                <StatCard
                  label="Kitaplar"
                  value={dashboard.data.active_books}
                  sub={`Toplam ${dashboard.data.total_books} kayıt`}
                />
                <StatCard
                  label="Nüshalar"
                  value={dashboard.data.total_copies}
                  sub={`${dashboard.data.available_copies} müsait · ${dashboard.data.borrowed_copies} ödünçte · ${dashboard.data.reserved_copies} ayrıldı`}
                />
                <StatCard
                  label="Üyeler"
                  value={dashboard.data.active_members}
                  sub={`${dashboard.data.suspended_members} askıda · toplam ${dashboard.data.total_members}`}
                />
                <StatCard
                  label="Aktif Ödünç"
                  value={dashboard.data.active_loans}
                  sub={`${dashboard.data.overdue_loans} geciken · toplam ${dashboard.data.total_loans}`}
                />
                <StatCard
                  label="Aktif Rezervasyon"
                  value={dashboard.data.active_reservations}
                  sub={`${dashboard.data.waiting_reservations} bekliyor · ${dashboard.data.ready_reservations} hazır`}
                />
                <StatCard
                  label="Kayıp / Hasarlı Nüsha"
                  value={dashboard.data.lost_copies + dashboard.data.damaged_copies}
                  sub={`${dashboard.data.lost_copies} kayıp · ${dashboard.data.damaged_copies} hasarlı · ${dashboard.data.inactive_copies} hizmet dışı`}
                />
                <StatCard
                  label="Ödenmemiş Ceza"
                  value={formatCurrency(dashboard.data.unpaid_fines_total)}
                  sub={`${dashboard.data.unpaid_fines_count} adet`}
                />
                <StatCard label="Tahsil Edilen Ceza" value={formatCurrency(dashboard.data.paid_fines_total)} />
              </div>

              <div className="grid gap-6 lg:grid-cols-2">
                <Card>
                  <CardHeader>
                    <CardTitle>Son 12 Aylık Ödünç Sayıları</CardTitle>
                  </CardHeader>
                  <CardContent className="h-72">
                    <ResponsiveContainer width="100%" height="100%">
                      <BarChart data={dashboard.data.monthly_loans}>
                        <CartesianGrid strokeDasharray="3 3" />
                        <XAxis dataKey="month" tick={{ fontSize: 11 }} />
                        <YAxis allowDecimals={false} tick={{ fontSize: 11 }} />
                        <Tooltip />
                        <Bar dataKey="count" name="Ödünç" fill="#2563eb" radius={[4, 4, 0, 0]} />
                      </BarChart>
                    </ResponsiveContainer>
                  </CardContent>
                </Card>

                <Card>
                  <CardHeader>
                    <CardTitle>Nüsha Durum Dağılımı</CardTitle>
                  </CardHeader>
                  <CardContent className="h-72">
                    <ResponsiveContainer width="100%" height="100%">
                      <PieChart>
                        <Pie
                          data={dashboard.data.copy_status_distribution.filter((d) => d.count > 0)}
                          dataKey="count"
                          nameKey="label"
                          cx="50%"
                          cy="50%"
                          outerRadius={88}
                          label={({ name, value }) => `${name}: ${value}`}
                        >
                          {dashboard.data.copy_status_distribution.map((entry, idx) => (
                            <Cell key={entry.status} fill={PIE_COLORS[idx % PIE_COLORS.length]} />
                          ))}
                        </Pie>
                        <Tooltip />
                      </PieChart>
                    </ResponsiveContainer>
                  </CardContent>
                </Card>
              </div>
            </>
          )}
        </div>
      )}

      {tab === "populer" && (
        <div className="grid gap-6">
          <div className="flex flex-wrap items-end justify-between gap-3">
            <div className="flex flex-wrap gap-3">
              <Label>
                Dönem
                <Select
                  id="pop-days"
                  value={popParams.days}
                  onChange={(e) => setPopParams({ ...popParams, days: e.target.value })}
                >
                  <option value="">Tüm zamanlar</option>
                  <option value="30">Son 30 gün</option>
                  <option value="90">Son 90 gün</option>
                  <option value="365">Son 1 yıl</option>
                </Select>
              </Label>
              <Label>
                Kayıt sayısı
                <Select
                  id="pop-limit"
                  value={popParams.limit}
                  onChange={(e) => setPopParams({ ...popParams, limit: e.target.value })}
                >
                  <option value="5">İlk 5</option>
                  <option value="10">İlk 10</option>
                  <option value="20">İlk 20</option>
                </Select>
              </Label>
            </div>
            <ExportLinks reportType="populer" params={popParams} />
          </div>

          <ErrorAlert error={popular.error} />

          {popular.data && (
            <>
              <Card>
                <CardHeader>
                  <CardTitle>En Çok Ödünç Alınan Kategoriler</CardTitle>
                </CardHeader>
                <CardContent className="grid gap-4 lg:grid-cols-2">
                  <div className="h-64">
                    <ResponsiveContainer width="100%" height="100%">
                      <BarChart data={popular.data.top_categories} layout="vertical">
                        <CartesianGrid strokeDasharray="3 3" />
                        <XAxis type="number" allowDecimals={false} tick={{ fontSize: 11 }} />
                        <YAxis type="category" dataKey="name" width={110} tick={{ fontSize: 11 }} />
                        <Tooltip />
                        <Bar dataKey="loan_count" name="Ödünç" fill="#0f766e" radius={[0, 4, 4, 0]} />
                      </BarChart>
                    </ResponsiveContainer>
                  </div>
                  <Table>
                    <thead>
                      <tr>
                        <Th>Kategori</Th>
                        <Th className="text-right">Ödünç Sayısı</Th>
                      </tr>
                    </thead>
                    <tbody>
                      {popular.data.top_categories.map((c) => (
                        <tr key={c.category_id}>
                          <Td className="font-medium">{c.name}</Td>
                          <Td className="text-right tabular-nums">{c.loan_count}</Td>
                        </tr>
                      ))}
                    </tbody>
                  </Table>
                </CardContent>
              </Card>

              <Card>
                <CardHeader>
                  <CardTitle>En Çok Ödünç Alınan Kitaplar</CardTitle>
                </CardHeader>
                <CardContent>
                  {!popular.data.top_books.length ? (
                    <p className="py-4 text-center text-sm text-muted-foreground">Kayıt bulunamadı.</p>
                  ) : (
                    <Table>
                      <thead>
                        <tr>
                          <Th>Kitap</Th>
                          <Th>Yazar</Th>
                          <Th className="text-right">Ödünç</Th>
                          <Th className="text-right">Müsait Nüsha</Th>
                        </tr>
                      </thead>
                      <tbody>
                        {popular.data.top_books.map((b) => (
                          <tr key={b.book_id}>
                            <Td className="font-medium">
                              {b.turkish_title || b.title}
                              {b.turkish_title && b.turkish_title !== b.title && (
                                <span className="ml-1 text-xs text-muted-foreground">({b.title})</span>
                              )}
                            </Td>
                            <Td className="text-muted-foreground">{b.authors || "—"}</Td>
                            <Td className="text-right tabular-nums font-medium">{b.loan_count}</Td>
                            <Td className="text-right tabular-nums">{b.available_copies}</Td>
                          </tr>
                        ))}
                      </tbody>
                    </Table>
                  )}
                </CardContent>
              </Card>
            </>
          )}
        </div>
      )}

      {tab === "geciken" && (
        <div className="grid gap-6">
          <div className="flex flex-wrap items-end justify-between gap-3">
            <div className="flex flex-wrap gap-3">
              <Label>
                Ceza başlangıç
                <Input
                  id="fine-from"
                  type="date"
                  value={fineParams.date_from}
                  onChange={(e) => setFineParams({ ...fineParams, date_from: e.target.value })}
                />
              </Label>
              <Label>
                Ceza bitiş
                <Input
                  id="fine-to"
                  type="date"
                  value={fineParams.date_to}
                  onChange={(e) => setFineParams({ ...fineParams, date_to: e.target.value })}
                />
              </Label>
            </div>
            <div className="flex flex-wrap gap-4">
              <div className="grid gap-1">
                <span className="text-xs text-muted-foreground">Gecikenler</span>
                <ExportLinks reportType="geciken" />
              </div>
              <div className="grid gap-1">
                <span className="text-xs text-muted-foreground">Cezalar</span>
                <ExportLinks reportType="cezalar" params={fineParams} />
              </div>
            </div>
          </div>

          <ErrorAlert error={overdue.error} />

          {overdue.data && (
            <>
              <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
                <StatCard
                  label="Geciken Ödünç"
                  value={overdue.data.summary.overdue_count}
                  sub={`Biriken: ${formatCurrency(overdue.data.summary.accrued_late_fee_total)}`}
                />
                <StatCard
                  label="Ödenmemiş Ceza"
                  value={formatCurrency(overdue.data.summary.unpaid_fines_total)}
                  sub={`${overdue.data.summary.unpaid_fines_count} kayıt`}
                />
                <StatCard
                  label="Tahsil Edilen Ceza"
                  value={formatCurrency(overdue.data.summary.paid_fines_total)}
                  sub={`${overdue.data.summary.paid_fines_count} kayıt`}
                />
                <StatCard
                  label="İptal Edilen Ceza"
                  value={formatCurrency(overdue.data.summary.cancelled_fines_total)}
                  sub={`${overdue.data.summary.cancelled_fines_count} kayıt`}
                />
              </div>

              <Card>
                <CardHeader>
                  <CardTitle>Geciken Aktif Ödünçler</CardTitle>
                </CardHeader>
                <CardContent>
                  {!overdue.data.overdue_loans.length ? (
                    <p className="py-4 text-center text-sm text-muted-foreground">Geciken ödünç yok.</p>
                  ) : (
                    <Table>
                      <thead>
                        <tr>
                          <Th>Barkod</Th>
                          <Th>Kitap</Th>
                          <Th>Üye</Th>
                          <Th>Son Teslim</Th>
                          <Th className="text-right">Gecikme</Th>
                          <Th className="text-right">Biriken Ceza</Th>
                        </tr>
                      </thead>
                      <tbody>
                        {overdue.data.overdue_loans.map((o) => (
                          <tr key={o.loan_id}>
                            <Td className="font-mono text-xs">{o.copy_barcode}</Td>
                            <Td className="font-medium">{o.book_title}</Td>
                            <Td>
                              {o.member_name} <span className="text-muted-foreground">#{o.member_id}</span>
                            </Td>
                            <Td className="tabular-nums text-destructive">{formatDate(o.due_date)}</Td>
                            <Td className="text-right tabular-nums">{o.overdue_days} gün</Td>
                            <Td className="text-right tabular-nums font-medium">{formatCurrency(o.accrued_fee)}</Td>
                          </tr>
                        ))}
                      </tbody>
                    </Table>
                  )}
                </CardContent>
              </Card>

              <Card>
                <CardHeader>
                  <CardTitle>Ceza Kayıtları</CardTitle>
                </CardHeader>
                <CardContent>
                  {!overdue.data.recent_fines.length ? (
                    <p className="py-4 text-center text-sm text-muted-foreground">Ceza kaydı yok.</p>
                  ) : (
                    <Table>
                      <thead>
                        <tr>
                          <Th>Üye</Th>
                          <Th>Kitap</Th>
                          <Th>Tür</Th>
                          <Th className="text-right">Tutar</Th>
                          <Th>Durum</Th>
                          <Th>Ödeme Tarihi</Th>
                          <Th>Gerekçe</Th>
                        </tr>
                      </thead>
                      <tbody>
                        {overdue.data.recent_fines.map((f) => (
                          <tr key={f.fine_id}>
                            <Td>{f.member_name}</Td>
                            <Td className="max-w-56 truncate">{f.book_title}</Td>
                            <Td>{f.type_display}</Td>
                            <Td className="text-right tabular-nums font-medium">{formatCurrency(f.amount)}</Td>
                            <Td>
                              <Badge tone={f.status === "ODENDI" ? "success" : f.status === "ODENMEDI" ? "danger" : "neutral"}>
                                {f.status_display}
                              </Badge>
                            </Td>
                            <Td className="tabular-nums">{formatDate(f.paid_date)}</Td>
                            <Td className="text-muted-foreground">{f.cancel_reason || "—"}</Td>
                          </tr>
                        ))}
                      </tbody>
                    </Table>
                  )}
                </CardContent>
              </Card>
            </>
          )}
        </div>
      )}
    </>
  );
}
