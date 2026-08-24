# Data note : demande agentique observée côté serveur, trois corpus

> **Statut : GATE 1.** Ce document est une note de données. Il n'est pas un article, ni un
> brouillon d'article. Il ne porte ni titre éditorial, ni accroche, ni nom de métrique, ni
> recommandation, ni interprétation causale. Le libellé ci-dessus est une étiquette de fichier,
> pas un titre. Le nommage et la mise en récit relèvent d'une décision humaine au gate 2.
>
> Généré le 2026-08-24T10:21:56+00:00 par `analyze.py report --template`.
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
| A | journal d'hôte virtuel dédié (1 fichier(s)) | 2026-08-21T17:53:54+00:00 -> 2026-08-23T12:20:47+00:00 | 1.7687 | 3 763 | 0 |
| B | journal courant plus 7 rotations quotidiennes, dont 6 compressées (8 fichier(s)) | 2026-08-09T23:00:40+00:00 -> 2026-08-17T09:10:59+00:00 | 7.4238 | 36 476 875 | 0 |
| C | rotations concaténées en un fichier (1 fichier(s)) | 2026-07-21T00:00:02+00:00 -> 2026-08-04T08:49:24+00:00 | 14.3676 | 2 838 859 | 0 |

### 1.1 ⚠️ Les trois fenêtres ne se recouvrent pas

C'est la limite structurante de toute cette note, et elle n'est pas réparable après coup.

- A : 2026-08-21T17:53:54+00:00 -> 2026-08-23T12:20:47+00:00
- B : 2026-08-09T23:00:40+00:00 -> 2026-08-17T09:10:59+00:00
- C : 2026-07-21T00:00:02+00:00 -> 2026-08-04T08:49:24+00:00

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

- **Corpus C : `oui`.** Un CDN est en frontal et les journaux sont pris **côté origine**.
  Toute réponse servie depuis le cache du CDN est absente. **Les volumes de C sont un plancher.**
- **Corpus B : `inconnu`.** Un cache Varnish répond en frontal ; la position exacte de ce cache
  par rapport au serveur qui écrit le journal n'a pas pu être établie depuis l'extérieur.
  `inconnu` n'est pas `non` : si le cache est devant le journal, **les volumes de B sont aussi un
  plancher**. Ils sont publiés sans correction, faute de pouvoir en mesurer une.
- **Corpus A : `non`.** Le nom du site résout directement vers l'adresse du serveur
  d'origine, et aucun en-tête de cache tiers n'apparaît dans la réponse.

### 1.3 Contrôle préalable : le journal porte-t-il l'adresse du client ?

Si un frontal masquait l'adresse du client, toute la section 3 serait sans valeur : on vérifierait
l'identité du cache, pas celle de l'agent. Le contrôle a donc été fait avant, avec
`analyze.py cdn-check`, en comparant les adresses des journaux aux plages publiées par le CDN.

| Corpus | Référentiel du frontal | Préfixes | Requêtes examinées | Adresses distinctes | Adresses dans les plages du frontal | **Requêtes** dans les plages du frontal | Contrôlé le |
|---|---|---|---|---|---|---|---|
| A | cloudflare-v4.txt, cloudflare-v6.txt | 22 | 3 763 | 451 | 9.8 % (44/451) | 3.4 % (127/3 763) | 2026-08-23T12:57:52+00:00 |
| B | cloudflare-v4.txt, cloudflare-v6.txt | 22 | 400 000 | 14 498 | 0.0 % (4/14 498) | 0.0 % (8/400 000) | 2026-08-23T12:57:53+00:00 |
| C | cloudflare-v4.txt, cloudflare-v6.txt | 22 | 400 000 | 39 217 | 0.1 % (32/39 217) | 0.4 % (1 453/400 000) | 2026-08-23T12:57:55+00:00 |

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

<!-- Genere par scripts/agentic-demand/analyze.py report. Ne pas editer a la main. -->

## Caractérisation des corpus

| Corpus | Description | Pays | Secteur | Stack | CDN/WAF frontal | Pages indexables (ordre) | Format de log | Fenêtre observée | Durée (j) | Requêtes retenues | Lignes illisibles | dont outillage de l'observateur |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| A | Site produit SaaS en phase de lancement, faible volume, stack Laravel rendu serveur | TN (éditeur), hébergement FR, pages publiées en FR et EN | SaaS B2B (audit SEO) | Laravel 13 + Blade rendu serveur, nginx, PHP-FPM | no | 135 URL au sitemap<br>journal : 21 chemins distincts servis en 2xx à un moteur classique | nginx combined | 2026-08-21T17:53:54+00:00 -> 2026-08-23T12:20:47+00:00 | 1.7687 | 3 763 | 0 (0.0 % (0/3 763)) | 3.5 % (132/3 763) |
| B | Média national généraliste, haute fréquence de publication, fort volume | TN | Média radio et actualité nationale, publication en arabe et français | PHP sur nginx 1.18 (Ubuntu), Varnish 6.6 en frontal, CMS maison | unknown | 62 URL au sitemap déclaré (sections seules, hors articles)<br>journal : 408 075 chemins distincts servis en 2xx à un moteur classique | nginx combined, +0100 | 2026-08-09T23:00:40+00:00 -> 2026-08-17T09:10:59+00:00 | 7.4238 | 36 476 875 | 0 (0.0 % (0/36 476 875)) | 0.1 % (46 693/36 476 875) |
| C | E-commerce généraliste national, catalogue étendu, forte profondeur d'URL | TN | E-commerce généraliste (électroménager, informatique, TV, gaming) | Magento sur PHP, nginx à l'origine | yes | aucun /sitemap.xml : 404 mesuré le 2026-08-23<br>journal : 14 709 chemins distincts servis en 2xx à un moteur classique | nginx combined, +0000 | 2026-07-21T00:00:02+00:00 -> 2026-08-04T08:49:24+00:00 | 14.3676 | 2 838 859 | 0 (0.0 % (0/2 838 859)) | 0.0 % (0/2 838 859) |

⚠️ Fenêtres d'observation DIFFÉRENTES : tout volume brut est incomparable entre corpus. Les colonnes `/j` normalisent, les colonnes brutes ne le font pas.  
A : 2026-08-21T17:53:54+00:00 -> 2026-08-23T12:20:47+00:00 (1.7687 j)  
B : 2026-08-09T23:00:40+00:00 -> 2026-08-17T09:10:59+00:00 (7.4238 j)  
C : 2026-07-21T00:00:02+00:00 -> 2026-08-04T08:49:24+00:00 (14.3676 j)

> ⚠️ Corpus B : la présence d'un cache frontal n'a pas pu être établie. `inconnu` n'est pas `non` : si un cache existe, les volumes de ce corpus sont un plancher. Ils sont publiés sans correction.
> ⚠️ Corpus C : journaux pris **côté origine** derrière un cache frontal. Les réponses servies depuis ce cache n'y figurent pas. Tout volume de ce corpus est un **plancher**, jamais un total.

## 1. Chemins agentiques demandés

⚠️ Fenêtres d'observation DIFFÉRENTES : tout volume brut est incomparable entre corpus. Les colonnes `/j` normalisent, les colonnes brutes ne le font pas.  

| Chemin | A req. | A req./j | A jours avec demande | A UA distincts | A codes HTTP | B req. | B req./j | B jours avec demande | B UA distincts | B codes HTTP | C req. | C req./j | C jours avec demande | C UA distincts | C codes HTTP |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `/.well-known/agent-skills` | 0 | 0.00 | 0.0 % (0/3) | 0 | aucune requête | 0 | 0.00 | 0.0 % (0/9) | 0 | aucune requête | 0 | 0.00 | 0.0 % (0/15) | 0 | aucune requête |
| `/.well-known/ai-plugin.json` | 0 | 0.00 | 0.0 % (0/3) | 0 | aucune requête | 2 | 0.27 | 11.1 % (1/9) | 1 | 404:2 | 0 | 0.00 | 0.0 % (0/15) | 0 | aucune requête |
| `/.well-known/api-catalog` | 0 | 0.00 | 0.0 % (0/3) | 0 | aucune requête | 2 | 0.27 | 11.1 % (1/9) | 1 | 404:2 | 1 | 0.07 | 6.7 % (1/15) | 1 | 404:1 |
| `/.well-known/http-message-signatures-directory` | 0 | 0.00 | 0.0 % (0/3) | 0 | aucune requête | 2 | 0.27 | 11.1 % (1/9) | 1 | 404:2 | 1 | 0.07 | 6.7 % (1/15) | 1 | 404:1 |
| `/.well-known/mcp` | 0 | 0.00 | 0.0 % (0/3) | 0 | aucune requête | 0 | 0.00 | 0.0 % (0/9) | 0 | aucune requête | 0 | 0.00 | 0.0 % (0/15) | 0 | aucune requête |
| `/.well-known/security.txt` | 2 | 1.13 | 66.7 % (2/3) | 2 | 404:2 | 138 | 18.59 | 100.0 % (9/9) | 24 | 301:1 404:116 502:21 | 68 | 4.73 | 100.0 % (15/15) | 20 | 200:1 301:1 302:13 404:52 499:1 |
| `/.well-known/webmcp` | 0 | 0.00 | 0.0 % (0/3) | 0 | aucune requête | 2 | 0.27 | 11.1 % (1/9) | 1 | 404:2 | 1 | 0.07 | 6.7 % (1/15) | 1 | 404:1 |
| `/ai.txt` | 0 | 0.00 | 0.0 % (0/3) | 0 | aucune requête | 5 | 0.67 | 22.2 % (2/9) | 2 | 301:3 302:1 404:1 | 0 | 0.00 | 0.0 % (0/15) | 0 | aucune requête |
| `/llms-full.txt` | 0 | 0.00 | 0.0 % (0/3) | 0 | aucune requête | 5 | 0.67 | 22.2 % (2/9) | 2 | 302:5 | 0 | 0.00 | 0.0 % (0/15) | 0 | aucune requête |
| `/llms.txt` | 3 | 1.70 | 66.7 % (2/3) | 3 | 200:3 | 45 | 6.06 | 88.9 % (8/9) | 18 | 301:11 302:20 404:14 | 14 | 0.97 | 66.7 % (10/15) | 7 | 302:2 404:12 |
| `/robots.txt` | 61 | 34.49 | 100.0 % (3/3) | 17 | 200:54 301:7 | 19 704 | 2 654.2 | 100.0 % (9/9) | 348 | 200:13359 206:206 301:475 302:117 304:8 404:5510 499:1 502:28 | 5 289 | 368.1 | 100.0 % (15/15) | 118 | 200:5017 204:5 301:2 302:242 400:3 404:15 499:4 503:1 |
| `/sitemap.xml` | 9 | 5.09 | 100.0 % (3/3) | 8 | 200:9 | 139 | 18.72 | 100.0 % (9/9) | 34 | 301:18 302:26 404:74 502:21 | 58 | 4.04 | 86.7 % (13/15) | 19 | 302:18 404:40 |

Ce tableau ne porte que les douze chemins de la liste de référence. Un `0` y est un **zéro mesuré** : la fenêtre a tourné et le chemin n'a jamais été demandé. Les chemins `/.well-known/*` découverts hors de cette liste sont en 1 bis.

⚠️ **Lire `jours avec demande` avant les volumes.** Les fenêtres sont de durées inégales, et une fenêtre longue a mécaniquement plus d'occasions de voir passer une requête unique qu'une fenêtre courte. Le volume par jour ne corrige pas ça : un chemin demandé une seule fois sur quatorze jours et un chemin demandé chaque jour peuvent afficher un `req./j` proche. La part de jours, elle, sépare une demande récurrente d'un passage unique, et elle se compare entre corpus.

Première et dernière occurrence, sur les chemins de référence effectivement demandés :

| Corpus | Chemin | Première | Dernière | Requêtes |
|---|---|---|---|---|
| A | `/.well-known/security.txt` | 2026-08-21T20:37:32+00:00 | 2026-08-22T09:51:45+00:00 | 2 |
| A | `/llms.txt` | 2026-08-22T11:26:29+00:00 | 2026-08-23T08:12:03+00:00 | 3 |
| A | `/robots.txt` | 2026-08-21T17:54:07+00:00 | 2026-08-23T12:06:40+00:00 | 61 |
| A | `/sitemap.xml` | 2026-08-21T17:54:07+00:00 | 2026-08-23T06:34:11+00:00 | 9 |
| B | `/.well-known/ai-plugin.json` | 2026-08-16T15:23:12+00:00 | 2026-08-16T15:23:12+00:00 | 2 |
| B | `/.well-known/api-catalog` | 2026-08-11T09:35:18+00:00 | 2026-08-11T09:35:18+00:00 | 2 |
| B | `/.well-known/http-message-signatures-directory` | 2026-08-11T09:35:18+00:00 | 2026-08-11T09:35:18+00:00 | 2 |
| B | `/.well-known/security.txt` | 2026-08-09T23:02:36+00:00 | 2026-08-17T07:57:24+00:00 | 138 |
| B | `/.well-known/webmcp` | 2026-08-11T09:35:18+00:00 | 2026-08-11T09:35:18+00:00 | 2 |
| B | `/ai.txt` | 2026-08-10T20:15:55+00:00 | 2026-08-14T23:51:17+00:00 | 5 |
| B | `/llms-full.txt` | 2026-08-14T19:46:24+00:00 | 2026-08-16T05:22:09+00:00 | 5 |
| B | `/llms.txt` | 2026-08-10T04:04:54+00:00 | 2026-08-17T05:44:42+00:00 | 45 |
| B | `/robots.txt` | 2026-08-09T23:01:11+00:00 | 2026-08-17T09:10:35+00:00 | 19 704 |
| B | `/sitemap.xml` | 2026-08-09T23:02:34+00:00 | 2026-08-17T08:32:44+00:00 | 139 |
| C | `/.well-known/api-catalog` | 2026-08-03T14:26:22+00:00 | 2026-08-03T14:26:22+00:00 | 1 |
| C | `/.well-known/http-message-signatures-directory` | 2026-08-03T14:26:22+00:00 | 2026-08-03T14:26:22+00:00 | 1 |
| C | `/.well-known/security.txt` | 2026-07-21T03:34:41+00:00 | 2026-08-04T04:50:45+00:00 | 68 |
| C | `/.well-known/webmcp` | 2026-08-03T14:26:23+00:00 | 2026-08-03T14:26:23+00:00 | 1 |
| C | `/llms.txt` | 2026-07-22T18:36:59+00:00 | 2026-08-03T14:26:22+00:00 | 14 |
| C | `/robots.txt` | 2026-07-21T00:00:05+00:00 | 2026-08-04T08:45:11+00:00 | 5 289 |
| C | `/sitemap.xml` | 2026-07-21T01:09:23+00:00 | 2026-08-03T22:17:21+00:00 | 58 |

### 1 bis. `/.well-known/*` observés hors liste de référence

