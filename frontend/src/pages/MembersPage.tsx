import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";
import { Link } from "react-router";

import { ErrorAlert, Pager, TemporaryPassword } from "@/components/feedback";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input, Label, Select } from "@/components/ui/input";
import { Table, Td, Th } from "@/components/ui/table";
import { api, type Page } from "@/lib/api";
import type { Member } from "@/lib/types";
import { formatDate } from "@/lib/utils";

type MemberForm = { name: string; email: string; phone: string };
const EMPTY: MemberForm = { name: "", email: "", phone: "" };

/** U-1 uye kaydi + giris hesabi, U-2 arama ve duzenleme, U-3 elle askiya alma / aktiflestirme.
 * Uyenin adina tiklaninca U-4 detay ekrani (/uyeler/:id) acilir. */
export function MembersPage() {
  const qc = useQueryClient();
  const [search, setSearch] = useState("");
  const [query, setQuery] = useState({ search: "", status: "", page: 1 });
  const [form, setForm] = useState(EMPTY);
  const [editing, setEditing] = useState<Member | null>(null);
  const [account, setAccount] = useState<Member | null>(null);

  const list = useQuery({
    queryKey: ["members", query],
    queryFn: () => api<Page<Member>>("/uyelik/members/", { params: query }),
    placeholderData: keepPreviousData,
  });
  const refresh = () => qc.invalidateQueries({ queryKey: ["members"] });

  const create = useMutation({
    mutationFn: (body: MemberForm) => api<Member>("/uyelik/members/", { method: "POST", body }),
    onSuccess: (m) => {
      setAccount(m);
      setForm(EMPTY);
      refresh();
    },
  });
  const save = useMutation({
    mutationFn: (m: Member) => api<Member>(`/uyelik/members/${m.id}/`, { method: "PATCH", body: { name: m.name, email: m.email, phone: m.phone } }),
    onSuccess: () => {
      setEditing(null);
      refresh();
    },
  });
  const action = useMutation({
    mutationFn: ({ id, name }: { id: number; name: "suspend" | "activate" | "create-account" }) =>
      api<Member>(`/uyelik/members/${id}/${name}/`, { method: "POST" }),
    onSuccess: (m) => {
      if (m.temporary_password) setAccount(m);
      refresh();
    },
  });

  function submitSearch(e: FormEvent) {
    e.preventDefault();
    setQuery({ ...query, search: search.trim(), page: 1 });
  }
  function submitCreate(e: FormEvent) {
    e.preventDefault();
    create.mutate(form);
  }

  return (
    <>
      <h1 className="text-xl font-semibold">Üyeler</h1>
      <Card>
        <CardHeader>
          <CardTitle>Yeni üye kaydı</CardTitle>
          <p className="text-sm text-muted-foreground">Üyeye giriş hesabı da açılır; kullanıcı adı e-posta adresidir.</p>
        </CardHeader>
        <CardContent className="grid gap-4">
          {account?.temporary_password && account.username && (
            <TemporaryPassword username={account.username} password={account.temporary_password} onClose={() => setAccount(null)} />
          )}
          <form className="grid gap-3 sm:grid-cols-3" onSubmit={submitCreate}>
            <Label>
              Ad soyad
              <Input id="member-name" required value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} />
            </Label>
            <Label>
              E-posta
              <Input id="member-email" type="email" required value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} />
            </Label>
            <Label>
              Telefon
              <Input id="member-phone" value={form.phone} onChange={(e) => setForm({ ...form, phone: e.target.value })} />
            </Label>
            <div className="sm:col-span-3">
              <Button type="submit" disabled={create.isPending}>
                Üyeyi kaydet
              </Button>
            </div>
          </form>
          <ErrorAlert error={create.error} />
        </CardContent>
      </Card>

      <Card>
        <CardContent className="grid gap-4">
          <form className="flex flex-wrap items-end gap-3" onSubmit={submitSearch}>
            <Label className="min-w-64 flex-1">
              Ara
              <Input id="member-search" placeholder="Ad, e-posta, telefon ya da üye no" value={search} onChange={(e) => setSearch(e.target.value)} />
            </Label>
            <Label>
              Durum
              <Select id="member-status" value={query.status} onChange={(e) => setQuery({ ...query, status: e.target.value, page: 1 })}>
                <option value="">Tümü</option>
                <option value="AKTIF">Aktif</option>
                <option value="ASKIDA">Askıda</option>
              </Select>
            </Label>
            <Button type="submit" variant="outline">
              Ara
            </Button>
          </form>
          <ErrorAlert error={list.error ?? save.error ?? action.error} />

          {editing && (
            <form
              className="grid gap-3 rounded-md border bg-muted/50 p-4 sm:grid-cols-[1fr_1fr_1fr_auto]"
              onSubmit={(e) => {
                e.preventDefault();
                save.mutate(editing);
              }}
            >
              <Label>
                Ad soyad
                <Input id="edit-name" value={editing.name} onChange={(e) => setEditing({ ...editing, name: e.target.value })} />
              </Label>
              <Label>
                E-posta
                <Input id="edit-email" type="email" value={editing.email} onChange={(e) => setEditing({ ...editing, email: e.target.value })} />
              </Label>
              <Label>
                Telefon
                <Input id="edit-phone" value={editing.phone} onChange={(e) => setEditing({ ...editing, phone: e.target.value })} />
              </Label>
              <div className="flex items-end gap-2">
                <Button type="submit" disabled={save.isPending}>
                  Kaydet
                </Button>
                <Button type="button" variant="ghost" onClick={() => setEditing(null)}>
                  Vazgeç
                </Button>
              </div>
            </form>
          )}

          <Table>
            <thead>
              <tr>
                <Th>No</Th>
                <Th>Ad soyad</Th>
                <Th>E-posta</Th>
                <Th>Telefon</Th>
                <Th>Durum</Th>
                <Th>Katılım</Th>
                <Th className="text-right">İşlem</Th>
              </tr>
            </thead>
            <tbody>
              {list.data?.results.map((m) => (
                <tr key={m.id}>
                  <Td className="tabular-nums text-muted-foreground">{m.id}</Td>
                  <Td className="font-medium">
                    <Link className="text-primary underline" to={`/uyeler/${m.id}`}>
                      {m.name}
                    </Link>
                  </Td>
                  <Td>{m.email || "—"}</Td>
                  <Td>{m.phone || "—"}</Td>
                  <Td>
                    <Badge tone={m.status === "AKTIF" ? "success" : "warning"}>
                      {m.status_display}
                      {m.suspension_reason && ` · ${m.suspension_reason_display}`}
                    </Badge>
                  </Td>
                  <Td>{formatDate(m.join_date)}</Td>
                  <Td>
                    <div className="flex justify-end gap-1">
                      <Button variant="ghost" size="sm" onClick={() => setEditing(m)}>
                        Düzenle
                      </Button>
                      {m.status === "AKTIF" ? (
                        <Button variant="ghost" size="sm" onClick={() => action.mutate({ id: m.id, name: "suspend" })}>
                          Askıya al
                        </Button>
                      ) : (
                        <Button variant="ghost" size="sm" onClick={() => action.mutate({ id: m.id, name: "activate" })}>
                          Aktifleştir
                        </Button>
                      )}
                      {!m.username && (
                        <Button variant="ghost" size="sm" disabled={!m.email} onClick={() => action.mutate({ id: m.id, name: "create-account" })}>
                          Hesap aç
                        </Button>
                      )}
                    </div>
                  </Td>
                </tr>
              ))}
            </tbody>
          </Table>
          <Pager page={query.page} count={list.data?.count ?? 0} onChange={(page) => setQuery({ ...query, page })} />
        </CardContent>
      </Card>
    </>
  );
}
