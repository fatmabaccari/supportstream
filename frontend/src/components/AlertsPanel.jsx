const fmt = (iso) => (iso ? new Date(iso).toLocaleString() : "");

export default function AlertsPanel({ alerts }) {
  return (
    <div className="card">
      <h3>Alerts</h3>
      {!alerts?.length && <p className="muted">No alerts.</p>}
      <ul className="alert-list">
        {alerts?.map((a, i) => (
          <li key={a.alert_id || a.created_at || i}>
            <span className="muted">{fmt(a.created_at)}</span>
            <span>{a.message || a.type || a.reason || "Anomaly detected"}</span>
            {a.status && <span className="badge">{a.status}</span>}
          </li>
        ))}
      </ul>
    </div>
  );
}