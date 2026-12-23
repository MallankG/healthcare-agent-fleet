"use client";

import { useEffect, useLayoutEffect, useRef, useState } from "react";
import { ArrowUp, Sparkles } from "lucide-react";
import { PUBLIC_DEMO, post } from "@/lib/api";
import { ErrorNote } from "@/components/ui/kit";

type Message = { id: number; me: boolean; text: string };

const SUGGESTIONS = ["What do I have booked?", "Find a cardiology slot this week", "Move my appointment to the afternoon", "Put me on the dermatology waitlist"];
const GREETING = "Hi! I can find, book, move or cancel your appointments. I can't give medical advice: for anything clinical I'll point you to your care team.";

/** The booking assistant, in Trojan Connect's chat style. */
export function Chat() {
  const [messages, setMessages] = useState<Message[]>([{ id: 0, me: false, text: GREETING }]);
  const [text, setText] = useState("");
  const [busy, setBusy] = useState(false);
  const [failed, setFailed] = useState("");
  const session = useRef<string | null>(null);
  const seq = useRef(1);
  const box = useRef<HTMLTextAreaElement>(null);
  const end = useRef<HTMLDivElement>(null);

  // Grow the composer with its content, up to a cap.
  useLayoutEffect(() => {
    const el = box.current;
    if (!el) return;
    el.style.height = "0px";
    el.style.height = `${Math.min(el.scrollHeight, 160)}px`;
  }, [text]);

  useEffect(() => {
    end.current?.scrollIntoView({ block: "nearest", behavior: "smooth" });
  }, [messages, busy]);

  const add = (me: boolean, t: string) => setMessages((m) => [...m, { id: seq.current++, me, text: t }]);

  const submit = async (value: string) => {
    const message = value.trim();
    if (!message || busy) return;
    setText("");
    setFailed("");
    setBusy(true);
    add(true, message);
    try {
      const r = await post<{ session_id: string; reply: string }>("/chat", { message, session_id: session.current });
      session.current = r.session_id;
      add(false, r.reply);
    } catch (e: any) {
      setFailed(`${e.message}. You can still book from the Book page.`);
    } finally {
      setBusy(false);
    }
  };

  return (
    <section aria-label="Conversation with the booking assistant" className="flex h-[min(72dvh,720px)] min-h-[440px] flex-col overflow-hidden rounded-[28px] border border-line bg-paper">
      <header className="z-10 flex items-center gap-3 border-b border-line bg-paper/85 px-4 py-3 backdrop-blur-xl">
        <span aria-hidden className={`grid size-10 place-items-center rounded-full bg-ai-soft text-ai ${busy ? "thinking-halo" : ""}`}>
          <Sparkles className="size-5" />
        </span>
        <div className="min-w-0 flex-1">
          <p className="font-semibold leading-tight">Booking assistant</p>
          <p className="text-[13px] text-gray-70">{busy ? "Working on it…" : "Confirms before it changes anything · sees only your appointments"}</p>
        </div>
      </header>

      <div className="min-h-0 flex-1 space-y-1 overflow-y-auto px-4 py-4" aria-live="polite">
        {messages.map((m) =>
          m.me ? (
            <div key={m.id} className="flex justify-end py-1">
              <p className="bubble-in w-fit max-w-[80%] whitespace-pre-wrap rounded-[22px] rounded-br-md bg-brand px-4 py-2.5 text-[15px] leading-snug text-on-brand" style={{ "--bubble-origin": "bottom right" } as React.CSSProperties}>
                {m.text}
              </p>
            </div>
          ) : (
            <div key={m.id} className="flex items-end gap-2 py-1">
              <span aria-hidden className="grid size-7 shrink-0 place-items-center rounded-full bg-ai-soft text-ai">
                <Sparkles className="size-3.5" />
              </span>
              <p className="bubble-in w-fit max-w-[80%] whitespace-pre-wrap rounded-[22px] rounded-bl-md bg-wash px-4 py-2.5 text-[15px] leading-snug">{m.text}</p>
            </div>
          ),
        )}
        {busy && (
          <div role="status" className="rise-in flex items-center gap-2.5 pt-1 pl-9">
            <span className="flex gap-1" aria-hidden>
              <span className="typing-dot size-1.5 rounded-full bg-ai" />
              <span className="typing-dot size-1.5 rounded-full bg-ai" />
              <span className="typing-dot size-1.5 rounded-full bg-ai" />
            </span>
            <span className="text-[13px] text-gray-70">The assistant is checking the schedule</span>
          </div>
        )}
        {failed && (
          <div className="rise-in pt-2">
            <ErrorNote>{failed}</ErrorNote>
          </div>
        )}
        <div ref={end} />
      </div>

      <div className="border-t border-line p-3">
        {messages.length < 2 && (
          <div className="mb-2.5 flex snap-x gap-2 overflow-x-auto pb-1 [scrollbar-width:none]">
            {SUGGESTIONS.map((s, i) => (
              <button
                key={s}
                type="button"
                onClick={() => submit(s)}
                className="chip-in shrink-0 snap-start rounded-full border border-line bg-paper px-3.5 py-2 text-left text-sm transition-[border-color,transform] hover:-translate-y-px hover:border-ink active:translate-y-0"
                style={{ animationDelay: `${i * 60}ms` }}
              >
                {s}
              </button>
            ))}
          </div>
        )}
        <form
          className="composer flex items-end gap-2 rounded-[26px] bg-wash p-1.5 pl-4"
          onSubmit={(e) => {
            e.preventDefault();
            submit(text);
          }}
        >
          <textarea
            ref={box}
            rows={1}
            value={text}
            maxLength={2000}
            onChange={(e) => setText(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === "Enter" && !e.shiftKey) {
                e.preventDefault();
                submit(text);
              }
            }}
            placeholder="Message the assistant"
            aria-label="Message"
            className="min-h-10 flex-1 resize-none bg-transparent py-2 text-[15px] placeholder:text-gray-70"
          />
          <button type="submit" disabled={busy || !text.trim()} aria-label="Send" className="send-key grid size-10 shrink-0 place-items-center rounded-full bg-brand text-on-brand hover:bg-brand-hover disabled:bg-gray-30">
            <ArrowUp className="size-5" strokeWidth={2.5} />
          </button>
        </form>
        <p className="px-2 pt-2 text-xs text-gray-70">In an emergency, call your local emergency number. This chat is not monitored for emergencies.{PUBLIC_DEMO && " Public demo: please don't type real personal or health details."}</p>
      </div>
    </section>
  );
}
