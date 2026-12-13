# Understanding benchmark (Basic mode, rules only)

**Overall: 66/70 correct (94%).**

Test sentences are written by the team (not real user data), so this measures behaviour on
realistic sentences, not field accuracy. Re-run: `python benchmarks/run_benchmark.py`.

| Group | Correct | Total | Accuracy |
|---|---|---|---|
| Water pipe vs drain (asks user) | 2 | 2 | 100% |
| Supported problem (5 categories) | 53 | 55 | 96% |
| Noise (asked to repeat) | 4 | 4 | 100% |
| Unsupported problem (told so) | 7 | 9 | 78% |
| Language: en | 33 | 37 | 89% |
| Language: hi | 9 | 9 | 100% |
| Language: kn | 9 | 9 | 100% |
| Language: mixed | 15 | 15 | 100% |
| Everyday phrasing (uses common words) | 56 | 58 | 97% |
| Harder phrasing (synonyms, overlap, indirect) | 10 | 12 | 83% |
| Landmark extracted (where one was said) | 24 | 24 | 100% |

## Misses

- [en] "Traffic signal is not working at the junction": expected `unsupported`, got `unclear`
- [en] "Loud music from the wedding hall near my house": expected `unsupported`, got `unclear`
- [en] "Rain water has stagnated in front of my house": expected `sewage`, got `water_leak`
- [en] "The pothole is full of water": expected `pothole`, got `water_leak`

## What the misses show

- **Unsupported problems that mention a place** ("... at the junction", "... near my house"):
  the app finds a landmark, so it treats the sentence as a place with no problem and asks "what
  is the problem?" instead of saying it cannot handle that. Fix: run the unsupported check
  before the landmark check.
- **Water plus another problem** ("pothole full of water", "rain water stagnated"): "water"
  pulls the answer to water leak. Fix: weigh words by position, or ask when two categories tie.
- **Not measured here:** AI mode (`--ai`, needs a Gemini key; not run for this report),
  real speech recognition errors, and real users' wording. The sentences were written by the
  team who also wrote the rules, so Basic mode is probably flattered. Collect a handful of
  sentences from people outside the team before quoting these numbers as accuracy.