Tous les `/.well-known/*` rencontrés sont comptés, y compris ceux qu'aucune spécification connue ne définit. Deux regroupements d'AFFICHAGE seulement : les jetons de validation de certificat (`acme-challenge/<jeton>`) tiennent une seule ligne, parce qu'une émission de certificat fabrique un chemin unique et jetable ; le détail intégral reste dans le JSON et en annexe. Les sondes déguisées en jeton (`acme-challenge/admin.php`) gardent leur ligne.

**Corpus A** : 0 chemin(s) distinct(s) hors liste de référence, 0 requête(s) au total.

_Aucun._

**Corpus B** : 83 chemin(s) distinct(s) hors liste de référence, 1 582 requête(s) au total.

| Chemin | Requêtes | Variantes regroupées | Req./j |
|---|---|---|---|
| `/.well-known/traffic-advice` | 679 | 1 | 91.46 |
| `/.well-known/jwks.json` | 227 | 1 | 30.58 |
| `/.well-known/assetlinks.json` | 47 | 1 | 6.33 |
| `/.well-known/apple-app-site-association` | 47 | 1 | 6.33 |
| `/.well-known/` | 39 | 1 | 5.25 |
| `/.well-known/ucp` | 34 | 1 | 4.58 |
| `/.well-known/acme-challenge/index.php` | 32 | 1 | 4.31 |
| `/.well-known/index.php` | 29 | 1 | 3.91 |
| `/.well-known/openid-configuration` | 28 | 1 | 3.77 |
| `/.well-known/about.php` | 25 | 1 | 3.37 |
| `/.well-known/gpc.json` | 20 | 1 | 2.69 |
| `/.well-known/change-password` | 18 | 1 | 2.42 |
| `/.well-known/dnt-policy.txt` | 16 | 1 | 2.16 |
| `/.well-known/logs233/index.php` | 16 | 1 | 2.16 |
| `/.well-known/disagrsxr.php` | 14 | 1 | 1.89 |
| `/.well-known/wp-links-opml.php` | 14 | 1 | 1.89 |
| `/.well-known/related-website-set.json` | 14 | 1 | 1.89 |
| `/.well-known/web-identity` | 14 | 1 | 1.89 |
| `/.well-known/passkey-endpoints` | 14 | 1 | 1.89 |
| `/.well-known/privacy-sandbox-attestations.json` | 14 | 1 | 1.89 |
| `/.well-known/webauthn` | 14 | 1 | 1.89 |
| `/.well-known/email-verification` | 14 | 1 | 1.89 |
| `/.well-known/resource-that-should-not-exist-whose-status-code-should-not-be-200/` | 14 | 1 | 1.89 |
| `/.well-known/autoconfig/mail/config-v1.1.xml` | 12 | 1 | 1.62 |
| `/.well-known/acme-challenge/disagrsxr.php` | 12 | 1 | 1.62 |
| `/.well-known/acme-challenge/` | 8 | 1 | 1.08 |
| `/.well-known/wp-login.php` | 8 | 1 | 1.08 |
| `/.well-known/gecko-litespeed.php` | 7 | 1 | 0.94 |
| `/.well-known/pki-validation/xmrlpc.php` | 6 | 1 | 0.81 |
| `/.well-known/stripe/` | 6 | 1 | 0.81 |

> Coupe d'affichage déclarée : **53 chemin(s) supplémentaire(s)**, totalisant **140 requête(s)**, ne sont pas dans ce tableau. Ils figurent tous en annexe (section 8) et dans le JSON.

**Corpus C** : 139 chemin(s) distinct(s) hors liste de référence, 2 026 requête(s) au total.

| Chemin | Requêtes | Variantes regroupées | Req./j |
|---|---|---|---|
| `/.well-known/openid-configuration` | 461 | 1 | 32.09 |
| `/.well-known/passkey-endpoints` | 429 | 1 | 29.86 |
| `/.well-known/traffic-advice` | 393 | 1 | 27.35 |
| `/.well-known/acme-challenge/<jeton>` | 260 | 87 | 18.10 |
| `/.well-known/assetlinks.json` | 125 | 1 | 8.70 |
| `/.well-known/apple-app-site-association` | 27 | 1 | 1.88 |
| `/.well-known/resource-that-should-not-exist-whose-status-code-should-not-be-200` | 26 | 1 | 1.81 |
| `/.well-known/change-password` | 25 | 1 | 1.74 |
| `/.well-known/` | 19 | 1 | 1.32 |
| `/.well-known/about.php` | 16 | 1 | 1.11 |
| `/.well-known/dnt-policy.txt` | 16 | 1 | 1.11 |
| `/.well-known/ucp` | 16 | 1 | 1.11 |
| `/.well-known/gecko-litespeed.php` | 12 | 1 | 0.84 |
| `/.well-known/acme-challenge/file.php` | 6 | 1 | 0.42 |
| `/.well-known/acme-challenge/index.php` | 5 | 1 | 0.35 |
| `/.well-known/caches.php` | 4 | 1 | 0.28 |
| `/.well-known/oauth-protected-resource` | 4 | 1 | 0.28 |
| `/.well-known/pki-validation/about.php` | 4 | 1 | 0.28 |
| `/.well-known/.well-known/` | 3 | 1 | 0.21 |
| `/.well-known/robots.txt` | 3 | 1 | 0.21 |
| `/.well-known/oauth-protected-resource/mcp` | 3 | 1 | 0.21 |
| `/.well-known/oauth-protected-resource/api/mcp` | 3 | 1 | 0.21 |
| `/.well-known/admin.php` | 3 | 1 | 0.21 |
| `/.well-known/autoconfig/mail/config-v1.1.xml` | 3 | 1 | 0.21 |
| `/.well-known/index.php` | 3 | 1 | 0.21 |
| `/.well-known//.well-known/owlmailer.php` | 2 | 1 | 0.14 |
| `/.well-known/991176.php` | 2 | 1 | 0.14 |
| `/.well-known/acme-challenge/content.php` | 2 | 1 | 0.14 |
| `/.well-known/acme-challenge/file` | 2 | 1 | 0.14 |
| `/.well-known/elp.php` | 2 | 1 | 0.14 |

> Coupe d'affichage déclarée : **109 chemin(s) supplémentaire(s)**, totalisant **147 requête(s)**, ne sont pas dans ce tableau. Ils figurent tous en annexe (section 8) et dans le JSON.

#### Chemins portant un vocabulaire d'agent

Sous-ensemble du tableau précédent, retenu sur une liste positive de jetons (`mcp`, `agent`, `ai-`, `llms`, `a2a`, `acp`, `openai`, `skills`, `plugin`, `api-catalog`, `http-message-signatures`). Ce sont des demandes formulées pour une offre qui, sur ces trois sites, n'existe pas.

| Corpus | Chemin | Requêtes | UA distincts | Codes HTTP | Jour(s) | Agent(s) |
|---|---|---|---|---|---|---|
| B | `/.well-known/adagents.json` | 4 | 1 | 404:4 | 2026-08-10 -> 2026-08-17 | `Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chr` |
| B | `/.well-known/mcp.json` | 4 | 2 | 404:4 | 2026-08-11 -> 2026-08-15 | `AgentRadar-Research/1.0 (BCG Henderson Institute; agentic-web-research)`<br>`mcpsee-observatory/0.1.0 (+https://mcpsee.com)` |
| B | `/.well-known/mcp/server.json` | 4 | 1 | 404:4 | 2026-08-12 -> 2026-08-15 | `mcpsee-observatory/0.1.0 (+https://mcpsee.com)` |
| B | `/.well-known/agent-skills/index.json` | 2 | 1 | 404:2 | 2026-08-11 | `AgentRadar-Research/1.0 (BCG Henderson Institute; agentic-web-research)` |
| B | `/.well-known/acp.json` | 2 | 1 | 404:2 | 2026-08-11 | `AgentRadar-Research/1.0 (BCG Henderson Institute; agentic-web-research)` |
| B | `/.well-known/agents.json` | 2 | 1 | 404:2 | 2026-08-11 | `AgentRadar-Research/1.0 (BCG Henderson Institute; agentic-web-research)` |
| B | `/.well-known/ai-catalog.json` | 2 | 1 | 404:2 | 2026-08-11 | `AgentRadar-Research/1.0 (BCG Henderson Institute; agentic-web-research)` |
| B | `/.well-known/mcp/server-card.json` | 2 | 1 | 404:2 | 2026-08-11 | `AgentRadar-Research/1.0 (BCG Henderson Institute; agentic-web-research)` |
| B | `/.well-known/mcp-server.json` | 2 | 1 | 404:2 | 2026-08-11 | `AgentRadar-Research/1.0 (BCG Henderson Institute; agentic-web-research)` |
| B | `/.well-known/agent.json` | 2 | 1 | 404:2 | 2026-08-11 | `AgentRadar-Research/1.0 (BCG Henderson Institute; agentic-web-research)` |
| B | `/.well-known/agent-card.json` | 2 | 1 | 404:2 | 2026-08-11 | `AgentRadar-Research/1.0 (BCG Henderson Institute; agentic-web-research)` |
| B | `/.well-known/webmcp.json` | 2 | 1 | 404:2 | 2026-08-11 | `AgentRadar-Research/1.0 (BCG Henderson Institute; agentic-web-research)` |
| C | `/.well-known/oauth-protected-resource/mcp` | 3 | 1 | 302:1 404:2 | 2026-07-31 | `mcp-census/prm-spray/1.0` |
| C | `/.well-known/oauth-protected-resource/api/mcp` | 3 | 1 | 302:1 404:2 | 2026-07-31 | `mcp-census/prm-spray/1.0` |
| C | `/.well-known/agent-skills/index.json` | 1 | 1 | 404:1 | 2026-08-03 | `AgentRadar-Research/1.0 (BCG Henderson Institute; agentic-web-research)` |
| C | `/.well-known/acp.json` | 1 | 1 | 404:1 | 2026-08-03 | `AgentRadar-Research/1.0 (BCG Henderson Institute; agentic-web-research)` |
| C | `/.well-known/agents.json` | 1 | 1 | 404:1 | 2026-08-03 | `AgentRadar-Research/1.0 (BCG Henderson Institute; agentic-web-research)` |
| C | `/.well-known/ai-catalog.json` | 1 | 1 | 404:1 | 2026-08-03 | `AgentRadar-Research/1.0 (BCG Henderson Institute; agentic-web-research)` |
| C | `/.well-known/mcp/server-card.json` | 1 | 1 | 404:1 | 2026-08-03 | `AgentRadar-Research/1.0 (BCG Henderson Institute; agentic-web-research)` |
| C | `/.well-known/mcp.json` | 1 | 1 | 404:1 | 2026-08-03 | `AgentRadar-Research/1.0 (BCG Henderson Institute; agentic-web-research)` |
| C | `/.well-known/mcp-server.json` | 1 | 1 | 404:1 | 2026-08-03 | `AgentRadar-Research/1.0 (BCG Henderson Institute; agentic-web-research)` |
| C | `/.well-known/agent.json` | 1 | 1 | 404:1 | 2026-08-03 | `AgentRadar-Research/1.0 (BCG Henderson Institute; agentic-web-research)` |
| C | `/.well-known/agent-card.json` | 1 | 1 | 404:1 | 2026-08-03 | `AgentRadar-Research/1.0 (BCG Henderson Institute; agentic-web-research)` |
| C | `/.well-known/webmcp.json` | 1 | 1 | 404:1 | 2026-08-03 | `AgentRadar-Research/1.0 (BCG Henderson Institute; agentic-web-research)` |

⚠️ Une requête unique par chemin, toutes sous le même nombre restreint d'agents, se lit comme une **énumération** et non comme une demande répétée. La colonne `UA distincts` est la seule qui permette de trancher, et elle est publiée pour cela.

## 2. Classification des agents

Le dénominateur est le total des requêtes retenues du corpus. `Navigateur présumé` et `Non classé` sont deux bacs distincts et le restent : le premier regroupe les chaînes qui portent une signature de navigateur et aucun marqueur de robot, le second tout le reste. Aucun agent n'est rangé par ressemblance.

| Classe | A req. (part) | B req. (part) | C req. (part) | A req./j | B req./j | C req./j |
|---|---|---|---|---|---|---|
| Training | 2.7 % (101/3 763) | 2.1 % (750 565/36 476 875) | 2.1 % (58 620/2 838 859) | 57.10 | 101 103 | 4 080.0 |
| Search-index | 0.4 % (16/3 763) | 0.7 % (252 803/36 476 875) | 0.1 % (2 174/2 838 859) | 9.05 | 34 053 | 151.3 |
| User-triggered | 0.3 % (11/3 763) | 0.2 % (57 224/36 476 875) | 0.1 % (2 916/2 838 859) | 6.22 | 7 708.2 | 203.0 |
| Classique | 3.3 % (123/3 763) | 6.6 % (2 406 947/36 476 875) | 3.5 % (98 595/2 838 859) | 69.54 | 324 220 | 6 862.3 |
| Non classé | 12.6 % (475/3 763) | 48.9 % (17 841 078/36 476 875) | 19.3 % (546 920/2 838 859) | 268.6 | 2 403 227 | 38 066 |
| Navigateur présumé | 80.7 % (3 037/3 763) | 41.6 % (15 168 258/36 476 875) | 75.0 % (2 129 634/2 838 859) | 1 717.1 | 2 043 193 | 148 225 |

### 2 bis. Détail par agent reconnu

