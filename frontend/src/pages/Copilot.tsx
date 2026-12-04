import { FormEvent, useEffect, useRef, useState } from "react";
import { AgentResultView } from "../components/agents";
import { PageHeader } from "../components/ui";
import { AgentRun, api } from "../lib/api";
import { useI18n } from "../lib/i18n";

interface Msg { role: "user" | "assistant"; text?: string; run?: AgentRun }

const SUGGESTIONS = [
  "What's on my schedule today?",
  "Find patient Jovanović",
  "check interaction: warfarin, ibuprofen, clarithromycin",
  "triage: bol u grudima i znojenje",
  "code: acute bronchitis with fever",
  "Which medications are low in stock?",
  "Show patients with overdue care",
  "Unpaid invoices",
  "Abnormal lab results",
  "Clinic KPIs",
];

export default function CopilotPage() {
  const { t, lang } = useI18n();
  const [msgs, setMsgs] = useState<Msg[]>([]);
  const [q, setQ] = useState("");
  const [busy, setBusy] = useState(false);
  const end = useRef<HTMLDivElement>(null);
  useEffect(() => {
    end.current?.scrollIntoView({ behavior: "smooth" });
  }, [msgs]);

  const ask = async (text: string) => {
    if (!text.trim()) return;
    setMsgs((m) => [...m, { role: "user", text }]);
    setQ("");
    setBusy(true);
    try {
      const run = await api.post<AgentRun>("/api/agents/copilot", { message: text, language: lang });
      setMsgs((m) => [...m, { role: "assistant", run }]);
    } catch (e) {
      setMsgs((m) => [...m, { role: "assistant", text: (e as Error).message }]);
    } finally {
      setBusy(false);
    }
  };
  const submit = (e: FormEvent) => {
    e.preventDefault();
    ask(q);
  };

  return (
    <div className="copilot">
      <PageHeader title={`✦ ${t("Copilot")}`} subtitle="Ask in English or Serbian. Answers come from your clinic's records and specialist agents." />
      <div className="chat">
        {!msgs.length && (
          <div className="chips">
            {SUGGESTIONS.map((s) => <button key={s} className="chip" onClick={() => ask(s)}>{s}</button>)}
          </div>
        )}
        {msgs.map((m, i) => (
          <div key={i} className={`bubble ${m.role}`}>
            {m.text}
            {m.run && <AgentResultView run={m.run} onChange={(r) => setMsgs((all) => all.map((x, j) => (j === i ? { ...x, run: r } : x)))} />}
          </div>
        ))}
        {busy && <div className="bubble assistant muted">…</div>}
        <div ref={end} />
      </div>
      <form className="chat-input row gap" onSubmit={submit}>
        <input className="grow" autoFocus placeholder={t("Ask Klinexa")} value={q} onChange={(e) => setQ(e.target.value)} />
        <button className="btn primary" disabled={busy}>{t("Send")}</button>
      </form>
    </div>
  );
}
