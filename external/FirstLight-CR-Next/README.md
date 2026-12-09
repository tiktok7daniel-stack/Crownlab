# FirstLight CR Next

Private integration workspace for the original FirstLight CR desktop application, with English UI patches and separate offline model profiles.

## Windows quick start

```powershell
git clone https://github.com/tiktok7daniel-stack/FirstLight-CR-Next.git
cd FirstLight-CR-Next
powershell -NoProfile -File .\setup.ps1 -CheckModels
```

Requires Git, repository access and Python 3.12 with Tkinter. Follow [Windows setup](docs/WINDOWS_SETUP.md) and the pinned upstream guide to configure the dedicated offline environment. Use `launch.cmd` to open the original interface after configuration. No separate application window is introduced.

## Components and documentation

| Component | State | Guide |
| --- | --- | --- |
| FirstLight source | Pinned Git submodule | [Upstream](docs/UPSTREAM.md) |
| English launcher and overlay | 261 source-line patches | [Localization](docs/LOCALIZATION.md) |
| Desktop setup | Script committed, execution pending | [Windows setup](docs/WINDOWS_SETUP.md) |
| Models | Seven registry entries; loading not verified | [Compatibility](docs/COMPATIBILITY.md) |
| RoyaleFish | Separate candidate source inventory | [Runtime profile](docs/ROYALEFISH_RUNTIME.md) |
| KataCR | Recorded-video exporter and evaluator | [Recorded vision](docs/RECORDED_VISION.md) |
| Observation adapter | Partial; missing-state validation | [Observation adapter](docs/OBSERVATION_ADAPTER.md) |
| V4 benchmark | Open-loop offline latency tool | [Policy benchmark](docs/POLICY_BENCHMARK.md) |
| Testing | 38 unit tests authored; execution unconfirmed | [Testing](docs/TESTING.md) |

## Scope and limitations

Preserve the original interface and offline match/replay modes. Keep the 15.535 and 16.635 model profiles separate. Do not invent missing observation fields. The original source is linked, not duplicated; model weights, proprietary resources and local changes have not been imported into the parent repository. Real model inference, CUDA speed, complete English runtime coverage and game connectivity remain unverified. No online automatic play is implemented.

## Upstream attribution

- [FirstLight CR](https://github.com/Jaasssoooonnnnn/FirstLight_CR)
- [RoyaleFish](https://github.com/copiaOriginal/clash)
- [KataCR](https://github.com/wty-yy/KataCR)

Preserve upstream licenses and notices, and review rights to model weights and assets. Never commit credentials, APKs or proprietary game resources. See [implementation and release criteria](docs/IMPLEMENTATION.md).
