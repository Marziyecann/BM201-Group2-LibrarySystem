import { useState, type FormEvent } from "react";
import { Link, Navigate, useLocation, useNavigate } from "react-router";

import { useLogin, useMe } from "@/auth/auth";
import { ErrorAlert } from "@/components/feedback";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input, Label } from "@/components/ui/input";

/** K-1 giris ekrani. Dakikada 5'ten fazla denemede backend 429 doner; mesaj olduğu gibi gosterilir. */
export function LoginPage() {
  const { data: me } = useMe();
  const login = useLogin();
  const navigate = useNavigate();
  const from = (useLocation().state as { from?: string } | null)?.from ?? "/";
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");

  if (me) return <Navigate to={from} replace />;

  function submit(e: FormEvent) {
    e.preventDefault();
    login.mutate({ username: username.trim(), password }, { onSuccess: () => navigate(from, { replace: true }) });
  }

  return (
    <div className="grid min-h-screen place-items-center px-4">
      <Card className="w-full max-w-sm">
        <CardHeader>
          <CardTitle>Kütüphane Yönetim Sistemi</CardTitle>
          <p className="text-sm text-muted-foreground">Devam etmek için giriş yapın.</p>
        </CardHeader>
        <CardContent>
          <form className="grid gap-4" onSubmit={submit}>
            <Label>
              Kullanıcı adı
              <Input
                id="username"
                autoComplete="username"
                autoFocus
                required
                value={username}
                onChange={(e) => setUsername(e.target.value)}
              />
              <span className="text-xs font-normal text-muted-foreground">Üyeler için e-posta adresi</span>
            </Label>
            <Label>
              Parola
              <Input
                id="password"
                type="password"
                autoComplete="current-password"
                required
                value={password}
                onChange={(e) => setPassword(e.target.value)}
              />
            </Label>
            <ErrorAlert error={login.error} />
            <Button type="submit" disabled={login.isPending}>
              {login.isPending ? "Giriş yapılıyor…" : "Giriş yap"}
            </Button>
            <Link className="text-center text-sm text-primary underline" to="/parola-sifirla">
              Parolamı unuttum
            </Link>
          </form>
        </CardContent>
      </Card>
    </div>
  );
}
