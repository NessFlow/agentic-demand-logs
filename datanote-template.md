# Data note : demande agentique observée côté serveur, trois corpus

> **Statut : GATE 1.** Ce document est une note de données. Il n'est pas un article, ni un
> brouillon d'article. Il ne porte ni titre éditorial, ni accroche, ni nom de métrique, ni
> recommandation, ni interprétation causale. Le libellé ci-dessus est une étiquette de fichier,
> pas un titre. Le nommage et la mise en récit relèvent d'une décision humaine au gate 2.
>
> Généré le {{GENERATED_AT}} par `analyze.py report --template`.
> Aucun chiffre de ce document n'est saisi à la main : tous viennent des fichiers JSON produits
> par le script. Un marqueur non résolu fait échouer la génération plutôt que de laisser passer
> un trou.

---

## 0. Objet

Mesurer, dans des journaux d'accès HTTP côté serveur, **quels chemins lisibles par une machine
sont réclamés, par qui, à quelle fréquence**, sur trois formes de site différentes.

Deux comptages sont tenus séparés et ne se somment jamais :

- un **`404` sur un chemin agentique est une demande sans offre** ;
- un **`200` est une consommation**.

La note ne dit pas si ces chemins sont utiles. Elle dit ce qui a été demandé.

---

## 1. Corpus

Les trois sites sont décrits par leur forme. Aucun nom de domaine ne figure dans ce document.

| Corpus | Forme |
|---|---|
| A | Site produit SaaS en phase de lancement, faible volume, stack Laravel rendu serveur |
| B | Média national généraliste, haute fréquence de publication, fort volume |
| C | E-commerce généraliste national, catalogue étendu, forte profondeur d'URL |

Fichiers lus :

| Corpus | Fichiers | Fenêtre observée (UTC) | Jours | Requêtes lues | Lignes illisibles |
|---|---|---|---|---|---|
| A | {{A_SOURCES}} | {{A_WINDOW}} | {{A_DAYS}} | {{A_REQUESTS}} | {{A_UNPARSED}} |
| B | {{B_SOURCES}} | {{B_WINDOW}} | {{B_DAYS}} | {{B_REQUESTS}} | {{B_UNPARSED}} |
| C | {{C_SOURCES}} | {{C_WINDOW}} | {{C_DAYS}} | {{C_REQUESTS}} | {{C_UNPARSED}} |

### 1.1 ⚠️ Les trois fenêtres ne se recouvrent pas

C'est la limite structurante de toute cette note, et elle n'est pas réparable après coup.

- A : {{A_WINDOW}}
- B : {{B_WINDOW}}
- C : {{C_WINDOW}}

**L'intersection des trois est vide**, et même deux à deux elle l'est. Les trois corpus décrivent
trois périodes consécutives et disjointes, pas un même moment vu de trois endroits.

Conséquences appliquées partout :

1. **Aucun volume brut n'est comparé entre corpus.** Chaque tableau porte une colonne `/j`.
2. **La présence ou l'absence d'un chemin rare n'est pas comparable entre corpus** de durées
   inégales. Une fenêtre de quatorze jours a mécaniquement plus d'occasions de voir passer une
   requête unique qu'une fenêtre de moins de deux jours. Aucune ligne de ce document ne conclut
   « ce corpus ne reçoit pas X » à partir d'un zéro sur une fenêtre courte.
3. **Aucune tendance n'est comparée entre corpus** : les périodes ne partagent ni jours de la
   semaine, ni saison, ni actualité.

Pourquoi la fenêtre de A est si courte : ce site n'a un journal d'accès **propre à son hôte
virtuel** que depuis le 2026-08-21. Avant cette date, ses lignes sont mélangées à celles de deux
autres hôtes virtuels dans un journal commun, sans champ d'hôte permettant de les séparer.
Élargir la fenêtre de A aurait donc voulu dire compter, sous l'étiquette A, des requêtes adressées
à deux autres sites. Le choix est assumé : fenêtre courte et propre plutôt que fenêtre longue et
contaminée.

### 1.2 ⚠️ Deux corpus sont derrière un cache frontal

- **Corpus C : `{{C_CDN}}`.** Un CDN est en frontal et les journaux sont pris **côté origine**.
  Toute réponse servie depuis le cache du CDN est absente. **Les volumes de C sont un plancher.**