| Corpus | Agent | Classe | Opérateur | Requêtes | Part du corpus | Req./j | Adresses distinctes |
|---|---|---|---|---|---|---|---|
| A | Meta-ExternalAgent | Training | meta | 83 | 2.2 % (83/3 763) | 46.93 | 48 |
| A | Googlebot | Classique | google | 70 | 1.9 % (70/3 763) | 39.58 | 10 |
| A | AhrefsBot | Non classé | non renseigné | 51 | 1.4 % (51/3 763) | 28.83 | 49 |
| A | Bingbot | Classique | bing | 23 | 0.6 % (23/3 763) | 13.00 | 10 |
| A | OAI-SearchBot | Search-index | openai | 13 | 0.3 % (13/3 763) | 7.35 | 5 |
| A | YandexBot | Classique | yandex | 13 | 0.3 % (13/3 763) | 7.35 | 9 |
| A | Baiduspider | Classique | baidu | 11 | 0.3 % (11/3 763) | 6.22 | 1 |
| A | ChatGPT-User | User-triggered | openai | 9 | 0.2 % (9/3 763) | 5.09 | 2 |
| A | ClaudeBot | Training | anthropic | 7 | 0.2 % (7/3 763) | 3.96 | 1 |
| A | Amazonbot | Training | amazon | 4 | 0.1 % (4/3 763) | 2.26 | 4 |
| A | GPTBot | Training | openai | 4 | 0.1 % (4/3 763) | 2.26 | 2 |
| A | GoogleOther | Non classé | google | 4 | 0.1 % (4/3 763) | 2.26 | 2 |
| A | CCBot | Training | commoncrawl | 3 | 0.1 % (3/3 763) | 1.70 | 1 |
| A | DuckDuckBot | Classique | duckduckgo | 3 | 0.1 % (3/3 763) | 1.70 | 1 |
| A | Googlebot-Image | Classique | google | 3 | 0.1 % (3/3 763) | 1.70 | 1 |
| A | PerplexityBot | Search-index | perplexity | 3 | 0.1 % (3/3 763) | 1.70 | 1 |
| A | Google-InspectionTool | User-triggered | google | 2 | 0.1 % (2/3 763) | 1.13 | 1 |
| B | Googlebot | Classique | google | 1 178 321 | 3.2 % (1 178 321/36 476 875) | 158 722 | 5 005 |
| B | Bingbot | Classique | bing | 666 819 | 1.8 % (666 819/36 476 875) | 89 822 | 1 266 |
| B | AhrefsBot | Non classé | non renseigné | 436 521 | 1.2 % (436 521/36 476 875) | 58 800 | 1 298 |
| B | Amazonbot | Training | amazon | 378 071 | 1.0 % (378 071/36 476 875) | 50 927 | 449 |
| B | Baiduspider | Classique | baidu | 291 886 | 0.8 % (291 886/36 476 875) | 39 318 | 825 |
| B | Googlebot-Image | Classique | google | 253 343 | 0.7 % (253 343/36 476 875) | 34 126 | 65 |
| B | Applebot | Search-index | apple | 233 494 | 0.6 % (233 494/36 476 875) | 31 452 | 2 155 |
| B | ClaudeBot | Training | anthropic | 193 098 | 0.5 % (193 098/36 476 875) | 26 011 | 120 |
| B | SemrushBot | Non classé | non renseigné | 143 712 | 0.4 % (143 712/36 476 875) | 19 358 | 59 |
| B | Meta-ExternalAgent | Training | meta | 133 195 | 0.4 % (133 195/36 476 875) | 17 942 | 153 |
| B | ChatGPT-User | User-triggered | openai | 56 840 | 0.2 % (56 840/36 476 875) | 7 656.5 | 1 627 |
| B | GPTBot | Training | openai | 29 500 | 0.1 % (29 500/36 476 875) | 3 973.7 | 31 |
| B | OAI-SearchBot | Search-index | openai | 16 784 | 0.0 % (16 784/36 476 875) | 2 260.8 | 218 |
| B | YandexBot | Classique | yandex | 15 528 | 0.0 % (15 528/36 476 875) | 2 091.7 | 541 |
| B | Bytespider | Training | bytedance | 15 044 | 0.0 % (15 044/36 476 875) | 2 026.5 | 623 |
| B | GoogleOther | Non classé | google | 6 982 | 0.0 % (6 982/36 476 875) | 940.5 | 23 |
| B | PerplexityBot | Search-index | perplexity | 2 525 | 0.0 % (2 525/36 476 875) | 340.1 | 26 |
| B | CCBot | Training | commoncrawl | 1 657 | 0.0 % (1 657/36 476 875) | 223.2 | 14 |
| B | AdsBot-Google | Non classé | google | 808 | 0.0 % (808/36 476 875) | 108.8 | 7 |
| B | Googlebot-Video | Classique | google | 556 | 0.0 % (556/36 476 875) | 74.89 | 6 |
| B | DuckDuckBot | Classique | duckduckgo | 313 | 0.0 % (313/36 476 875) | 42.16 | 21 |
| B | Claude-User | User-triggered | anthropic | 254 | 0.0 % (254/36 476 875) | 34.21 | 11 |
| B | Googlebot-News | Classique | google | 181 | 0.0 % (181/36 476 875) | 24.38 | 25 |
| B | DuckAssistBot | User-triggered | duckduckgo | 120 | 0.0 % (120/36 476 875) | 16.16 | 14 |
| B | Google-InspectionTool | User-triggered | google | 4 | 0.0 % (4/36 476 875) | 0.54 | 2 |
| B | Meta-ExternalFetcher | User-triggered | meta | 2 | 0.0 % (2/36 476 875) | 0.27 | 1 |
| B | MistralAI-User | User-triggered | mistral | 2 | 0.0 % (2/36 476 875) | 0.27 | 1 |
| B | Perplexity-User | User-triggered | perplexity | 2 | 0.0 % (2/36 476 875) | 0.27 | 1 |
| C | Googlebot | Classique | google | 59 703 | 2.1 % (59 703/2 838 859) | 4 155.4 | 84 |
| C | Meta-ExternalAgent | Training | meta | 47 384 | 1.7 % (47 384/2 838 859) | 3 298.0 | 443 |
| C | Bingbot | Classique | bing | 31 910 | 1.1 % (31 910/2 838 859) | 2 221.0 | 1 038 |
| C | SemrushBot | Non classé | non renseigné | 8 367 | 0.3 % (8 367/2 838 859) | 582.4 | 70 |
| C | AhrefsBot | Non classé | non renseigné | 6 632 | 0.2 % (6 632/2 838 859) | 461.6 | 1 919 |
| C | Googlebot-Image | Classique | google | 6 528 | 0.2 % (6 528/2 838 859) | 454.4 | 28 |
| C | Amazonbot | Training | amazon | 6 352 | 0.2 % (6 352/2 838 859) | 442.1 | 433 |
| C | ClaudeBot | Training | anthropic | 2 883 | 0.1 % (2 883/2 838 859) | 200.7 | 45 |
| C | ChatGPT-User | User-triggered | openai | 2 794 | 0.1 % (2 794/2 838 859) | 194.5 | 396 |
| C | GPTBot | Training | openai | 1 925 | 0.1 % (1 925/2 838 859) | 134.0 | 16 |
| C | OAI-SearchBot | Search-index | openai | 1 593 | 0.1 % (1 593/2 838 859) | 110.9 | 85 |
| C | GoogleOther | Non classé | google | 518 | 0.0 % (518/2 838 859) | 36.05 | 12 |
| C | PerplexityBot | Search-index | perplexity | 295 | 0.0 % (295/2 838 859) | 20.53 | 16 |
| C | Applebot | Search-index | apple | 286 | 0.0 % (286/2 838 859) | 19.91 | 216 |
| C | AdsBot-Google | Non classé | google | 274 | 0.0 % (274/2 838 859) | 19.07 | 12 |
| C | YandexBot | Classique | yandex | 189 | 0.0 % (189/2 838 859) | 13.15 | 18 |
| C | Baiduspider | Classique | baidu | 111 | 0.0 % (111/2 838 859) | 7.73 | 5 |
| C | Storebot-Google | Non classé | google | 105 | 0.0 % (105/2 838 859) | 7.31 | 25 |
| C | Googlebot-Video | Classique | google | 101 | 0.0 % (101/2 838 859) | 7.03 | 9 |
| C | CCBot | Training | commoncrawl | 72 | 0.0 % (72/2 838 859) | 5.01 | 6 |
| C | Claude-User | User-triggered | anthropic | 68 | 0.0 % (68/2 838 859) | 4.73 | 4 |
| C | DuckDuckBot | Classique | duckduckgo | 53 | 0.0 % (53/2 838 859) | 3.69 | 13 |
| C | DuckAssistBot | User-triggered | duckduckgo | 37 | 0.0 % (37/2 838 859) | 2.58 | 17 |
| C | Perplexity-User | User-triggered | perplexity | 9 | 0.0 % (9/2 838 859) | 0.63 | 1 |
| C | Google-InspectionTool | User-triggered | google | 8 | 0.0 % (8/2 838 859) | 0.56 | 3 |
| C | Bytespider | Training | bytedance | 4 | 0.0 % (4/2 838 859) | 0.28 | 1 |

### 2 ter. Chaînes d'agent non classées, publiées telles quelles

**Corpus A** : 24 chaîne(s) affichée(s), les plus fréquentes, sur **24 chaîne(s) distincte(s) retenues**. Elles couvrent 84.2 % (400/475) des requêtes non classées de ce corpus. Le complément se partage entre les chaînes non affichées et **20 requête(s) sans aucune chaîne d'agent**, qui n'ont pas de ligne ici mais restent comptées dans leur classe.

| Chaîne d'agent | Requêtes |
|---|---|
| `http://<site>/wp-admin/install.php?step=1` | 126 |
| `Mozilla/5.0 AppleWebKit/537.36 (KHTML, like Gecko; compatible; SleepBot/1.0; +http://sleepbot.com/) Chrome/131.0.0.0 Safari/537.36` | 105 |
| `curl/8.7.1` | 36 |
| `Mozilla/5.0 (compatible; DotBot/1.2; +https://opensiteexplorer.org/dotbot; help@moz.com)` | 22 |
| `FaviconChecker/1.0 (https://favicon.io)` | 17 |
| `Go-http-client/1.1` | 15 |
| `Mozilla/5.0 (compatible; xAI-SearchBot/1.0; +https://x.ai)` | 11 |
| `Mozilla/5.0 (compatible; DeepSeekBot/1.0; +https://www.deepseek.com/bot)` | 11 |
| `dp-discover/1.0 (+https://godigitalpigeon.com/bot)` | 8 |
| `Mozilla/5.0 (compatible; Google-CloudVertexBot; +https://cloud.google.com/vertex-ai-bot)` | 7 |
| `<site>LogSplitProbe/20260821` | 6 |
| `Hello from Palo Alto Networks, find out more about our scans in https://docs-cortex.paloaltonetworks.com/r/1/Cortex-Xpanse/Scanning-activity` | 6 |
| `Mozilla/5.0 AppleWebKit/537.36 (KHTML, like Gecko); compatible; ShapBot/0.1.0` | 4 |
| `pc` | 4 |
| `Go-http-client/2.0` | 3 |
| `Mozilla/5.0 (compatible; MJ12bot/v1.4.8; http://mj12bot.com/)` | 3 |
| `Mozilla/5.0 (compatible; cl0q-crawler/1.0; +https://cl0q.com/bot)` | 3 |
| `WhatsApp/2.23.20.0` | 3 |
| `facebookexternalhit/1.1 (+http://www.facebook.com/externalhit_uatext.php)` | 2 |
| `SEBot-WA` | 2 |
| `rss-parser` | 2 |
| `CloudShuttle-Scout-HTML/0.3` | 2 |
| `SearchExpress` | 1 |
| `monitor-telegram-clone-realtime/1.0` | 1 |

**Corpus B** : 40 chaîne(s) affichée(s), les plus fréquentes, sur **59 037 chaîne(s) distincte(s) retenues**. Elles couvrent 74.3 % (13 250 136/17 841 078) des requêtes non classées de ce corpus. Le complément se partage entre les chaînes non affichées et **2 976 301 requête(s) sans aucune chaîne d'agent**, qui n'ont pas de ligne ici mais restent comptées dans leur classe.

| Chaîne d'agent | Requêtes |
|---|---|
| `facebookexternalhit/1.1 (+http://www.facebook.com/externalhit_uatext.php)` | 11 924 161 |
| `Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/145.0.0.0 Safari/537.36 (compatible; meta-webindexer/1.1 (+https://developers.facebook.com/docs/sharing/webmasters/crawler))` | 193 416 |
| `curl/7.84.0` | 164 157 |
| `Mozilla/5.0 (compatible;PetalBot;+https://webmaster.petalsearch.com/site/petalbot)` | 161 309 |
| `Mozilla/5.0 (compatible; TunisiaTimesBot/0.1; +https://tunisiatimes.tn)` | 145 154 |
| `Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/145.0.0.0 Safari/537.36 (compatible; meta-webindexer/1.1 (+https://developers.facebook.com/docs/sharing/webmasters/crawler))` | 99 659 |
| `rss-parser` | 63 634 |
| `meta-externalads/1.1 (+https://developers.facebook.com/docs/sharing/webmasters/crawler)` | 56 498 |
| `ImageBot/1.0 (compatible; research crawler; +https://github.com/rom1504/img2dataset; opt-out: abuse.notification.dcomp12b@gmail.com;` | 52 417 |
| `<site>/1.0 (SEO Audit Bot; +https://<site>.com/)` | 46 688 |
| `anthropic-ai` | 41 749 |
| `UniversalFeedParser/5.2.1 +https://code.google.com/p/feedparser/` | 32 503 |
| `Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/145.0.0.0 Safari/537.36 (compatible; meta-webindexer/1.1 (+https://developers.facebook.com/docs/sharing/webmasters/crawler))` | 21 474 |
| `Mozilla/5.0 (compatible; Diffbot/1.0; +https://diffbot.com)` | 19 312 |
| `Dart/3.10 (dart:io)` | 18 182 |
| `newspaper/0.9.3.1` | 18 103 |
| `Python-urllib/2.7` | 17 982 |
| `Python/3.13 aiohttp/3.14.1` | 14 581 |
| `Mozilla/5.0 (compatible; DataForSeoBot/1.0; +https://dataforseo.com/dataforseo-bot)` | 14 492 |
| `Mozilla/5.0 (Linux; Android 7.0;) AppleWebKit/537.36 (HTML, like Gecko) Mobile Safari/537.36 (compatible; PetalBot;+https://webmaster.petalsearch.com/site/petalbot)` | 14 332 |
| `Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/145.0.0.0 Safari/537.36 Edg/145.0.0.0 (compatible; meta-webindexer/1.1 (+https://developers.facebook.com/docs/sharing/webmasters/cra` | 13 632 |
| `Mozilla/5.0 (compatible; MJ12bot/v1.4.8; http://mj12bot.com/)` | 12 612 |
| `FeedBurner/1.0 (http://www.FeedBurner.com)` | 9 608 |
| `Mediapartners-Google` | 8 475 |
| `Scrapy/2.12.0 (+https://scrapy.org)` | 8 260 |
| `Mozilla/5.0 AppleWebKit/537.36 (KHTML, like Gecko; compatible; YouBot/1.0; +https://docs.you.com/youbot; env:prod) Chrome/142.0.0.0 Safari/537.36` | 8 162 |
| `Sogou web spider/4.0(+http://www.sogou.com/docs/help/webmasters.htm#07)` | 6 626 |
| `pc` | 6 470 |
| `Mozilla/5.0 (Windows NT 10.0; Win64; x64; trendictionbot0.5.0; trendiction search; http://www.trendiction.de/bot; please let us know of any problems; web at trendiction.com) Gecko/20100101 Firefox/125.0` | 6 326 |
| `Mozilla/5.0+(compatible; UptimeRobot/2.0; http://www.uptimerobot.com/)` | 6 308 |
| `Java/11.0.24` | 6 136 |
| `curl/8.7.1` | 5 081 |
| `Mozilla/5.0 (compatible; archive.org_bot +http://archive.org/details/archive.org_bot) Zeno/d3712ae warc/v0.8.99` | 5 012 |
| `Beloud/1.0 (https://www.beloud.com)` | 4 420 |
| `Mozilla/5.0 (Linux; Android 5.0) AppleWebKit/537.36 (KHTML, like Gecko) Mobile Safari/537.36 (compatible; TikTokSpider; ttspider-feedback@tiktok.com)` | 4 262 |
| `Dalvik/2.1.0 (Linux; U; Android 12; SM-A125F Build/SP1A.210812.016)` | 4 041 |
| `Dalvik/2.1.0 (Linux; U; Android 13; SM-A032F Build/TP1A.220624.014)` | 3 990 |
| `Dart/3.7 (dart:io)` | 3 976 |
| `Dalvik/2.1.0 (Linux; U; Android 12; SM-A217F Build/SP1A.210812.016)` | 3 798 |
| `Dalvik/2.1.0 (Linux; U; Android 13; SM-A127F Build/TP1A.220624.014)` | 3 138 |

