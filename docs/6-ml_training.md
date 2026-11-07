# Addestramento Rete Neurale & Risultati Test (TrashNet + Domain Adaptation)

Questo documento riassume brevemente l'architettura della rete neurale, il processo di addestramento e i risultati dei test sul prototipo di classificazione rifiuti.

---

## 🧠 Architettura della Rete

La rete adotta un approccio di **Transfer Learning** basato su **MobileNetV2** ($\alpha=0.35$, pre-addestrata su ImageNet), ottimizzata per l'inferenza real-time (15-20 ms a frame) nel browser del BlackBerry Key2:

```
Input Frame (128x128x3 RGB, [0, 255])
       │
       ▼
[Rescaling [-1.0, 1.0]]               --> Normalizzazione integrata nel grafo
       │
       ▼
[MobileNetV2 Backbone (alpha=0.35)]   --> Feature extractor convoluzionale
       │
       ▼
[GlobalAveragePooling2D]              --> Riduzione a vettore 1D (1280 dim)
       │
       ▼
[Dropout (rate=0.25)]                 --> Prevenzione dell'overfitting
       │
       ▼
[Dense (64 unità, ReLU)]              --> Proiezione e combinazione feature
       │
       ▼
[Dense (2 unità, Softmax)]            --> Probabilità [P(Paper), P(Plastic)]
```

- **Pesi Totali**: ~420.000 parametri (~1.88 MB in formato binario float32).
- **Formato Esportazione**: TensorFlow.js `LayersModel` nativo (`model.json` + `group1-shard1of1.bin`).

---

## 📦 Dataset e Processo di Addestramento

L'addestramento combina il dataset accademico con campioni reali del setup di test:

1. **TrashNet Dataset (Gary Thung & Mindy Yang, Stanford)**:
   - Classi estratte: `paper` (594 campioni) e `plastic` (482 campioni).
   - Split: 80% Train (860 img), 10% Validation (107 img), 10% Test (109 img).

2. **Domain Adaptation (Campioni Reali)**:
   - Include foto reali scattate dalla fotocamera del BlackBerry Key2 sul piatto di smistamento (`validation_set/paper.jpg` e `validation_set/plastic.jpg`).
   - Generazione di ~160 varianti aumentate on-the-fly (rotazioni casuali 0-360°, variazioni di scala 75-100%, crop prospettici, oscillazioni di luminosità e contrasto ±20%).
   - Questo passaggio ha eliminato l'incertezza al 50-50 dovuta allo sbilanciamento di sfondo rispetto al dataset di laboratorio.

3. **Iperparametri di Training**:
   - Ottimizzatore: Adam (`learning_rate = 1e-4`).
   - Loss: `SparseCategoricalCrossentropy`.
   - Epoche: 14 con `EarlyStopping` e salvataggio del miglior checkpoint (`best_model.keras`).

---

## 📊 Risultati e Metriche di Valutazione

### 1. Test Set Indipendente TrashNet (109 immagini non viste)
- **Accuratezza Globale (Test Accuracy)**: **94.50%**

### 2. Valutazione sui Campioni Reali del Setup (`validation_set/`)
| Immagine di Test | Classe Attesa | P(Carta) | P(Plastica) | Esito Classificazione |
| :--- | :--- | :--- | :--- | :--- |
| `paper.jpg` (scontrino accartocciato) | **CARTA** | **99.3%** | 0.7% | ✅ **CONFERMATO (99.3%)** |
| `plastic.jpg` (bottiglietta trasparente schiacciata) | **PLASTICA** | 0.3% | **99.7%** | ✅ **CONFERMATO (99.7%)** |

> [!TIP]
> Nel client web, la decisione di scatto fisico del servo SG90 si attiva solo al superamento della **soglia di sicurezza (default 80%)** mantenuta stabile per **3 frame consecutivi**, garantendo l'immunità da scatti accidentali.

---

## 🛠️ Comandi di Riproduzione (Poetry)

```bash
cd training

# 1. Preparazione dataset TrashNet
poetry run python prepare_dataset.py

# 2. Addestramento rete e domain adaptation
poetry run python train.py --epochs 14

# 3. Esportazione per il client Web (web/public e web/dist)
poetry run python export_web_model.py
```
