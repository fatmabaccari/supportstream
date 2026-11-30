// Script d'initialisation MongoDB.
// Exécuté UNE SEULE FOIS, au premier démarrage, quand le volume /data/db est vide.
// Pour le rejouer : docker compose down -v (supprime aussi les données).

const dbName = process.env.MONGO_DATABASE;
const appUser = process.env.MONGO_APP_USER;
const appPassword = process.env.MONGO_APP_PASSWORD;

if (!dbName || !appUser || !appPassword) {
  throw new Error("Variables MONGO_DATABASE, MONGO_APP_USER ou MONGO_APP_PASSWORD manquantes");
}

const appDb = db.getSiblingDB(dbName);

// ---------- Utilisateur applicatif (moindre privilège) ----------
appDb.createUser({
  user: appUser,
  pwd: appPassword,
  roles: [{ role: "readWrite", db: dbName }],
});

// ---------- Collections ----------
[
  "tickets_raw",       // tickets bruts tels que reçus de Kafka
  "tickets_enriched",  // tickets avec sujet, sentiment, urgence
  "ticket_stats",      // agrégats par fenêtre temporelle
  "anomaly_results",   // résultat de la détection à chaque fenêtre
  "alerts",            // alertes générées
  "faq_documents",     // FAQ et documents de support (module RAG)
].forEach((name) => appDb.createCollection(name));

// ---------- Index ----------
// Les tickets sont identifiés par ticket_id : unique, ce qui rend l'écriture idempotente.
appDb.tickets_raw.createIndex({ ticket_id: 1 }, { unique: true });

appDb.tickets_enriched.createIndex({ ticket_id: 1 }, { unique: true });
appDb.tickets_enriched.createIndex({ timestamp: -1 });
appDb.tickets_enriched.createIndex({ priority: 1, timestamp: -1 });
appDb.tickets_enriched.createIndex({ topic: 1, timestamp: -1 });
appDb.tickets_enriched.createIndex({ sentiment: 1, timestamp: -1 });
appDb.tickets_enriched.createIndex({ customer_id: 1 });

appDb.ticket_stats.createIndex({ window_start: -1 });

appDb.anomaly_results.createIndex({ window_start: -1 });

appDb.alerts.createIndex({ created_at: -1 });
appDb.alerts.createIndex({ status: 1, created_at: -1 });

appDb.faq_documents.createIndex({ category: 1 });

print("SupportStream : initialisation MongoDB terminée pour la base " + dbName);