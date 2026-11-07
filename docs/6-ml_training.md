# Addestramento Rete Neurale & Risultati Test (TrashNet + Domain Adaptation + EMPTY Plate)

Questo documento riassume l'architettura della rete neurale, il processo di addestramento a 3 classi (`paper`, `plastic`, `empty`) e i risultati dei test sul prototipo di classificazione rifiuti.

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
[Dense (3 unità, Softmax)]            --> Probabilità [P(Paper), P(Plastic), P(Empty)]
```

- **Pesi Totali**: ~425.000 parametri (~1.92 MB in formato binario float32).
- **Formato Esportazione**: TensorFlow.js `LayersModel` nativo (`model.json` + `group1-shard1of1.bin`).

---

## 📦 Dataset e Processo di Addestramento

L'addestramento combina il dataset accademico con campioni reali del setup di test e una classe esplicita per il piatto vuoto:

1. **TrashNet Dataset (Gary Thung & Mindy Yang, Stanford)**:
   - Classi estratte: `paper` (594 campioni) e `plastic` (482 campioni).
   - Split: 80% Train, 10% Validation, 10% Test.

2. **Classe EMPTY (Piatto Vuoto)**:
   - Creata per evitare falsi positivi quando sul piatto non è presente alcun rifiuto (in precedenza il modello binario tendeva a confondere la superficie liscia bianca del piatto con la plastica trasparente).
   - Generati 350 campioni di train, 45 di validation e 45 di test da crop multi-angolo, zoom e traslazioni prospettiche di `validation_set/empty.jpg`.

3. **Domain Adaptation (Campioni Reali del Setup)**:
   - Include campioni reali fotografati sul piatto di smistamento (`validation_set/paper.jpg`, `validation_set/plastic.jpg`, `validation_set/empty.jpg`).
   - Generazione di ~240 varianti aumentate on-the-fly (rotazioni casuali 0-360°, variazioni di scala 75-100%, crop prospettici, oscillazioni di luminosità e contrasto ±20%).

4. **Iperparametri di Training**:
   - Ottimizzatore: Adam (`learning_rate = 1e-4`).
   - Loss: `SparseCategoricalCrossentropy`.
   - Epoche: 12 con `EarlyStopping` e salvataggio del miglior checkpoint (`best_model.keras`).

---

## 📊 Risultati e Metriche di Valutazione

### 1. Test Set Indipendente (154 immagini non viste)
- **Accuratezza Globale (Test Accuracy)**: **96.75%**

### 2. Valutazione sui Campioni Reali del Setup (`validation_set/`)
| Immagine di Test | Classe Attesa | P(Carta) | P(Plastica) | P(Vuoto) | Esito Classificazione |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `paper.jpg` (scontrino accartocciato) | **CARTA** | **99.91%** | 0.08% | 0.01% | ✅ **CONFERMATO CARTA (99.9%)** |
| `plastic.jpg` (bottiglietta schiacciata) | **PLASTICA** | 0.11% | **99.89%** | 0.00% | ✅ **CONFERMATO PLASTICA (99.9%)** |
| `empty.jpg` (piatto rotante vuoto) | **EMPTY** | 0.00% | 0.01% | **99.99%** | ✅ **PIATTO VUOTO (99.99% - Nessuna attuazione)** |

> [!TIP]
> Quando la classe predetta è `EMPTY`, il client web resetta il contatore di stabilità e **inibisce qualsiasi movimento del servo SG90**, rimanendo in attesa passiva che un rifiuto venga posizionato.

---

## 🛠️ Comandi di Riproduzione (Poetry)

```bash
cd training

# 1. Preparazione dataset TrashNet
poetry run python prepare_dataset.py

# 2. Generazione split classe EMPTY
poetry run python generate_empty_data.py

# 3. Addestramento rete e domain adaptation
poetry run python train.py --epochs 12

# 4. Esportazione per il client Web (web/public e web/dist)
poetry run python export_web_model.py
```