- **Corpus B : `{{B_CDN}}`.** Un cache Varnish répond en frontal ; la position exacte de ce cache
  par rapport au serveur qui écrit le journal n'a pas pu être établie depuis l'extérieur.
  `inconnu` n'est pas `non` : si le cache est devant le journal, **les volumes de B sont aussi un
  plancher**. Ils sont publiés sans correction, faute de pouvoir en mesurer une.
- **Corpus A : `{{A_CDN}}`.** Le nom du site résout directement vers l'adresse du serveur
  d'origine, et aucun en-tête de cache tiers n'apparaît dans la réponse.

### 1.3 Contrôle préalable : le journal porte-t-il l'adresse du client ?

Si un frontal masquait l'adresse du client, toute la section 3 serait sans valeur : on vérifierait
l'identité du cache, pas celle de l'agent. Le contrôle a donc été fait avant, avec
`analyze.py cdn-check`, en comparant les adresses des journaux aux plages publiées par le CDN.

{{CDN_CHECK}}

**C'est la part de REQUÊTES qui tranche, pas la part d'adresses.** Un serveur qui journalise
l'adresse de son frontal la porterait près de 100 % : une poignée d'adresses y émettrait la
totalité du trafic. Une part d'adresses non nulle, elle, s'explique sans anomalie, et le corpus A
le montre : des visiteurs et des robots sortent légitimement du réseau d'un CDN, par un tunnel ou
parce qu'ils y sont hébergés, sur un site qui n'est pas derrière ce CDN.

Sur les trois corpus, la part de requêtes reste très loin de 100 %. **Les journaux portent
l'adresse réelle du client, et la vérification d'identité de la section 3 est valide.**

Ce contrôle ne dit rien d'autre. En particulier, il ne dit ni qu'un cache est absent, ni que les
volumes sont complets : il ne porte que sur l'adresse.

---

## 2. Méthode

### 2.1 Ce qui n'entre pas dans cette note

- **Aucune donnée Search Console.** Impressions et requêtes serveur n'ont pas le même
  dénominateur et ne peuvent pas alimenter un même chiffre. Aucune comparaison n'est faite ici.
- **Aucune capture d'écran.** Aucun chiffre de ce document ne vient d'un écran. Tous viennent des
  journaux, par un script rejouable.
- **Aucune adresse IP**, ni en clair, ni tronquée, ni hachée. Les adresses vivent en mémoire le
  temps de la résolution inverse ; seul le verdict est conservé. Les seules grandeurs dérivées
  publiées sont des **comptes** : adresses distinctes, blocs /24 et /48 distincts.
- **Aucune estimation, extrapolation ou moyenne sectorielle.** Ce qui n'a pas été mesuré est
  déclaré non mesuré.

### 2.2 Lecture des journaux

Format `combined` sur les trois corpus, lu par une expression régulière tolérante (nom d'hôte en
tête facultatif, champs supplémentaires en queue admis, `.gz` transparent). Les octets non
décodables sont remplacés plutôt que la ligne jetée. **Toute ligne illisible est comptée et
publiée** ; le tableau du paragraphe 1 en donne le nombre et la part par corpus.

Normalisations appliquées au chemin, et elles seules : retrait de la chaîne de requête et du
fragment, réduction d'une URL absolue à son chemin, passage en minuscules.

### 2.3 Classification des agents

Cinq bacs, plus un sixième pour ce qui n'est pas un robot :

| Bac | Contenu |
|---|---|
| Training | GPTBot, ClaudeBot, CCBot, Meta-ExternalAgent, Amazonbot, Bytespider, Applebot-Extended |
| Search-index | OAI-SearchBot, Claude-SearchBot, PerplexityBot, Applebot |
| User-triggered | ChatGPT-User, Claude-User, Perplexity-User, Meta-ExternalFetcher, Google-InspectionTool, DuckAssistBot, MistralAI-User |
| Classique | Googlebot et sa famille, Bingbot, msnbot, DuckDuckBot, YandexBot, Baiduspider |
| Non classé | tout agent reconnu dont la finalité publiée est ambiguë, tout robot non reconnu, tout client générique, toute chaîne vide |
| Navigateur présumé | chaîne portant une signature de navigateur et **aucun** marqueur de robot |

Règles tenues par le code, et vérifiables par `analyze.py selftest` :

- **Liste positive uniquement.** Un agent n'entre dans un bac que s'il correspond à une entrée de
  `operators.json`. Rien n'est classé par ressemblance de chaîne.
- **La liste positive passe avant l'heuristique de navigateur.** Meta-ExternalAgent s'annonce dans
  une chaîne qui commence par `Mozilla/5.0 ... Chrome/145` ; l'ordre inverse le rangerait parmi
  les humains. Le contrôle existe dans `selftest`.
