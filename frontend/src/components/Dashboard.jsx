import { RefreshCw } from "lucide-react";
import {
  Area, AreaChart, Bar, BarChart, CartesianGrid, Cell, Legend,
  Pie, PieChart, ResponsiveContainer, Tooltip, XAxis, YAxis,
} from "recharts";

import { usePolling } from "../hooks/usePolling";
import { Badge, Card, Empty, ErrorState, Kpi, Skeleton } from "./ui";
import { getAlerts, getMetrics, getStats, resolveAlert } from "../api/client";
const SENTIMENT_COLORS = { negative: "var(--danger)", neutral: "var(--muted)", positive: "var(--success)" };
const severityTone = { critical: "danger", high: "danger", warning: "warn", medium: "warn" };
const toRows = (o = {}) => Object.entries(o).map(([name, value]) => ({ name, value }));
const hhmm = (iso) => new Date(iso).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
const tip = { contentStyle: { background: "var(--card)", border: "1px solid var(--border)", borderRadius: 8 } };

export default function Dashboard() {
  const stats = usePolling(getStats);
  const metrics = usePolling(() => getMetrics(60));
  const alerts = usePolling(() => getAlerts(10));

  if (stats.error && !stats.data) return <ErrorState text={stats.error} onRetry={stats.refresh} />;

  const s = stats.data;
  const loading = !s;
  const negPct = s?.total ? Math.round(((s.by_sentiment?.negative ?? 0) / s.total) * 100) : 0;
  const openAlerts = (alerts.data || []).filter((a) => a.status !== "resolved").length;
  const series = [...(metrics.data || [])].reverse().map((m) => ({
    time: hhmm(m.window_start), tickets: m.ticket_count ?? 0, negative: m.negative_count ?? 0,
  }));

  return (
    <>
      <div className="page-head">
        <div>
          <h2>Overview</h2>
          <p className="muted">Real-time customer support activity</p>
        </div>
        <div className="live">
          <span className="dot" />
          {stats.updatedAt ? `Updated ${stats.updatedAt.toLocaleTimeString()}` : "Connecting…"}
          <button className="btn btn--icon" onClick={() => { stats.refresh(); metrics.refresh(); alerts.refresh(); }} aria-label="Refresh">
            <RefreshCw size={14} />
          </button>
        </div>
      </div>

      <section className="grid grid--4">
        <Kpi loading={loading} label="Total tickets" value={s?.total.toLocaleString()} spark={series.map((p) => p.tickets)} />
        <Kpi loading={loading} label="High priority" value={(s?.by_priority?.high ?? 0).toLocaleString()} tone="warn" hint="Needs fast handling" />
        <Kpi loading={loading} label="Negative sentiment" value={`${negPct}%`} tone="danger" spark={series.map((p) => p.negative)} />
        <Kpi loading={alerts.loading} label="Open alerts" value={openAlerts} tone={openAlerts ? "danger" : "success"} hint="Last 10 alerts" />
      </section>

      <section className="grid grid--2">
        <Card title="Ticket volume · 15-minute windows">
          {metrics.loading ? <Skeleton h={260} /> : series.length === 0 ? <Empty text="No metrics yet." /> : (
            <ResponsiveContainer width="100%" height={260}>
              <AreaChart data={series}>
                <CartesianGrid stroke="var(--border)" strokeDasharray="3 3" vertical={false} />
                <XAxis dataKey="time" stroke="var(--muted)" fontSize={12} />
                <YAxis stroke="var(--muted)" fontSize={12} allowDecimals={false} />
                <Tooltip {...tip} />
                <Legend />
                <Area type="monotone" dataKey="tickets" stroke="var(--primary)" fill="var(--primary)" fillOpacity={0.15} />
                <Area type="monotone" dataKey="negative" stroke="var(--danger)" fill="var(--danger)" fillOpacity={0.15} />
              </AreaChart>
            </ResponsiveContainer>
          )}
        </Card>

        <Card title="Sentiment">
          {loading ? <Skeleton h={260} /> : (
            <ResponsiveContainer width="100%" height={260}>
              <PieChart>
                <Pie data={toRows(s.by_sentiment)} dataKey="value" nameKey="name" innerRadius={60} outerRadius={90} paddingAngle={2}>
                  {toRows(s.by_sentiment).map((r) => <Cell key={r.name} fill={SENTIMENT_COLORS[r.name] || "var(--muted)"} />)}
                </Pie>
                <Tooltip {...tip} />
                <Legend />
              </PieChart>
            </ResponsiveContainer>
          )}
        </Card>
      </section>

      <section className="grid grid--2">
        <Card title="Tickets by category">
          {loading ? <Skeleton h={240} /> : (
            <ResponsiveContainer width="100%" height={240}>
              <BarChart data={toRows(s.by_category)} layout="vertical" margin={{ left: 20 }}>
                <CartesianGrid stroke="var(--border)" strokeDasharray="3 3" horizontal={false} />
                <XAxis type="number" stroke="var(--muted)" fontSize={12} allowDecimals={false} />
                <YAxis type="category" dataKey="name" stroke="var(--muted)" fontSize={12} width={90} />
                <Tooltip {...tip} cursor={{ fill: "var(--border)", opacity: 0.4 }} />
                <Bar dataKey="value" fill="var(--primary)" radius={[0, 4, 4, 0]} />
              </BarChart>
            </ResponsiveContainer>
          )}
        </Card>

        <Card title="Recent alerts">
          {alerts.loading ? <Skeleton h={200} /> : !alerts.data?.length ? <Empty text="No alerts. All quiet." /> : (
            <ul className="alert-list">
              {alerts.data.map((a, i) => (
                <li key={a.alert_id || a.created_at || i}>
                  <Badge tone={severityTone[a.severity || a.level] || "warn"}>{a.severity || a.level || a.type || "alert"}</Badge>
                  <span className="grow">{a.message || a.reason || "Anomaly detected"}</span>
                  <span className="muted small">{a.created_at && new Date(a.created_at).toLocaleString()}</span>
                  {a.status === "resolved" ? (
                    <Badge tone="success">resolved</Badge>
                  ) : (
                    a.alert_id && (
                      <button className="btn" onClick={() => resolveAlert(a.alert_id).then(alerts.refresh)}>
                        Resolve
                      </button>
                    )
                  )}
                </li>
              ))}
            </ul>
          )}
        </Card>
      </section>
    </>
  );
}