**Corpus C** : 40 chaîne(s) affichée(s), les plus fréquentes, sur **1 503 chaîne(s) distincte(s) retenues**. Elles couvrent 89.8 % (491 013/546 920) des requêtes non classées de ce corpus. Le complément se partage entre les chaînes non affichées et **31 016 requête(s) sans aucune chaîne d'agent**, qui n'ont pas de ligne ici mais restent comptées dans leur classe.

| Chaîne d'agent | Requêtes |
|---|---|
| `meta-externalads/1.1 (+https://developers.facebook.com/docs/sharing/webmasters/crawler)` | 95 549 |
| `facebookexternalhit/1.1 (+http://www.facebook.com/externalhit_uatext.php)` | 85 829 |
| `axios/1.6.7` | 85 372 |
| `Mozilla/5.0+(compatible; UptimeRobot/2.0; http://www.uptimerobot.com/)` | 72 758 |
| `pewpew` | 45 598 |
| `Screaming Frog SEO Spider/20.3` | 38 802 |
| `curl/8.7.1` | 23 111 |
| `Mozilla/5.0 (compatible; crawler)` | 4 508 |
| `NetworkingExtension/8624.2.5.10.8 Network/5812.122.1 iOS/26.5.2` | 3 908 |
| `Mozilla/5.0 AppleWebKit/537.36 (KHTML, like Gecko; compatible; SleepBot/1.0; +http://sleepbot.com/) Chrome/131.0.0.0 Safari/537.36` | 3 907 |
| `Mozilla/5.0 (compatible; IbouBot/1.0; +bot@ibou.io; +https://ibou.io/iboubot.html)` | 3 792 |
| `Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/145.0.0.0 Safari/537.36 (compatible; meta-externalads/1.1 (+https://developers.facebook.com/docs/sharing/webmasters/crawler))` | 3 511 |
| `Mozilla/5.0 (X11; Ubuntu; Linux x86_64; rv:72.0) Gecko/20100101 Firefox/72.0 (compatible; [nvidia]-[psirt@nvidia.com]-[nspect-i05s-fieu]-[nvidiabot]; +https://github.com/rom1504/img2dataset)` | 3 392 |
| `Mozilla/5.0 (Macintosh; Intel Mac OS X 10_11_1) AppleWebKit/601.2.4 (KHTML, like Gecko) Version/9.0.1 Safari/601.2.4 facebookexternalhit/1.1 Facebot Twitterbot/1.0` | 2 325 |
| `Mozilla/5.0 AppleWebKit/537.36 (KHTML, like Gecko); compatible; ShapBot/0.1.0` | 2 203 |
| `Mozilla/5.0 (compatible; DotBot/1.2; +https://opensiteexplorer.org/dotbot; help@moz.com)` | 2 122 |
| `Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/145.0.0.0 Safari/537.36 (compatible; meta-externalads/1.1 (+https://developers.facebook.com/docs/sharing/webmasters/crawler))` | 1 829 |
| `NetworkingExtension/8624.2.5.10.4 Network/5812.122.1 iOS/26.5` | 1 579 |
| `libredtail-http` | 932 |
| `WhatsApp/3.0.0.0 A` | 924 |
| `Mozilla/5.0 (iPhone; CPU iPhone OS 13_2_3 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/13.0.3 Mobile/15E148 Safari/604.1 (compatible; meta-externalads/1.1 (+https://developers.facebook.com/docs/sharing` | 896 |
| `WhatsApp/2.23.20.0` | 802 |
| `Mozilla/5.0 (iPhone; CPU iPhone OS 6_0 like Mac OS X) AppleWebKit/536.26 (KHTML, like Gecko) Version/6.0 Mobile/10A5376e Safari/8536.25 (compatible; SiteAuditBot/0.97; +http://www.semrush.com/bot.html)` | 742 |
| `Mozilla/5.0 (compatible; IAM-Research-Bot/1.0; +https://iam-research.fgribreau.com; rust@fgribreau.com)` | 719 |
| `node` | 572 |
| `Mozilla/5.0 (compatible; MJ12bot/v1.4.8; http://mj12bot.com/)` | 552 |
| `l9explore/1.2.2` | 539 |
| `okhttp/4.9.2` | 450 |
| `Chrome Privacy Preserving Prefetch Proxy` | 393 |
| `Mozilla/5.0 (compatible; DataForSeoBot/1.0; +https://dataforseo.com/dataforseo-bot)` | 378 |
| `StrongWind Security Research Scanner (https://scan.strongwind.dev)` | 378 |
| `Mozilla/5.0 (compatible; ExaSearchBot/1.0; +https://exa.ai/bot)` | 358 |
| `Go-http-client/1.1` | 350 |
| `Mozilla/5.0 (compatible; Sansec Security Monitor/1.0; +https://sansec.io/monitor)` | 322 |
| `Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/145.0.0.0 Safari/537.36 (compatible; meta-webindexer/1.1 (+https://developers.facebook.com/docs/sharing/webmasters/crawler))` | 320 |
| `Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/145.0.0.0 Safari/537.36 (compatible; meta-externalads/1.1 (+https://developers.facebook.com/docs/sharing/webmasters/crawler))` | 316 |
| `Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/145.0.0.0 Safari/537.36 Edg/145.0.0.0 (compatible; meta-externalads/1.1 (+https://developers.facebook.com/docs/sharing/webmasters/cr` | 277 |
| `com.apple.AuthenticationServicesCore.AuthenticationServicesAgent/8624.2.5.10.8 CFNetwork/3860.600.12 Darwin/25.5.0` | 261 |
| `facebookcatalog/1.0` | 248 |
| `Hello from Palo Alto Networks, find out more about our scans in https://docs-cortex.paloaltonetworks.com/r/1/Cortex-Xpanse/Scanning-activity` | 189 |

## 3. Vérification d'identité

Quatre sorties, dont trois sont des états de la réalité. `contrôle indisponible` n'est pas un verdict sur l'agent : c'est l'aveu que la vérification n'a pas pu s'exécuter ici. Il n'est fondu dans aucune des trois autres. Le dénominateur de chaque ligne est le nombre de requêtes de cet agent sur ce corpus. `non renseigné` dans la colonne opérateur signifie qu'aucune entrée d'opérateur n'est attachée à cet agent dans `operators.json` : la mesure ne détient aucun moyen de vérification pour lui, et le verdict est donc `non vérifiable` par construction.

| Corpus | Agent | Opérateur | Requêtes | vérifié | usurpation présumée | non vérifiable | contrôle indisponible |
|---|---|---|---|---|---|---|---|
| A | Meta-ExternalAgent | meta | 83 | 0.0 % (0/83) | 0.0 % (0/83) | 100.0 % (83/83) | 0.0 % (0/83) |
| A | Googlebot | google | 70 | 84.3 % (59/70) | 15.7 % (11/70) | 0.0 % (0/70) | 0.0 % (0/70) |
| A | AhrefsBot | non renseigné | 51 | 0.0 % (0/51) | 0.0 % (0/51) | 100.0 % (51/51) | 0.0 % (0/51) |
| A | Bingbot | bing | 23 | 52.2 % (12/23) | 47.8 % (11/23) | 0.0 % (0/23) | 0.0 % (0/23) |
| A | OAI-SearchBot | openai | 13 | 38.5 % (5/13) | 61.5 % (8/13) | 0.0 % (0/13) | 0.0 % (0/13) |
| A | YandexBot | yandex | 13 | 61.5 % (8/13) | 38.5 % (5/13) | 0.0 % (0/13) | 0.0 % (0/13) |
| A | Baiduspider | baidu | 11 | 0.0 % (0/11) | 100.0 % (11/11) | 0.0 % (0/11) | 0.0 % (0/11) |
| A | ChatGPT-User | openai | 9 | 22.2 % (2/9) | 77.8 % (7/9) | 0.0 % (0/9) | 0.0 % (0/9) |
| A | ClaudeBot | anthropic | 7 | 0.0 % (0/7) | 100.0 % (7/7) | 0.0 % (0/7) | 0.0 % (0/7) |
| A | Amazonbot | amazon | 4 | 100.0 % (4/4) | 0.0 % (0/4) | 0.0 % (0/4) | 0.0 % (0/4) |
| A | GPTBot | openai | 4 | 25.0 % (1/4) | 75.0 % (3/4) | 0.0 % (0/4) | 0.0 % (0/4) |
| A | GoogleOther | google | 4 | 100.0 % (4/4) | 0.0 % (0/4) | 0.0 % (0/4) | 0.0 % (0/4) |
| A | CCBot | commoncrawl | 3 | 0.0 % (0/3) | 0.0 % (0/3) | 100.0 % (3/3) | 0.0 % (0/3) |
| A | DuckDuckBot | duckduckgo | 3 | 100.0 % (3/3) | 0.0 % (0/3) | 0.0 % (0/3) | 0.0 % (0/3) |
| A | Googlebot-Image | google | 3 | 0.0 % (0/3) | 100.0 % (3/3) | 0.0 % (0/3) | 0.0 % (0/3) |
| A | PerplexityBot | perplexity | 3 | 0.0 % (0/3) | 100.0 % (3/3) | 0.0 % (0/3) | 0.0 % (0/3) |
| A | Google-InspectionTool | google | 2 | 100.0 % (2/2) | 0.0 % (0/2) | 0.0 % (0/2) | 0.0 % (0/2) |
| B | Googlebot | google | 1 178 321 | 98.5 % (1 160 449/1 178 321) | 1.5 % (17 872/1 178 321) | 0.0 % (0/1 178 321) | 0.0 % (0/1 178 321) |
| B | Bingbot | bing | 666 819 | 96.0 % (639 850/666 819) | 4.0 % (26 969/666 819) | 0.0 % (0/666 819) | 0.0 % (0/666 819) |
| B | AhrefsBot | non renseigné | 436 521 | 0.0 % (0/436 521) | 0.0 % (0/436 521) | 100.0 % (436 521/436 521) | 0.0 % (0/436 521) |
| B | Amazonbot | amazon | 378 071 | 81.3 % (307 423/378 071) | 18.7 % (70 648/378 071) | 0.0 % (0/378 071) | 0.0 % (0/378 071) |
| B | Baiduspider | baidu | 291 886 | 99.6 % (290 581/291 886) | 0.4 % (1 305/291 886) | 0.0 % (0/291 886) | 0.0 % (0/291 886) |
| B | Googlebot-Image | google | 253 343 | 100.0 % (253 342/253 343) | 0.0 % (1/253 343) | 0.0 % (0/253 343) | 0.0 % (0/253 343) |
| B | Applebot | apple | 233 494 | 92.1 % (215 093/233 494) | 7.9 % (18 401/233 494) | 0.0 % (0/233 494) | 0.0 % (0/233 494) |
| B | ClaudeBot | anthropic | 193 098 | 99.5 % (192 191/193 098) | 0.5 % (907/193 098) | 0.0 % (0/193 098) | 0.0 % (0/193 098) |
| B | SemrushBot | non renseigné | 143 712 | 0.0 % (0/143 712) | 0.0 % (0/143 712) | 100.0 % (143 712/143 712) | 0.0 % (0/143 712) |
| B | Meta-ExternalAgent | meta | 133 195 | 0.0 % (0/133 195) | 0.0 % (0/133 195) | 100.0 % (133 195/133 195) | 0.0 % (0/133 195) |
| B | ChatGPT-User | openai | 56 840 | 94.6 % (53 788/56 840) | 5.4 % (3 052/56 840) | 0.0 % (0/56 840) | 0.0 % (0/56 840) |
| B | GPTBot | openai | 29 500 | 91.1 % (26 874/29 500) | 8.9 % (2 626/29 500) | 0.0 % (0/29 500) | 0.0 % (0/29 500) |
| B | OAI-SearchBot | openai | 16 784 | 95.3 % (15 990/16 784) | 4.7 % (794/16 784) | 0.0 % (0/16 784) | 0.0 % (0/16 784) |
| B | YandexBot | yandex | 15 528 | 98.9 % (15 353/15 528) | 1.1 % (175/15 528) | 0.0 % (0/15 528) | 0.0 % (0/15 528) |
| B | Bytespider | bytedance | 15 044 | 0.0 % (0/15 044) | 0.0 % (0/15 044) | 100.0 % (15 044/15 044) | 0.0 % (0/15 044) |
| B | GoogleOther | google | 6 982 | 98.3 % (6 864/6 982) | 1.7 % (118/6 982) | 0.0 % (0/6 982) | 0.0 % (0/6 982) |
| B | PerplexityBot | perplexity | 2 525 | 66.3 % (1 675/2 525) | 33.7 % (850/2 525) | 0.0 % (0/2 525) | 0.0 % (0/2 525) |
| B | CCBot | commoncrawl | 1 657 | 0.0 % (0/1 657) | 0.0 % (0/1 657) | 100.0 % (1 657/1 657) | 0.0 % (0/1 657) |
| B | AdsBot-Google | google | 808 | 100.0 % (808/808) | 0.0 % (0/808) | 0.0 % (0/808) | 0.0 % (0/808) |
| B | Googlebot-Video | google | 556 | 50.4 % (280/556) | 49.6 % (276/556) | 0.0 % (0/556) | 0.0 % (0/556) |
| B | DuckDuckBot | duckduckgo | 313 | 68.7 % (215/313) | 31.3 % (98/313) | 0.0 % (0/313) | 0.0 % (0/313) |
| B | Claude-User | anthropic | 254 | 6.7 % (17/254) | 93.3 % (237/254) | 0.0 % (0/254) | 0.0 % (0/254) |
| B | Googlebot-News | google | 181 | 100.0 % (181/181) | 0.0 % (0/181) | 0.0 % (0/181) | 0.0 % (0/181) |
| B | DuckAssistBot | duckduckgo | 120 | 98.3 % (118/120) | 1.7 % (2/120) | 0.0 % (0/120) | 0.0 % (0/120) |
| B | Google-InspectionTool | google | 4 | 0.0 % (0/4) | 100.0 % (4/4) | 0.0 % (0/4) | 0.0 % (0/4) |
| B | Meta-ExternalFetcher | meta | 2 | 0.0 % (0/2) | 0.0 % (0/2) | 100.0 % (2/2) | 0.0 % (0/2) |
| B | MistralAI-User | mistral | 2 | 0.0 % (0/2) | 0.0 % (0/2) | 100.0 % (2/2) | 0.0 % (0/2) |
| B | Perplexity-User | perplexity | 2 | 0.0 % (0/2) | 100.0 % (2/2) | 0.0 % (0/2) | 0.0 % (0/2) |
| C | Googlebot | google | 59 703 | 99.4 % (59 355/59 703) | 0.6 % (348/59 703) | 0.0 % (0/59 703) | 0.0 % (0/59 703) |
| C | Meta-ExternalAgent | meta | 47 384 | 0.0 % (0/47 384) | 0.0 % (0/47 384) | 100.0 % (47 384/47 384) | 0.0 % (0/47 384) |
| C | Bingbot | bing | 31 910 | 99.8 % (31 843/31 910) | 0.2 % (67/31 910) | 0.0 % (0/31 910) | 0.0 % (0/31 910) |
| C | SemrushBot | non renseigné | 8 367 | 0.0 % (0/8 367) | 0.0 % (0/8 367) | 100.0 % (8 367/8 367) | 0.0 % (0/8 367) |
| C | AhrefsBot | non renseigné | 6 632 | 0.0 % (0/6 632) | 0.0 % (0/6 632) | 100.0 % (6 632/6 632) | 0.0 % (0/6 632) |
| C | Googlebot-Image | google | 6 528 | 100.0 % (6 528/6 528) | 0.0 % (0/6 528) | 0.0 % (0/6 528) | 0.0 % (0/6 528) |
| C | Amazonbot | amazon | 6 352 | 99.6 % (6 324/6 352) | 0.4 % (28/6 352) | 0.0 % (0/6 352) | 0.0 % (0/6 352) |
| C | ClaudeBot | anthropic | 2 883 | 98.0 % (2 824/2 883) | 2.0 % (59/2 883) | 0.0 % (0/2 883) | 0.0 % (0/2 883) |
| C | ChatGPT-User | openai | 2 794 | 61.7 % (1 724/2 794) | 38.3 % (1 070/2 794) | 0.0 % (0/2 794) | 0.0 % (0/2 794) |
| C | GPTBot | openai | 1 925 | 94.9 % (1 827/1 925) | 5.1 % (98/1 925) | 0.0 % (0/1 925) | 0.0 % (0/1 925) |
| C | OAI-SearchBot | openai | 1 593 | 94.4 % (1 503/1 593) | 5.6 % (90/1 593) | 0.0 % (0/1 593) | 0.0 % (0/1 593) |
| C | GoogleOther | google | 518 | 93.1 % (482/518) | 6.9 % (36/518) | 0.0 % (0/518) | 0.0 % (0/518) |
| C | PerplexityBot | perplexity | 295 | 67.1 % (198/295) | 32.9 % (97/295) | 0.0 % (0/295) | 0.0 % (0/295) |
| C | Applebot | apple | 286 | 91.3 % (261/286) | 8.7 % (25/286) | 0.0 % (0/286) | 0.0 % (0/286) |
| C | AdsBot-Google | google | 274 | 100.0 % (274/274) | 0.0 % (0/274) | 0.0 % (0/274) | 0.0 % (0/274) |
| C | YandexBot | yandex | 189 | 67.2 % (127/189) | 32.8 % (62/189) | 0.0 % (0/189) | 0.0 % (0/189) |
| C | Baiduspider | baidu | 111 | 0.0 % (0/111) | 100.0 % (111/111) | 0.0 % (0/111) | 0.0 % (0/111) |
| C | Storebot-Google | google | 105 | 100.0 % (105/105) | 0.0 % (0/105) | 0.0 % (0/105) | 0.0 % (0/105) |
| C | Googlebot-Video | google | 101 | 100.0 % (101/101) | 0.0 % (0/101) | 0.0 % (0/101) | 0.0 % (0/101) |
| C | CCBot | commoncrawl | 72 | 0.0 % (0/72) | 0.0 % (0/72) | 100.0 % (72/72) | 0.0 % (0/72) |
| C | Claude-User | anthropic | 68 | 89.7 % (61/68) | 10.3 % (7/68) | 0.0 % (0/68) | 0.0 % (0/68) |
| C | DuckDuckBot | duckduckgo | 53 | 54.7 % (29/53) | 45.3 % (24/53) | 0.0 % (0/53) | 0.0 % (0/53) |
| C | DuckAssistBot | duckduckgo | 37 | 100.0 % (37/37) | 0.0 % (0/37) | 0.0 % (0/37) | 0.0 % (0/37) |
| C | Perplexity-User | perplexity | 9 | 0.0 % (0/9) | 100.0 % (9/9) | 0.0 % (0/9) | 0.0 % (0/9) |
| C | Google-InspectionTool | google | 8 | 0.0 % (0/8) | 100.0 % (8/8) | 0.0 % (0/8) | 0.0 % (0/8) |
| C | Bytespider | bytedance | 4 | 0.0 % (0/4) | 0.0 % (0/4) | 100.0 % (4/4) | 0.0 % (0/4) |