- **Chaque entrée porte qui a décidé sa classe** (`assigned_by`) : `brief` quand la classe est
  nommée dans le cahier des charges de la mesure, `operator-doc` quand elle vient de la
  documentation de l'opérateur. Aucune autre source n'est admise, et **tout agent dont la finalité
  publiée est ambiguë reste en `non classé`**, y compris quand il est manifestement un agent d'IA.
  Le tableau 2 ter publie ces chaînes telles quelles : c'est là qu'il faut aller chercher ce que
  la classification n'a pas voulu trancher.

### 2.4 Vérification d'identité

**Quatre sorties, dont trois seulement décrivent la réalité.**

| Sortie | Signification |
|---|---|
| `vérifié` | l'adresse figure dans le référentiel publié par l'opérateur, **ou** la résolution inverse pointe chez lui et une résolution directe confirme la boucle |
| `usurpation présumée` | l'opérateur publie un moyen de vérification, ce moyen a pu s'exécuter, et il refuse l'adresse |
| `non vérifiable` | l'opérateur ne publie aucun moyen de vérification |
| `contrôle indisponible` | l'opérateur publie un moyen, mais il n'a pas pu s'exécuter ici |

La quatrième n'est **pas** un quatrième état du monde : c'est l'aveu que la mesure n'a pas eu lieu.
Elle est publiée à côté des trois autres et n'est fondue dans aucune. La confondre avec
`non vérifiable` ferait passer une panne de résolution pour une politique d'opérateur ; la
confondre avec `usurpation présumée` accuserait un robot légitime.

Une résolution inverse **seule** ne prouve rien : qui maîtrise une zone `in-addr.arpa` peut y
écrire n'importe quel nom. C'est la résolution directe qui ferme la boucle, et elle est exigée.

Opérateurs pour lesquels **aucune accusation n'est prononçable**, faute de moyen publié :
Meta, Common Crawl, ByteDance, Mistral. Leurs requêtes sortent en `non vérifiable`, quel qu'en soit
le volume.

⚠️ **Piège rencontré en construisant l'outil, et corrigé.** Le rapatriement des référentiels ne se
fie pas au code de retour HTTP. Mesuré le 2026-08-23 : `search.developer.apple.com` répond **200
avec une page HTML** sur un chemin inventé. Un rapatriement qui aurait cru le code aurait écrit un
fichier vide sur le disque, et la vérification serait devenue muette sans un mot. Le script exige
donc une charge réellement JSON portant un tableau `prefixes` non vide, et **échoue bruyamment
sinon**. La section 7 publie l'URL, la date de rapatriement, l'empreinte et le nombre de préfixes
de chaque référentiel utilisé.

### 2.5 Filtrage : ce qui est retiré, et ce qui ne l'est pas

**Rien n'est retiré.** Aucune requête n'est exclue d'aucun comptage de cette note, y compris celles
qui portent une signature de scanner de sécurité, y compris celles émises sous une identité
d'opérateur présumée usurpée.

Ce choix est explicite parce que l'inverse l'aurait été aussi : retirer silencieusement les
scanners aurait supprimé une part des `404` sur chemins agentiques, c'est-à-dire une part de
l'objet même de la mesure.

En contrepartie, la section 6 publie de quoi refaire le calcul dans l'autre sens : la liste des
chemins à signature de scanner rencontrés et leur volume, et le nombre de requêtes vers ces chemins
émises sous une identité d'opérateur connue. Le critère est une **liste positive de motifs de
chemin** (`scanner_signatures` dans `operators.json`), jamais une heuristique sur l'agent.

### 2.6 Regroupements d'affichage, et coupes déclarées

Deux seulement, tous deux réversibles depuis le JSON :

- **Jetons de validation de certificat.** Une émission de certificat fabrique un chemin
  `/.well-known/acme-challenge/<jeton>` unique et jetable. Les laisser un par un remplirait le
  tableau de centaines de lignes à trois requêtes. Ils tiennent une ligne, avec le nombre de
  variantes regroupées. Les sondes déguisées en jeton (`acme-challenge/admin.php`) gardent la leur.
- **Coupes de volume.** Le tableau 1 bis n'affiche que les premières lignes par corpus ; le nombre
  exact de chemins et de requêtes non affichés est écrit sous le tableau, et **la liste intégrale
  est en annexe (section 8)**. Les plafonds mémoire du script (adresses vérifiées, chaînes d'agent
  distinctes retenues) sont eux aussi publiés, en section 7, avec ce qu'ils ont laissé de côté.

