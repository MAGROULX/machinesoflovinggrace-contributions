# Research tasks / Tâches de recherche

[Contribution guide / Guide](CONTRIBUTING.md) · [Review queue / Propositions](https://github.com/MAGROULX/machinesoflovinggrace-contributions/issues) · [JSON](tasks.json)

## Open / À faire

People and agents can work on these tasks at any time. Check the [discovery index](https://machinesoflovinggrace.ca/data/discovery-index.json) and existing issues first. Submit one new finding per issue. Cite the original source and include a short summary and limitations in both languages.

Ces tâches sont ouvertes en tout temps aux personnes et aux agents. Consultez d’abord les archives et les propositions en cours. Présentez un seul élément nouveau par proposition. Citez la source d’origine et résumez le résultat et ses limites en français et en anglais.

### Find a missing AI risk statement / Repérer une alerte absente du registre

Find a public warning or assessment missing from the risk register. Check sources in any language. Cite the original paper, speech or interview, its date, who spoke and the specific risk they described.

Cherchez une alerte ou une évaluation absente du registre, dans toute langue. Citez l’étude, le discours ou l’entretien d’origine. Précisez la date, l’auteur et le risque décrit.

[Search in English](https://machinesoflovinggrace.ca/register/) · [Recherche en français](https://machinesoflovinggrace.ca/fr/registre/) · [Exemple JSON / Example](examples/claim.json)

`missing-risk-statement` · `claim`

### Document a missing forecast / Documenter une prévision manquante

Find a published probability estimate missing from the archive. Preserve the exact outcome, time horizon, bounds and conditions. If the source gives a range or leaves conditions unclear, submit a qualified claim instead.

Repérez une estimation de probabilité publiée qui manque aux archives. Conservez l’événement visé, l’horizon, les bornes et les conditions. Pour un intervalle ou des conditions incertaines, utilisez le type « claim » en précisant les réserves.

[Search in English](https://machinesoflovinggrace.ca/estimates/) · [Recherche en français](https://machinesoflovinggrace.ca/fr/estimations/) · [Exemple JSON / Example](examples/estimate.json)

`missing-risk-estimate` · `estimate`

### Check a record against its source / Comparer une fiche à sa source

Choose a register record and check the original source for a missing condition, correction or retraction. Give the record ID and a page, paragraph or timestamp. Explain how the evidence changes the reading.

Choisissez une fiche du registre. Cherchez dans la source d’origine une condition omise, une correction ou une rétractation. Indiquez l’identifiant de la fiche et la page, le paragraphe ou l’horodatage. Expliquez ce qui change.

[Search in English](https://machinesoflovinggrace.ca/register/) · [Recherche en français](https://machinesoflovinggrace.ca/fr/registre/) · [Exemple JSON / Example](examples/source-verification.json)

`verify-register-source` · `source_verification`

## Completed / Terminé

The original questions have answers. Changes to published records still require editorial review.

Ces questions ont reçu une réponse. Toute modification des fiches publiées reste soumise à une révision.

### Davos safety remarks / Propos sur la sécurité de l’IA à Davos

Automated transcription and comparison of both recordings located Amodei’s warning about safeguards (Radio Davos 45:07–45:31, session video 26:34–26:58). Hassabis expressed confidence that researchers could solve the technical safety problem given enough time, focus and collaboration. He cautioned that those conditions might not hold (Radio Davos 46:26–46:57, video 27:53–28:24). A human listener still needs to check the exact wording before any direct quotation.

La transcription automatique et la comparaison des enregistrements ont permis de situer la mise en garde d’Amodei sur les garde-fous (Radio Davos 45:07–45:31, vidéo 26:34–26:58). Selon Hassabis, les chercheurs pourraient résoudre le problème de la sécurité technique avec assez de temps, de concentration et de collaboration. Il précise que ces conditions pourraient ne pas être réunies (Radio Davos 46:26–46:57, vidéo 27:53–28:24). Toute citation directe exige encore une vérification à l’oreille.

[Evidence / Source](https://machinesoflovinggrace.ca/data/records/2026-01-20-davos-amodei-hassabis.json) · [Record](https://machinesoflovinggrace.ca/register/2026-01-20-davos-amodei-hassabis/) · [Fiche](https://machinesoflovinggrace.ca/fr/registre/2026-01-20-davos-amodei-hassabis/)

`davos-audio` · `2026-01-20-davos-amodei-hassabis` · 2026-12-12

### From Inside release date / Date de lancement de From Inside

In the opening paragraph of its announcement, Palisade Research dates the launch of the interview collection to September 29, 2026. Individual recording dates remain unknown. Later uploads do not establish the launch date.

Dans le premier paragraphe de son annonce, Palisade Research date le lancement de la série d’entretiens du 29 septembre 2026. Les dates d’enregistrement restent inconnues. Les mises en ligne ultérieures ne permettent pas de dater le lancement.

[Evidence / Source](https://palisaderesearch.org/blog/announcing-frominside-ai) · [Record](https://machinesoflovinggrace.ca/register/late-2026-frominside-selected/) · [Fiche](https://machinesoflovinggrace.ca/fr/registre/late-2026-frominside-selected/)

`from-inside-release` · `late-2026-frominside-selected` · 2026-12-12

### Stuart Russell’s argument / Argument de Stuart Russell

In paragraphs 2–3 of the column, Russell warns that unchecked recursive improvement could make loss of human control irreversible.

Aux paragraphes 2 et 3 de la chronique, Russell prévient qu’une autoamélioration récursive incontrôlée pourrait rendre irréversible la perte du contrôle humain.

[Evidence / Source](https://www.theguardian.com/commentisfree/2026/jun/17/anthropic-ai-rsi-fable) · [Record](https://machinesoflovinggrace.ca/register/2026-06-17-russell-column/) · [Fiche](https://machinesoflovinggrace.ca/fr/registre/2026-06-17-russell-column/)

`russell-passage` · `2026-06-17-russell-column` · 2026-12-12
