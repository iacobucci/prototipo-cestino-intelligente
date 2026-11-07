# Addestramento Rete Neurale & Risultati Test (TrashNet)

Questo documento riassume la procedura di addestramento, l'architettura utilizzata e i test di accuratezza eseguiti sul dataset **TrashNet** (Gary Thung & Mindy Yang, Stanford University).

---

## 📦 Dataset e Split

Il prototipo è focalizzato sullo smistamento binario tra **PAPER (Carta)** e **PLASTIC (Plastica)**:

- **Immagini totali di classe**:
  - `paper`: 594 immagini
  - `plastic`: 482 immagini
  - *Totale*: 1076 immagini fotografate su fondo bianco in condizioni controllate.
- **Ripartizione (Seed: 42)**:
  - **Train (80%)**: 860 immagini (475 Carta, 385 Plastica) con data augmentation (rotazione ±15°, flip orizzontale/verticale, zoom ±10%, contrasto casuale).
  - **Validation (10%)**: 107 immagini (59 Carta, 48 Plastica).
  - **Test (10%)**: 109 immagini (60 Carta, 49 Plastica) mantenute completamente separate per la valutazione finale.

Lo script `training/prepare_dataset.py` automatizza il download e la ripartizione dei dati.

---

## 🧠 Architettura della Rete

Per massimizzare l'accuratezza con campioni limitati, è stata utilizzata una tecnica di **Transfer Learning** basata su **MobileNetV2** (alpha=0.35, pre-addestrata su ImageNet) con testa di classificazione personalizzata:

```
Input Frame (128x128x3 RGB)
       │
       ▼
[Rescaling [-1.0, 1.0]]
       │
       ▼
[MobileNetV2 Backbone (alpha=0.35)]  --> Estrazione feature
       │
       ▼
[GlobalAveragePooling2D]            --> Riduzione a vettore di feature
       │
       ▼
[Dropout (rate=0.2)]                --> Regolarizzazione
       │
       ▼
[Dense (2 unità, Softmax)]          --> Probabilità [P(Paper), P(Plastic)]
```

- **Parametri Totali**: 412,770 (~1.57 MB)
- **Dimensione file pesi convertito**: ~1.6 MB (scaricato una sola volta dal browser in pochi millisecondi).

---

## 📊 Risultati della Valutazione sul Test Set

I test eseguiti con `training/evaluate.py` sul test set (109 immagini mai viste) hanno restituito:

| Metrica | Risultato Ottenuto |
| :--- | :--- |
| **Accuratezza Globale (Test Accuracy)** | **86.24%** (94 / 109 predizioni corrette) |
| **Precisione CARTA (Paper Precision)** | **95.92%** |
| **Recall CARTA (Paper Recall)** | **78.33%** |
| **Precisione PLASTICA (Plastic Precision)** | **78.33%** |
| **Recall PLASTICA (Plastic Recall)** | **95.92%** |

### Matrice di Confusione

```
                     Predetto CARTA   Predetto PLASTICA
  Reale CARTA:             47                13
  Reale PLASTICA:           2                47
```

> [!NOTE]
> Solo **2 campioni** di plastica sono stati erroneamente classificati come carta. La combinazione con la soglia di confidenza al **80%** e la stabilità a 3 frame azzera praticamente i falsi inneschi sul dispositivo fisico.

---

## 🛠️ Come Riprodurre l'Addestramento (Gestito con Poetry)

Il progetto di training è gestito interamente tramite Poetry con Python 3.12:

```bash
cd training

# 1. Installazione dell'ambiente isolato
poetry install

# 2. Preparazione dataset
poetry run python prepare_dataset.py

# 3. Addestramento rete (genera best_model.keras)
poetry run python train.py --epochs 8 --model-type mobilenet

# 4. Valutazione standalone
poetry run python evaluate.py

# 5. Esportazione per il client Web
poetry run python export_web_model.py
```
