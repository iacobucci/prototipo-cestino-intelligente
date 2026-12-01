# Riconoscimento offline di oggetti e materiali

Il prototipo sperimentale usa RF-DETR Nano a 384 × 384. Ogni riquadro ha un tipo di oggetto, un materiale visivo e un punteggio. Il modello include ad esempio le combinazioni bottiglia/plastica, bottiglia/vetro e scontrino/carta. Con una foto senza proposte sopra soglia restituisce una lista vuota. La cattura e il comando del motore restano responsabilità dell'applicazione.

Su 56 scene TACO di lotti riservati, con 48 bersagli carta/plastica, la testa specializzata trova 15 bersagli e genera 84 falsi positivi. Bower trova 10 bersagli con 12 falsi positivi e YOLO-World ne trova 9 con 8 falsi positivi. Il prototipo impiega 204 ms per frame in mediana e raggiunge 279 MiB di RSS sul profilo Linux descritto sotto. L'accuratezza su scene aperte resta insufficiente per un impiego autonomo.

Nelle 12 foto CORD il prototipo localizza tutti gli scontrini, emettendo anche 87 riquadri scontrino errati o duplicati. Tenendo unicamente la predizione con il punteggio più alto per foto, identifica e localizza correttamente 10 scontrini su 12. Il secondo dato descrive il caso ristretto di una foto con un solo scontrino annotato.

## Provare una foto su Windows

Su questo PC, dalla radice del progetto in PowerShell, usa l'ambiente Python Windows già preparato nella cache:

```powershell
& .\training\data\raw\edge-bench\windows-venv\Scripts\python.exe training/edge_benchmark/run.py adapted --image training/data/raw/edge-bench/images/taco-794.png
```

Il comando accetta anche il percorso di una tua foto dopo `--image`. Per ricreare l'ambiente, usa `python -m venv training/data/raw/edge-bench/windows-venv` e installa `onnxruntime==1.23.2`, `numpy==1.26.4` e `Pillow==11.3.0` con il suo `python.exe -m pip install`. Il benchmark con cgroup e isolamento di rete richiede Linux.

## Provare una foto su Linux

Da questa copia di lavoro, con Python, Pillow, NumPy e ONNX Runtime CPU installati e il grafo già preparato:

```sh
python3 training/edge_benchmark/run.py adapted --image /percorso/foto.jpg
```

Le coordinate `box` sono `[sinistra, alto, destra, basso]` normalizzate fra 0 e 1 nell'immagine orientata. L'inferenza legge il grafo da `training/data/raw/edge-bench/adapted.onnx`, la tabella delle classi da `rf_waste_labels.json` e la foto dal disco. I modelli associati alle altre opzioni di `run.py` sono i termini di confronto.

Su questo host, dalla radice del progetto in PowerShell, il seguente comando usa l'ambiente Ubuntu già preparato e una scena campione presente nella cache.

```powershell
wsl -d Ubuntu --exec env PYTHONPATH=/home/ale/.cache/cestino-vision-ort-1232 python3 training/edge_benchmark/run.py adapted --image training/data/raw/edge-bench/images/taco-794.png
```

Per preparare il grafo da un clone pulito basta scaricare una volta il backbone su una macchina di preparazione e applicare i coefficienti appresi, inclusi in `rf_waste_head.npz`. L'esportazione richiede anche il pacchetto Python `onnx`. Trasferire il grafo ottenuto e il runtime sul dispositivo prima di scollegarlo.

```sh
mkdir -p training/data/raw/edge-bench
curl -fL https://huggingface.co/onnx-community/rfdetr_nano-ONNX/resolve/eae21cee0687a91bcf9fa071605c48d7705d2d91/onnx/model.onnx -o training/data/raw/edge-bench/rf.onnx
python3 training/edge_benchmark/fit_head.py --export-only
```

## Come leggere la prova

