import { useEffect, useState } from "react";
import { Bot, LayoutDashboard, Moon, Sun, Ticket } from "lucide-react";
import Dashboard from "./components/Dashboard";
import TicketsPage from "./components/TicketsPage";
import RagAssistant from "./components/RagAssistant";
import { ErrorBoundary } from "./components/ui";

const NAV = [
  { id: "dashboard", label: "Dashboard", icon: LayoutDashboard },
  { id: "tickets", label: "Tickets", icon: Ticket },
  { id: "assistant", label: "Assistant", icon: Bot },
];

function initialTheme() {
  try { const saved = localStorage.getItem("theme"); if (saved) return saved; } catch { /* storage unavailable */ }
  return window.matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light";
}

export default function App() {
  const [tab, setTab] = useState("dashboard");
  const [pending, setPending] = useState(null);
  const [theme, setTheme] = useState(initialTheme);

  useEffect(() => {
    document.documentElement.dataset.theme = theme;
    try { localStorage.setItem("theme", theme); } catch { /* ignore */ }
  }, [theme]);

  const askAbout = (text) => { setPending({ text, id: Date.now() }); setTab("assistant"); };

  return (
    <div className="shell">
      <aside className="sidebar">
        <div className="brand"><span className="brand__logo">S</span> SupportStream</div>
        <nav>
          {NAV.map(({ id, label, icon: Icon }) => (
            <button key={id} className={`nav ${tab === id ? "nav--active" : ""}`} onClick={() => setTab(id)}>
              <Icon size={16} /> <span>{label}</span>
            </button>
          ))}
        </nav>
        <button className="nav nav--theme" onClick={() => setTheme(theme === "dark" ? "light" : "dark")}>
          {theme === "dark" ? <Sun size={16} /> : <Moon size={16} />} <span>{theme === "dark" ? "Light" : "Dark"} mode</span>
        </button>
      </aside>

      <main className="content">
        <ErrorBoundary key={tab}>
          {tab === "dashboard" && <Dashboard />}
          {tab === "tickets" && <TicketsPage onAsk={askAbout} />}
          {tab === "assistant" && <RagAssistant initialQuestion={pending} onConsumed={() => setPending(null)} />}
        </ErrorBoundary>
      </main>
    </div>
  );
}