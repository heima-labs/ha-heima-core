# CA4-163 remaining Reaction locale dependency

Planning Layer 2 §2.7 and Layer 5 §4.2 require Opening and Reaction composed names to compare translated components in every shipped locale and render referenced objects by effective name. The implementation now has one shipped `en`/`it` Opening label source and renderer (`runtime/opening_presentation.py`), verified in `testing/C1_OPENING_PRESENTATION_LOCALES.md`. The same source is used by Opening staging. A Room name sourced from HA is live presentation data and remains outside staging collision checks under Layer 2 §2.7.

The Layer-5 Reaction catalog, descriptor-label locale source and subject effective-name renderer do not exist yet. Its composed/explicit collision check cannot be completed until those real inputs are staged. No planning file was changed.
