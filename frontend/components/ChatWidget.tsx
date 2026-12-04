"use client";

import { FormEvent, Fragment, useCallback, useEffect, useRef, useState, useSyncExternalStore } from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { api } from "@/lib/api";
import { getSessionId, resetSessionId } from "@/lib/session";

type ToolCall = { name: string; args: unknown; result?: string };
type ChatAction = { label: "Download receipt" | "View booking" | "Pay online"; url: string };
type ChatMessage = {
  id: string;
  role: "user" | "assistant";
  text: string;
  timeLabel?: string;
  awaitingConfirmation?: boolean;
  actions?: ChatAction[];
  toolCalls?: ToolCall[];
};

type RecognitionResult = { isFinal: boolean; 0: { transcript: string } };
type RecognitionEvent = { results: ArrayLike<RecognitionResult> };
type RecognitionErrorEvent = { error: string };
type BrowserSpeechRecognition = {
  lang: string;
  continuous: boolean;
  interimResults: boolean;
  onstart: (() => void) | null;
  onresult: ((event: RecognitionEvent) => void) | null;
  onerror: ((event: RecognitionErrorEvent) => void) | null;
  onend: (() => void) | null;
  start: () => void;
  stop: () => void;
  abort: () => void;
};
type SpeechRecognitionConstructor = new () => BrowserSpeechRecognition;

const subscribeToNothing = () => () => {};
const CHAT_STORAGE_PREFIX = "safarai_chat_history:";

declare global {
  interface Window {
    SpeechRecognition?: SpeechRecognitionConstructor;
    webkitSpeechRecognition?: SpeechRecognitionConstructor;
  }
}

const quickPrompts = [
  { label: "Islamabad → Lahore tomorrow", query: "Islamabad to Lahore tomorrow" },
  { label: "Terminal in Lahore", query: "Terminal address in Lahore" },
  { label: "Refund & luggage policy", query: "What is your refund and luggage policy?" },
  { label: "Check booking status", query: "Check my booking status" },
];

function toolLabel(name: string) {
  return name.replaceAll("_", " ").replace(/\b\w/g, (letter) => letter.toUpperCase());
}

function shortToolInput(args: unknown) {
  if (!args || typeof args !== "object" || Array.isArray(args)) return "Checking booking information";

  const hiddenKeys = new Set(["passenger_name", "passenger_phone", "passenger_email", "email", "phone"]);
  const summary = Object.entries(args)
    .filter(([key, value]) => !hiddenKeys.has(key.toLowerCase()) && value !== "" && value != null)
    .slice(0, 4)
    .map(([key, value]) => {
      const label = key.replaceAll("_", " ");
      const display = Array.isArray(value) ? value.join(", ") : String(value);
      return `${label}: ${display}`;
    })
    .join(" · ");

  if (!summary) return "Checking booking information";
  return summary.length > 120 ? `${summary.slice(0, 117)}…` : summary;
}

function hideRawUrls(text: string) {
  return text.replace(/https?:\/\/[^\s]+/gi, "").replace(/\n{3,}/g, "\n\n").trim();
}

