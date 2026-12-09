# Performance notes

| Observation | Result | Status |
|---|---:|---|
| Current synthetic YOLO GPU image | 55.41 ms preprocessing, 13.53 ms inference, 1.99 ms postprocessing, about 70.92 ms combined | VERIFIED |
| Earlier synthetic YOLO GPU image | 21.80 ms preprocessing, 17.16 ms inference, 0.72 ms postprocessing, about 39.68 ms combined | REPORTED |
| Current hand module import after prior dependencies loaded | 0.069 s, 548 retained templates | VERIFIED |
| Earlier hand load | 0.255 s, 548 templates | REPORTED |
| Earlier suite durations | 45.03 s and 20.75 s | REPORTED |

Single-image model timings describe library stages. Sustained FPS, capture-to-decision latency and tactical accuracy need independent measurements. The hand patch reduces repeated compressed-array access by inspection. The earlier test timings are an uncontrolled comparison.
