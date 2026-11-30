export default function KpiCard({ label, value, hint, tone = "default" }) {
  return (
    <div className={`card kpi kpi--${tone}`}>
      <span className="kpi__label">{label}</span>
      <strong className="kpi__value">{value}</strong>
      {hint && <span className="kpi__hint">{hint}</span>}
    </div>
  );
}