import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { Link } from "react-router";

import { ErrorAlert, Pager } from "@/components/feedback";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Select } from "@/components/ui/input";
import { api, type Page } from "@/lib/api";
import type { NotificationItem, NotificationType } from "@/lib/types";
import { cn, formatDateTime } from "@/lib/utils";

const TYPE_TONE: Record<NotificationType, "info" | "success" | "danger"> = {
  ODUNC_VERILDI: "info",
  NUSHA_AYRILDI: "success",
  UYE_ASKIYA_ALINDI: "danger",
  UYE_AKTIFLESTI: "success",
};

/** Bildirimden ilgili sayfaya gecis. */
const TYPE_LINK: Record<NotificationType, string> = {
  ODUNC_VERILDI: "/oduncler",
  NUSHA_AYRILDI: "/rezervasyonlar",
  UYE_ASKIYA_ALINDI: "/cezalar",
  UYE_AKTIFLESTI: "/cezalar",
};

const UNREAD_KEY = ["bildirim", "okunmamis"];

/** Ust menudeki okunmamis bildirim rozeti; dakikada bir yenilenir. */
export function NotificationBell() {
  const unread = useQuery({
    queryKey: UNREAD_KEY,
    queryFn: () => api<{ count: number }>("/bildirim/okunmamis/"),
    refetchInterval: 60_000,
  });
  const count = unread.data?.count ?? 0;
  return (
    <Link
      to="/bildirimler"
      className="relative rounded-md px-2 py-1 text-sm hover:bg-muted"
      aria-label={count ? `Bildirimler, ${count} okunmamış` : "Bildirimler"}
    >
      Bildirimler
      {count > 0 && (
        <span className="ml-1.5 inline-flex min-w-5 justify-center rounded-full bg-destructive px-1.5 text-xs font-medium text-white tabular-nums">
          {count > 99 ? "99+" : count}
        </span>
      )}
    </Link>
  );
}

/** B-1 uygulama ici bildirimler (/bildirimler). Herkes yalnizca kendi bildirimlerini gorur. */
export function NotificationsPage() {
  const qc = useQueryClient();
  const [query, setQuery] = useState({ is_read: "", page: 1 });
  const list = useQuery({
    queryKey: ["bildirim", "liste", query],
    queryFn: () => api<Page<NotificationItem>>("/bildirim/", { params: query }),
    placeholderData: keepPreviousData,
  });
  const refresh = () => qc.invalidateQueries({ queryKey: ["bildirim"] });
  const markRead = useMutation({
    mutationFn: (id: number) => api<NotificationItem>(`/bildirim/${id}/okundu/`, { method: "POST" }),
    onSuccess: refresh,
  });
  const markAll = useMutation({
    mutationFn: () => api<{ updated: number }>("/bildirim/hepsini_oku/", { method: "POST" }),
    onSuccess: refresh,
  });
  const items = list.data?.results ?? [];

  return (
    <>
      <div className="flex flex-wrap items-end justify-between gap-3">
        <h1 className="text-xl font-semibold">Bildirimler</h1>
        <div className="flex items-center gap-2">
          <Select
            aria-label="Bildirim filtresi"
            value={query.is_read}
            onChange={(e) => setQuery({ is_read: e.target.value, page: 1 })}
          >
            <option value="">Tümü</option>
            <option value="false">Okunmamış</option>
            <option value="true">Okunmuş</option>
          </Select>
          <Button variant="outline" size="sm" disabled={markAll.isPending} onClick={() => markAll.mutate()}>
            Tümünü okundu yap
          </Button>
        </div>
      </div>
      <ErrorAlert error={list.error ?? markRead.error ?? markAll.error} />
      <Card>
        <CardContent className="grid gap-0 p-0">
          {items.length === 0 && list.data && <p className="px-5 py-6 text-center text-sm text-muted-foreground">Bildirim yok.</p>}
          <ul>
            {items.map((n) => (
              <li key={n.id} className={cn("flex flex-wrap items-start gap-3 border-b px-5 py-3 last:border-b-0", !n.is_read && "bg-primary/5")}>
                <div className="grid min-w-0 flex-1 gap-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <Badge tone={TYPE_TONE[n.type]}>{n.type_display}</Badge>
                    <span className="text-xs text-muted-foreground">{formatDateTime(n.created_at)}</span>
                    {!n.is_read && <span className="text-xs font-medium text-primary">Yeni</span>}
                  </div>
                  <p className="text-sm">{n.message}</p>
                </div>
                <div className="flex gap-2">
                  <Link to={TYPE_LINK[n.type]} className="rounded-md px-2 py-1 text-xs text-primary hover:bg-muted">
                    Git
                  </Link>
                  {!n.is_read && (
                    <Button variant="ghost" size="sm" disabled={markRead.isPending} onClick={() => markRead.mutate(n.id)}>
                      Okundu
                    </Button>
                  )}
                </div>
              </li>
            ))}
          </ul>
        </CardContent>
      </Card>
      <Pager page={query.page} count={list.data?.count ?? 0} onChange={(page) => setQuery({ ...query, page })} />
    </>
  );
}
