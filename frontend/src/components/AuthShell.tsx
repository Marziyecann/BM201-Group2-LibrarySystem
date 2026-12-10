import type { ReactNode } from "react";

import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input, Label } from "@/components/ui/input";

/** Menusuz, ortalanmis kart: giris, parola degistirme ve parola sifirlama ekranlari. */
export function AuthShell({ title, description, children }: { title: string; description?: ReactNode; children: ReactNode }) {
  return (
    <div className="grid min-h-screen place-items-center px-4">
      <Card className="w-full max-w-sm">
        <CardHeader>
          <CardTitle>{title}</CardTitle>
          {description && <p className="text-sm text-muted-foreground">{description}</p>}
        </CardHeader>
        <CardContent>{children}</CardContent>
      </Card>
    </div>
  );
}

export type NewPassword = { password: string; repeat: string };

/** Yeni parola + tekrari. Kurallarin asil kontrolu backend'de (Django parola dogrulayicilari). */
export function NewPasswordFields({ value, onChange }: { value: NewPassword; onChange: (v: NewPassword) => void }) {
  return (
    <>
      <div className="grid gap-1.5">
        <Label>
          Yeni parola
          <Input
            id="new-password"
            type="password"
            autoComplete="new-password"
            required
            minLength={8}
            aria-describedby="new-password-hint"
            value={value.password}
            onChange={(e) => onChange({ ...value, password: e.target.value })}
          />
        </Label>
        <span id="new-password-hint" className="text-xs text-muted-foreground">
          En az 8 karakter; yalnızca rakam ya da çok yaygın bir parola olamaz.
        </span>
      </div>
      <Label>
        Yeni parola (tekrar)
        <Input
          id="new-password-repeat"
          type="password"
          autoComplete="new-password"
          required
          value={value.repeat}
          onChange={(e) => onChange({ ...value, repeat: e.target.value })}
        />
      </Label>
    </>
  );
}

export const MISMATCH = "Yeni parola ile tekrarı aynı değil.";
