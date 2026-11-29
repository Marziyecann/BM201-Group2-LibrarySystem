import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";

import { useMe } from "@/auth/auth";
import { ErrorAlert, TemporaryPassword } from "@/components/feedback";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input, Label, Select } from "@/components/ui/input";
import { Table, Td, Th } from "@/components/ui/table";
import { api, type Page } from "@/lib/api";
import type { Staff } from "@/lib/types";
import { formatDate } from "@/lib/utils";

const EMPTY = { username: "", email: "", first_name: "", last_name: "", role: "Kütüphaneci" };

/** K-3 personel hesabi yonetimi (yalnizca Admin). Hesap silinmez, pasiflestirilir. */
export function StaffPage() {
  const qc = useQueryClient();
  const { data: me } = useMe();
  const [form, setForm] = useState(EMPTY);
  const [created, setCreated] = useState<Staff | null>(null);
  const list = useQuery({ queryKey: ["staff"], queryFn: () => api<Page<Staff>>("/kimlik/staff/") });

  const create = useMutation({
    mutationFn: (body: typeof EMPTY) => api<Staff>("/kimlik/staff/", { method: "POST", body }),
    onSuccess: (staff) => {
      setCreated(staff);
      setForm(EMPTY);
      qc.invalidateQueries({ queryKey: ["staff"] });
    },
  });
  const update = useMutation({
    mutationFn: ({ id, ...body }: Partial<Staff> & { id: number }) => api<Staff>(`/kimlik/staff/${id}/`, { method: "PATCH", body }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["staff"] }),
  });

  function submit(e: FormEvent) {
    e.preventDefault();
    create.mutate(form);
  }
  const set = (key: keyof typeof EMPTY) => (e: { target: { value: string } }) => setForm({ ...form, [key]: e.target.value });

  return (
    <>
      <h1 className="text-xl font-semibold">Personel hesapları</h1>
      <Card>
        <CardHeader>
          <CardTitle>Yeni personel</CardTitle>
        </CardHeader>
        <CardContent className="grid gap-4">
          {created?.temporary_password && (
            <TemporaryPassword username={created.username} password={created.temporary_password} onClose={() => setCreated(null)} />
          )}
          <form className="grid gap-3 sm:grid-cols-2 lg:grid-cols-5" onSubmit={submit}>
            <Label>
              Kullanıcı adı
              <Input id="staff-username" required value={form.username} onChange={set("username")} />
            </Label>
            <Label>
              E-posta
              <Input id="staff-email" type="email" value={form.email} onChange={set("email")} />
            </Label>
            <Label>
              Ad
              <Input id="staff-first" value={form.first_name} onChange={set("first_name")} />
            </Label>
            <Label>
              Soyad
              <Input id="staff-last" value={form.last_name} onChange={set("last_name")} />
            </Label>
            <Label>
              Rol
              <Select id="staff-role" value={form.role} onChange={set("role")}>
                <option>Kütüphaneci</option>
                <option>Admin</option>
              </Select>
            </Label>
            <div className="sm:col-span-2 lg:col-span-5">
              <Button type="submit" disabled={create.isPending}>
                Hesap aç
              </Button>
            </div>
          </form>
          <ErrorAlert error={create.error} />
        </CardContent>
      </Card>

      <Card>
        <CardContent>
          <ErrorAlert error={list.error ?? update.error} />
          <Table>
            <thead>
              <tr>
                <Th>Kullanıcı adı</Th>
                <Th>Ad soyad</Th>
                <Th>E-posta</Th>
                <Th>Rol</Th>
                <Th>Durum</Th>
                <Th>Son giriş</Th>
              </tr>
            </thead>
            <tbody>
              {list.data?.results.map((s) => {
                const self = s.id === me?.id;
                return (
                  <tr key={s.id}>
                    <Td className="font-medium">{s.username}</Td>
                    <Td>{`${s.first_name} ${s.last_name}`.trim() || "—"}</Td>
                    <Td>{s.email || "—"}</Td>
                    <Td>
                      <Select
                        aria-label={`${s.username} rolü`}
                        value={s.role ?? ""}
                        disabled={self}
                        onChange={(e) => update.mutate({ id: s.id, role: e.target.value as Staff["role"] })}
                      >
                        <option>Kütüphaneci</option>
                        <option>Admin</option>
                      </Select>
                    </Td>
                    <Td>
                      <div className="flex items-center gap-2">
                        <Badge tone={s.is_active ? "success" : "neutral"}>{s.is_active ? "Aktif" : "Pasif"}</Badge>
                        {!self && (
                          <Button variant="ghost" size="sm" onClick={() => update.mutate({ id: s.id, is_active: !s.is_active })}>
                            {s.is_active ? "Pasifleştir" : "Aktifleştir"}
                          </Button>
                        )}
                      </div>
                    </Td>
                    <Td>{formatDate(s.last_login)}</Td>
                  </tr>
                );
              })}
            </tbody>
          </Table>
        </CardContent>
      </Card>
    </>
  );
}
