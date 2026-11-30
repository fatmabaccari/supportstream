import { useMemo, useState } from "react";
import { Search, Sparkles, X } from "lucide-react";
import { getStats, getTickets } from "../api/client";
import { usePolling } from "../hooks/usePolling";
import { Badge, Card, Empty, ErrorState, Skeleton, priorityTone, sentimentTone } from "./ui";

const PAGE_SIZE = 15;
const fmt = (iso) => (iso ? new Date(iso).toLocaleString() : "–");

export default function TicketsPage({ onAsk }) {
  const [page, setPage] = useState(1);
  const [filters, setFilters] = useState({ sentiment: "", category: "", priority: "" });
  const [query, setQuery] = useState("");
  const [selected, setSelected] = useState(null);

  const stats = usePolling(getStats, [], 60000);
  const active = Object.fromEntries(Object.entries(filters).filter(([, v]) => v));
  const tickets = usePolling(() => getTickets({ page, page_size: PAGE_SIZE, ...active }), [page, filters]);

  const setFilter = (key) => (e) => { setPage(1); setFilters((f) => ({ ...f, [key]: e.target.value })); };
  const data = tickets.data;
  const pages = data ? Math.max(1, Math.ceil(data.total / PAGE_SIZE)) : 1;

  // The API has no text search: this filters the tickets of the current page only.
  const rows = useMemo(() => {
    const q = query.trim().toLowerCase();
    return (data?.items || []).filter((t) => !q || `${t.message} ${t.ticket_id} ${t.customer_id}`.toLowerCase().includes(q));
  }, [data, query]);

  const select = (name, label, values) => (
    <select value={filters[name]} onChange={setFilter(name)} aria-label={label}>
      <option value="">{label}</option>
      {values.map((v) => <option key={v}>{v}</option>)}
    </select>
  );

  return (
    <>
      <div className="page-head">
        <div><h2>Tickets</h2><p className="muted">{data ? `${data.total.toLocaleString()} tickets` : "Loading…"}</p></div>
      </div>

      <Card>
        <div className="toolbar">
          <div className="search">
            <Search size={14} />
            <input value={query} onChange={(e) => setQuery(e.target.value)} placeholder="Search this page…" />
          </div>
          {select("sentiment", "All sentiments", ["negative", "neutral", "positive"])}
          {select("category", "All categories", Object.keys(stats.data?.by_category || {}))}
          {select("priority", "All priorities", Object.keys(stats.data?.by_priority || {}))}
        </div>

        {tickets.error && !data ? <ErrorState text={tickets.error} onRetry={tickets.refresh} /> : (
          <div className="table-wrap">
            <table>
              <thead><tr><th>Created</th><th>Message</th><th>Category</th><th>Sentiment</th><th>Priority</th></tr></thead>
              <tbody>
                {!data && Array.from({ length: 6 }, (_, i) => <tr key={i}><td colSpan={5}><Skeleton h={18} /></td></tr>)}
                {rows.map((t) => (
                  <tr key={t.ticket_id} className="row" onClick={() => setSelected(t)}>
                    <td className="nowrap muted">{fmt(t.created_at)}</td>
                    <td>{t.message}</td>
                    <td>{t.category}</td>
                    <td><Badge tone={sentimentTone[t.sentiment]}>{t.sentiment}</Badge></td>
                    <td><Badge tone={priorityTone[t.priority]}>{t.priority}</Badge></td>
                  </tr>
                ))}
              </tbody>
            </table>
            {data && rows.length === 0 && <Empty text="No tickets match." />}
          </div>
        )}

        <div className="pager">
          <button className="btn" disabled={page <= 1} onClick={() => setPage(page - 1)}>Previous</button>
          <span className="muted">Page {page} / {pages}</span>
          <button className="btn" disabled={page >= pages} onClick={() => setPage(page + 1)}>Next</button>
        </div>
      </Card>

      {selected && (
        <>
          <div className="scrim" onClick={() => setSelected(null)} />
          <aside className="drawer" role="dialog" aria-label="Ticket details">
            <header className="card__head">
              <h3>Ticket details</h3>
              <button className="btn btn--icon" onClick={() => setSelected(null)} aria-label="Close"><X size={16} /></button>
            </header>
            <p className="drawer__msg">{selected.message}</p>
            <dl>
              {[["Ticket", selected.ticket_id], ["Customer", selected.customer_id], ["Created", fmt(selected.created_at)],
                ["Channel", selected.channel], ["Product", selected.product], ["Category", selected.category],
                ["Sentiment", selected.sentiment], ["Priority", selected.priority], ["Status", selected.status]]
                .map(([k, v]) => <div key={k}><dt>{k}</dt><dd>{v ?? "–"}</dd></div>)}
            </dl>
            <button className="btn btn--primary" onClick={() => onAsk(selected.message)}>
              <Sparkles size={14} /> Ask the assistant
            </button>
          </aside>
        </>
      )}
    </>
  );
}