function messageLanguage(text: string): "english" | "roman_urdu" | "urdu_script" {
  if (/[\u0600-\u06ff]/.test(text)) return "urdu_script";
  const tokens = new Set(text.toLowerCase().match(/[a-z']+/g) || []);
  return ["aap", "kya", "kia", "hai", "hain", "mujhe", "mera", "meri", "chahiye", "haan", "nahi", "kar", "karna", "karo"]
    .some((token) => tokens.has(token)) ? "roman_urdu" : "english";
}

function chatErrorText(language: "english" | "roman_urdu" | "urdu_script") {
  if (language === "urdu_script") return "معذرت، ابھی رابطہ نہیں ہو سکا۔ براہ کرم کچھ دیر بعد دوبارہ کوشش کریں۔";
  if (language === "roman_urdu") return "Maazrat, rabta nahi ho saka. Barah-e-karam kuch dair baad dobara koshish karein.";
  return "Sorry, I could not connect right now. Please try again shortly.";
}

function currentTimeLabel() {
  try {
    return new Intl.DateTimeFormat("en-US", {
      hour: "numeric",
      minute: "2-digit",
    }).format(new Date());
  } catch {
    return "";
  }
}

function toInternalBookingPath(url: string): string | null {
  try {
    const parsed = new URL(url, window.location.origin);
    if (parsed.pathname.startsWith("/booking/")) {
      return parsed.pathname + parsed.search;
    }
  } catch {
    /* ignore */
  }
  return null;
}

function renderInlineTokens(line: string) {
  const parts = line.split(/(\*\*[^*]+\*\*|\bSAF-[A-Z0-9]{4,8}\b)/g);
  return parts.map((part, idx) => {
    if (part.startsWith("**") && part.endsWith("**") && part.length > 4) {
      return (
        <strong key={idx} className="font-semibold">
          {part.slice(2, -2)}
        </strong>
      );
    }
    if (/^SAF-[A-Z0-9]{4,8}$/.test(part)) {
      return (
        <Link
          key={idx}
          href={`/booking/${encodeURIComponent(part)}`}
          className="mx-0.5 inline-flex items-center rounded-md bg-primary/10 px-1.5 py-0.5 font-mono text-xs font-bold text-primary underline decoration-primary/40 hover:bg-primary/20"
        >
          {part}
        </Link>
      );
    }
    return <Fragment key={idx}>{part}</Fragment>;
  });
}

function FormattedMessage({ text, isUser }: { text: string; isUser: boolean }) {
  const cleaned = isUser ? text : hideRawUrls(text);
  const lines = cleaned.split("\n");

  return (
    <div dir="auto" className="space-y-1.5 text-sm leading-6">
      {lines.map((rawLine, idx) => {
        const line = rawLine.trimEnd();
        if (!line.trim()) {
          return <div key={idx} className="h-1" />;
        }
        const bulletMatch = line.match(/^\s*[-•*]\s+(.+)$/);
        if (bulletMatch) {
          return (
            <div key={idx} className="flex items-start gap-2">
              <span className={`mt-2 h-1.5 w-1.5 shrink-0 rounded-full ${isUser ? "bg-white/80" : "bg-primary"}`} aria-hidden="true" />
              <span className="min-w-0 flex-1">{renderInlineTokens(bulletMatch[1])}</span>
            </div>
          );
        }
        return <p key={idx}>{renderInlineTokens(line)}</p>;
      })}
    </div>
  );
}

export default function ChatWidget() {
  const pathname = usePathname();
  const [open, setOpen] = useState(false);
  const [draft, setDraft] = useState("");
  const [sending, setSending] = useState(false);
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const hydratedRef = useRef(false);
  const speechInputSupported = useSyncExternalStore(
    subscribeToNothing,
    () => Boolean(window.SpeechRecognition || window.webkitSpeechRecognition),
    () => false,
  );
  const speechOutputSupported = useSyncExternalStore(
    subscribeToNothing,
    () => typeof window.speechSynthesis?.speak === "function" && typeof SpeechSynthesisUtterance === "function",
    () => false,
  );
  const [voiceLanguage, setVoiceLanguage] = useState("ur-PK");
  const [listening, setListening] = useState(false);
  const [voiceError, setVoiceError] = useState("");
  const [speakingMessageId, setSpeakingMessageId] = useState<string | null>(null);

  const scrollRef = useRef<HTMLDivElement>(null);
  const inputRef = useRef<HTMLInputElement>(null);
  const recognitionRef = useRef<BrowserSpeechRecognition | null>(null);
  const recognizedTextRef = useRef("");
  const silenceTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const sendingRef = useRef(false);

  const closeChat = useCallback(() => {
    recognizedTextRef.current = "";
    if (silenceTimerRef.current) clearTimeout(silenceTimerRef.current);
    silenceTimerRef.current = null;
    recognitionRef.current?.abort();
    recognitionRef.current = null;
    setListening(false);
    window.speechSynthesis?.cancel();
    setSpeakingMessageId(null);
    setOpen(false);
  }, []);

  useEffect(() => {
    const timer = window.setTimeout(() => {
      try {
        const saved = sessionStorage.getItem(`${CHAT_STORAGE_PREFIX}${getSessionId()}`);
        if (saved) {
          const parsed = JSON.parse(saved) as ChatMessage[];
          if (Array.isArray(parsed) && parsed.length) setMessages(parsed);
        }
      } catch {
        /* ignore */
      } finally {
        hydratedRef.current = true;
      }
    }, 0);
    return () => window.clearTimeout(timer);
  }, []);

  useEffect(() => {
    if (!hydratedRef.current) return;
    try {
      sessionStorage.setItem(`${CHAT_STORAGE_PREFIX}${getSessionId()}`, JSON.stringify(messages.slice(-40)));
    } catch {
      /* ignore storage errors */
    }
  }, [messages]);

  useEffect(() => {
    scrollRef.current?.scrollTo({ top: scrollRef.current.scrollHeight, behavior: "smooth" });
  }, [messages, sending, open]);

  useEffect(() => {
    if (open) inputRef.current?.focus();
  }, [open]);

  useEffect(() => {
    if (!open) return;
    function onKeyDown(event: KeyboardEvent) {
      if (event.key === "Escape") closeChat();
    }
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [open, closeChat]);

  useEffect(() => {
    function handleOpenEvent(event: Event) {
      const custom = event as CustomEvent<{ prompt?: string }>;
      setOpen(true);
      const prompt = custom.detail?.prompt?.trim();
      if (prompt) {
        setDraft(prompt);
        setTimeout(() => inputRef.current?.focus(), 50);
      }
    }
    window.addEventListener("safar:open-chat", handleOpenEvent);
    return () => window.removeEventListener("safar:open-chat", handleOpenEvent);
  }, []);

  useEffect(() => {
    return () => {
      recognitionRef.current?.abort();
      if (silenceTimerRef.current) clearTimeout(silenceTimerRef.current);
      window.speechSynthesis?.cancel();
    };
  }, []);

  if (pathname.startsWith("/admin")) return null;

  async function sendMessage(text: string) {
    const message = text.trim();
    if (!message || sendingRef.current) return;

    sendingRef.current = true;
    setDraft("");
    recognizedTextRef.current = "";
    setVoiceError("");
    setSending(true);
    setMessages((current) => [
      ...current,
      {
        id: crypto.randomUUID(),
        role: "user",
        text: message,
        timeLabel: currentTimeLabel(),
      },
    ]);

    try {
      const response = await api.chat(getSessionId(), message);
      setMessages((current) => [
        ...current,
        {
          id: crypto.randomUUID(),
          role: "assistant",
          text: response.reply,
          timeLabel: currentTimeLabel(),
          awaitingConfirmation: response.awaiting_confirmation,
          actions: response.actions,
          toolCalls: response.tool_calls,
        },
      ]);
    } catch {
      setMessages((current) => [
        ...current,
        {
          id: crypto.randomUUID(),
          role: "assistant",
          text: chatErrorText(messageLanguage(message)),
          timeLabel: currentTimeLabel(),
        },
      ]);
    } finally {
      sendingRef.current = false;
      setSending(false);
    }
  }

  function startNewChat() {
    if (sendingRef.current) return;
    recognitionRef.current?.abort();
    setListening(false);
    window.speechSynthesis?.cancel();
    setSpeakingMessageId(null);
    setVoiceError("");
    try {
      sessionStorage.removeItem(`${CHAT_STORAGE_PREFIX}${getSessionId()}`);
    } catch {
      /* ignore */
    }
    resetSessionId();
    setMessages([]);
    setDraft("");
    inputRef.current?.focus();
  }

  function toggleVoiceInput() {
    const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
    if (!SpeechRecognition) return;

    if (listening) {
      recognitionRef.current?.stop();
      return;
    }

    setVoiceError("");
    recognizedTextRef.current = "";
    const recognition = new SpeechRecognition();
    recognition.lang = voiceLanguage;
    recognition.continuous = true;
    recognition.interimResults = true;
    recognition.onstart = () => setListening(true);
    recognition.onresult = (event) => {
      let finalText = "";
      let interimText = "";
      for (let index = 0; index < event.results.length; index += 1) {
        const result = event.results[index];
        if (result.isFinal) finalText += result[0].transcript;
        else interimText += result[0].transcript;
      }
      const transcript = `${finalText}${interimText}`.trim().slice(0, 500);
      recognizedTextRef.current = transcript;
      setDraft(transcript);
      if (silenceTimerRef.current) clearTimeout(silenceTimerRef.current);
      silenceTimerRef.current = setTimeout(() => recognition.stop(), 1300);
    };
    recognition.onerror = (event) => {
      const messagesByError: Record<string, string> = {
        "not-allowed": "Allow microphone access in your browser to use voice input.",
        "no-speech": "No speech was detected. Try speaking again.",
        network: "Voice recognition is unavailable right now. Check your connection and try again.",
      };
      recognizedTextRef.current = "";
      setVoiceError(messagesByError[event.error] || "Voice input stopped. Please try again.");
      setListening(false);
    };
    recognition.onend = () => {
      setListening(false);
      recognitionRef.current = null;
      if (silenceTimerRef.current) clearTimeout(silenceTimerRef.current);
      silenceTimerRef.current = null;
      const recognizedText = recognizedTextRef.current.trim();
      if (recognizedText) void sendMessage(recognizedText);
    };
    recognitionRef.current = recognition;
    try {
      recognition.start();
    } catch {
      recognitionRef.current = null;
      setListening(false);
      setVoiceError("Could not start voice input. Please try again.");
    }
  }

  function speakReply(message: ChatMessage) {
    if (!speechOutputSupported) return;
    const synthesis = window.speechSynthesis;
    if (speakingMessageId === message.id) {
      synthesis.cancel();
      setSpeakingMessageId(null);
      return;
    }

    synthesis.cancel();
    const utterance = new SpeechSynthesisUtterance(hideRawUrls(message.text));
    utterance.lang = /[\u0600-\u06ff]/i.test(message.text) ? "ur-PK" : "en-PK";
    const voices = synthesis.getVoices();
    const language = utterance.lang.toLowerCase();
    utterance.voice =
      voices.find((voice) => voice.lang.toLowerCase() === language) ||
      voices.find((voice) => voice.lang.toLowerCase().startsWith(language.slice(0, 2))) ||
      null;
    utterance.onend = () => setSpeakingMessageId(null);
    utterance.onerror = () => setSpeakingMessageId(null);
    setSpeakingMessageId(message.id);
    synthesis.speak(utterance);
  }

  function onSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    void sendMessage(draft);
  }

  return (
    <>
      {open && (
        <section
          role="dialog"
          aria-modal="true"
          aria-label="Chat with Safar Express AI"
          className="fixed inset-0 z-50 flex h-[100dvh] max-h-[100dvh] flex-col bg-surface shadow-2xl sm:inset-auto sm:bottom-6 sm:right-6 sm:h-[min(700px,calc(100dvh-3rem))] sm:max-h-none sm:w-[min(440px,calc(100vw-3rem))] sm:overflow-hidden sm:rounded-3xl sm:border sm:border-primary/15"
        >
          {/* Modern Concierge Header */}
          <header className="flex shrink-0 items-center justify-between gap-3 bg-gradient-to-r from-emerald-950 via-primary-dark to-primary px-4 pb-3.5 pt-[max(0.875rem,env(safe-area-inset-top))] text-white sm:px-5 sm:pt-4">
            <div className="flex items-center gap-3">
              <div className="relative flex h-10 w-10 items-center justify-center rounded-2xl bg-white/15 ring-1 ring-white/25 backdrop-blur-xs">
                <svg viewBox="0 0 24 24" className="h-5 w-5" fill="none" stroke="currentColor" strokeWidth="1.8" aria-hidden="true">
                  <path strokeLinecap="round" strokeLinejoin="round" d="M12 3v2m0 14v2M5.6 5.6l1.4 1.4m10 10 1.4 1.4M3 12h2m14 0h2M5.6 18.4 7 17m10-10 1.4-1.4" />
                  <circle cx="12" cy="12" r="4" />
                </svg>
                <span className="absolute -bottom-0.5 -right-0.5 h-3 w-3 rounded-full border-2 border-primary-dark bg-emerald-400" aria-hidden="true" />
              </div>
              <div>
                <h2 className="text-sm font-bold tracking-tight">Safar AI Concierge</h2>
                <p className="text-[11px] text-emerald-100/90">Live booking · English, Roman Urdu &amp; اردو</p>
              </div>
            </div>

            <div className="flex items-center gap-1">
              {messages.length > 0 && (
                <button
                  type="button"
                  onClick={startNewChat}
                  disabled={sending}
                  className="rounded-lg bg-white/10 px-2.5 py-1.5 text-[11px] font-semibold text-white transition hover:bg-white/20 disabled:opacity-50"
                  title="Start a new conversation"
                >
                  New chat
                </button>
              )}
              <button
                type="button"
                onClick={closeChat}
                className="flex h-8 w-8 items-center justify-center rounded-full text-lg leading-none text-white/90 transition hover:bg-white/15"
                aria-label="Close chat"
              >
                &times;
              </button>
            </div>
          </header>

          {/* Conversation Canvas */}
          <div
            ref={scrollRef}
            className="min-h-0 flex-1 space-y-4 overflow-y-auto overscroll-contain bg-background px-4 py-5"
            aria-live="polite"
            aria-relevant="additions text"
          >
            {!messages.length && (
              <div className="space-y-4">
                <div className="rounded-2xl border border-primary/15 bg-white p-4 shadow-xs">
                  <div className="flex items-center gap-2 text-xs font-bold uppercase tracking-wider text-primary">
                    <span className="h-2 w-2 rounded-full bg-emerald-500" aria-hidden="true" />
                    Ready to assist
                  </div>
                  <p className="mt-2 text-sm leading-6 text-foreground">
                    Assalam-o-alaikum! Tell me your route and travel date — I can check live coaches, reserve seats, look up terminals, or check your ticket status.
                  </p>
                  <div className="mt-3 flex flex-wrap gap-1.5 text-[11px] text-muted">
                    <span className="rounded-md bg-background px-2 py-1">Search trips</span>
                    <span className="rounded-md bg-background px-2 py-1">Book seats</span>
                    <span className="rounded-md bg-background px-2 py-1">Cancel / Status</span>
                    <span className="rounded-md bg-background px-2 py-1">Voice input</span>
                  </div>
                </div>

                <div>
                  <p className="mb-2 px-1 text-[11px] font-semibold uppercase tracking-wider text-muted">
                    Try asking
                  </p>
                  <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
                    {quickPrompts.map((item) => (
                      <button
                        key={item.query}
                        type="button"
                        disabled={sending}
                        onClick={() => void sendMessage(item.query)}
                        className="rounded-xl border border-border bg-white px-3.5 py-2.5 text-left text-xs font-medium text-foreground shadow-2xs transition hover:border-primary/40 hover:bg-primary/5 hover:text-primary disabled:opacity-50"
                      >
                        {item.label}
                      </button>
                    ))}
                  </div>
                </div>

                {/* WhatsApp fallback link */}
                <div className="mt-4 text-center">
                  <span className="text-[11px] text-muted">or</span>
                  <a
                    href={`https://wa.me/${process.env.NEXT_PUBLIC_COMPANY_WHATSAPP ?? "923000000000"}?text=${encodeURIComponent("Hi! I'd like to book a bus ticket with Safar Express.")}`}
                    target="_blank"
                    rel="noreferrer"
                    className="ml-1.5 inline-flex items-center gap-1 text-[11px] font-semibold text-green-700 underline-offset-2 hover:underline"
                    aria-label="Book instantly on WhatsApp"
                  >
                    <svg viewBox="0 0 24 24" className="h-3.5 w-3.5" fill="currentColor" aria-hidden="true">
                      <path d="M17.472 14.382c-.297-.149-1.758-.867-2.03-.967-.273-.099-.471-.148-.67.15-.197.297-.767.966-.94 1.164-.173.199-.347.223-.644.075-.297-.15-1.255-.463-2.39-1.475-.883-.788-1.48-1.761-1.653-2.059-.173-.297-.018-.458.13-.606.134-.133.298-.347.446-.52.149-.174.198-.298.298-.497.099-.198.05-.371-.025-.52-.075-.149-.669-1.612-.916-2.207-.242-.579-.487-.5-.669-.51-.173-.008-.371-.01-.57-.01-.198 0-.52.074-.792.372-.272.297-1.04 1.016-1.04 2.479 0 1.462 1.065 2.875 1.213 3.074.149.198 2.096 3.2 5.077 4.487.709.306 1.262.489 1.694.625.712.227 1.36.195 1.871.118.571-.085 1.758-.719 2.006-1.413.248-.694.248-1.289.173-1.413-.074-.124-.272-.198-.57-.347z"/>
                      <path d="M12 0C5.373 0 0 5.373 0 12c0 2.062.522 4.004 1.44 5.701L0 24l6.49-1.404A11.937 11.937 0 0 0 12 24c6.627 0 12-5.373 12-12S18.627 0 12 0zm0 21.818a9.806 9.806 0 0 1-5.016-1.374l-.36-.214-3.728.806.84-3.63-.234-.373A9.818 9.818 0 0 1 2.182 12C2.182 6.57 6.57 2.182 12 2.182S21.818 6.57 21.818 12 17.43 21.818 12 21.818z"/>
                    </svg>
                    Book instantly on WhatsApp
                  </a>
                </div>
              </div>
            )}

            {messages.map((message, index) => {
              const isUser = message.role === "user";
              const isLatestMessage = index === messages.length - 1;
              return (
                <article
                  key={message.id}
                  className={`flex max-w-full items-end gap-2.5 ${isUser ? "ml-auto flex-row-reverse" : "mr-auto"}`}
                >
                  <span
                    aria-hidden="true"
                    className={`mb-5 flex h-7 w-7 shrink-0 items-center justify-center rounded-full text-[10px] font-bold shadow-2xs ${
                      isUser
                        ? "bg-primary/15 text-primary"
                        : "bg-gradient-to-br from-primary-dark to-primary text-white"
                    }`}
                  >
                    {isUser ? "You" : "AI"}
                  </span>

                  <div className={`flex min-w-0 max-w-[calc(100%-2.75rem)] flex-col ${isUser ? "items-end" : "items-start"}`}>
                    <div
                      className={`break-words rounded-2xl px-4 py-3 ${
                        isUser
                          ? "rounded-br-sm bg-primary text-white shadow-xs"
                          : "rounded-bl-sm border border-border bg-white text-foreground shadow-xs"
                      }`}
                    >
                      <FormattedMessage text={message.text} isUser={isUser} />
                    </div>

                    {/* Message meta & speech playback */}
                    <div className={`mt-1 flex items-center gap-2.5 px-1 text-[11px] text-muted ${isUser ? "flex-row-reverse" : ""}`}>
                      {message.timeLabel && <span>{message.timeLabel}</span>}
                      {!isUser && speechOutputSupported && (
                        <button
                          type="button"
                          onClick={() => speakReply(message)}
                          className="inline-flex items-center gap-1 rounded-full px-2 py-0.5 font-semibold text-primary transition hover:bg-primary/10"
                          aria-label={speakingMessageId === message.id ? "Stop reading reply" : "Read reply aloud"}
                        >
                          <svg viewBox="0 0 24 24" className="h-3.5 w-3.5" fill="none" stroke="currentColor" strokeWidth="1.9" aria-hidden="true">
                            <path strokeLinecap="round" strokeLinejoin="round" d="M11 5 6 9H3v6h3l5 4V5Zm4 4a5 5 0 0 1 0 6m3-9a9 9 0 0 1 0 12" />
                          </svg>
                          {speakingMessageId === message.id ? "Stop" : "Listen"}
                        </button>
                      )}
                    </div>

                    {/* Action buttons (Receipt / View booking / Pay online) */}
                    {!isUser && Boolean(message.actions?.length) && (
                      <div className="mt-2 flex flex-wrap gap-2">
                        {message.actions?.map((action, actionIdx) => {
                          const internalPath = action.label !== "Download receipt" ? toInternalBookingPath(action.url) : null;
                          const isPrimaryAction = action.label === "Pay online" || action.label === "Download receipt";
                          const cls = `inline-flex min-h-9 items-center justify-center rounded-xl px-3.5 py-2 text-xs font-semibold transition ${
                            isPrimaryAction
                              ? "bg-primary text-white shadow-2xs hover:bg-primary-dark"
                              : "border border-primary/25 bg-white text-primary hover:bg-primary/5"
                          }`;
                          if (internalPath) {
                            return (
                              <Link
                                key={`${action.label}-${actionIdx}`}
                                href={internalPath}
                                onNavigate={() => setOpen(false)}
                                className={cls}
                              >
                                {action.label} →
                              </Link>
                            );
                          }
                          return (
                            <a
                              key={`${action.label}-${actionIdx}`}
                              href={action.url}
                              target="_blank"
                              rel="noreferrer"
                              className={cls}
                            >
                              {action.label}
                            </a>
                          );
                        })}
                      </div>
                    )}

                    {/* Confirmation prompt quick replies — only active on latest message */}
                    {!isUser && message.awaitingConfirmation && isLatestMessage && (
                      <div className="mt-2.5 w-full rounded-2xl border border-primary/20 bg-primary/5 p-3">
                        <p className="mb-2 text-[11px] font-semibold uppercase tracking-wider text-primary">
                          Action required
                        </p>
                        <div className="flex flex-wrap gap-2">
                          {(() => {
                            const language = messageLanguage(message.text);
                            const yes = language === "urdu_script" ? "ہاں" : language === "roman_urdu" ? "Haan" : "Yes, confirm";
                            const no = language === "urdu_script" ? "نہیں" : language === "roman_urdu" ? "Nahi" : "No, cancel";
                            return (
                              <>
                                <button
                                  type="button"
                                  disabled={sending}
                                  onClick={() => void sendMessage(yes)}
                                  className="rounded-xl bg-primary px-4 py-2 text-xs font-semibold text-white shadow-2xs transition hover:bg-primary-dark disabled:opacity-50"
                                >
                                  ✓ {yes}
                                </button>
                                <button
                                  type="button"
                                  disabled={sending}
                                  onClick={() => void sendMessage(no)}
                                  className="rounded-xl border border-border bg-white px-4 py-2 text-xs font-semibold text-foreground transition hover:bg-slate-50 disabled:opacity-50"
                                >
                                  ✕ {no}
                                </button>
                              </>
                            );
                          })()}
                        </div>
                      </div>
                    )}

                    {/* Collapsible Agent Activity Drawer */}
                    {!isUser && Boolean(message.toolCalls?.length) && (
                      <details className="mt-2 w-full rounded-xl border border-border bg-white/80 text-xs">
                        <summary className="flex cursor-pointer list-none items-center justify-between gap-2 px-3 py-2 font-medium text-muted hover:text-foreground">
                          <span className="inline-flex items-center gap-1.5">
                            <span className="h-1.5 w-1.5 rounded-full bg-primary" aria-hidden="true" />
                            Checked {message.toolCalls?.length} system step{message.toolCalls?.length === 1 ? "" : "s"}
                          </span>
                          <span className="text-[10px] text-primary">Details ▾</span>
                        </summary>
                        <ul className="space-y-2 border-t border-border px-3 py-2.5">
                          {message.toolCalls?.map((tool, toolIndex) => (
                            <li key={`${tool.name}-${toolIndex}`} className="border-l-2 border-primary/25 pl-2.5">
                              <p className="font-semibold text-primary">{toolLabel(tool.name)}</p>
                              <p className="mt-0.5 break-words text-[11px] text-muted">{shortToolInput(tool.args)}</p>
                            </li>
                          ))}
                        </ul>
                      </details>
                    )}
                  </div>
                </article>
              );
            })}

            {sending && (
              <div role="status" aria-label="Safar AI is responding" className="mr-auto flex items-end gap-2.5">
                <span aria-hidden="true" className="flex h-7 w-7 items-center justify-center rounded-full bg-gradient-to-br from-primary-dark to-primary text-[10px] font-bold text-white">
                  AI
                </span>
                <div className="flex items-center gap-2 rounded-2xl rounded-bl-sm border border-border bg-white px-4 py-3 shadow-xs">
                  <span className="sr-only">Safar Express is typing</span>
                  <span aria-hidden="true" className="flex items-center gap-1">
                    <i className="h-2 w-2 animate-bounce rounded-full bg-primary/70 [animation-delay:-0.2s]" />
                    <i className="h-2 w-2 animate-bounce rounded-full bg-primary/70 [animation-delay:-0.1s]" />
                    <i className="h-2 w-2 animate-bounce rounded-full bg-primary/70" />
                  </span>
                  <span className="text-xs text-muted">Checking live schedules…</span>
                </div>
              </div>
            )}
          </div>

          {/* Composer */}
          <form
            onSubmit={onSubmit}
            className="flex shrink-0 flex-col gap-2 border-t border-border bg-white p-3 pb-[max(0.75rem,env(safe-area-inset-bottom))]"
          >
            {listening && (
              <div role="status" className="flex items-center justify-between rounded-xl bg-red-50 px-3 py-1.5 text-xs font-medium text-red-700">
                <span className="flex items-center gap-2">
                  <span className="h-2 w-2 animate-ping rounded-full bg-red-600" aria-hidden="true" />
                  Listening ({voiceLanguage === "ur-PK" ? "Urdu" : "English"})…
                </span>
                <span>Tap mic to send</span>
              </div>
            )}
            {voiceError && (
              <p role="alert" className="rounded-lg bg-red-50 px-3 py-1.5 text-xs text-red-700">
                {voiceError}
              </p>
            )}
            <div className="flex items-center gap-2">
              <input
                ref={inputRef}
                value={draft}
                onChange={(event) => setDraft(event.target.value)}
                maxLength={500}
                placeholder="Ask routes, seats, booking status…"
                aria-label="Message Safar Express AI"
                className="min-w-0 flex-1 rounded-2xl border border-border bg-background/60 px-4 py-3 text-sm outline-none transition focus:border-primary focus:bg-white focus:ring-4 focus:ring-primary/10"
              />
              {speechInputSupported && (
                <>
                  <label className="sr-only" htmlFor="chat-voice-language">Voice input language</label>
                  <select
                    id="chat-voice-language"
                    value={voiceLanguage}
                    onChange={(event) => setVoiceLanguage(event.target.value)}
                    disabled={listening || sending}
                    className="rounded-2xl border border-border bg-background/60 px-2.5 py-3 text-xs font-semibold text-foreground disabled:opacity-60"
                  >
                    <option value="ur-PK">UR</option>
                    <option value="en-PK">EN</option>
                  </select>
                  <button
                    type="button"
                    onClick={toggleVoiceInput}
                    disabled={sending}
                    className={`flex h-11 w-11 shrink-0 items-center justify-center rounded-2xl border transition ${
                      listening
                        ? "border-red-300 bg-red-50 text-red-700 ring-4 ring-red-100"
                        : "border-border bg-background/60 text-primary hover:bg-primary/10"
                    } disabled:opacity-50`}
                    aria-label={listening ? "Stop recording and send" : "Start voice input"}
                    aria-pressed={listening}
                  >
                    <svg viewBox="0 0 24 24" className="h-5 w-5" fill="none" stroke="currentColor" strokeWidth="1.8" aria-hidden="true">
                      <rect x="9" y="2" width="6" height="12" rx="3" />
                      <path strokeLinecap="round" strokeLinejoin="round" d="M5 10v2a7 7 0 0 0 14 0v-2m-7 9v3m-4 0h8" />
                    </svg>
                  </button>
                </>
              )}
              <button
                type="submit"
                disabled={!draft.trim() || sending || listening}
                className="flex h-11 items-center justify-center rounded-2xl bg-primary px-4 text-sm font-semibold text-white shadow-xs transition hover:bg-primary-dark disabled:cursor-not-allowed disabled:opacity-50"
                aria-label="Send message"
              >
                <svg viewBox="0 0 24 24" className="h-5 w-5" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden="true">
                  <path strokeLinecap="round" strokeLinejoin="round" d="M5 12h14m-6-6 6 6-6 6" />
                </svg>
              </button>
            </div>
          </form>
        </section>
      )}

      {!open && (
        <button
          type="button"
          onClick={() => setOpen(true)}
          className="fixed bottom-5 right-5 z-50 flex items-center gap-2.5 rounded-full bg-gradient-to-r from-primary-dark to-primary px-4 py-3.5 text-sm font-semibold text-white shadow-xl shadow-emerald-950/25 ring-1 ring-white/20 transition hover:scale-[1.03] hover:brightness-110 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary sm:bottom-6 sm:right-6"
          aria-label="Open Safar AI assistant"
          aria-expanded={false}
        >
          <span className="relative flex h-6 w-6 items-center justify-center rounded-full bg-white/15">
            <svg viewBox="0 0 24 24" className="h-4 w-4" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden="true">
              <path strokeLinecap="round" strokeLinejoin="round" d="M7 8h10M7 12h6m-8 8 1.9-3.8A8 8 0 1 1 12 20c-1.8 0-3.5-.6-4.9-1.6L5 20Z" />
            </svg>
            <span className="absolute -right-0.5 -top-0.5 h-2.5 w-2.5 rounded-full bg-emerald-300 ring-2 ring-primary" aria-hidden="true" />
          </span>
          <span>Ask Safar AI</span>
        </button>
      )}
    </>
  );
}