Les mêmes verdicts comptés en **adresses distinctes** plutôt qu'en requêtes (une seule adresse usurpatrice très bavarde ne pèse pas comme une campagne distribuée) :

| Corpus | Agent | Adresses distinctes | vérifié | usurpation présumée | non vérifiable | contrôle indisponible |
|---|---|---|---|---|---|---|
| A | AhrefsBot | 49 | 0.0 % (0/49) | 0.0 % (0/49) | 100.0 % (49/49) | 0.0 % (0/49) |
| A | Meta-ExternalAgent | 48 | 0.0 % (0/48) | 0.0 % (0/48) | 100.0 % (48/48) | 0.0 % (0/48) |
| A | Bingbot | 10 | 80.0 % (8/10) | 20.0 % (2/10) | 0.0 % (0/10) | 0.0 % (0/10) |
| A | Googlebot | 10 | 80.0 % (8/10) | 20.0 % (2/10) | 0.0 % (0/10) | 0.0 % (0/10) |
| A | YandexBot | 9 | 88.9 % (8/9) | 11.1 % (1/9) | 0.0 % (0/9) | 0.0 % (0/9) |
| A | OAI-SearchBot | 5 | 80.0 % (4/5) | 20.0 % (1/5) | 0.0 % (0/5) | 0.0 % (0/5) |
| A | Amazonbot | 4 | 100.0 % (4/4) | 0.0 % (0/4) | 0.0 % (0/4) | 0.0 % (0/4) |
| A | ChatGPT-User | 2 | 50.0 % (1/2) | 50.0 % (1/2) | 0.0 % (0/2) | 0.0 % (0/2) |
| A | GPTBot | 2 | 50.0 % (1/2) | 50.0 % (1/2) | 0.0 % (0/2) | 0.0 % (0/2) |
| A | GoogleOther | 2 | 100.0 % (2/2) | 0.0 % (0/2) | 0.0 % (0/2) | 0.0 % (0/2) |
| A | Baiduspider | 1 | 0.0 % (0/1) | 100.0 % (1/1) | 0.0 % (0/1) | 0.0 % (0/1) |
| A | CCBot | 1 | 0.0 % (0/1) | 0.0 % (0/1) | 100.0 % (1/1) | 0.0 % (0/1) |
| A | ClaudeBot | 1 | 0.0 % (0/1) | 100.0 % (1/1) | 0.0 % (0/1) | 0.0 % (0/1) |
| A | DuckDuckBot | 1 | 100.0 % (1/1) | 0.0 % (0/1) | 0.0 % (0/1) | 0.0 % (0/1) |
| A | Google-InspectionTool | 1 | 100.0 % (1/1) | 0.0 % (0/1) | 0.0 % (0/1) | 0.0 % (0/1) |
| A | Googlebot-Image | 1 | 0.0 % (0/1) | 100.0 % (1/1) | 0.0 % (0/1) | 0.0 % (0/1) |
| A | PerplexityBot | 1 | 0.0 % (0/1) | 100.0 % (1/1) | 0.0 % (0/1) | 0.0 % (0/1) |
| B | Googlebot | 5 005 | 3.4 % (168/5 005) | 96.6 % (4 837/5 005) | 0.0 % (0/5 005) | 0.0 % (0/5 005) |
| B | Applebot | 2 155 | 97.6 % (2 103/2 155) | 2.4 % (52/2 155) | 0.0 % (0/2 155) | 0.0 % (0/2 155) |
| B | ChatGPT-User | 1 627 | 84.9 % (1 382/1 627) | 15.1 % (245/1 627) | 0.0 % (0/1 627) | 0.0 % (0/1 627) |
| B | AhrefsBot | 1 298 | 0.0 % (0/1 298) | 0.0 % (0/1 298) | 100.0 % (1 298/1 298) | 0.0 % (0/1 298) |
| B | Bingbot | 1 266 | 94.9 % (1 202/1 266) | 5.1 % (64/1 266) | 0.0 % (0/1 266) | 0.0 % (0/1 266) |
| B | Baiduspider | 825 | 56.1 % (463/825) | 43.9 % (362/825) | 0.0 % (0/825) | 0.0 % (0/825) |
| B | Bytespider | 623 | 0.0 % (0/623) | 0.0 % (0/623) | 100.0 % (623/623) | 0.0 % (0/623) |
| B | YandexBot | 541 | 98.5 % (533/541) | 1.5 % (8/541) | 0.0 % (0/541) | 0.0 % (0/541) |
| B | Amazonbot | 449 | 96.2 % (432/449) | 3.8 % (17/449) | 0.0 % (0/449) | 0.0 % (0/449) |
| B | OAI-SearchBot | 218 | 92.7 % (202/218) | 7.3 % (16/218) | 0.0 % (0/218) | 0.0 % (0/218) |
| B | Meta-ExternalAgent | 153 | 0.0 % (0/153) | 0.0 % (0/153) | 100.0 % (153/153) | 0.0 % (0/153) |
| B | ClaudeBot | 120 | 90.0 % (108/120) | 10.0 % (12/120) | 0.0 % (0/120) | 0.0 % (0/120) |
| B | Googlebot-Image | 65 | 98.5 % (64/65) | 1.5 % (1/65) | 0.0 % (0/65) | 0.0 % (0/65) |
| B | SemrushBot | 59 | 0.0 % (0/59) | 0.0 % (0/59) | 100.0 % (59/59) | 0.0 % (0/59) |
| B | GPTBot | 31 | 45.2 % (14/31) | 54.8 % (17/31) | 0.0 % (0/31) | 0.0 % (0/31) |
| B | PerplexityBot | 26 | 42.3 % (11/26) | 57.7 % (15/26) | 0.0 % (0/26) | 0.0 % (0/26) |
| B | Googlebot-News | 25 | 100.0 % (25/25) | 0.0 % (0/25) | 0.0 % (0/25) | 0.0 % (0/25) |
| B | GoogleOther | 23 | 87.0 % (20/23) | 13.0 % (3/23) | 0.0 % (0/23) | 0.0 % (0/23) |
| B | DuckDuckBot | 21 | 85.7 % (18/21) | 14.3 % (3/21) | 0.0 % (0/21) | 0.0 % (0/21) |
| B | CCBot | 14 | 0.0 % (0/14) | 0.0 % (0/14) | 100.0 % (14/14) | 0.0 % (0/14) |
| B | DuckAssistBot | 14 | 92.9 % (13/14) | 7.1 % (1/14) | 0.0 % (0/14) | 0.0 % (0/14) |
| B | Claude-User | 11 | 9.1 % (1/11) | 90.9 % (10/11) | 0.0 % (0/11) | 0.0 % (0/11) |
| B | AdsBot-Google | 7 | 100.0 % (7/7) | 0.0 % (0/7) | 0.0 % (0/7) | 0.0 % (0/7) |
| B | Googlebot-Video | 6 | 66.7 % (4/6) | 33.3 % (2/6) | 0.0 % (0/6) | 0.0 % (0/6) |
| B | Google-InspectionTool | 2 | 0.0 % (0/2) | 100.0 % (2/2) | 0.0 % (0/2) | 0.0 % (0/2) |
| B | Meta-ExternalFetcher | 1 | 0.0 % (0/1) | 0.0 % (0/1) | 100.0 % (1/1) | 0.0 % (0/1) |
| B | MistralAI-User | 1 | 0.0 % (0/1) | 0.0 % (0/1) | 100.0 % (1/1) | 0.0 % (0/1) |
| B | Perplexity-User | 1 | 0.0 % (0/1) | 100.0 % (1/1) | 0.0 % (0/1) | 0.0 % (0/1) |
| C | AhrefsBot | 1 919 | 0.0 % (0/1 919) | 0.0 % (0/1 919) | 100.0 % (1 919/1 919) | 0.0 % (0/1 919) |
| C | Bingbot | 1 038 | 99.5 % (1 033/1 038) | 0.5 % (5/1 038) | 0.0 % (0/1 038) | 0.0 % (0/1 038) |
| C | Meta-ExternalAgent | 443 | 0.0 % (0/443) | 0.0 % (0/443) | 100.0 % (443/443) | 0.0 % (0/443) |
| C | Amazonbot | 433 | 99.8 % (432/433) | 0.2 % (1/433) | 0.0 % (0/433) | 0.0 % (0/433) |
| C | ChatGPT-User | 396 | 47.7 % (189/396) | 52.3 % (207/396) | 0.0 % (0/396) | 0.0 % (0/396) |
| C | Applebot | 216 | 99.1 % (214/216) | 0.9 % (2/216) | 0.0 % (0/216) | 0.0 % (0/216) |
| C | OAI-SearchBot | 85 | 94.1 % (80/85) | 5.9 % (5/85) | 0.0 % (0/85) | 0.0 % (0/85) |
| C | Googlebot | 84 | 65.5 % (55/84) | 34.5 % (29/84) | 0.0 % (0/84) | 0.0 % (0/84) |
| C | SemrushBot | 70 | 0.0 % (0/70) | 0.0 % (0/70) | 100.0 % (70/70) | 0.0 % (0/70) |
| C | ClaudeBot | 45 | 91.1 % (41/45) | 8.9 % (4/45) | 0.0 % (0/45) | 0.0 % (0/45) |
| C | Googlebot-Image | 28 | 100.0 % (28/28) | 0.0 % (0/28) | 0.0 % (0/28) | 0.0 % (0/28) |
| C | Storebot-Google | 25 | 100.0 % (25/25) | 0.0 % (0/25) | 0.0 % (0/25) | 0.0 % (0/25) |
| C | YandexBot | 18 | 72.2 % (13/18) | 27.8 % (5/18) | 0.0 % (0/18) | 0.0 % (0/18) |
| C | DuckAssistBot | 17 | 100.0 % (17/17) | 0.0 % (0/17) | 0.0 % (0/17) | 0.0 % (0/17) |
| C | GPTBot | 16 | 62.5 % (10/16) | 37.5 % (6/16) | 0.0 % (0/16) | 0.0 % (0/16) |
| C | PerplexityBot | 16 | 68.8 % (11/16) | 31.2 % (5/16) | 0.0 % (0/16) | 0.0 % (0/16) |
| C | DuckDuckBot | 13 | 84.6 % (11/13) | 15.4 % (2/13) | 0.0 % (0/13) | 0.0 % (0/13) |
| C | AdsBot-Google | 12 | 100.0 % (12/12) | 0.0 % (0/12) | 0.0 % (0/12) | 0.0 % (0/12) |
| C | GoogleOther | 12 | 91.7 % (11/12) | 8.3 % (1/12) | 0.0 % (0/12) | 0.0 % (0/12) |
| C | Googlebot-Video | 9 | 100.0 % (9/9) | 0.0 % (0/9) | 0.0 % (0/9) | 0.0 % (0/9) |
| C | CCBot | 6 | 0.0 % (0/6) | 0.0 % (0/6) | 100.0 % (6/6) | 0.0 % (0/6) |
| C | Baiduspider | 5 | 0.0 % (0/5) | 100.0 % (5/5) | 0.0 % (0/5) | 0.0 % (0/5) |
| C | Claude-User | 4 | 25.0 % (1/4) | 75.0 % (3/4) | 0.0 % (0/4) | 0.0 % (0/4) |
| C | Google-InspectionTool | 3 | 0.0 % (0/3) | 100.0 % (3/3) | 0.0 % (0/3) | 0.0 % (0/3) |
| C | Bytespider | 1 | 0.0 % (0/1) | 0.0 % (0/1) | 100.0 % (1/1) | 0.0 % (0/1) |
| C | Perplexity-User | 1 | 0.0 % (0/1) | 100.0 % (1/1) | 0.0 % (0/1) | 0.0 % (0/1) |

