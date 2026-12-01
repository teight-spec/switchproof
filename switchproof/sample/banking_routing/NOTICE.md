# Support routing rehearsal: dataset attribution

Source: **BANKING77**, PolyAI. Iñigo Casanueva, Tadas Temčinas, Daniela
Gerz, Matthew Henderson, and Ivan Vulić (2020), *Efficient Intent Detection
with Dual Sentence Encoders*. https://aclanthology.org/2020.nlp4convai-1.5/
Dataset and CC BY 4.0 notice:
https://github.com/PolyAI-LDN/task-specific-datasets/tree/57ec275d8078af65b7731c2a98be812d844a6d6b/banking_data
License: Creative Commons Attribution 4.0 International,
https://creativecommons.org/licenses/by/4.0/; full legal text accompanies this file.

We select 48 declared intents, normalize and deduplicate phrases, map to five
fictional review routes, fit two small separate classifiers on the published
training split, and retain only synthetic reference IDs, predicted routes,
scores where required, and adjudicated route derived from the published test labels.
The time blocks, net reviewer minutes and missing labels are deliberate fixtures.
The published data includes no utterance text, personal contact details, model
secrets or actual staffing information. Not endorsed by or affiliated with PolyAI.
