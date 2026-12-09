# Offline V4 inference benchmark

The benchmark uses the original pinned FirstLight PolicyService and release checkpoint manifest. Only the original 15.535 model profile is supported here. RoyaleFish requires its separate compatible offline runtime and is not loaded by this tool.

Provide a JSON file with source set to annotated_offline_replay, episode containing the actual EpisodeConfigV1 encoding, initial_elixir with explicit values for both players, and observations containing the corresponding independently annotated FAIR ObservationV1 sequence. Begin at tick zero, retain public tracker observations before tick 90, then include every five-tick decision from tick 90 onward. Exclude terminal/truncated frames. Do not invent missing fields or use raw KataCR exports as complete observations.

After preparing the pinned upstream and installing its dependencies:

```powershell
py -3.12 -m integration.benchmark_policy --record path/to/episode.json --model general --device cuda --warmup 5
```

Use the upstream virtual environment's Python instead of the py launcher if the dependencies were installed there. CUDA is explicit; unavailable CUDA causes an error rather than CPU fallback. The report includes checkpoint identity, load latency, policy-reported inference latency and total local request latency, with mean, median, p95 and maximum after warmup. Timing excludes vision and game transport. The policy's selected actions are not executed or emitted. The sequence is open-loop: recorded subsequent states may not reflect the policy's own decisions, so this cannot establish playing strength, win rate, closed-loop stability or online readiness. Five warmup decisions is a provisional default. Full offline environment evaluation is a separate task.

The Python source and seven unit tests are committed; real checkpoints and compatible complete annotations must be supplied to run the actual benchmark.
