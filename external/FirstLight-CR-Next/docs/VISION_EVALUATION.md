# Recorded vision accuracy evaluation

Compare the export's `states.jsonl` against independently annotated frames from the same recording. Each annotation line must contain `frame_index` and `state`, including `unit_infos` (class, side, cell coordinates), five card classifier indices in the original next-card/hand order, and elixir. Use the same class vocabulary, coordinate convention and frame indices as the export. An empty unit list is a deliberate annotation of no units, not missing truth.

Run from the repository root:

```sh
python -m integration.evaluate_vision --predictions reports/vision-run-001/states.jsonl --annotations path/to/annotations.jsonl --radius 0.75
```

The 0.75-cell threshold is a provisional evaluation setting, not a validated accuracy requirement. Matching maximizes the number of one-to-one class/side matches within that radius; it does not minimize total position error. Missing annotated frames count as missed detections and card slots. Elixir error is calculated only for observed estimates, with coverage reported separately. Unannotated exported frames are not scored. Null metrics indicate no denominator. Compare runs using identical annotations and thresholds. Neither structural validation nor high detection scores establish policy readiness.

No real recordings, independent annotations or model inference results are available in the repository yet. The evaluator is independent of GPU libraries and does not control any game. The unit tests use synthetic fixtures.
