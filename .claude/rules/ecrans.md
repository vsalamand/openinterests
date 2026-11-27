---
paths:
  - "tests/fixtures/**"
  - "src/openinterests/app/**"
  - "web/**"
  - "tests/test_ux_coverage.py"
---

# Écrans

- Les références sous un `VALIDATED.json` et `tests/fixtures/ux/` sont les écrans que Vincent a validés : un
  changement visible change leur empreinte et revient à lui. Claude ne les édite pas (règle deny) ; elles se
  réépinglent par `python3 scripts/local_tests.py --repin` et se nomment par `scripts/name_validation.py`, en un seul
  commit, après ses mots.
- Toute surface visible a sa référence validée, sinon la CI échoue (`tests/test_ux_coverage.py`).
- Avant de demander une validation : `python3 scripts/local_tests.py --references`, toutes les pages qui diffèrent dans
  une seule demande, sur une page publiée (skill `qualite`, §5).
- Aucun texte explicatif dans l'interface ; l'information secondaire derrière un ⓘ ; un message ne déplace jamais un
  élément ; le design system (`docs/DESIGN-SYSTEM.md`) fait foi.
- Les parcours à 400 et 1 280 px, menus ouverts ; la PR porte « Journeys. ».