---

{{TABLES}}

---

## 9. Ce que ces données ne disent pas

1. **Elles ne comparent pas trois sites au même moment.** Les trois fenêtres sont disjointes
   (§1.1). Tout écart entre corpus mélange l'effet de la forme du site et celui de la période.
   Rien ici ne permet de les séparer.
2. **Elles ne mesurent pas un volume total sur deux corpus sur trois.** B et C sont derrière un
   cache frontal et les journaux sont pris derrière ce cache. Leurs volumes sont des planchers.
   L'écart entre le plancher et le réel n'est pas mesuré, et aucune correction n'est appliquée.
3. **Elles ne disent pas si un chemin demandé aurait été utile.** Un `404` dit qu'une machine a
   demandé et n'a rien reçu. Il ne dit pas que servir ce chemin aurait changé quoi que ce soit.
4. **Elles ne distinguent pas une demande d'une énumération.** Un chemin vu une fois, sous un seul
   agent, le même jour, ressemble davantage à un balayage systématique qu'à un besoin. La colonne
   `UA distincts` et les colonnes de dates sont publiées pour que le lecteur tranche ; le script
   ne tranche pas à sa place.
5. **Elles ne prouvent pas l'identité des agents dont l'opérateur ne publie aucun moyen de
   vérification.** Pour Meta, Common Crawl et ByteDance, une chaîne d'agent est tout ce qu'on a.
   Les volumes concernés figurent au tableau 3, en `non vérifiable`, et ne sont présentés comme
   authentifiés nulle part. Ils ne sont pas non plus présentés comme usurpés : les deux
   affirmations sont hors de portée de cette mesure.
6. **Elles ne mesurent pas l'usage humain des réponses d'IA.** La section 4 compte des visites
   portant un référent connu. Un assistant qui cite un site sans que personne ne clique n'y laisse
   aucune trace ; un navigateur qui supprime le référent non plus.
7. **Une partie du trafic mesuré vient de l'observateur.** Les trois sites sont audités par
   l'outil qui a servi à cette mesure, et son robot apparaît donc dans les journaux qu'il analyse.
   Le tableau du paragraphe 1 en donne le volume et la part, par corpus. Ces requêtes ne sont pas
   retirées des totaux, pour la même raison que les scanners : les retirer changerait les
   dénominateurs sans que personne puisse le refaire dans l'autre sens. Elles sont comptées à part
   pour qu'on puisse le refaire.
8. **Elles ne recouvrent pas le trafic servi sans journal.** Sur le corpus A, plusieurs
   emplacements de fichiers statiques sont explicitement muets côté serveur. Aucun chemin agentique
   n'est concerné, mais les totaux de requêtes de A n'incluent pas ces réponses.
9. **Une classe n'est pas une intention.** « Training », « search-index » et « user-triggered »
   reprennent la finalité **déclarée** par les opérateurs. Aucun élément de ces journaux ne permet
   de vérifier qu'un agent fait ce que sa documentation annonce.
10. **Le bac « non classé » n'est pas un résidu.** Il contient des agents d'IA nommément
   identifiables que la règle a refusé de classer faute de finalité publiée non ambiguë, des
   outils SEO tiers, des clients génériques et des robots inconnus. Son volume est au tableau 2 et
   les chaînes sont au tableau 2 ter. Le lire comme du bruit serait une erreur de lecture ; c'est
   là que se trouve une partie de ce que la mesure cherchait.
11. **Trois corpus ne sont pas un échantillon.** Rien ici n'est généralisable à une population de
    sites. Ce sont trois mesures, chacune avec sa fenêtre.

---

## 10. Trous

Ce qui manque pour conclure, et ce qu'il faudrait mesurer pour le combler.

