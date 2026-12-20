import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";

import { ErrorAlert, Pager } from "@/components/feedback";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input, Label } from "@/components/ui/input";
import { Table, Td, Th } from "@/components/ui/table";
import { api, type Page } from "@/lib/api";

type NamedEntity = {
  id: number;
  name: string;
  book_count?: number;
};

type Props = {
  endpoint: string;
  queryKey: string;
  pickerQueryKey: string;
  title: string;
  entityLabel: string;
  searchPlaceholder: string;
  onNotice: (message: string) => void;
};

/** Yazar ve yayinevi yonetimi icin ortak, hata alani yalitilmis CRUD sekmesi. */
export function NamedEntityTab({
  endpoint,
  queryKey,
  pickerQueryKey,
  title,
  entityLabel,
  searchPlaceholder,
  onNotice,
}: Props) {
  const qc = useQueryClient();
  const [search, setSearch] = useState("");
  const [page, setPage] = useState(1);
  const [edit, setEdit] = useState<{ id: number | null; name: string }>({ id: null, name: "" });

  const list = useQuery({
    queryKey: [queryKey, search, page],
    queryFn: () => api<Page<NamedEntity>>(endpoint, { params: { search: search.trim(), page } }),
    placeholderData: keepPreviousData,
  });

  const save = useMutation({
    mutationFn: () =>
      edit.id
        ? api<NamedEntity>(`${endpoint}${edit.id}/`, { method: "PATCH", body: { name: edit.name.trim() } })
        : api<NamedEntity>(endpoint, { method: "POST", body: { name: edit.name.trim() } }),
    onSuccess: (saved) => {
      onNotice(edit.id ? `${entityLabel} "${saved.name}" güncellendi.` : `${entityLabel} "${saved.name}" eklendi.`);
      setEdit({ id: null, name: "" });
      qc.invalidateQueries({ queryKey: [queryKey] });
      qc.invalidateQueries({ queryKey: [pickerQueryKey] });
    },
  });

  const remove = useMutation({
    mutationFn: (id: number) => api<void>(`${endpoint}${id}/`, { method: "DELETE" }),
    onSuccess: () => {
      onNotice(`${entityLabel} silindi.`);
      qc.invalidateQueries({ queryKey: [queryKey] });
      qc.invalidateQueries({ queryKey: [pickerQueryKey] });
    },
  });

  const lower = entityLabel.toLocaleLowerCase("tr-TR");

  return (
    <Card>
      <CardHeader>
        <CardTitle>{title}</CardTitle>
      </CardHeader>
      <CardContent className="grid gap-4">
        <ErrorAlert error={list.error || save.error || remove.error} />

        <form
          className="flex flex-wrap items-end gap-3"
          onSubmit={(e) => {
            e.preventDefault();
            onNotice("");
            remove.reset();
            save.mutate();
          }}
        >
          <Label className="min-w-60 flex-1">
            {edit.id ? `${entityLabel} adını düzenle` : `Yeni ${lower} adı`}
            <Input required value={edit.name} onChange={(e) => setEdit({ ...edit, name: e.target.value })} />
          </Label>
          <Button type="submit" disabled={save.isPending}>
            {edit.id ? "Güncelle" : "Ekle"}
          </Button>
          {edit.id && (
            <Button
              type="button"
              variant="outline"
              onClick={() => {
                save.reset();
                setEdit({ id: null, name: "" });
              }}
            >
              İptal
            </Button>
          )}
        </form>

        <Input
          placeholder={searchPlaceholder}
          value={search}
          onChange={(e) => {
            setSearch(e.target.value);
            setPage(1);
          }}
        />

        <Table>
          <thead>
            <tr>
              <Th>{entityLabel}</Th>
              <Th>Kitap sayısı</Th>
              <Th />
            </tr>
          </thead>
          <tbody>
            {list.data?.results.map((item) => (
              <tr key={item.id}>
                <Td>{item.name}</Td>
                <Td>{item.book_count ?? 0}</Td>
                <Td className="text-right">
                  <div className="flex justify-end gap-2">
                    <Button
                      size="sm"
                      variant="outline"
                      onClick={() => {
                        save.reset();
                        remove.reset();
                        setEdit({ id: item.id, name: item.name });
                      }}
                    >
                      Düzenle
                    </Button>
                    <Button
                      size="sm"
                      variant="outline"
                      disabled={remove.isPending}
                      onClick={() => {
                        onNotice("");
                        save.reset();
                        remove.mutate(item.id);
                      }}
                    >
                      Sil
                    </Button>
                  </div>
                </Td>
              </tr>
            ))}
          </tbody>
        </Table>
        {list.data && <Pager page={page} count={list.data.count} onChange={setPage} />}
      </CardContent>
    </Card>
  );
}