- **TACO.** Il campione stratificato comprende 48 scene con un oggetto e 12 con più oggetti. Le 75 istanze appartengono a nove categorie originali. Nel test sui materiali, carta e plastica sono i bersagli. Vetro e metallo consentono di contare le assegnazioni errate. La metrica principale per la testa appresa usa tutte le scene provenienti da lotti interamente estranei sia all'addestramento sia alla calibrazione. [Dataset e annotazioni TACO](https://github.com/pedropro/TACO)
- **Scontrini.** Le prime 12 fotografie del test CORD usano il rettangolo che racchiude il poligono ufficiale, limitato ai bordi visibili. CORD indica una regione vuota quando vale l'intero fotogramma. Sei compositi usano scansioni SROIE 000–005 in posizioni note su altrettanti ritagli TACO privi di oggetti annotati. Gli stessi ritagli, senza scontrino, fungono da controlli. [CORD](https://github.com/clovaai/cord) · [Scansioni SROIE](https://github.com/zzzDavid/ICDAR-2019-SROIE)
- **Addestramento pilota.** RF-DETR propone fino a 300 riquadri. Una regressione logistica apprende le combinazioni oggetto/materiale sulle rappresentazioni del decoder. Le immagini di addestramento provengono dai lotti TACO 2, 7 e 10, dalle prime 40 foto del training CORD e da 36 compositi con altre scansioni. Il lotto 4, otto ulteriori foto del training CORD e otto compositi servono per scegliere la soglia che massimizza F1 carta/plastica. Ogni immagine sorgente del test o dei suoi sfondi è esclusa dalla preparazione TACO per URL. Il grafo finale incorpora la nuova matrice del classificatore. Backbone, selezione delle proposte e regressore dei riquadri conservano i pesi originali. [RF-DETR](https://github.com/roboflow/rf-detr)
- **Metriche.** Una predizione deve avere classe corretta e intersezione su unione (IoU) almeno 0,50. Gli abbinamenti sono uno a uno per immagine, in ordine di punteggio. La precisione è la frazione di predizioni corrette fra quelle emesse, il richiamo è la frazione di istanze annotate trovate. Per il classificatore MobileNet si misura solo la classe dell'immagine. Per RF-DETR COCO si possono valutare bottiglie e bicchieri sul vocabolario comune. La soglia è 0,80 per l'accettazione MobileNet, 0,25 per YOLO e Bower (entrambe le teste), 0,30 per RF-DETR COCO e 0,10 per OWL-ViT e YOLO-World. Per la testa appresa soglia e curva di calibrazione sono in `rf_waste_labels.json`. Le soglie dei vari modelli rappresentano punti operativi diversi.
- **Risorse.** Ubuntu WSL2 x86-64, Intel Core i5-8400, due CPU logiche, 3 GiB al processo con cgroup v2, swap disabilitato, solo interfaccia di loopback, ONNX Runtime CPU 1.23.2. Batch 1, tre frame di riscaldamento. Mediana e 95º percentile su 72 immagini dalla disponibilità del frame RGB al risultato, inclusi ridimensionamento e postprocessing. Il picco RSS include il processo Python e il caricamento del modello. Camera, decodifica del file e avvio a freddo sono fuori dalla latenza. Le 12 fotografie CORD sono valutate separatamente. La simulazione non misura istruzioni ARM, consumo o throttling del dispositivo.

I risultati aggregati sono in `results.json`. La cache locale contiene anche i risultati per immagine (`*-run.json`, `*-cord.json`), le annotazioni sorgente e i grafi. I candidati includono il MobileNet realmente distribuito dal progetto, un [YOLO per materiali](https://huggingface.co/avgsoyam/yolo-garbage-detector-onnx), [Bower YOLOv8m a due teste](https://huggingface.co/BowerApp/bowie-yolov8-multihead-trash-detection), [RF-DETR Nano COCO](https://huggingface.co/onnx-community/rfdetr_nano-ONNX), [OWL-ViT B/32 quantizzato](https://huggingface.co/Xenova/owlvit-base-patch32) e [YOLO-World v2 Small](https://docs.ultralytics.com/models/yolo-world). Per i due modelli a vocabolario aperto le dieci descrizioni sono identiche. YOLO-World le incorpora prima dell'esportazione.

## Riproduzione delle misure

1. Eseguire `python3 training/edge_benchmark/prepare.py` con `requests` e Pillow. Le revisioni e gli hash delle sorgenti sono nello script. La preparazione usa Internet.
2. Eseguire `export_baseline.py` e `fit_head.py --export-only` dalla cartella degli script. Per Bower e YOLO-World usare `export_bower.py` e `export_world.py` su una macchina di preparazione. Per le esportazioni originali sono stati usati PyTorch CPU 2.4.1, torchvision 0.19.1, ONNX 1.16.2 (Bower e World), il [fork Bower alla revisione usata](https://github.com/PantaPasen/ultralytics/tree/d4c88f851a2aadca64a598c04a3d222e9febbe36), ultralytics 8.3.199 e [CLIP a questa revisione](https://github.com/openai/CLIP/tree/dcba3cb2e2827b402d2701e7e1c7d9fed8a20ef1) con i pesi ViT-B/32. Il frontend TF.js è rappresentato dal suo grafo MobileNet ricostruito in ONNX usando lo shard originale. Le tre probabilità per classe si possono confrontare con `training/test_evaluation.json`.
3. Per ripetere anche l'apprendimento della testa, eseguire `prepare_training.py` con PyArrow 17 e poi `fit_head.py` con scikit-learn 1.5.2. Questo passaggio rigenera i coefficienti e la tabella delle classi. Per ripetere solo l'inferenza bastano i coefficienti forniti.
4. In Linux con systemd utente e cgroup v2, eseguire `bash training/edge_benchmark/run_linux.sh` dalla radice del progetto. Il Python attivo deve includere ONNX Runtime 1.23.2, NumPy 1.26.4, Pillow 11.3.0 e tokenizers 0.22.1. Ogni modello gira in un processo nuovo e verifica affinità, memoria, swap e rete dall'interno.