| Trou | Pourquoi il bloque | Ce qui le comblerait |
|---|---|---|
| Aucune fenêtre commune aux trois corpus | Interdit toute comparaison de volume brut et toute lecture de présence ou absence sur les chemins rares | Rejouer le script sur une même fenêtre calendaire, une fois que les trois sites disposent d'un journal couvrant la même période. Pour A, cela suppose d'attendre : son journal propre commence le 2026-08-21 |
| Volumes de B et C tronqués par un cache frontal | Les volumes sont des planchers d'ampleur inconnue | Journaux du CDN pour C ; établir la topologie exacte du cache pour B, puis journaliser en amont de lui |
| Identité invérifiable pour Meta, Common Crawl, ByteDance | Des volumes importants restent invérifiables, dans les deux sens | Résolution du numéro de système autonome de l'adresse, qui ne demande pas de référentiel publié par l'opérateur. Le script ne le fait pas aujourd'hui et ne dispose d'aucune base pour le faire hors ligne |
| Demande ou énumération, non tranché | Un chemin vu une fois sous un agent unique ne se lit pas | Suivre les mêmes chemins sur une fenêtre longue : une énumération ne se répète pas, une demande revient |
| Ce qui se passe quand l'offre existe n'est mesuré que d'un côté | Un seul des trois sites sert `/llms.txt` en `200` ; les deux autres répondent `404` ou `302`. On a donc une demande satisfaite d'un côté, insatisfaite de l'autre, mais sur trois sites, trois périodes et trois formes différentes. Rien ne permet d'attribuer l'écart au fait de servir le chemin | Servir le chemin sur un des deux sites qui ne le servent pas, et mesurer la même grandeur avant et après sur le MÊME site. C'est une expérience, pas une observation, et elle n'a pas été faite |
| Le sens d'un `302` sur un chemin agentique n'est pas établi | Sur deux corpus, une partie des demandes de `/llms.txt` reçoit une redirection et non un `404`. Un agent redirigé vers une page HTML n'a pas reçu ce qu'il demandait, mais le journal ne dit pas où il a atterri ni ce qu'il en a fait | Suivre la chaîne de redirection depuis le journal, ou la reproduire côté client, et compter ce qui est finalement servi |
| Search Console non exploitée | Un pan entier de la mesure d'exposition reste hors champ | Une mesure séparée, avec sa propre méthode et son propre dénominateur, jamais fondue dans celle-ci |
| Le vocabulaire agentique testé est celui d'aujourd'hui | Un chemin qui n'existe pas encore ne peut pas être compté | La liste `agentic_paths` et les jetons de vocabulaire de `operators.json` sont des données, pas du code : les tenir à jour et rejouer |
| Les trois corpus viennent du même parc d'audit | Ils partagent une aire géographique étroite, et le choix des trois sites n'est pas un tirage : ce sont ceux dont les journaux étaient accessibles. Trois mesures, pas un échantillon | Rejouer sur des journaux d'autres marchés et d'autres langues, obtenus indépendamment |
| L'observateur est dans la mesure | Son robot d'audit émet une part non nulle du trafic de deux corpus sur trois, et cette part n'est pas la même partout. Elle est comptée et publiée, mais elle reste dans les dénominateurs | Rejouer en publiant les deux jeux de totaux, avec et sans l'outillage, plutôt qu'un seul |

---

## 11. Reproduire

```bash
# 1. Rapatrier les référentiels d'adresses publiés (échoue bruyamment si l'un ment)
python3 analyze.py fetch-ranges

# 2. Vérifier le harnais avant de croire un seul chiffre
python3 analyze.py selftest

# 3. Analyser un corpus
python3 analyze.py analyze \
    --corpus X --description "..." --pays .. --secteur .. --stack .. \
    --cdn yes|no|unknown --log-format "..." \
    --input /chemin/access.log /chemin/access.log.*.gz \
    --out out/X.json

# 4. Régénérer ce document. Les trois JSON de CETTE mesure sont versionnés dans
#    data/ : la note se régénère sans les journaux bruts.
python3 analyze.py report --public \
    --input data/{A,B,C}.json \
    --cdn-check data/cdn-check.json \
    --template datanote-template.md \
    --out DATANOTE.md
```

```bash
# 5. Refuser la note si elle publie une adresse ou un nom de site
python3 analyze.py check-note \
    --input DATANOTE.md \
    --forbid <nom-de-site-1> <nom-de-site-2>
```

Le contrôle des adresses ne peut pas être « aucun motif d'adresse » : une chaîne d'agent contient
des numéros de version qui en ont exactement la forme (`Chrome/145.0.0.0`), et ces chaînes sont un
livrable. Il porte donc sur l'endroit : tout motif d'adresse doit se trouver dans un fragment de
code, c'est-à-dire dans une valeur recopiée d'un journal, jamais dans une phrase ni dans une
cellule calculée. Le script ne calcule aucune adresse ; s'il en sortait une, elle atterrirait hors
fragment et le contrôle la verrait.

Le script n'a aucune dépendance hors bibliothèque standard. Les journaux bruts ne sont pas
versionnés : ils contiennent des adresses IP.
