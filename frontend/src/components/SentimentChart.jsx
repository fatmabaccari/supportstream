import { Cell, Legend, Pie, PieChart, ResponsiveContainer, Tooltip } from "recharts";

const SENTIMENTS = [
  { key: "negative", label: "Négatif", color: "#dc2626" },
  { key: "neutral", label: "Neutre", color: "#94a3b8" },
  { key: "positive", label: "Positif", color: "#16a34a" },
];

function SentimentChart({ counts = {} }) {
  const data = SENTIMENTS.map(({ key, label, color }) => ({
    name: label,
    value: counts[key] ?? 0,
    color,
  })).filter((entry) => entry.value > 0);

  return (
    <section className="card" aria-label="Répartition des sentiments">
      <h2 className="card__title">Sentiments</h2>

      {data.length === 0 ? (
        <p className="state">Aucune donnée.</p>
      ) : (
        <div className="chart">
          <ResponsiveContainer width="100%" height="100%">
            <PieChart>
              <Pie
                data={data}
                dataKey="value"
                nameKey="name"
                innerRadius="55%"
                outerRadius="80%"
                paddingAngle={2}
                stroke="none"
              >
                {data.map((entry) => (
                  <Cell key={entry.name} fill={entry.color} />
                ))}
              </Pie>
              <Tooltip />
              <Legend verticalAlign="bottom" iconType="circle" />
            </PieChart>
          </ResponsiveContainer>
        </div>
      )}
    </section>
  );
}

export default SentimentChart;