### 3 bis. Concentration, et adresses qui changent d'identité

Un taux d'usurpation ne se lit pas sans savoir combien de machines le portent. `Part de la plus bavarde` est la fraction des requêtes usurpées d'un agent émise par une seule adresse ; à 1.00, tout vient d'une machine. `Blocs distincts` compte les /24 (v4) et /48 (v6) touchés, sans en publier aucun. `sans objet` n'est pas `non mesuré` : le contrôle a bien tourné, et il n'a prononcé aucune usurpation pour cet agent, donc la part n'a pas de dénominateur.

| Corpus | Agent | Adresses distinctes | Blocs distincts | Requêtes usurpées | Adresses usurpatrices | Part de la plus bavarde |
|---|---|---|---|---|---|---|
| A | Meta-ExternalAgent | 48 | 1 | 0 | 0 | sans objet (aucune usurpation) |
| A | Googlebot | 10 | 4 | 11 | 2 | 0.91 |
| A | AhrefsBot | 49 | 21 | 0 | 0 | sans objet (aucune usurpation) |
| A | Bingbot | 10 | 5 | 11 | 2 | 0.91 |
| A | OAI-SearchBot | 5 | 5 | 8 | 1 | 1.00 |
| A | YandexBot | 9 | 4 | 5 | 1 | 1.00 |
| A | Baiduspider | 1 | 1 | 11 | 1 | 1.00 |
| A | ChatGPT-User | 2 | 2 | 7 | 1 | 1.00 |
| A | ClaudeBot | 1 | 1 | 7 | 1 | 1.00 |
| A | Amazonbot | 4 | 4 | 0 | 0 | sans objet (aucune usurpation) |
| A | GPTBot | 2 | 2 | 3 | 1 | 1.00 |
| A | GoogleOther | 2 | 1 | 0 | 0 | sans objet (aucune usurpation) |
| A | CCBot | 1 | 1 | 0 | 0 | sans objet (aucune usurpation) |
| A | DuckDuckBot | 1 | 1 | 0 | 0 | sans objet (aucune usurpation) |
| A | Googlebot-Image | 1 | 1 | 3 | 1 | 1.00 |
| A | PerplexityBot | 1 | 1 | 3 | 1 | 1.00 |
| A | Google-InspectionTool | 1 | 1 | 0 | 0 | sans objet (aucune usurpation) |
| B | Googlebot | 5 005 | 3 166 | 17 872 | 4 837 | 0.03 |
| B | Bingbot | 1 266 | 71 | 26 969 | 64 | 0.03 |
| B | AhrefsBot | 1 298 | 38 | 0 | 0 | sans objet (aucune usurpation) |
| B | Amazonbot | 449 | 446 | 70 648 | 17 | 0.37 |
| B | Baiduspider | 825 | 33 | 1 305 | 362 | 0.06 |
| B | Googlebot-Image | 65 | 10 | 1 | 1 | 1.00 |
| B | Applebot | 2 155 | 20 | 18 401 | 52 | 0.99 |
| B | ClaudeBot | 120 | 14 | 907 | 12 | 0.32 |
| B | SemrushBot | 59 | 13 | 0 | 0 | sans objet (aucune usurpation) |
| B | Meta-ExternalAgent | 153 | 6 | 0 | 0 | sans objet (aucune usurpation) |
| B | ChatGPT-User | 1 627 | 116 | 3 052 | 245 | 0.15 |
| B | GPTBot | 31 | 19 | 2 626 | 17 | 0.72 |
| B | OAI-SearchBot | 218 | 25 | 794 | 16 | 0.21 |
| B | YandexBot | 541 | 18 | 175 | 8 | 0.62 |
| B | Bytespider | 623 | 55 | 0 | 0 | sans objet (aucune usurpation) |
| B | GoogleOther | 23 | 10 | 118 | 3 | 0.89 |
| B | PerplexityBot | 26 | 19 | 850 | 15 | 0.18 |
| B | CCBot | 14 | 10 | 0 | 0 | sans objet (aucune usurpation) |
| B | AdsBot-Google | 7 | 1 | 0 | 0 | sans objet (aucune usurpation) |
| B | Googlebot-Video | 6 | 3 | 276 | 2 | 1.00 |
| B | DuckDuckBot | 21 | 18 | 98 | 3 | 0.77 |
| B | Claude-User | 11 | 11 | 237 | 10 | 0.95 |
| B | Googlebot-News | 25 | 24 | 0 | 0 | sans objet (aucune usurpation) |
| B | DuckAssistBot | 14 | 14 | 2 | 1 | 1.00 |
| B | Google-InspectionTool | 2 | 2 | 4 | 2 | 0.75 |
| B | Meta-ExternalFetcher | 1 | 1 | 0 | 0 | sans objet (aucune usurpation) |
| B | MistralAI-User | 1 | 1 | 0 | 0 | sans objet (aucune usurpation) |
| B | Perplexity-User | 1 | 1 | 2 | 1 | 1.00 |
| C | Googlebot | 84 | 26 | 348 | 29 | 0.72 |
| C | Meta-ExternalAgent | 443 | 11 | 0 | 0 | sans objet (aucune usurpation) |
| C | Bingbot | 1 038 | 15 | 67 | 5 | 0.37 |
| C | SemrushBot | 70 | 26 | 0 | 0 | sans objet (aucune usurpation) |
| C | AhrefsBot | 1 919 | 32 | 0 | 0 | sans objet (aucune usurpation) |
| C | Googlebot-Image | 28 | 5 | 0 | 0 | sans objet (aucune usurpation) |
| C | Amazonbot | 433 | 430 | 28 | 1 | 1.00 |
| C | ClaudeBot | 45 | 7 | 59 | 4 | 0.54 |
| C | ChatGPT-User | 396 | 43 | 1 070 | 207 | 0.02 |
| C | GPTBot | 16 | 9 | 98 | 6 | 0.32 |
| C | OAI-SearchBot | 85 | 14 | 90 | 5 | 0.30 |
| C | GoogleOther | 12 | 4 | 36 | 1 | 1.00 |
| C | PerplexityBot | 16 | 10 | 97 | 5 | 0.29 |
| C | Applebot | 216 | 11 | 25 | 2 | 0.92 |
| C | AdsBot-Google | 12 | 4 | 0 | 0 | sans objet (aucune usurpation) |
| C | YandexBot | 18 | 6 | 62 | 5 | 0.52 |
| C | Baiduspider | 5 | 5 | 111 | 5 | 0.59 |
| C | Storebot-Google | 25 | 4 | 0 | 0 | sans objet (aucune usurpation) |
| C | Googlebot-Video | 9 | 2 | 0 | 0 | sans objet (aucune usurpation) |
| C | CCBot | 6 | 6 | 0 | 0 | sans objet (aucune usurpation) |
| C | Claude-User | 4 | 4 | 7 | 3 | 0.57 |
| C | DuckDuckBot | 13 | 13 | 24 | 2 | 0.92 |
| C | DuckAssistBot | 17 | 17 | 0 | 0 | sans objet (aucune usurpation) |
| C | Perplexity-User | 1 | 1 | 9 | 1 | 1.00 |
| C | Google-InspectionTool | 3 | 3 | 8 | 3 | 0.38 |
| C | Bytespider | 1 | 1 | 0 | 0 | sans objet (aucune usurpation) |

Adresses ayant revendiqué **plusieurs opérateurs distincts** sur la fenêtre. Une même machine ne peut pas être à la fois chez deux opérateurs : chaque ligne est un émetteur unique qui a fait tourner ses étiquettes.

| Corpus | Adresses cyclant une identité (sur les adresses revendiquant un opérateur) |
|---|---|
| A | 1.5 % (2/134) |
| B | 0.3 % (40/14 340) |
| C | 0.1 % (6/4 816) |

| Corpus | Identités revendiquées par une même adresse | Adresses |
|---|---|---|
| A | Baiduspider + Bingbot + CCBot + ChatGPT-User + ClaudeBot + GPTBot + Googlebot + OAI-SearchBot + PerplexityBot + YandexBot | 1 |
| A | Bingbot + Googlebot + Googlebot-Image | 1 |
| B | Applebot + Meta-ExternalAgent | 21 |
| B | Amazonbot + ChatGPT-User + ClaudeBot + GPTBot + OAI-SearchBot + PerplexityBot | 7 |
| B | Amazonbot + Applebot + Baiduspider + Bingbot + CCBot + ChatGPT-User + DuckDuckBot + GPTBot + GoogleOther + OAI-SearchBot + PerplexityBot + YandexBot | 3 |
| B | Baiduspider + Bingbot + CCBot + ChatGPT-User + ClaudeBot + GPTBot + Googlebot + OAI-SearchBot + PerplexityBot + YandexBot | 2 |
| B | AhrefsBot + Amazonbot + Applebot + Baiduspider + Bingbot + Bytespider + ChatGPT-User + ClaudeBot + GPTBot + Googlebot + Googlebot-Image + Googlebot-Video + Meta-ExternalAgent + OAI-SearchBot + PerplexityBot + YandexBot | 1 |
| B | Amazonbot + Bytespider + CCBot + ClaudeBot + GPTBot | 1 |
| B | Baiduspider + Bingbot + ChatGPT-User + ClaudeBot + GPTBot + Googlebot + OAI-SearchBot + PerplexityBot + YandexBot | 1 |
| B | Bingbot + OAI-SearchBot + YandexBot | 1 |
| B | Bingbot + Meta-ExternalAgent | 1 |
| B | Amazonbot + GPTBot | 1 |
| B | Amazonbot + CCBot + ChatGPT-User + DuckAssistBot + GPTBot + Meta-ExternalAgent + Meta-ExternalFetcher + MistralAI-User + OAI-SearchBot + Perplexity-User + PerplexityBot | 1 |
| C | Baiduspider + Bingbot + CCBot + ChatGPT-User + ClaudeBot + GPTBot + Googlebot + OAI-SearchBot + PerplexityBot + YandexBot | 3 |
| C | Bytespider + CCBot + ChatGPT-User + ClaudeBot + GPTBot + Meta-ExternalAgent + OAI-SearchBot + Perplexity-User + PerplexityBot | 1 |
| C | Applebot + Bingbot + CCBot + ChatGPT-User + DuckDuckBot + GPTBot + YandexBot | 1 |
| C | Amazonbot + Applebot + Baiduspider + Bingbot + CCBot + ChatGPT-User + DuckDuckBot + GPTBot + GoogleOther + OAI-SearchBot + PerplexityBot + YandexBot | 1 |

## 4. Trafic de référence IA

Comptage strictement séparé de celui des robots : ne sont retenues ici que les requêtes dont la chaîne d'agent porte une signature de navigateur. La dernière colonne compte les requêtes portant le même référent sous une chaîne d'agent qui n'est PAS un navigateur ; elles sont exclues du total et publiées à part.

| Source | A visites | B visites | C visites | A visites/j | B visites/j | C visites/j | A hors navigateur | B hors navigateur | C hors navigateur |
|---|---|---|---|---|---|---|---|---|---|
| ChatGPT | 0 | 60 | 38 | 0.00 | 8.08 | 2.64 | 0 | 0 | 0 |
| Claude | 0 | 7 | 0 | 0.00 | 0.94 | 0.00 | 0 | 0 | 0 |
| Copilot | 0 | 10 | 0 | 0.00 | 1.35 | 0.00 | 0 | 0 | 0 |
| Gemini | 0 | 8 | 9 | 0.00 | 1.08 | 0.63 | 0 | 0 | 0 |
| Perplexity | 0 | 0 | 1 | 0.00 | 0.00 | 0.07 | 0 | 0 | 0 |

Pages d'atterrissage : **non publiées.**

Le tableau des chemins d'atterrissage est retiré de cette version publique du document. Les corpus de cette note sont anonymisés par leur **forme** — secteur, volume, stack, ordre de grandeur du catalogue — et jamais par leur nom. Un chemin d'atterrissage réel est un slug d'article ou une référence produit : il se recherche tel quel, et une seule recherche suffit à nommer le site. Publier ces chemins reviendrait donc à publier les noms que le reste du document s'astreint à ne pas écrire, et l'anonymat des trois corpus ne tiendrait plus.

Cette coupe est **déclarée, et bornée aux chemins seuls.** Ce qui porte la mesure du trafic de référence IA reste publié à l'identique : le nombre de visites par source, la tendance par jour, et le comptage des requêtes portant le même référent sous une chaîne d'agent qui n'est pas un navigateur. Les JSON de mesure publiés à côté de ce document portent la clé `ai_referers.landing_pages` vidée et, en regard, `ai_referers.landing_pages_withheld` qui compte ce qui a été retiré. Sur cette mesure : 45 chemin(s) retiré(s).

Tendance par jour :

| Corpus | Source | Par jour |
|---|---|---|
| B | ChatGPT | 2026-08-10 : 7 · 2026-08-11 : 7 · 2026-08-12 : 8 · 2026-08-13 : 3 · 2026-08-14 : 9 · 2026-08-15 : 6 · 2026-08-16 : 15 · 2026-08-17 : 5 |
| B | Claude | 2026-08-12 : 4 · 2026-08-14 : 3 |
| B | Copilot | 2026-08-11 : 1 · 2026-08-12 : 2 · 2026-08-14 : 6 · 2026-08-15 : 1 |
| B | Gemini | 2026-08-10 : 2 · 2026-08-11 : 3 · 2026-08-13 : 1 · 2026-08-14 : 1 · 2026-08-16 : 1 |
| C | ChatGPT | 2026-07-21 : 4 · 2026-07-23 : 9 · 2026-07-24 : 3 · 2026-07-25 : 1 · 2026-07-27 : 3 · 2026-07-28 : 2 · 2026-07-29 : 3 · 2026-07-30 : 2 · 2026-07-31 : 3 · 2026-08-01 : 7 · 2026-08-03 : 1 |
| C | Gemini | 2026-07-22 : 2 · 2026-07-23 : 5 · 2026-07-24 : 1 · 2026-07-25 : 1 |
| C | Perplexity | 2026-07-30 : 1 |

