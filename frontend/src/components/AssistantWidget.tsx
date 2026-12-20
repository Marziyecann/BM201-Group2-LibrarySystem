import { useMutation } from "@tanstack/react-query";
import { useEffect, useRef, useState, type FormEvent } from "react";
import { useLocation, useNavigate } from "react-router";

import { ErrorAlert } from "@/components/feedback";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { api } from "@/lib/api";
import type { AssistantReply } from "@/lib/types";

type ChatMessage = {
  id: number;
  role: "user" | "assistant";
  text: string;
  data?: AssistantReply;
};

const INTENT_LABELS: Record<string, string> = {
  kitap_arama: "Kitap Arama",
  musaitlik: "Müsaitlik",
  oneri: "Öneri",
  odunc_durumu: "Ödünç Durumu",
  ceza_sorgulama: "Ceza Sorgulama",
  kurallar: "Kurallar",
  kapsam_disi: "Seçenekler",
};

const INITIAL_MESSAGES: ChatMessage[] = [
  {
    id: 0,
    role: "assistant",
    text: "Merhaba! Kitap arama, müsaitlik, öneriler, ödünç durumu, cezalar veya kütüphane kuralları hakkında soru sorabilirsiniz.",
  },
];

export function AssistantChat({ compact = false, onNavigate }: { compact?: boolean; onNavigate?: () => void }) {
  const navigate = useNavigate();
  const [input, setInput] = useState("");
  const [messages, setMessages] = useState<ChatMessage[]>(INITIAL_MESSAGES);
  const nextId = useRef(1);
  const listRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (listRef.current) listRef.current.scrollTop = listRef.current.scrollHeight;
  }, [messages.length]);

  const ask = useMutation({
    mutationFn: (message: string) => api<AssistantReply>("/asistan/sor/", { method: "POST", body: { message } }),
    onSuccess: (data) => {
      setMessages((prev) => [
        ...prev,
        { id: nextId.current++, role: "assistant", text: data.reply, data },
      ]);
    },
  });

  function sendText(text: string) {
    const trimmed = text.trim();
    if (!trimmed || ask.isPending) return;
    ask.reset();
    setMessages((prev) => [...prev, { id: nextId.current++, role: "user", text: trimmed }]);
    setInput("");
    ask.mutate(trimmed);
  }

  function handleSubmit(e: FormEvent) {
    e.preventDefault();
    sendText(input);
  }

  function go(url: string) {
    onNavigate?.();
    navigate(url);
  }

  return (
    <div className="grid gap-3">
      <div
        ref={listRef}
        className={compact ? "grid max-h-80 gap-3 overflow-y-auto pr-1" : "grid max-h-[28rem] gap-3 overflow-y-auto pr-1"}
      >
        {messages.map((m) => (
          <div key={m.id} className={m.role === "user" ? "flex justify-end" : "flex justify-start"}>
            <div
              className={
                m.role === "user"
                  ? "max-w-[85%] rounded-lg bg-primary px-3 py-2 text-sm text-primary-foreground"
                  : "grid max-w-[92%] gap-2 rounded-lg border bg-muted/40 px-3 py-2 text-sm"
              }
            >
              <p>{m.text}</p>

              {m.data && (
                <div className="flex flex-wrap items-center gap-1.5">
                  <Badge tone={m.data.understood ? "info" : "neutral"}>
                    {INTENT_LABELS[m.data.intent] ?? m.data.intent}
                  </Badge>
                  {m.data.model_loaded && (
                    <span className="text-xs text-muted-foreground">Güven: %{Math.round(m.data.confidence * 100)}</span>
                  )}
                </div>
              )}

              {m.data && m.data.book_suggestions.length > 0 && (
                <div className="grid gap-1.5 pt-1">
                  {m.data.book_suggestions.map((b) => (
                    <button
                      key={b.id}
                      type="button"
                      onClick={() => go(b.url)}
                      className="flex items-center justify-between gap-2 rounded border bg-card px-2.5 py-1.5 text-left text-xs hover:border-primary"
                    >
                      <span className="font-medium">{b.turkish_title || b.title}</span>
                      <Badge tone={b.available_copies > 0 ? "success" : "neutral"}>
                        {b.available_copies > 0 ? `${b.available_copies} müsait` : "Müsait yok"}
                      </Badge>
                    </button>
                  ))}
                </div>
              )}

              {m.data && m.data.options.length > 0 && (
                <div className="flex flex-wrap gap-1.5 pt-1">
                  {m.data.options.map((opt) => (
                    <Button key={opt.label} type="button" size="sm" variant="outline" onClick={() => go(opt.url)}>
                      {opt.label}
                    </Button>
                  ))}
                </div>
              )}

              {m.data?.redirect_url && (
                <div className="pt-1">
                  <Button type="button" size="sm" onClick={() => go(m.data!.redirect_url!)}>
                    İlgili sayfaya git →
                  </Button>
                </div>
              )}
            </div>
          </div>
        ))}
      </div>

      <ErrorAlert error={ask.error} />

      <form className="flex gap-2" onSubmit={handleSubmit}>
        <Input
          aria-label="Asistana sor"
          placeholder="Örn. Uçurtma Avcısı müsait mi?"
          value={input}
          onChange={(e) => setInput(e.target.value)}
        />
        <Button type="submit" disabled={ask.isPending}>
          {ask.isPending ? "..." : "Gönder"}
        </Button>
      </form>
    </div>
  );
}

/** Layout icinde sag alt koseden acilan sohbet penceresi. */
export function AssistantWidget() {
  const [open, setOpen] = useState(false);
  const location = useLocation();
  if (location.pathname === "/asistan") return null;

  return (
    <div className="fixed right-5 bottom-5 z-40">
      {open ? (
        <Card className="w-80 shadow-lg sm:w-96">
          <CardHeader className="flex flex-row items-center justify-between py-3">
            <CardTitle className="text-base">Kütüphane Asistanı</CardTitle>
            <Button size="sm" variant="ghost" onClick={() => setOpen(false)}>
              Kapat
            </Button>
          </CardHeader>
          <CardContent className="pt-0">
            <AssistantChat compact onNavigate={() => setOpen(false)} />
          </CardContent>
        </Card>
      ) : (
        <Button onClick={() => setOpen(true)} className="shadow-md">
          Asistana sor
        </Button>
      )}
    </div>
  );
}
