# CRForge 17.456 general training

In Crownlab, open **Training Lab → Training → CRForge 17.456 general training**.
Choose a unique run name and start GPU or CPU. The two lanes use separate
checkpoints and can run together. Keep Crownlab open; closing it stops its
training processes. Stop preserves the last completed checkpoint.
Choose one or two of the starter, hog, giant and lava decks. Selecting the
same deck twice trains one deck. To compare two fixed decks without training,
open **CRForge Simulator → Background battles**, choose both decks and policies,
then run up to 50 headless battles. Results and replay paths appear there.

Files are stored under
`~/.CoC_Bot/royale_ai/general_17456/<run name>/`: `policy.pt` is the
model and optimizer state, `metadata.json` records the simulator schema,
`curve.csv` has results per deck, and `training.log` has progress and errors.
To continue later, enter the same name, set a *higher total update target*,
and click **Resume saved run**. Resume keeps model, optimizer and random state;
the interrupted simulator episode restarts. A changed schema or vocabulary is
refused. These checkpoints are offline experiments and do not enter Play.

The installed application needs the local CRForge Python, engine distribution,
and 17.456 tables. An installer on a clean machine does not currently bundle
those research dependencies.
