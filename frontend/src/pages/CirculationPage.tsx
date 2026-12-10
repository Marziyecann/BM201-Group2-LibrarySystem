import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useRef, useState, type FormEvent } from "react";
import { Link, useSearchParams } from "react-router";

import { ErrorAlert } from "@/components/feedback";
import { MemberSummaryCards } from "@/components/MemberSummary";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input, Label } from "@/components/ui/input";
import { api, errorMessage } from "@/lib/api";
import type { Loan, Member, MemberSummary, ReturnResult } from "@/lib/types";
import { cn, formatDate } from "@/lib/utils";

import { returnNotice } from "./OverduePage";

type Entry = { id: number; time: string; kind: "Ödünç" | "İade"; tone: "success" | "warning" | "danger"; text: string };

const TONE = {
  success: "border-success/30 bg-success/8",
  warning: "border-warning/40 bg-warning/10",
  danger: "border-destructive/30 bg-destructive/8 text-destructive",
};

/**
 * O-5: Barkodla hizli odunc ve iade. Barkod okuyucu klavye gibi yazip Enter'a basar; bu yuzden her alan
 * kendi formudur ve islemden sonra temizlenip yeniden odaklanir. Kutuphaneci arka arkaya okutabilir,
 * sonuclar (hatalar dahil) asagidaki islem gunlugune duser.
 */
