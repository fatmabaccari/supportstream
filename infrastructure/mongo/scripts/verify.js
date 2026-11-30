// Script de vérification : liste les collections et leurs index.
// Lancé manuellement avec mongosh (voir la section Vérification).

const dbName = process.env.MONGO_DATABASE;
const d = db.getSiblingDB(dbName);

print("Base : " + dbName);
d.getCollectionNames()
  .sort()
  .forEach((c) => {
    const indexes = d.getCollection(c).getIndexes().map((i) => i.name);
    print(" - " + c + " -> " + indexes.join(", "));
  });