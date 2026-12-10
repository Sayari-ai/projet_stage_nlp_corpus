# Tâche 1 — Sous-étape 1 : sélection des éditions Wikipédia en langues africaines

Date de collecte : 23/10/2026, vers 11:37 UTC.
Résultat : produit par `notebooks/inventaire_wikimedia.ipynb` (étapes 1 et 2).

## Sources consultées

| Source | Usage | Constat |
|---|---|---|
| Page officielle https://www.wikipedia.org/ | Liste des éditions par palier de taille (1 000 000+, 100 000+, 10 000+, 1 000+, 100+ articles) | N'affiche que les éditions d'au moins 100 articles ; renvoie à Meta « List of Wikipedias » pour les autres |
| Doc Wikipedia-API (PyPI, v0.16.0 du 04/09/2026) | Bibliothèque Python pour lire le contenu des pages (texte, sections, catégories, liens interlangues) | Ne fournit ni la liste des éditions, ni les statistiques de site, ni les dumps : il faut compléter avec l'API MediaWiki |
| API MediaWiki `action=sitematrix` (meta.wikimedia.org) | Liste exhaustive des éditions Wikipédia, avec leur état (ouverte / fermée) | 364 éditions Wikipédia au total |
| Wikidata (SPARQL, query.wikidata.org) | Rattacher chaque édition à sa langue (P407) et la langue à l'Afrique | Voir critère ci-dessous |

## Critère de sélection

Une édition est retenue si la langue qu'elle représente est une langue africaine. Le critère reproductible est le suivant :

1. Requête Wikidata : édition Wikipédia (Q10876391) → langue (P407) → lieu « indigène à » (P2341) ou pays (P17) situé en Afrique (continent Q15).
2. Revue manuelle des résultats :
   - **exclusion** des langues d'origine non africaine, présentes en Afrique par la colonisation ou par une diaspora (anglais, espagnol, portugais, pendjabi, tamoul, yiddish, ladino) et d'un faux positif (slovène) ;
   - le **français** est conservé comme langue de comparaison ;
   - **ajout** des langues africaines que la requête ne détecte pas : le peul (ff), dont la fiche Wikidata n'a pas de lieu « indigène à », et six éditions fermées dont les lieux sont des régions et non des pays (aa, ak, hz, kj, ng, kr).

## Résultat

| Décision | Éditions ouvertes | Éditions fermées | Total |
|---|---|---|---|
| Incluses (langues africaines) | 61 | 6 | 67 |
| À décider (arabe standard, `ar`) | 1 | 0 | 1 |
| Référence (français) | 1 | 0 | 1 |
| Exclues | 9 | 0 | 9 |

Les six langues initiales (wo, tw, ee, fon, yo, ha) sont toutes incluses.

## Limites

- Le classement « langue africaine » dépend de Wikidata, puis d'une revue manuelle. Les choix sont justifiés ligne par ligne dans la colonne `commentaire` du notebook (étape 2).
- Les projets en Incubator (Wikipédias en test, non publiées) ne sont pas comptés ici.
- La sitematrix et Wikidata évoluent : relancer la sélection peut donner un résultat légèrement différent.
