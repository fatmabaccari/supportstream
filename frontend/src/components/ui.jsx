/* eslint-disable react-refresh/only-export-components */
import { Component } from "react";
import { Area, AreaChart, ResponsiveContainer } from "recharts";
import { AlertCircle, Inbox } from "lucide-react";

export const Card = ({ title, action, children, className = "" }) => (
  <section className={`card ${className}`}>
    {(title || action) && (
      <header className="card__head"><h3>{title}</h3>{action}</header>
    )}
    {children}
  </section>
);

export const Skeleton = ({ h = 20, w = "100%" }) => (
  <div className="skeleton" style={{ height: h, width: w }} />
);

export const Badge = ({ tone = "neutral", children }) => (
  <span className={`badge badge--${tone}`}>{children}</span>
);

export const Empty = ({ text }) => (
  <div className="state"><Inbox size={20} /><span>{text}</span></div>
);

export const ErrorState = ({ text, onRetry }) => (
  <div className="state state--error">
    <AlertCircle size={20} /><span>{text}</span>
    {onRetry && <button className="btn" onClick={onRetry}>Retry</button>}
  </div>
);

export const sentimentTone = { negative: "danger", positive: "success", neutral: "neutral" };
export const priorityTone = { high: "danger", medium: "warn", low: "neutral" };

export function Kpi({ label, value, hint, tone = "primary", spark, loading }) {
  return (
    <Card className="kpi">
      <span className="muted">{label}</span>
      {loading ? <Skeleton h={34} w="60%" /> : <strong className={`kpi__value kpi__value--${tone}`}>{value}</strong>}
      {hint && <span className="muted small">{hint}</span>}
      {spark?.length > 1 && (
        <div className="kpi__spark">
          <ResponsiveContainer width="100%" height={36}>
            <AreaChart data={spark.map((v, i) => ({ i, v }))}>
              <Area type="monotone" dataKey="v" stroke={`var(--${tone})`} fill={`var(--${tone})`} fillOpacity={0.12} strokeWidth={1.5} isAnimationActive={false} />
            </AreaChart>
          </ResponsiveContainer>
        </div>
      )}
    </Card>
  );
}

export class ErrorBoundary extends Component {
  state = { failed: false };
  static getDerivedStateFromError() { return { failed: true }; }
  render() {
    return this.state.failed
      ? <ErrorState text="Something went wrong displaying this page." onRetry={() => this.setState({ failed: false })} />
      : this.props.children;
  }
}