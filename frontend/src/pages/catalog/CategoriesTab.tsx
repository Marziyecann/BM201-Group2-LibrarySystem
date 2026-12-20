import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";

import { ErrorAlert } from "@/components/feedback";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input, Label, Select } from "@/components/ui/input";
import { Table, Td, Th } from "@/components/ui/table";
import { api } from "@/lib/api";
import type { Category } from "@/lib/types";

type Props = {
  categories: Category[] | undefined;
  onNotice: (message: string) => void;
};

/** KT-4 Kategori yonetimi sekmesi (ust kategori secimi ve izole hata mesaji ile). */
export function CategoriesTab({ categories, onNotice }: Props) {
  const qc = useQueryClient();
  const [catEdit, setCatEdit] = useState<{ id: number | null; name: string; parent: string }>({
    id: null,
    name: "",
    parent: "",
  });

  const saveCategory = useMutation({
    mutationFn: () => {
      const body = { name: catEdit.name.trim(), parent: catEdit.parent ? Number(catEdit.parent) : null };
      return catEdit.id
        ? api<Category>(`/katalog/categories/${catEdit.id}/`, { method: "PATCH", body })
        : api<Category>("/katalog/categories/", { method: "POST", body });
    },
    onSuccess: (c) => {
      onNotice(catEdit.id ? `Kategori "${c.name}" güncellendi.` : `Kategori "${c.name}" eklendi.`);
      setCatEdit({ id: null, name: "", parent: "" });
      qc.invalidateQueries({ queryKey: ["katalog-categories"] });
    },
  });

  const deleteCategory = useMutation({
    mutationFn: (id: number) => api<void>(`/katalog/categories/${id}/`, { method: "DELETE" }),
    onSuccess: () => {
      onNotice("Kategori silindi.");
      qc.invalidateQueries({ queryKey: ["katalog-categories"] });
    },
  });

  return (
    <Card>
      <CardHeader>
        <CardTitle>Kategori yönetimi (KT-4)</CardTitle>
      </CardHeader>
      <CardContent className="grid gap-4">
        <ErrorAlert error={saveCategory.error || deleteCategory.error} />

        <form
          className="flex flex-wrap items-end gap-3"
          onSubmit={(e) => {
            e.preventDefault();
            onNotice("");
            deleteCategory.reset();
            saveCategory.mutate();
          }}
        >
          <Label className="min-w-52 flex-1">
            {catEdit.id ? "Kategori adını düzenle" : "Yeni kategori adı"}
            <Input required value={catEdit.name} onChange={(e) => setCatEdit({ ...catEdit, name: e.target.value })} />
          </Label>
          <Label>
            Üst kategori (isteğe bağlı)
            <Select value={catEdit.parent} onChange={(e) => setCatEdit({ ...catEdit, parent: e.target.value })}>
              <option value="">Yok (ana kategori)</option>
              {categories
                ?.filter((c) => c.id !== catEdit.id)
                .map((c) => (
                  <option key={c.id} value={c.id}>
                    {c.name}
                  </option>
                ))}
            </Select>
          </Label>
          <Button type="submit" disabled={saveCategory.isPending}>
            {catEdit.id ? "Güncelle" : "Ekle"}
          </Button>
          {catEdit.id && (
            <Button
              type="button"
              variant="outline"
              onClick={() => {
                saveCategory.reset();
                setCatEdit({ id: null, name: "", parent: "" });
              }}
            >
              İptal
            </Button>
          )}
        </form>

        <Table>
          <thead>
            <tr>
              <Th>Kategori</Th>
              <Th>Üst kategori</Th>
              <Th>Kitap sayısı</Th>
              <Th />
            </tr>
          </thead>
          <tbody>
            {categories?.map((c) => (
              <tr key={c.id}>
                <Td className="font-medium">{c.name}</Td>
                <Td>{c.parent_name ?? "—"}</Td>
                <Td>{c.book_count ?? 0}</Td>
                <Td className="text-right">
                  <div className="flex justify-end gap-2">
                    <Button
                      size="sm"
                      variant="outline"
                      onClick={() => {
                        saveCategory.reset();
                        deleteCategory.reset();
                        setCatEdit({ id: c.id, name: c.name, parent: c.parent ? String(c.parent) : "" });
                      }}
                    >
                      Düzenle
                    </Button>
                    <Button
                      size="sm"
                      variant="outline"
                      disabled={deleteCategory.isPending}
                      onClick={() => {
                        onNotice("");
                        saveCategory.reset();
                        deleteCategory.mutate(c.id);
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
      </CardContent>
    </Card>
  );
}
