import { RefreshCw } from "lucide-react";

function formatTime(date) {
  return date
    ? date.toLocaleTimeString("fr-FR", { hour: "2-digit", minute: "2-digit", second: "2-digit" })
    : "—";
}

function Header({ lastUpdate, refreshing, error, onRefresh }) {
  const status = error ? "error" : "live";

  return (
    <header className="header">
      <div className="container header__inner">
        <div>
          <h1 className="header__title">SupportStream</h1>
          <p className="header__subtitle">Suivi des tickets clients en temps réel</p>
        </div>

        <div className="header__actions">
          <span className={`status status--${status}`} role="status">
            <span className="status__dot" aria-hidden="true" />
            {error ?? `Mis à jour à ${formatTime(lastUpdate)}`}
          </span>

          <button
            type="button"
            className="button"
            onClick={onRefresh}
            disabled={refreshing}
            aria-label="Rafraîchir les données"
          >
            <RefreshCw size={16} className={refreshing ? "spin" : ""} aria-hidden="true" />
            Actualiser
          </button>
        </div>
      </div>
    </header>
  );
}

export default Header;