import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";
import { Link, useNavigate, useParams } from "react-router";

import { useLogout, useMe } from "@/auth/auth";
import { AuthShell, MISMATCH, NewPasswordFields } from "@/components/AuthShell";
import { ErrorAlert, SuccessAlert } from "@/components/feedback";
import { Button } from "@/components/ui/button";
import { Input, Label } from "@/components/ui/input";
import { api, ensureCsrf } from "@/lib/api";
import type { Me } from "@/lib/types";

/** K-4 parola degistirme. Gecici parolayla giren kullanici buraya yonlendirilir ve baska sayfaya gecemez. */
export function ChangePasswordPage() {
  const { data: me } = useMe();
  const qc = useQueryClient();
  const navigate = useNavigate();
  const logout = useLogout();
  const forced = !!me?.must_change_password;
  const [oldPassword, setOldPassword] = useState("");
  const [next, setNext] = useState({ password: "", repeat: "" });
  const [error, setError] = useState<unknown>(null);
  const [done, setDone] = useState(false);

  const change = useMutation({
    mutationFn: () => api<Me>("/kimlik/password/", { method: "POST", body: { old_password: oldPassword, new_password: next.password } }),
    onSuccess: (updated) => {
      qc.setQueryData(["me"], updated);
      if (forced) navigate("/", { replace: true });
      else {
        setDone(true);
        setOldPassword("");
        setNext({ password: "", repeat: "" });
      }
    },
    onError: setError,
  });

  function submit(e: FormEvent) {
    e.preventDefault();
    setDone(false);
    if (next.password !== next.repeat) return setError(MISMATCH);
    setError(null);
    change.mutate();
  }

  return (
    <AuthShell
      title={forced ? "Parolanızı değiştirin" : "Parola değiştir"}
      description={
        forced
          ? "Hesabınız geçici bir parolayla açıldı. Devam etmeden önce yalnızca sizin bildiğiniz yeni bir parola belirleyin."
          : `${me?.username ?? ""} hesabının parolası`
      }
    >
      <form className="grid gap-4" onSubmit={submit}>
        <Label>
          {forced ? "Geçici parola" : "Mevcut parola"}
          <Input
            id="old-password"
            type="password"
            autoComplete="current-password"
            autoFocus
            required
            value={oldPassword}
            onChange={(e) => setOldPassword(e.target.value)}
          />
        </Label>
        <NewPasswordFields value={next} onChange={setNext} />
        <ErrorAlert error={error} />
        {done && <SuccessAlert>Parolanız değiştirildi.</SuccessAlert>}
        <Button type="submit" disabled={change.isPending}>
          Parolayı değiştir
        </Button>
        {forced ? (
          <Button type="button" variant="ghost" onClick={() => logout.mutate(undefined, { onSettled: () => navigate("/giris") })}>
            Çıkış yap
          </Button>
        ) : (
          <Link className="text-center text-sm text-primary underline" to="/">
            Ana sayfaya dön
          </Link>
        )}
      </form>
    </AuthShell>
  );
}

/** K-5 adim 1: e-postaya sifirlama baglantisi. Yanit, adres kayitli olsun olmasin aynidir. */
export function ForgotPasswordPage() {
  const [email, setEmail] = useState("");
  const request = useMutation({
    mutationFn: async () => {
      await ensureCsrf();
      return api<{ detail: string }>("/kimlik/password-reset/", { method: "POST", body: { email: email.trim() } });
    },
  });

  return (
    <AuthShell title="Parolamı unuttum" description="Hesabınıza kayıtlı e-posta adresini yazın; parola sıfırlama bağlantısı gönderelim.">
      <form
        className="grid gap-4"
        onSubmit={(e) => {
          e.preventDefault();
          request.mutate();
        }}
      >
        <Label>
          E-posta
          <Input id="reset-email" type="email" autoComplete="email" autoFocus required value={email} onChange={(e) => setEmail(e.target.value)} />
        </Label>
        <ErrorAlert error={request.error} />
        {request.data && <SuccessAlert>{request.data.detail}</SuccessAlert>}
        <Button type="submit" disabled={request.isPending}>
          Bağlantı gönder
        </Button>
        <Link className="text-center text-sm text-primary underline" to="/giris">
          Girişe dön
        </Link>
      </form>
    </AuthShell>
  );
}

/** K-5 adim 2: e-postadaki baglanti (/parola-sifirla/:uid/:token) ile yeni parola. */
export function ResetPasswordPage() {
  const { uid = "", token = "" } = useParams();
  const [next, setNext] = useState({ password: "", repeat: "" });
  const [error, setError] = useState<unknown>(null);
  const confirm = useMutation({
    mutationFn: async () => {
      await ensureCsrf();
      return api<{ detail: string }>("/kimlik/password-reset/confirm/", { method: "POST", body: { uid, token, new_password: next.password } });
    },
    onError: setError,
  });

  if (confirm.isSuccess) {
    return (
      <AuthShell title="Parola sıfırlandı">
        <div className="grid gap-4">
          <SuccessAlert>{confirm.data.detail}</SuccessAlert>
          <Link className="text-center text-sm text-primary underline" to="/giris">
            Giriş yap
          </Link>
        </div>
      </AuthShell>
    );
  }

  return (
    <AuthShell title="Yeni parola belirleyin">
      <form
        className="grid gap-4"
        onSubmit={(e) => {
          e.preventDefault();
          if (next.password !== next.repeat) return setError(MISMATCH);
          setError(null);
          confirm.mutate();
        }}
      >
        <NewPasswordFields value={next} onChange={setNext} />
        <ErrorAlert error={error} />
        <Button type="submit" disabled={confirm.isPending}>
          Parolayı kaydet
        </Button>
        <Link className="text-center text-sm text-primary underline" to="/parola-sifirla">
          Yeni bağlantı iste
        </Link>
      </form>
    </AuthShell>
  );
}
