import { useEffect, useRef, useState } from "react";
import { AlertTriangle, Bot, Check, Copy, Send, User } from "lucide-react";
import { askRag } from "../api/client";
import { Card } from "./ui";

const EXAMPLES = [
  "My payment was charged twice",
  "I cannot log in to my account",
  "Unauthorized charge on my account, this is urgent",
  "The application crashes every time I open it",
];

const withCitations = (text) =>
  text.split(/(\[\d+\])/g).map((p, i) => /^\[\d+\]$/.test(p) ? <sup key={i} className="cite">{p.slice(1, -1)}</sup> : p);

function Reply({ result }) {
  const [copied, setCopied] = useState(false);
  if (result.error) return <p className="error">{result.error}</p>;
  if (result.status === "insufficient_context")
    return <div className="banner banner--info">{result.message || "No reliable answer found. Please escalate to a human agent."}</div>;

  const copy = async () => {
    await navigator.clipboard.writeText(result.answer.replace(/\[\d+\]/g, "").trim());
    setCopied(true);
    setTimeout(() => setCopied(false), 1500);
  };

  return (
    <>
      <div className="banner banner--warn"><AlertTriangle size={14} /> Draft: human validation required before sending</div>
      <p className="answer">{withCitations(result.answer)}</p>
      <ol className="sources">
        {result.sources.map((s) => (
          <li key={s.index} value={s.index}>
            {s.title} <span className="muted small">· {s.source} · relevance {s.score.toFixed(2)}</span>
          </li>
        ))}
      </ol>
      <div className="reply__foot">
        <button className="btn btn--ghost" onClick={copy}>{copied ? <Check size={14} /> : <Copy size={14} />} {copied ? "Copied" : "Copy draft"}</button>
        <span className="muted small">{result.model}</span>
      </div>
    </>
  );
}

export default function RagAssistant({ initialQuestion, onConsumed }) {
  const [input, setInput] = useState("");
  const [messages, setMessages] = useState([]);
  const [loading, setLoading] = useState(false);
  const end = useRef(null);

  useEffect(() => { end.current?.scrollIntoView({ behavior: "smooth" }); }, [messages, loading]);

  async function send(text) {
    const q = text.trim();
    if (q.length < 3 || loading) return;
    setMessages((m) => [...m, { role: "user", text: q }]);
    setInput("");
    setLoading(true);
    try {
      const result = await askRag(q);
      setMessages((m) => [...m, { role: "assistant", result }]);
    } catch (err) {
      const error = err.response?.data?.detail;
      setMessages((m) => [...m, { role: "assistant", result: { error: typeof error === "string" ? error : "The assistant is unavailable. Please try again." } }]);
    } finally {
      setLoading(false);
    }
  }

   useEffect(() => {
    if (!initialQuestion) return undefined;
    const id = setTimeout(() => {
      send(initialQuestion.text);
      onConsumed?.();
    }, 0);
    return () => clearTimeout(id);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [initialQuestion]);

  return (
    <>
      <div className="page-head">
        <div><h2>Support assistant</h2><p className="muted">Answers come only from the knowledge base and always need human review.</p></div>
      </div>

      <Card className="chat">
        <div className="chat__log">
          {messages.length === 0 && (
            <div className="chat__empty">
              <Bot size={28} />
              <p className="muted">Paste a customer message or try an example.</p>
              <div className="chips">{EXAMPLES.map((e) => <button key={e} className="chip" onClick={() => send(e)}>{e}</button>)}</div>
            </div>
          )}
          {messages.map((m, i) => (
            <div key={i} className={`msg msg--${m.role}`}>
              <span className="avatar">{m.role === "user" ? <User size={14} /> : <Bot size={14} />}</span>
              <div className="bubble">{m.role === "user" ? m.text : <Reply result={m.result} />}</div>
            </div>
          ))}
          {loading && <div className="msg msg--assistant"><span className="avatar"><Bot size={14} /></span><div className="bubble typing"><i /><i /><i /></div></div>}
          <div ref={end} />
        </div>

        <div className="composer">
          <textarea
            rows={2} value={input} maxLength={1000} placeholder="Type a question… (Enter to send, Shift+Enter for a new line)"
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={(e) => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); send(input); } }}
          />
          <button className="btn btn--primary" disabled={loading || input.trim().length < 3} onClick={() => send(input)} aria-label="Send"><Send size={16} /></button>
        </div>
      </Card>
    </>
  );
}