export function CirculationPage() {
  const qc = useQueryClient();
  const [params, setParams] = useSearchParams();
  const [log, setLog] = useState<Entry[]>([]);
  const add = (e: Omit<Entry, "id" | "time">) =>
    setLog((l) => [{ ...e, id: Date.now() + Math.random(), time: new Date().toLocaleTimeString("tr-TR") }, ...l].slice(0, 50));
  const refresh = () => {
    qc.invalidateQueries({ queryKey: ["members"] });
    qc.invalidateQueries({ queryKey: ["loans"] });
  };

  // --- Iade -----------------------------------------------------------------
  const returnRef = useRef<HTMLInputElement>(null);
  const [returnCode, setReturnCode] = useState("");
  const giveBack = useMutation({
    mutationFn: (barcode: string) => api<ReturnResult>("/odunc/loans/return-by-barcode/", { method: "POST", body: { barcode } }),
    onSuccess: (loan) => add({ kind: "İade", tone: loan.late_fee || loan.reserved_for ? "warning" : "success", text: returnNotice(loan) }),
    onError: (e, barcode) => add({ kind: "İade", tone: "danger", text: `${barcode}: ${errorMessage(e)}` }),
    onSettled: () => {
      setReturnCode("");
      returnRef.current?.focus();
      refresh();
    },
  });

  // --- Odunc ----------------------------------------------------------------
  const initial = params.get("uye");
  const memberRef = useRef<HTMLInputElement>(null);
  const lendRef = useRef<HTMLInputElement>(null);
  const [memberInput, setMemberInput] = useState(initial ?? "");
  const [memberId, setMemberId] = useState<number | null>(initial && /^\d+$/.test(initial) ? Number(initial) : null);
  const member = useQuery({ queryKey: ["members", memberId], queryFn: () => api<Member>(`/uyelik/members/${memberId}/`), enabled: memberId !== null });
  const summary = useQuery({
    queryKey: ["members", memberId, "summary"],
    queryFn: () => api<MemberSummary>(`/uyelik/members/${memberId}/summary/`),
    enabled: memberId !== null,
  });
  const [lendCode, setLendCode] = useState("");
  const lend = useMutation({
    mutationFn: (barcode: string) => api<Loan>("/odunc/loans/", { method: "POST", body: { member: memberId, barcode } }),
    onSuccess: (loan) =>
      add({
        kind: "Ödünç",
        tone: "success",
        text: `${loan.book_title} (${loan.copy_barcode}) ${loan.member_name} adlı üyeye verildi. Son teslim: ${formatDate(loan.due_date)}.`,
      }),
    onError: (e, barcode) => add({ kind: "Ödünç", tone: "danger", text: `${barcode}: ${errorMessage(e)}` }),
    onSettled: () => {
      setLendCode("");
      lendRef.current?.focus();
      refresh();
    },
  });

  const ready = !!member.data && !!summary.data;
  const canBorrow = summary.data?.can_borrow ?? false;
  useEffect(() => {
    if (ready && canBorrow) lendRef.current?.focus();
  }, [ready, canBorrow, memberId]);

  function chooseMember(e: FormEvent) {
    e.preventDefault();
    const id = memberInput.trim();
    if (!/^\d+$/.test(id)) return;
    setMemberId(Number(id));
    setParams({ uye: id }, { replace: true });
  }
  function changeMember() {
    setMemberId(null);
    setMemberInput("");
    setParams({}, { replace: true });
    setTimeout(() => memberRef.current?.focus());
  }
  // Islem surerken alan kilitlenmez (yeniden odaklanabilsin); ayni anda ikinci istek gonderilmez.
  function submitCode(e: FormEvent, code: string, pending: boolean, run: (barcode: string) => void) {
    e.preventDefault();
    if (code.trim() && !pending) run(code.trim());
  }

  return (
    <>
      <div className="grid gap-1">
        <h1 className="text-xl font-semibold">Hızlı ödünç ve iade</h1>
        <p className="text-sm text-muted-foreground">Barkod okuyucuyla okutun ya da yazıp Enter'a basın. Her işlemden sonra alan temizlenir; arka arkaya okutabilirsiniz.</p>
      </div>

      <div className="grid gap-6 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle>İade al</CardTitle>
            <p className="text-sm text-muted-foreground">Yalnızca nüsha barkodu yeterli. Gecikme varsa ceza yazılır; kitabı bekleyen varsa nüsha ona ayrılır.</p>
          </CardHeader>
          <CardContent>
            <form onSubmit={(e) => submitCode(e, returnCode, giveBack.isPending, giveBack.mutate)}>
              <Label>
                Nüsha barkodu
                <Input
                  id="return-barcode"
                  ref={returnRef}
                  autoFocus
                  autoComplete="off"
                  placeholder="KB000001"
                  value={returnCode}
                  onChange={(e) => setReturnCode(e.target.value)}
                />
              </Label>
            </form>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Ödünç ver</CardTitle>
            <p className="text-sm text-muted-foreground">Önce üye numarası, sonra nüsha barkodları. Aynı üyeye arka arkaya kitap verilebilir.</p>
          </CardHeader>
          <CardContent className="grid gap-4">
            {memberId === null ? (
              <form onSubmit={chooseMember}>
                <Label>
                  Üye no
                  <Input
                    id="lend-member-no"
                    ref={memberRef}
                    inputMode="numeric"
                    autoComplete="off"
                    placeholder="ör. 1024"
                    value={memberInput}
                    onChange={(e) => setMemberInput(e.target.value.replace(/\D/g, ""))}
                  />
                </Label>
              </form>
            ) : (
              <>
                <ErrorAlert error={member.error ?? summary.error} />
                {member.data && (
                  <div className="flex flex-wrap items-center justify-between gap-2 text-sm">
                    <span>
                      <Link className="font-medium text-primary underline" to={`/uyeler/${member.data.id}`}>
                        {member.data.name}
                      </Link>{" "}
                      <span className="text-muted-foreground">#{member.data.id}</span>{" "}
                      <Badge tone={member.data.status === "AKTIF" ? "success" : "warning"}>{member.data.status_display}</Badge>
                    </span>
                    <Button variant="ghost" size="sm" onClick={changeMember}>
                      Üyeyi değiştir
                    </Button>
                  </div>
                )}
                {summary.data && <MemberSummaryCards summary={summary.data} />}
                <form onSubmit={(e) => submitCode(e, lendCode, lend.isPending, lend.mutate)}>
                  <Label>
                    Nüsha barkodu
                    <Input
                      id="lend-barcode-fast"
                      ref={lendRef}
                      autoComplete="off"
                      placeholder="KB000001"
                      value={lendCode}
                      disabled={!ready || !canBorrow}
                      onChange={(e) => setLendCode(e.target.value)}
                    />
                  </Label>
                </form>
              </>
            )}
          </CardContent>
        </Card>
      </div>

      <Card>
        <CardHeader className="flex flex-row items-center justify-between">
          <CardTitle>İşlem günlüğü</CardTitle>
          {log.length > 0 && (
            <Button variant="ghost" size="sm" onClick={() => setLog([])}>
              Temizle
            </Button>
          )}
        </CardHeader>
        <CardContent>
          {log.length === 0 ? (
            <p className="py-4 text-center text-sm text-muted-foreground">Bu oturumda henüz işlem yok.</p>
          ) : (
            <ol className="grid gap-2" aria-label="İşlem günlüğü">
              {log.map((e) => (
                <li key={e.id} className={cn("flex gap-3 rounded-md border px-3 py-2 text-sm", TONE[e.tone])}>
                  <span className="shrink-0 tabular-nums text-muted-foreground">{e.time}</span>
                  <b className="shrink-0">{e.kind}</b>
                  <span>{e.text}</span>
                </li>
              ))}
            </ol>
          )}
        </CardContent>
      </Card>
    </>
  );
}
