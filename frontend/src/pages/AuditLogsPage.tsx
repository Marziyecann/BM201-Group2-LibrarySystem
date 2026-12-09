import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";

import { ErrorAlert, Pager } from "@/components/feedback";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Input, Label, Select } from "@/components/ui/input";
import { Table, Td, Th } from "@/components/ui/table";
import { api, type Page } from "@/lib/api";
import type { AuditLogFilterOptions, AuditLogItem } from "@/lib/types";
import { buildExportUrl, formatDateTime } from "@/lib/utils";

/** Y-2 audit log goruntuleme, Y-3 filtreleme ve CSV/PDF disa aktarma (yalnizca Admin). */
export function AuditLogsPage() {
  const [searchInput, setSearchInput] = useState("");
  const [query, setQuery] = useState({
    action: "",
    entity: "",
    user: "",
    date_from: "",
    date_to: "",
    search: "",
    page: 1,
  });

  const filterOpts = useQuery({
    queryKey: ["audit-log-filters"],
    queryFn: () => api<AuditLogFilterOptions>("/yonetim/audit-logs/filters/"),
  });

  const list = useQuery({
    queryKey: ["audit-logs", query],
    queryFn: () => api<Page<AuditLogItem>>("/yonetim/audit-logs/", { params: query }),
    placeholderData: keepPreviousData,
  });

  function submitSearch(e: FormEvent) {
    e.preventDefault();
    setQuery({ ...query, search: searchInput.trim(), page: 1 });
  }

  function clearFilters() {
    setSearchInput("");
    setQuery({ action: "", entity: "", user: "", date_from: "", date_to: "", search: "", page: 1 });
  }

  const exportParams = {
    action: query.action,
    entity: query.entity,
    user: query.user,
    date_from: query.date_from,
    date_to: query.date_to,
    search: query.search,
  };

  return (
    <>
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h1 className="text-xl font-semibold">Audit Log</h1>
        <div className="flex gap-2">
          <a
            href={buildExportUrl("/yonetim/audit-logs/export/csv/", exportParams)}
            className="inline-flex h-8 items-center rounded-md border bg-card px-3 text-xs font-medium hover:bg-muted"
          >
            CSV indir
          </a>
          <a
            href={buildExportUrl("/yonetim/audit-logs/export/pdf/", exportParams)}
            className="inline-flex h-8 items-center rounded-md border bg-card px-3 text-xs font-medium hover:bg-muted"
          >
            PDF indir
          </a>
        </div>
      </div>

      <Card>
        <CardContent className="grid gap-4">
          <form className="grid gap-3 sm:grid-cols-2 lg:grid-cols-6" onSubmit={submitSearch}>
            <Label className="lg:col-span-2">
              Ara
              <Input
                id="audit-search"
                placeholder="İşlem, kayıt no, kullanıcı veya detay"
                value={searchInput}
                onChange={(e) => setSearchInput(e.target.value)}
              />
            </Label>
            <Label>
              İşlem
              <Select
                id="audit-action"
                value={query.action}
                onChange={(e) => setQuery({ ...query, action: e.target.value, page: 1 })}
              >
                <option value="">Tümü</option>
                {filterOpts.data?.actions.map((a) => (
                  <option key={a} value={a}>
                    {a}
                  </option>
                ))}
              </Select>
            </Label>
            <Label>
              Varlık
              <Select
                id="audit-entity"
                value={query.entity}
                onChange={(e) => setQuery({ ...query, entity: e.target.value, page: 1 })}
              >
                <option value="">Tümü</option>
                {filterOpts.data?.entities.map((ent) => (
                  <option key={ent} value={ent}>
                    {ent}
                  </option>
                ))}
              </Select>
            </Label>
            <Label>
              Kullanıcı
              <Select
                id="audit-user"
                value={query.user}
                onChange={(e) => setQuery({ ...query, user: e.target.value, page: 1 })}
              >
                <option value="">Tümü</option>
                {filterOpts.data?.users.map((u) => (
                  <option key={u.id} value={u.id}>
                    {u.username}
                  </option>
                ))}
              </Select>
            </Label>
            <div className="flex items-end gap-2">
              <Button type="submit" variant="outline">
                Ara
              </Button>
              <Button type="button" variant="ghost" onClick={clearFilters}>
                Temizle
              </Button>
            </div>
            <Label>
              Başlangıç tarihi
              <Input
                id="audit-date-from"
                type="date"
                value={query.date_from}
                onChange={(e) => setQuery({ ...query, date_from: e.target.value, page: 1 })}
              />
            </Label>
            <Label>
              Bitiş tarihi
              <Input
                id="audit-date-to"
                type="date"
                value={query.date_to}
                onChange={(e) => setQuery({ ...query, date_to: e.target.value, page: 1 })}
              />
            </Label>
          </form>

          <ErrorAlert error={list.error} />

          {!list.data?.results.length ? (
            <p className="py-6 text-center text-sm text-muted-foreground">Audit log kaydı bulunamadı.</p>
          ) : (
            <Table>
              <thead>
                <tr>
                  <Th>Tarih / Saat</Th>
                  <Th>Kullanıcı</Th>
                  <Th>İşlem</Th>
                  <Th>Varlık</Th>
                  <Th>Detay</Th>
                </tr>
              </thead>
              <tbody>
                {list.data.results.map((log) => (
                  <tr key={log.id}>
                    <Td className="whitespace-nowrap tabular-nums text-xs">{formatDateTime(log.timestamp)}</Td>
                    <Td className="font-medium">{log.username ?? "Sistem"}</Td>
                    <Td>
                      <Badge tone="info">{log.action}</Badge>
                    </Td>
                    <Td className="whitespace-nowrap font-mono text-xs">
                      {log.entity}
                      {log.entity_id ? `#${log.entity_id}` : ""}
                    </Td>
                    <Td className="max-w-md text-muted-foreground">{log.detail || "—"}</Td>
                  </tr>
                ))}
              </tbody>
            </Table>
          )}
          <Pager page={query.page} count={list.data?.count ?? 0} onChange={(page) => setQuery({ ...query, page })} />
        </CardContent>
      </Card>
    </>
  );
}