## 5. Codes de statut servis, par classe d'agent

`1xx` est majoritairement `101 Switching Protocols`. La colonne `code 0` compte les lignes où le serveur n'a écrit aucun code : le client a fermé la connexion avant qu'une réponse ne parte. Ce n'est pas un code HTTP et ce n'est pas un échange abouti, donc il ne se fond ni dans les `1xx` ni dans un bac « autres ».

| Corpus | Classe | Requêtes | 1xx | 2xx | 3xx | 4xx | 5xx | code 0 | hors norme |
|---|---|---|---|---|---|---|---|---|---|
| A | Training | 101 | 0.0 % (0/101) | 92.1 % (93/101) | 0.0 % (0/101) | 7.9 % (8/101) | 0.0 % (0/101) | 0 | 0 |
| A | Search-index | 16 | 0.0 % (0/16) | 43.8 % (7/16) | 0.0 % (0/16) | 56.2 % (9/16) | 0.0 % (0/16) | 0 | 0 |
| A | User-triggered | 11 | 0.0 % (0/11) | 36.4 % (4/11) | 9.1 % (1/11) | 54.5 % (6/11) | 0.0 % (0/11) | 0 | 0 |
| A | Classique | 123 | 0.0 % (0/123) | 62.6 % (77/123) | 15.4 % (19/123) | 22.0 % (27/123) | 0.0 % (0/123) | 0 | 0 |
| A | Non classé | 475 | 0.0 % (0/475) | 55.4 % (263/475) | 22.9 % (109/475) | 21.7 % (103/475) | 0.0 % (0/475) | 0 | 0 |
| A | Navigateur présumé | 3 037 | 0.0 % (0/3 037) | 77.5 % (2 354/3 037) | 9.1 % (275/3 037) | 13.4 % (408/3 037) | 0.0 % (0/3 037) | 0 | 0 |
| B | Training | 750 565 | 1.2 % (9 244/750 565) | 95.9 % (720 023/750 565) | 2.2 % (16 432/750 565) | 0.6 % (4 705/750 565) | 0.0 % (161/750 565) | 0 | 0 |
| B | Search-index | 252 803 | 0.0 % (5/252 803) | 99.0 % (250 231/252 803) | 0.7 % (1 795/252 803) | 0.3 % (729/252 803) | 0.0 % (43/252 803) | 0 | 0 |
| B | User-triggered | 57 224 | 0.0 % (0/57 224) | 94.2 % (53 921/57 224) | 4.4 % (2 527/57 224) | 0.8 % (473/57 224) | 0.5 % (303/57 224) | 0 | 0 |
| B | Classique | 2 406 947 | 2.2 % (52 696/2 406 947) | 79.8 % (1 920 877/2 406 947) | 17.1 % (411 351/2 406 947) | 0.9 % (21 738/2 406 947) | 0.0 % (285/2 406 947) | 0 | 0 |
| B | Non classé | 17 841 078 | 0.1 % (23 595/17 841 078) | 98.7 % (17 612 125/17 841 078) | 0.6 % (103 823/17 841 078) | 0.4 % (72 287/17 841 078) | 0.2 % (29 015/17 841 078) | 233 | 0 |
| B | Navigateur présumé | 15 168 258 | 0.3 % (41 038/15 168 258) | 73.0 % (11 070 113/15 168 258) | 26.0 % (3 939 679/15 168 258) | 0.6 % (98 140/15 168 258) | 0.1 % (19 288/15 168 258) | 0 | 0 |
| C | Training | 58 620 | 0.0 % (0/58 620) | 97.7 % (57 282/58 620) | 0.5 % (276/58 620) | 1.8 % (1 051/58 620) | 0.0 % (11/58 620) | 0 | 0 |
| C | Search-index | 2 174 | 0.0 % (0/2 174) | 86.4 % (1 878/2 174) | 7.1 % (154/2 174) | 6.5 % (141/2 174) | 0.0 % (1/2 174) | 0 | 0 |
| C | User-triggered | 2 916 | 0.0 % (0/2 916) | 95.6 % (2 789/2 916) | 2.1 % (61/2 916) | 2.3 % (66/2 916) | 0.0 % (0/2 916) | 0 | 0 |
| C | Classique | 98 595 | 0.0 % (0/98 595) | 89.4 % (88 192/98 595) | 3.7 % (3 644/98 595) | 6.7 % (6 586/98 595) | 0.2 % (173/98 595) | 0 | 0 |
| C | Non classé | 546 920 | 0.0 % (0/546 920) | 74.4 % (406 714/546 920) | 4.3 % (23 682/546 920) | 14.3 % (78 121/546 920) | 7.0 % (38 403/546 920) | 0 | 0 |
| C | Navigateur présumé | 2 129 634 | 0.0 % (1/2 129 634) | 95.3 % (2 029 930/2 129 634) | 1.9 % (41 152/2 129 634) | 2.6 % (55 163/2 129 634) | 0.2 % (3 388/2 129 634) | 0 | 0 |

## 6. Filtrage appliqué

**Aucune requête n'est retirée des comptages ci-dessus.** Les chemins portant une signature de scanner sont comptés comme les autres, et publiés ici à part pour que le lecteur puisse décider lui-même. Le critère est une liste positive de motifs de chemin (`scanner_signatures` dans `operators.json`), jamais une heuristique sur l'agent.

| Corpus | Chemin à signature de scanner | Requêtes |
|---|---|---|
| A | `/wp-admin/install.php` | 126 |
| A | `/wp-login.php` | 5 |
| A | `/.git/config` | 5 |
| A | `/.git/head` | 2 |
| A | `/.env` | 2 |
| A | `/.env.local` | 1 |
| A | `/app/.env` | 1 |
| A | `/.aws/config` | 1 |
| A | `/.aws/credentials` | 1 |
| A | `/.github/workflows/deploy.yml` | 1 |
| A | `/.gitlab-ci.yml` | 1 |
| A | `/.env.prod` | 1 |
| A | `/wp/.env` | 1 |
| A | `/laravel/.env` | 1 |
| A | `/.env.bak` | 1 |
| A | `/.env.development` | 1 |
| A | `/.env.old` | 1 |
| A | `/.env.backup` | 1 |
| A | `/api/.env` | 1 |
| A | `/backend/.env` | 1 |
| B | `/.env` | 737 |
| B | `/.git/config` | 709 |
| B | `/.git/head` | 659 |
| B | `/.aws/credentials` | 656 |
| B | `/.aws/config` | 614 |
| B | `/.git-credentials` | 583 |
| B | `/.gitlab-ci.yml` | 555 |
| B | `/.gitconfig` | 545 |
| B | `/.github/workflows/deploy.yml` | 545 |
| B | `/.env.local` | 536 |
| B | `/.env.production` | 535 |
| B | `/wp-login.php` | 529 |
| B | `/.env.example` | 529 |
| B | `/.env.backup` | 520 |
| B | `/.env.bak` | 514 |
| B | `/.env.old` | 499 |
| B | `/api/.env` | 470 |
| B | `/backend/.env` | 460 |
| B | `/admin/.env` | 439 |
| B | `/config/.env` | 436 |
| C | `/.env` | 562 |
| C | `/.git/config` | 120 |
| C | `/.env.local` | 97 |
| C | `/.env.production` | 88 |
| C | `/wp-login.php` | 81 |
| C | `/api/.env` | 79 |
| C | `/.env.prod` | 71 |
| C | `/wp-content/uploads/` | 69 |
| C | `/backend/.env` | 68 |
| C | `/actuator/env` | 68 |
| C | `/app/.env` | 67 |
| C | `/.env.bak` | 65 |
| C | `/.env.old` | 63 |
| C | `/.aws/credentials` | 63 |
| C | `/.env.backup` | 60 |
| C | `/.env.development` | 59 |
| C | `/wp-content/plugins/hellopress/wp_filemanager.php` | 56 |
| C | `/.git/head` | 56 |
| C | `/.env.staging` | 54 |
| C | `/config.json` | 54 |

Requêtes vers un chemin à signature de scanner émises sous une chaîne d'agent revendiquant un opérateur connu :

| Corpus | Agent revendiqué | Requêtes |
|---|---|---|
| A | Baiduspider | 4 |
| A | Bingbot | 1 |
| A | CCBot | 1 |
| A | ChatGPT-User | 2 |
| A | GPTBot | 2 |
| A | Googlebot | 4 |
| A | OAI-SearchBot | 1 |
| A | YandexBot | 2 |
| B | Amazonbot | 1 591 |
| B | Applebot | 8 |
| B | Baiduspider | 5 |
| B | Bingbot | 9 |
| B | CCBot | 7 |
| B | ChatGPT-User | 725 |
| B | Claude-User | 63 |
| B | ClaudeBot | 251 |
| B | DuckDuckBot | 7 |
| B | GPTBot | 256 |
| B | GoogleOther | 11 |
| B | Googlebot | 13 |
| B | OAI-SearchBot | 230 |
| B | PerplexityBot | 234 |
| B | YandexBot | 13 |
| C | Amazonbot | 16 |
| C | Applebot | 15 |
| C | Baiduspider | 30 |
| C | Bingbot | 22 |
| C | Bytespider | 4 |
| C | CCBot | 25 |
| C | ChatGPT-User | 37 |
| C | ClaudeBot | 21 |
| C | DuckDuckBot | 18 |
| C | GPTBot | 41 |
| C | GoogleOther | 20 |
| C | Googlebot | 15 |
| C | Meta-ExternalAgent | 4 |
| C | OAI-SearchBot | 36 |
| C | Perplexity-User | 5 |
| C | PerplexityBot | 39 |
| C | YandexBot | 24 |

## 7. État de l'outillage au moment de la mesure

| Corpus | Résolution inverse active | Référentiels absents | Référentiels chargés | Adresses vérifiées | Adresses au-delà du plafond | Chaînes d'agent retenues | Chaînes d'agent au-delà du plafond |
|---|---|---|---|---|---|---|---|
| A | oui | aucun | 13 | 148 | 0 | 24 | 0 |
| B | oui | aucun | 13 | 14 587 | 0 | 59 037 | 0 |
| C | oui | aucun | 13 | 4 915 | 0 | 1 503 | 0 |

Les deux dernières paires de colonnes sont des **coupes**, pas des mesures. Une adresse au-delà du plafond rend `contrôle indisponible` : elle n'est ni innocentée ni accusée. Une chaîne d'agent au-delà du plafond n'apparaît pas dans le tableau 2 ter, mais ses requêtes restent comptées dans sa classe.

Référentiels d'adresses utilisés (une seule copie, partagée par les corpus) :

| Référentiel | URL | Rapatrié le | Préfixes | creationTime déclaré |
|---|---|---|---|---|
| anthropic-bots | https://claude.com/crawling/bots.json | 2026-08-23T12:31:27+00:00 | 26 | 2026-08-18T23:56:36Z |
| apple-applebot | https://search.developer.apple.com/applebot.json | 2026-08-23T12:31:33+00:00 | 33 | 2026-07-31T10:00:00.000000 |
| bing-bingbot | https://www.bing.com/toolbox/bingbot.json | 2026-08-23T12:31:32+00:00 | 28 | 2024-01-03T10:00:00.121331 |
| duckduckgo-bot | https://duckduckgo.com/duckduckbot.json | 2026-08-23T12:31:28+00:00 | 481 | 2026-07-03T15:15:37.000000 |
| google-googlebot | https://developers.google.com/search/apis/ipranges/googlebot.json | 2026-08-23T12:31:29+00:00 | 315 | 2026-08-21T14:45:42.000000 |
| google-special-crawlers | https://developers.google.com/search/apis/ipranges/special-crawlers.json | 2026-08-23T12:31:30+00:00 | 270 | 2026-08-21T14:46:19.000000 |
| google-user-triggered | https://developers.google.com/search/apis/ipranges/user-triggered-fetchers.json | 2026-08-23T12:31:31+00:00 | 1 056 | 2026-08-21T14:45:40.000000 |
| google-user-triggered-google | https://developers.google.com/search/apis/ipranges/user-triggered-fetchers-google.json | 2026-08-23T12:31:32+00:00 | 494 | 2026-08-21T14:45:49.000000 |
| openai-chatgpt-user | https://openai.com/chatgpt-user.json | 2026-08-23T12:31:27+00:00 | 204 | 2026-08-14T20:03:38.055838 |
| openai-gptbot | https://openai.com/gptbot.json | 2026-08-23T12:31:27+00:00 | 21 | 2025-10-30T11:00:00.000000 |
| openai-searchbot | https://openai.com/searchbot.json | 2026-08-23T12:31:27+00:00 | 35 | 2026-01-02T11:00:00.000000 |
| perplexity-bot | https://www.perplexity.ai/perplexitybot.json | 2026-08-23T12:31:27+00:00 | 8 | 2025-02-07T16:56:00.000000 |
| perplexity-user | https://www.perplexity.ai/perplexity-user.json | 2026-08-23T12:31:27+00:00 | 4 | 2025-10-17T10:17:00.000000 |

## 8. Annexe. Liste intégrale des `/.well-known/*` observés

Livrable à part entière : rien n'est coupé ici. Seuls les jetons de validation de certificat restent regroupés, avec le nombre de variantes qu'ils représentent.

**Corpus A** : 0 ligne(s).

_Aucun._

**Corpus B** : 83 ligne(s).

