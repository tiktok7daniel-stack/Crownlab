# English localization

The original launcher and native overlay are translated by source-matched patches. The card catalog retains its existing bilingual data, while the two UI modules display English card names. No separate interface is introduced.

## Windows usage

1. Clone this private repository with Git.
2. Run `powershell -NoProfile -File scripts/prepare_source.ps1`.
3. Follow the upstream installation guide to configure Python 3.12, dependencies and the offline environment.
4. Run `py -3.12 scripts/apply_english.py --check` to validate the patches without changing files.
5. Run `launch.cmd` to apply the translations and invoke the original launcher.

The patcher verifies the pinned commit, original Git blob SHA, exact source lines and Python syntax before modifying either file. It refuses to overwrite unrelated local changes and can be run repeatedly. The two translated modules will appear modified inside the submodule; this is intentional. The translations themselves are tracked in the parent repository.

## Validation and limitations

Run `py -3.12 -m unittest discover -s tests` for patcher unit tests. The original interface and overlay translation patches cover 261 source lines. Other modules, dynamically supplied text, game resources, local custom deck additions, and full runtime behavior have not been verified. This is not a complete English release or an online connection.
