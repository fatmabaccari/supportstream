# SupportStream

> **Plateforme de traitement intelligent des tickets de support client
> en temps réel, avec analyse de flux, détection d'alertes et assistant
> documentaire RAG.**

SupportStream est un projet d'architecture distribuée qui simule
l'arrivée de tickets de support, les transporte via Apache Kafka, les
traite avec Spark Structured Streaming, puis expose les données
enrichies et les indicateurs dans une API FastAPI et une interface
React. Le projet comprend également un assistant RAG qui recherche des
informations dans une base documentaire FAQ à l'aide d'embeddings et de
Qdrant, puis peut solliciter un modèle de langage compatible avec l'API
OpenAI.

Ce README présente l'architecture et les fonctionnalités identifiées
lors de l'analyse statique du dépôt. Les éléments signalés comme
incomplets ou à vérifier ne doivent pas être considérés comme validés en
exécution.

------------------------------------------------------------------------

## Sommaire

-   [Objectifs](#objectifs)
-   [Fonctionnalités](#fonctionnalités)
-   [Architecture générale](#architecture-générale)
-   [Parcours des données](#parcours-des-données)
-   [Composants](#composants)
-   [Technologies](#technologies)
-   [Démarrage local](#démarrage-local)
-   [Configuration](#configuration)
-   [Vérification et observation](#vérification-et-observation)
-   [Limites et points de vigilance](#limites-et-points-de-vigilance)
-   [Pistes d'amélioration](#pistes-damélioration)
-   [Sécurité](#sécurité)
-   [État du projet](#état-du-projet)

------------------------------------------------------------------------

## Objectifs

Le projet vise à illustrer une chaîne de traitement de données
événementielle appliquée au support client.

Les objectifs principaux sont :

1.  **Produire des événements de support** : générer des tickets
    synthétiques avec des scénarios normaux ou de crise.
2.  **Découpler la production et le traitement** : utiliser Kafka comme
    couche de transport des événements.
3.  **Traiter les flux** : valider, dédupliquer et enrichir les tickets
    avec Spark Structured Streaming.
4.  **Conserver les résultats** : enregistrer les tickets traités, les
    statistiques et les alertes dans MongoDB.
5.  **Exposer les données** : fournir des endpoints via FastAPI et une
    interface de consultation React.
6.  **Interroger une base documentaire** : mettre en place un assistant
    RAG fondé sur des FAQ, des embeddings et une recherche vectorielle
    Qdrant.

## Fonctionnalités

### Pipeline de données

-   Génération de tickets synthétiques en scénario normal ou en
    situation de crise.
-   Publication des événements dans le topic Kafka `tickets.raw`.
-   Validation des données entrantes.
-   Déduplication des tickets à partir de `ticket_id`.
-   Enrichissement des tickets avec une catégorie, un sentiment, une
    priorité et une date de traitement.
-   Écriture des tickets valides dans MongoDB par opération d'upsert.
-   Routage des messages invalides vers le topic `tickets.dlq`.
-   Calcul de métriques sur des fenêtres de 15 minutes.
-   Détection de pics de volume et gestion de la résolution des alertes.

### API et interface

-   Consultation des statistiques globales.
-   Consultation des tickets avec pagination et filtres MongoDB.
-   Consultation et résolution des alertes.
-   Tableau de bord avec visualisations.
-   Écran de consultation des tickets.
-   Interface d'assistant RAG.
-   Journaux structurés, identifiant de requête et gestion centralisée
    des erreurs côté API.

### Assistant RAG

-   Découpage des FAQ en blocs `QUESTION/ANSWER`.
-   Attribution d'identifiants déterministes aux blocs.
-   Vectorisation avec Sentence Transformers.
-   Stockage des vecteurs dans Qdrant.
-   Recherche des passages les plus proches d'une question.
-   Refus de générer une réponse lorsqu'aucun passage pertinent ne
    dépasse le seuil configuré.
-   Génération d'une réponse avec un LLM compatible OpenAI.
-   Vérification des citations avant acceptation de la réponse.

------------------------------------------------------------------------

## Architecture générale

SupportStream est organisé autour de deux parcours complémentaires : un
pipeline analytique événementiel et un sous-système de recherche
documentaire RAG.

### Vue d'ensemble

``` mermaid
flowchart TB
    subgraph INGESTION["Ingestion des événements"]
        SIM["Simulateur Python"]
        KRAW["Kafka : tickets.raw"]
        KDLQ["Kafka : tickets.dlq"]
        SIM --> KRAW
    end

    subgraph PROCESSING["Traitement de flux"]
        SPARK["Spark Structured Streaming"]
        VALID["Validation"]
        DEDUP["Déduplication"]
        ENRICH["Enrichissement"]
        METRICS["Agrégations et alertes"]
        SPARK --> VALID --> DEDUP --> ENRICH
        ENRICH --> METRICS
    end

    subgraph STORAGE["Persistance"]
        MONGO[("MongoDB")]
        QDRANT[("Qdrant")]
    end

    subgraph SERVING["Exposition"]
        API["FastAPI"]
        NGINX["Nginx"]
        UI["React / Vite"]
        API --> NGINX
        NGINX --> UI
    end

    KRAW --> SPARK
    VALID -->|"Messages invalides"| KDLQ
    ENRICH -->|"Tickets enrichis"| MONGO
    METRICS -->|"Statistiques et alertes"| MONGO
    MONGO --> API
    QDRANT --> API
    UI -->|"Requêtes HTTP"| NGINX
```

> Le schéma représente les responsabilités et les flux logiques
> identifiés. Il ne constitue pas une preuve de disponibilité de tous
> les services à chaque démarrage : Spark, le simulateur et certains
> outils sont optionnels dans la configuration Compose.

### Pourquoi cette architecture ?

  ------------------------------------------------------------------------
  Choix             Rôle dans le      Intérêt            Compromis
                    projet                               
  ----------------- ----------------- ------------------ -----------------
  Kafka             Transport des     Découple la        Nécessite la
                    tickets bruts et  génération du      gestion des
                    des rejets        traitement et      topics, offsets
                                      permet de          et checkpoints
                                      conserver un flux  
                                      d'événements       

  Spark Structured  Traitement des    Permet validation, Ajoute une couche
  Streaming         événements en     enrichissement et  de calcul plus
                    micro-lots        agrégations        lourde à
                                                         exploiter

  MongoDB           Stockage des      Simplifie la       Le même datastore
                    tickets,          persistance et la  sert aux données
                    statistiques et   lecture par l'API  opérationnelles
                    alertes           dans un            et analytiques
                                      environnement      
                                      local              

  Qdrant            Recherche         Recherche          Nécessite une
                    vectorielle des   sémantique à       indexation
                    FAQ               partir             préalable et une
                                      d'embeddings       gestion de la
                                                         dimension des
                                                         vecteurs

  FastAPI           API de            Sépare le          Les routes
                    consultation et   traitement des     doivent être
                    d'assistant       données de leur    protégées avant
                                      exposition         toute exposition
                                                         partagée

  React et Nginx    Interface et      Sépare l'interface La recherche côté
                    reverse proxy     de l'API et        interface est
                                      centralise le      actuellement
                                      routage HTTP       limitée à la page
                                                         chargée

  Docker Compose    Environnement     Facilite le        Ne remplace pas
                    multi-services    lancement local de une stratégie de
                                      l'infrastructure   déploiement et de
                                                         haute
                                                         disponibilité
  ------------------------------------------------------------------------

------------------------------------------------------------------------

## Parcours des données

### 1. Parcours analytique des tickets

1.  Le simulateur construit un ticket à partir du modèle Pydantic
    `Ticket`.
2.  Le ticket est sérialisé en JSON.
3.  Le producteur publie le message dans le topic Kafka `tickets.raw`.
    La clé du message correspond au `customer_id`.
4.  Spark Structured Streaming consomme le topic et décode le JSON à
    l'aide du schéma `TICKET_SCHEMA`.
5.  Les champs essentiels, notamment `ticket_id`, `message` et
    `created_at`, sont vérifiés.
6.  Les messages invalides sont transformés en payloads de rejet et
    envoyés vers `tickets.dlq`.
7.  Les tickets valides sont dédupliqués à partir de `ticket_id`.
8.  Le traitement ajoute notamment `category`, `sentiment`, `priority`
    et `processed_at`.
9.  Les tickets enrichis sont enregistrés dans MongoDB par upsert sur
    `ticket_id`.
10. Les métriques et alertes sont calculées à partir des données
    traitées.
11. FastAPI lit les données persistées et les expose au frontend via
    Nginx.

### 2. Parcours RAG

Le sous-système RAG suit deux phases.

**Préparation des documents :**

1.  Les FAQ sont lues depuis les fichiers prévus par le projet.
2.  Les contenus sont découpés en blocs `QUESTION/ANSWER`.
3.  Chaque bloc reçoit un UUID déterministe.
4.  Sentence Transformers transforme le texte en vecteur numérique.
5.  Les vecteurs et leurs informations associées sont stockés dans une
    collection Qdrant configurée avec une distance cosinus.

**Traitement d'une question :**

1.  L'utilisateur soumet une question depuis l'interface.
2.  La question est vectorisée avec le modèle d'embedding.
3.  Qdrant recherche les passages les plus proches.
4.  Si aucun passage ne dépasse le seuil de pertinence, le système ne
    génère pas de réponse.
5.  Si un contexte pertinent est trouvé, un LLM compatible OpenAI est
    sollicité.
6.  La réponse est vérifiée : les citations doivent correspondre aux
    sources sélectionnées.
7.  FastAPI retourne un brouillon accompagné des sources, du modèle et
    du statut.

**Point important :** le code d'indexation est présent, mais l'analyse
statique n'a pas identifié de lancement automatique de cette indexation
dans Docker Compose. Il faut donc vérifier et documenter la procédure
d'indexation effective avant de considérer l'assistant prêt à l'emploi.

------------------------------------------------------------------------

## Composants

  -----------------------------------------------------------------------
  Composant                           Responsabilité
  ----------------------------------- -----------------------------------
  Simulateur                          Générer des tickets synthétiques et
                                      les publier dans Kafka

  Kafka                               Transporter les événements bruts et
                                      les messages rejetés

  Spark                               Valider, dédupliquer, enrichir et
                                      agréger les événements

  MongoDB                             Persister les tickets traités,
                                      statistiques et alertes

  Qdrant                              Stocker et rechercher les
                                      embeddings de la base documentaire

  FastAPI                             Exposer les données, alertes et
                                      fonctionnalités RAG

  Nginx                               Servir le frontend et relayer les
                                      requêtes `/api` vers FastAPI

  React                               Afficher le tableau de bord, les
                                      tickets et l'assistant

  Kafka UI                            Fournir une interface d'observation
                                      Kafka lorsqu'elle est activée
  -----------------------------------------------------------------------

### Topics Kafka identifiés

  Topic           Utilisation
  --------------- -------------------------------------------------
  `tickets.raw`   Événements de tickets publiés par le simulateur
  `tickets.dlq`   Messages rejetés lors de la validation

Le cluster Kafka est configuré en mode **KRaft mono-nœud**, sans
ZooKeeper.

### Stockage MongoDB identifié dans le code applicatif

Le rapport d'analyse indique que le runtime utilise les collections
suivantes :

-   `tickets`
-   `ticket_stats`
-   `alerts`

Il relève également que le script d'initialisation mentionne d'autres
collections :

-   `tickets_raw`
-   `tickets_enriched`
-   `faq_documents`
-   `anomaly_results`

Cette différence est une incohérence à traiter : les index créés à
l'initialisation peuvent ne pas s'appliquer aux collections réellement
utilisées par l'application.

------------------------------------------------------------------------

## Technologies

Les versions ci-dessous sont celles relevées lors de l'analyse statique
du dépôt. Elles doivent être revalidées avec les fichiers de dépendances
et les images effectivement utilisées avant une publication de release.

  -----------------------------------------------------------------------
  Domaine                             Technologies identifiées
  ----------------------------------- -----------------------------------
  Conteneurisation                    Docker, Docker Compose

  Streaming                           Apache Kafka 4.3.1, mode KRaft

  Traitement distribué                Apache Spark / PySpark 3.5.8

  Base de données                     MongoDB 8.0

  Recherche vectorielle               Qdrant 1.15.4

  Backend                             Python 3.11, FastAPI 0.128,
                                      Uvicorn, Pydantic 2, PyMongo

  NLP et embeddings                   Sentence Transformers, Hugging Face
                                      Transformers, PyTorch CPU

  Communication HTTP                  httpx, API compatible OpenAI

  Frontend                            React 19, Vite 8, Axios, Recharts,
                                      Lucide

  Serveur web                         Nginx unprivileged

  Qualité et tests                    pytest, Vitest, ESLint

  CI/CD                               GitHub Actions, publication
                                      d'images GHCR
  -----------------------------------------------------------------------

Spark utilise également Java 17. Les dépendances exactes sont à
consulter dans les fichiers `requirements.txt`, `requirements-nlp.txt`
et `package.json`.

------------------------------------------------------------------------

## Démarrage local

### Prérequis

Avant de démarrer, vérifier la présence de :

-   Docker Desktop ou Docker Engine avec Docker Compose ;
-   Git ;
-   suffisamment de mémoire et de ressources CPU pour les conteneurs, en
    particulier Spark et les composants NLP ;
-   un fournisseur LLM compatible avec l'API OpenAI si l'on souhaite
    utiliser la génération RAG.

### 1. Récupérer le dépôt

``` bash
git clone <URL_DU_DEPOT>
cd supportstream
```

### 2. Préparer la configuration

Le dépôt contient un fichier `.env.example`. Copier ce fichier vers
`.env`, puis renseigner les variables nécessaires selon les noms et
commentaires présents dans `.env.example`.

Sous PowerShell :

``` powershell
Copy-Item .env.example .env
```

Ne jamais publier le fichier `.env`, ses clés API, ses mots de passe ou
ses identifiants. Le fichier `.env.example` doit contenir uniquement des
valeurs fictives ou des indications de configuration.

### 3. Construire et démarrer les services Compose

``` bash
docker compose config
docker compose up -d --build
```

La première commande permet de vérifier la configuration Compose
résolue. La seconde construit les images nécessaires et démarre les
services définis comme actifs par défaut.

### 4. Vérifier l'état des conteneurs

``` bash
docker compose ps
```

Consulter les journaux d'un service en cas de problème :

``` bash
docker compose logs -f api
docker compose logs -f mongodb
docker compose logs -f kafka
```

Les noms des services optionnels et les profils disponibles sont définis
dans `docker-compose.yml`.

### 5. Activer les outils optionnels

Le rapport identifie le simulateur et Kafka UI dans le profil Compose
`tools`. Pour démarrer les services de ce profil :

``` bash
docker compose --profile tools up -d
```

Spark est également identifié comme service optionnel. Vérifier son
profil, sa commande et ses dépendances directement dans
`docker-compose.yml` avant de le démarrer. Ne pas supposer qu'il est
lancé automatiquement avec la commande de démarrage standard.

> Les commandes ci-dessus sont des indications de démarrage fondées sur
> la configuration décrite par l'analyse statique. Les ports, variables
> obligatoires, profils Spark et procédure exacte d'indexation RAG
> doivent être confirmés dans les fichiers du dépôt.

------------------------------------------------------------------------

## Configuration

La configuration effective doit être vérifiée dans `.env.example`,
`docker-compose.yml` et les modules de configuration du backend et de
Spark.

Les paramètres fonctionnels identifiés comprennent notamment :

  -----------------------------------------------------------------------
  Paramètre / élément                 Utilité
  ----------------------------------- -----------------------------------
  Configuration MongoDB               URI, base de données et accès
                                      applicatif

  Configuration Kafka                 Brokers, topics et paramètres du
                                      producteur/consommateur

  `SENTIMENT_ENGINE`                  Sélection du moteur de sentiment ;
                                      le mode Transformer est activé
                                      lorsque la valeur correspondante
                                      est configurée

  Configuration Qdrant                Adresse du service, collection et
                                      paramètres de recherche

  Configuration du modèle LLM         Endpoint compatible OpenAI et
                                      paramètres d'appel

  Seuil de pertinence RAG             Détermine si le contexte récupéré
                                      est suffisamment pertinent pour
                                      générer une réponse
  -----------------------------------------------------------------------

Ne pas inventer de valeurs par défaut : utiliser les valeurs et noms
exacts définis dans les fichiers de configuration du dépôt.

------------------------------------------------------------------------

## Vérification et observation

### Vérifier les services

``` bash
docker compose ps
docker compose logs -f
```

### Vérifier l'API

L'API expose une route de santé identifiée sous `/health`. Lorsque le
service API est accessible, cette route permet de vérifier son état de
santé.

L'adresse et le port exacts doivent être confirmés dans
`docker-compose.yml`.

### Observer Kafka

Kafka UI est disponible comme service optionnel via le profil `tools`.
Il permet d'inspecter les topics et les messages lorsque le service est
démarré.

Les topics importants à observer sont :

-   `tickets.raw`
-   `tickets.dlq`

### Observer le traitement

Pour valider le pipeline de bout en bout, vérifier successivement :

1.  qu'un ticket est produit par le simulateur ;
2.  qu'il apparaît dans `tickets.raw` ;
3.  que Spark consomme le message ;
4.  que le ticket enrichi est enregistré dans MongoDB ;
5.  que les statistiques et alertes sont mises à jour ;
6.  que l'API retourne les données attendues ;
7.  que le frontend affiche les résultats.

Cette séquence constitue une procédure de validation recommandée. Le
rapport statique ne démontre pas qu'un test end-to-end automatisé existe
déjà.

------------------------------------------------------------------------

## Limites et points de vigilance

Les éléments suivants ont été relevés par l'analyse statique. Ils
doivent être confirmés par des tests d'exécution.

### 1. Incohérence des collections MongoDB

Le script d'initialisation crée `tickets_raw`, `tickets_enriched`,
`faq_documents` et `anomaly_results`, tandis que le runtime utilise
`tickets`, `ticket_stats` et `alerts`.

**Conséquence possible :** les index initialisés peuvent ne pas être
appliqués aux collections utilisées en production locale.

**Action recommandée :** définir une nomenclature unique, aligner le
script d'initialisation et les accès applicatifs, puis tester les index
réellement présents.

### 2. Indexation RAG non automatisée

La fonction `index_documents()` existe dans le code, mais aucun
démarrage automatique ni service Compose dédié n'a été identifié dans
l'analyse.

**Conséquence possible :** Qdrant peut être vide et les requêtes peuvent
retourner `insufficient_context`.

**Action recommandée :** documenter une commande d'indexation
reproductible et prévoir un mécanisme explicite d'initialisation ou de
mise à jour de l'index.

### 3. Absence d'authentification API

Aucun mécanisme d'authentification n'a été identifié sur les routes
FastAPI.

**Conséquence :** les routes de consultation et de résolution d'alertes
ne doivent pas être exposées à un réseau partagé sans protection
supplémentaire.

**Action recommandée :** mettre en place une authentification, une
autorisation par rôle et une gestion sécurisée des secrets avant tout
déploiement partagé.

### 4. Protection Qdrant

La clé API Qdrant est commentée dans la configuration Compose relevée.
Le port est limité à localhost dans la configuration décrite.

**Action recommandée :** activer l'authentification et restreindre
l'accès réseau dans tout environnement partagé.

### 5. Recherche frontend limitée

La recherche textuelle filtre les résultats de la page actuellement
chargée. Elle ne recherche donc pas nécessairement dans l'ensemble des
tickets.

**Action recommandée :** déplacer la recherche textuelle côté API et
l'intégrer à la pagination serveur.

### 6. Couverture CI partielle

Le workflow CI identifié exécute les tests backend, le lint frontend et
le build Docker. Les tests Spark et Vitest ne sont pas directement
exécutés dans ce workflow selon le rapport.

**Action recommandée :** compléter la CI avec les tests frontend et
Spark, puis ajouter des tests d'intégration des services.

### 7. Recalcul des métriques non bloquant

Une erreur de recalcul des métriques peut être capturée après
l'enregistrement réussi d'un lot.

**Conséquence :** les tickets peuvent être présents dans MongoDB alors
que les statistiques ou alertes sont obsolètes.

**Action recommandée :** ajouter une supervision du recalcul, une
stratégie de reprise et des indicateurs de fraîcheur des métriques.

### 8. DLQ et rejeu

La gestion de la DLQ est décrite comme étant au moins une fois. Un rejeu
peut donc créer des doublons de rejets.

**Action recommandée :** définir une clé stable ou une stratégie de
déduplication des messages DLQ.

### 9. Tests de bout en bout

L'analyse n'a pas identifié de tests automatisés couvrant toute la
chaîne Kafka → Spark → MongoDB → API.

**Action recommandée :** créer un scénario d'intégration reproductible
avec un ticket de test, des assertions sur MongoDB et une vérification
de la réponse API.

------------------------------------------------------------------------

## Pistes d'amélioration

Ordre de travail suggéré :

  -----------------------------------------------------------------------
  Priorité                Amélioration            Résultat attendu
  ----------------------- ----------------------- -----------------------
  P0                      Aligner les collections Schéma de persistance
                          et les index MongoDB    cohérent

  P0                      Automatiser ou          Assistant initialisable
                          documenter l'indexation de façon reproductible
                          RAG                     

  P0                      Ajouter une             Accès mieux contrôlés
                          authentification API et 
                          sécuriser Qdrant        

  P1                      Ajouter des tests       Validation de la chaîne
                          end-to-end Kafka →      complète
                          Spark → MongoDB → API   

  P1                      Compléter la CI avec    Régressions détectées
                          les tests Spark et      plus tôt
                          Vitest                  

  P1                      Rendre la recherche de  Résultats de recherche
                          tickets compatible avec complets
                          la pagination globale   

  P1                      Superviser les          Détection des agrégats
                          métriques et leur       obsolètes
                          fraîcheur               

  P2                      Ajouter la persistance  Historique des
                          des conversations RAG   interactions

  P2                      Prévoir l'indexation    Base documentaire
                          incrémentale des FAQ    maintenable

  P2                      Étudier les             Dimensionnement plus
                          performances NLP et     fiable
                          Spark sous charge       
  -----------------------------------------------------------------------

------------------------------------------------------------------------

## Sécurité

Le projet est décrit comme un environnement local dont plusieurs ports
de services sont liés à `127.0.0.1`. Cette configuration réduit
l'exposition réseau locale, mais ne remplace pas une sécurité
applicative.

Avant un déploiement partagé :

-   ajouter une authentification et une autorisation sur l'API ;
-   activer la protection de Qdrant ;
-   conserver les secrets hors du dépôt ;
-   limiter les permissions des comptes MongoDB ;
-   contrôler les accès aux interfaces d'administration ;
-   définir des politiques de rétention pour les tickets et les messages
    DLQ ;
-   vérifier les journaux afin de ne pas y exposer de données sensibles
    ;
-   mettre en place TLS et une configuration réseau adaptée à
    l'environnement cible.

Les images non-root identifiées pour les principaux composants
constituent une bonne mesure de durcissement, mais elles ne suffisent
pas à sécuriser l'ensemble du système.

------------------------------------------------------------------------

## État du projet

D'après l'analyse statique disponible :

**Fonctionnalités présentes dans le code :**

-   génération et ingestion des tickets ;
-   traitement Kafka et Spark ;
-   validation, déduplication et enrichissement ;
-   stockage MongoDB ;
-   métriques et détection d'alertes ;
-   API FastAPI ;
-   interface React ;
-   composants d'indexation et de recherche RAG ;
-   workflow CI backend/frontend et publication d'images GHCR.

**Intégration ou validation à compléter :**

-   démarrage automatique de l'indexation RAG ;
-   exécution et supervision du traitement Spark ;
-   cohérence des collections MongoDB ;
-   authentification de l'API ;
-   protection de Qdrant ;
-   tests de bout en bout ;
-   couverture complète de la CI.

Le statut réel de chaque fonctionnalité doit être confirmé par des tests
d'exécution. La présence d'un module dans le dépôt ne garantit pas à
elle seule qu'il est intégré au démarrage standard ou opérationnel dans
l'environnement local.

------------------------------------------------------------------------

## Structure du dépôt

Structure de premier niveau communiquée pour le projet :

``` text
supportstream/
├── .github/
├── backend/
├── docs/
├── frontend/
├── infrastructure/
├── simulator/
├── spark/
├── .env.example
├── docker-compose.yml
├── README.md
└── ruff.toml
```

Rôle général des répertoires :

  -----------------------------------------------------------------------
  Répertoire                          Responsabilité
  ----------------------------------- -----------------------------------
  `backend/`                          API FastAPI, services métier et
                                      intégration des stockages

  `frontend/`                         Interface React/Vite

  `infrastructure/`                   Configuration des services et
                                      initialisation de l'infrastructure

  `simulator/`                        Génération et publication des
                                      tickets

  `spark/`                            Traitement de flux et agrégations

  `docs/`                             Documentation technique

  `.github/`                          Workflows d'intégration et de
                                      livraison continues
  -----------------------------------------------------------------------

Pour connaître les modules et fichiers exacts, se référer à
l'arborescence réelle du dépôt.

------------------------------------------------------------------------

## Conclusion

SupportStream met en pratique plusieurs concepts importants de
l'ingénierie des données et du développement logiciel : architecture
événementielle, streaming, traitement distribué, persistance, API,
visualisation et recherche augmentée par génération.

Son intérêt pédagogique réside dans l'intégration de plusieurs
technologies au sein d'un même cas d'usage : analyser l'activité d'un
support client en temps réel et assister la recherche d'informations à
partir d'une base documentaire.

Les prochaines étapes les plus importantes sont de fiabiliser la
cohérence MongoDB, de rendre l'indexation RAG reproductible, de
sécuriser les accès et de valider la chaîne complète avec des tests
d'intégration.

------------------------------------------------------------------------

*Documentation rédigée à partir du rapport d'analyse statique
disponible. Les paramètres exacts de configuration, les commandes
propres à chaque profil Compose, les ports, la procédure d'indexation
RAG et le comportement réel à l'exécution doivent être confirmés dans le
dépôt et par des tests.*