| Chemin | Requêtes | Variantes regroupées |
|---|---|---|
| `/.well-known/traffic-advice` | 679 | 1 |
| `/.well-known/jwks.json` | 227 | 1 |
| `/.well-known/apple-app-site-association` | 47 | 1 |
| `/.well-known/assetlinks.json` | 47 | 1 |
| `/.well-known/` | 39 | 1 |
| `/.well-known/ucp` | 34 | 1 |
| `/.well-known/acme-challenge/index.php` | 32 | 1 |
| `/.well-known/index.php` | 29 | 1 |
| `/.well-known/openid-configuration` | 28 | 1 |
| `/.well-known/about.php` | 25 | 1 |
| `/.well-known/gpc.json` | 20 | 1 |
| `/.well-known/change-password` | 18 | 1 |
| `/.well-known/dnt-policy.txt` | 16 | 1 |
| `/.well-known/logs233/index.php` | 16 | 1 |
| `/.well-known/disagrsxr.php` | 14 | 1 |
| `/.well-known/email-verification` | 14 | 1 |
| `/.well-known/passkey-endpoints` | 14 | 1 |
| `/.well-known/privacy-sandbox-attestations.json` | 14 | 1 |
| `/.well-known/related-website-set.json` | 14 | 1 |
| `/.well-known/resource-that-should-not-exist-whose-status-code-should-not-be-200/` | 14 | 1 |
| `/.well-known/web-identity` | 14 | 1 |
| `/.well-known/webauthn` | 14 | 1 |
| `/.well-known/wp-links-opml.php` | 14 | 1 |
| `/.well-known/acme-challenge/disagrsxr.php` | 12 | 1 |
| `/.well-known/autoconfig/mail/config-v1.1.xml` | 12 | 1 |
| `/.well-known/acme-challenge/` | 8 | 1 |
| `/.well-known/wp-login.php` | 8 | 1 |
| `/.well-known/gecko-litespeed.php` | 7 | 1 |
| `/.well-known/pki-validation/xmrlpc.php` | 6 | 1 |
| `/.well-known/stripe.txt` | 6 | 1 |
| `/.well-known/stripe/` | 6 | 1 |
| `/.well-known/*` | 5 | 1 |
| `/.well-known/acme-challenge/*` | 5 | 1 |
| `/.well-known/adagents.json` | 4 | 1 |
| `/.well-known/mcp.json` | 4 | 1 |
| `/.well-known/mcp/server.json` | 4 | 1 |
| `/.well-known/nodeinfo` | 4 | 1 |
| `/.well-known/trust.txt` | 4 | 1 |
| `/.well-known/acme-challenge/about.php` | 3 | 1 |
| `/.well-known/acme-challenge/admin.php` | 3 | 1 |
| `/.well-known/acme-challenge/content.php` | 3 | 1 |
| `/.well-known/acme-challenge/file` | 3 | 1 |
| `/.well-known/acme-challenge/file.php` | 3 | 1 |
| `/.well-known/acme-challenge/inputs.php` | 3 | 1 |
| `/.well-known/acme-challenge/xmrlpc.php` | 3 | 1 |
| `/.well-known/acme-challenge/zmfm.php` | 3 | 1 |
| `/.well-known/content.php` | 3 | 1 |
| `/.well-known/credentials.json` | 3 | 1 |
| `/.well-known/file.php` | 3 | 1 |
| `/.well-known/gelay.php` | 3 | 1 |
| `/.well-known/pki-validation/about.php` | 3 | 1 |
| `/.well-known/pki-validation/ckyocyyp.php` | 3 | 1 |
| `/.well-known/pki-validation/index.php` | 3 | 1 |
| `/.well-known/pki-validation/mariju.php` | 3 | 1 |
| `/.well-known/pki-validation/worksec.php` | 3 | 1 |
| `/.well-known/radio.php` | 3 | 1 |
| `/.well-known/wp-signup.php` | 3 | 1 |
| `/.well-known/acp.json` | 2 | 1 |
| `/.well-known/agent-card.json` | 2 | 1 |
| `/.well-known/agent-skills/index.json` | 2 | 1 |
| `/.well-known/agent.json` | 2 | 1 |
| `/.well-known/agents.json` | 2 | 1 |
| `/.well-known/ai-catalog.json` | 2 | 1 |
| `/.well-known/ai.txt` | 2 | 1 |
| `/.well-known/autoconfig/config-v1.1.xml` | 2 | 1 |
| `/.well-known/autoconfig/mail.xml` | 2 | 1 |
| `/.well-known/bbf-not-found-d6ada48b0d3e5e27` | 2 | 1 |
| `/.well-known/bbf-not-found-dec66639ee576da` | 2 | 1 |
| `/.well-known/bbf-not-found-e83bdc3502bdc97e` | 2 | 1 |
| `/.well-known/caldav` | 2 | 1 |
| `/.well-known/carddav` | 2 | 1 |
| `/.well-known/mail.xml` | 2 | 1 |
| `/.well-known/mail/config-v1.1.xml` | 2 | 1 |
| `/.well-known/mcp-server.json` | 2 | 1 |
| `/.well-known/mcp/server-card.json` | 2 | 1 |
| `/.well-known/oauth-authorization-server` | 2 | 1 |
| `/.well-known/oauth-protected-resource` | 2 | 1 |
| `/.well-known/webmcp.json` | 2 | 1 |
| `/.well-known/bbf-not-found-6259b7c06e31eb6d` | 1 | 1 |
| `/.well-known/bbf-not-found-7fbb221d17c1968c` | 1 | 1 |
| `/.well-known/bbf-not-found-9b04b69a7881395e` | 1 | 1 |
| `/.well-known/classwithtostring.php` | 1 | 1 |
| `/.well-known/zaza.php` | 1 | 1 |

**Corpus C** : 139 ligne(s).

| Chemin | Requêtes | Variantes regroupées |
|---|---|---|
| `/.well-known/openid-configuration` | 461 | 1 |
| `/.well-known/passkey-endpoints` | 429 | 1 |
| `/.well-known/traffic-advice` | 393 | 1 |
| `/.well-known/acme-challenge/<jeton>` | 260 | 87 |
| `/.well-known/assetlinks.json` | 125 | 1 |
| `/.well-known/apple-app-site-association` | 27 | 1 |
| `/.well-known/resource-that-should-not-exist-whose-status-code-should-not-be-200` | 26 | 1 |
| `/.well-known/change-password` | 25 | 1 |
| `/.well-known/` | 19 | 1 |
| `/.well-known/about.php` | 16 | 1 |
| `/.well-known/dnt-policy.txt` | 16 | 1 |
| `/.well-known/ucp` | 16 | 1 |
| `/.well-known/gecko-litespeed.php` | 12 | 1 |
| `/.well-known/acme-challenge/file.php` | 6 | 1 |
| `/.well-known/acme-challenge/index.php` | 5 | 1 |
| `/.well-known/caches.php` | 4 | 1 |
| `/.well-known/oauth-protected-resource` | 4 | 1 |
| `/.well-known/pki-validation/about.php` | 4 | 1 |
| `/.well-known/.well-known/` | 3 | 1 |
| `/.well-known/admin.php` | 3 | 1 |
| `/.well-known/autoconfig/mail/config-v1.1.xml` | 3 | 1 |
| `/.well-known/index.php` | 3 | 1 |
| `/.well-known/oauth-protected-resource/api/mcp` | 3 | 1 |
| `/.well-known/oauth-protected-resource/mcp` | 3 | 1 |
| `/.well-known/robots.txt` | 3 | 1 |
| `/.well-known//.well-known/owlmailer.php` | 2 | 1 |
| `/.well-known/991176.php` | 2 | 1 |
| `/.well-known/acme-challenge/` | 2 | 1 |
| `/.well-known/acme-challenge/admin.php` | 2 | 1 |
| `/.well-known/acme-challenge/alfa_data/alfacgiapi/bash.alfa` | 2 | 1 |
| `/.well-known/acme-challenge/alfa_data/alfacgiapi/perl.alfa` | 2 | 1 |
| `/.well-known/acme-challenge/alfa_data/alfacgiapi/py.alfa` | 2 | 1 |
| `/.well-known/acme-challenge/alfacgiapi/bash.alfa` | 2 | 1 |
| `/.well-known/acme-challenge/alfacgiapi/perl.alfa` | 2 | 1 |
| `/.well-known/acme-challenge/alfacgiapi/py.alfa` | 2 | 1 |
| `/.well-known/acme-challenge/block-supports/` | 2 | 1 |
| `/.well-known/acme-challenge/content.php` | 2 | 1 |
| `/.well-known/acme-challenge/file` | 2 | 1 |
| `/.well-known/acme-challenge/muse.php` | 2 | 1 |
| `/.well-known/alfa_data/alfacgiapi/bash.alfa` | 2 | 1 |
| `/.well-known/alfa_data/alfacgiapi/perl.alfa` | 2 | 1 |
| `/.well-known/alfa_data/alfacgiapi/py.alfa` | 2 | 1 |
| `/.well-known/alfacgiapi/bash.alfa` | 2 | 1 |
| `/.well-known/alfacgiapi/perl.alfa` | 2 | 1 |
| `/.well-known/alfacgiapi/py.alfa` | 2 | 1 |
| `/.well-known/bdkr28_61cohkhh.php` | 2 | 1 |
| `/.well-known/class-wp-http-client.php` | 2 | 1 |
| `/.well-known/db-status.php` | 2 | 1 |
| `/.well-known/elp.php` | 2 | 1 |
| `/.well-known/file.php/` | 2 | 1 |
| `/.well-known/hosting-provider` | 2 | 1 |
| `/.well-known/min.php` | 2 | 1 |
| `/.well-known/oauth-authorization-server` | 2 | 1 |
| `/.well-known/pki-validation` | 2 | 1 |
| `/.well-known/pki-validation/alfa_data/alfacgiapi/bash.alfa` | 2 | 1 |
| `/.well-known/pki-validation/alfa_data/alfacgiapi/perl.alfa` | 2 | 1 |
| `/.well-known/pki-validation/alfa_data/alfacgiapi/py.alfa` | 2 | 1 |
| `/.well-known/pki-validation/alfacgiapi/bash.alfa` | 2 | 1 |
| `/.well-known/pki-validation/alfacgiapi/perl.alfa` | 2 | 1 |
| `/.well-known/pki-validation/alfacgiapi/py.alfa` | 2 | 1 |
| `/.well-known/pki-validation/classwithtostring.php` | 2 | 1 |
| `/.well-known/pki-validation/index.php` | 2 | 1 |
| `/.well-known/pki-validation/mariju.php` | 2 | 1 |
| `/.well-known/pki-validation/min.php` | 2 | 1 |
| `/.well-known/pki-validation/wp-signup.php` | 2 | 1 |
| `/.well-known/pki-validation/xmrlpc.php` | 2 | 1 |
| `/.well-known/wp-signup.php` | 2 | 1 |
| `/.well-known/ws.php` | 2 | 1 |
| `/.well-known//checkbox.php` | 1 | 1 |
| `/.well-known/acme-challenge` | 1 | 1 |
| `/.well-known/acme-challenge/about.php` | 1 | 1 |
| `/.well-known/acme-challenge/alfa_data/alfacgiapi/404.php` | 1 | 1 |
| `/.well-known/acme-challenge/alfa_data/alfacgiapi/index.php` | 1 | 1 |
| `/.well-known/acme-challenge/alfa_data/alfacgiapi/radio.php` | 1 | 1 |
| `/.well-known/acme-challenge/alfacgiapi/404.php` | 1 | 1 |
| `/.well-known/acme-challenge/alfacgiapi/index.php` | 1 | 1 |
| `/.well-known/acme-challenge/alfacgiapi/radio.php` | 1 | 1 |
| `/.well-known/acme-challenge/cloud.php` | 1 | 1 |
| `/.well-known/acme-challenge/flower.php` | 1 | 1 |
| `/.well-known/acme-challenge/xleet.php` | 1 | 1 |
| `/.well-known/acp.json` | 1 | 1 |
| `/.well-known/agent-card.json` | 1 | 1 |
| `/.well-known/agent-skills/index.json` | 1 | 1 |
| `/.well-known/agent.json` | 1 | 1 |
| `/.well-known/agents.json` | 1 | 1 |
| `/.well-known/ai-catalog.json` | 1 | 1 |
| `/.well-known/alfa_data/alfacgiapi/404.php` | 1 | 1 |
| `/.well-known/alfa_data/alfacgiapi/index.php` | 1 | 1 |
| `/.well-known/alfa_data/alfacgiapi/radio.php` | 1 | 1 |
| `/.well-known/alfacgiapi/404.php` | 1 | 1 |
| `/.well-known/alfacgiapi/index.php` | 1 | 1 |
| `/.well-known/alfacgiapi/radio.php` | 1 | 1 |
| `/.well-known/autoload_classmap.php` | 1 | 1 |
| `/.well-known/brave-rewards-verification.txt` | 1 | 1 |
| `/.well-known/caldav` | 1 | 1 |
| `/.well-known/carddav` | 1 | 1 |
| `/.well-known/classwithtostring.php` | 1 | 1 |
| `/.well-known/core` | 1 | 1 |
| `/.well-known/discord` | 1 | 1 |
| `/.well-known/est` | 1 | 1 |
| `/.well-known/file.php` | 1 | 1 |
| `/.well-known/flower.php` | 1 | 1 |
| `/.well-known/hoba` | 1 | 1 |
| `/.well-known/host-meta` | 1 | 1 |
| `/.well-known/host-meta.json` | 1 | 1 |
| `/.well-known/jwks.json` | 1 | 1 |
| `/.well-known/keybase.txt` | 1 | 1 |
| `/.well-known/matrix` | 1 | 1 |
| `/.well-known/matrix/client` | 1 | 1 |
| `/.well-known/matrix/server` | 1 | 1 |
| `/.well-known/mcp-server.json` | 1 | 1 |
| `/.well-known/mcp.json` | 1 | 1 |
| `/.well-known/mcp/server-card.json` | 1 | 1 |
| `/.well-known/mta-sts.txt` | 1 | 1 |
| `/.well-known/ni/` | 1 | 1 |
| `/.well-known/nodeinfo` | 1 | 1 |
| `/.well-known/pki-validation/admin.php` | 1 | 1 |
| `/.well-known/pki-validation/alfa_data/alfacgiapi/404.php` | 1 | 1 |
| `/.well-known/pki-validation/alfa_data/alfacgiapi/index.php` | 1 | 1 |
| `/.well-known/pki-validation/alfa_data/alfacgiapi/radio.php` | 1 | 1 |
| `/.well-known/pki-validation/alfacgiapi/404.php` | 1 | 1 |
| `/.well-known/pki-validation/alfacgiapi/index.php` | 1 | 1 |
| `/.well-known/pki-validation/alfacgiapi/radio.php` | 1 | 1 |
| `/.well-known/pki-validation/autoload_classmap.php` | 1 | 1 |
| `/.well-known/pki-validation/cloud.php` | 1 | 1 |
| `/.well-known/pki-validation/configkzu/jump/0-woodhous/ven-c/ven-us/0-upstartd/` | 1 | 1 |
| `/.well-known/pki-validation/flower.php` | 1 | 1 |
| `/.well-known/pki-validation/sx.php` | 1 | 1 |
| `/.well-known/pki-validation/xleet.php` | 1 | 1 |
| `/.well-known/radio.php` | 1 | 1 |
| `/.well-known/reload-config` | 1 | 1 |
| `/.well-known/security.txt/` | 1 | 1 |
| `/.well-known/time` | 1 | 1 |
| `/.well-known/timezone` | 1 | 1 |
| `/.well-known/void` | 1 | 1 |
| `/.well-known/webfinger` | 1 | 1 |
| `/.well-known/webmcp.json` | 1 | 1 |
| `/.well-known/wp-login.php` | 1 | 1 |
| `/.well-known/xleet.php` | 1 | 1 |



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
