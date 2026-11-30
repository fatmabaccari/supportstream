const CATEGORY_LABELS = {
  payment: "Paiement",
  account: "Compte",
  subscription: "Abonnement",
  technical: "Technique",
  other: "Autre",
};

const SENTIMENT_LABELS = {
  negative: "Négatif",
  neutral: "Neutre",
  positive: "Positif",
};

const PRIORITY_LABELS = {
  high: "Haute",
  normal: "Normale",
};

function formatDate(value) {
  if (!value) return "—";
  return new Date(value).toLocaleString("fr-FR", {
    day: "2-digit",
    month: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
  });
}

function Badge({ kind, value, labels }) {
  return <span className={`badge badge--${kind}-${value}`}>{labels[value] ?? value}</span>;
}

function TicketTable({ tickets }) {
  return (
    <section className="card card--table" aria-label="Derniers tickets">
      <h2 className="card__title">Derniers tickets</h2>

      {tickets.length === 0 ? (
        <p className="state">Aucun ticket pour le moment.</p>
      ) : (
        <div className="table-wrap">
          <table className="table">
            <thead>
              <tr>
                <th scope="col">Date</th>
                <th scope="col">Message</th>
                <th scope="col">Catégorie</th>
                <th scope="col">Sentiment</th>
                <th scope="col">Priorité</th>
              </tr>
            </thead>
            <tbody>
              {tickets.map((ticket) => (
                <tr key={ticket.ticket_id}>
                  <td className="nowrap">{formatDate(ticket.created_at)}</td>
                  <td className="message" title={ticket.ticket_id}>
                    {ticket.message}
                  </td>
                  <td>{CATEGORY_LABELS[ticket.category] ?? ticket.category}</td>
                  <td>
                    <Badge kind="sentiment" value={ticket.sentiment} labels={SENTIMENT_LABELS} />
                  </td>
                  <td>
                    <Badge kind="priority" value={ticket.priority} labels={PRIORITY_LABELS} />
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  );
}

export default TicketTable;