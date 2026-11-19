# Client Web, Inferenza ML & Panic Console

L'applicazione web client è progettata per girare direttamente nel browser dello smartphone (o di un computer/tablet collegato). Essa unisce tre funzioni essenziali:
1. **Acquisizione video in tempo reale** del piatto rotante con mirino di puntamento.
2. **Classificazione locale con Machine Learning** via TensorFlow.js (senza inviare immagini al server).
3. **Pannello di controllo Panic Override** per gestire la demo con il pubblico in massima sicurezza.

---

## 🏗️ Pre-bundling Diretto da Host (`msi`)

Come richiesto, l'applicazione web viene compilata e impacchettata direttamente sull'host di sviluppo (`msi`) prima del deploy.

Per ricompilare il bundle statico:
```bash
cd web
npm run build
```
L'output risiede in `web/dist/` e contiene:
- `index.html`: Entry point minificato.
- `assets/`: Bundle JavaScript (incluso TensorFlow.js ottimizzato) e fogli di stile CSS.
- `model/`: Pesi e manifest del modello addestrato (`model.json`, `group1-shard1of1.bin`, `weights.bin`).

Il server Python legge ed eroga direttamente i file da questa directory pre-bundlata, rendendo l'intero sistema **completamente offline e indipendente da connessioni internet esterne**.

---

## 🎯 Puntamento della Fotocamera & Mirino

All'apertura della pagina, il browser richiede l'accesso alla fotocamera tramite `navigator.mediaDevices.getUserMedia`:
- Di default viene selezionata la fotocamera posteriore (`facingMode: { ideal: "environment" }`).
- Il pulsante **📷 Cambia Cam** consente di commutare tra fotocamera frontale e posteriore.
- Un cerchio tratteggiato in sovraimpressione (**Mirino Piatto**) guida l'inquadratura: posizionare il telefono in modo che il piatto rotante si trovi all'interno del mirino circolare.
- La porzione centrale inquadrata viene ritagliata e riscalata a **128x128 pixel** per alimentare la rete neurale.

---

## 🧠 Logica di Riconoscimento & Soglia di Sicurezza

> [!IMPORTANT]
> **Regola Fondamentale**: *"Quando il modello non è sicuro non deve far cadere il rifiuto."*

Per soddisfare questa specifica, la classe `WasteClassifier` implementa un filtro a tre stadi:

1. **Soglia di Confidenza Minima (Regolabile via Slider, default 80%)**:
   - Se sia la probabilità di CARTA che di PLASTICA sono inferiori alla soglia (es. max prob < 80%), lo stato viene impostato su **`UNCERTAIN` (INCERTO)**.
   - Il piatto rimane fermo in orizzontale a 90° e il sistema mostra un avviso color ambra/rosso.
2. **Debounce Multi-Frame (Stabilità di 3 Frame consecutivi)**:
   - Per evitare falsi positivi dovuti al movimento della mano durante il posizionamento del rifiuto, il modello deve classificare **la stessa categoria con confidenza sopra soglia per almeno 3 frame consecutivi**.
   - Solo al raggiungimento del terzo frame stabile viene inviato il comando di scarico.
3. **Lock di Cooldown Post-Scarico (4.5 secondi)**:
   - Una volta attivato lo scarico, l'inferenza viene temporaneamente bloccata per consentire al servo di completare l'inclinazione, far cadere il rifiuto e tornare in posizione piana.

---

## 📐 Calibrazione Zero Piatto Orizzontale

L'interfaccia web include un modulo dedicato per impostare e calibrare il punto di **Zero** (la rotazione del servo che corrisponde al piatto perfettamente orizzontale in piano):
- **Slider & Pulsanti Passo-Passo (`-5°`, `-1°`, `+1°`, `+5°`)**: Permettono una regolazione precisa dell'angolo di zero (intervallo ammesso: 50° - 130°, default globale 105°).
- **Ricalcolo Dinamico delle Rotazioni (Δ 70°)**:
  - Inclinazione Carta = `Zero - 70°` (es. 105° - 70° = 35°)
  - Inclinazione Plastica = `Zero + 70°` (es. 105° + 70° = 175°)
- **🎯 Testa Posizione**: Muove temporaneamente il piatto all'angolo selezionato per consentire una verifica visiva dell'allineamento orizzontale.
- **💾 Salva Nuovo Zero**: Trasmette il valore ad Arduino (`POST /api/zero`) che lo memorizza in modo persistente nella sua EEPROM, e salva la preferenza nel `localStorage` del browser.
- **↺ Default 105°**: Ripristina velocemente la centratura predefinita globale a 105°.

---

## 🚨 Comandi Rapidi di Panic (Override Manuale)

Durante una presentazione live, l'ordine di smistamento non è prevedibile: il pubblico può decidere se buttare prima plastica o carta, oppure possono verificarsi condizioni di luce impreviste.

I pulsanti di **PANIC OVERRIDE** bypassano istantaneamente l'inferenza client e forzano l'azione desiderata:
- 📄 **SCARTA CARTA (PANIC)**: Invia `POST /api/panic` con `override=paper`. Il piatto si inclina verso Carta (`Zero - 70°`).
- 🧴 **SCARTA PLASTICA (PANIC)**: Invia `POST /api/panic` con `override=plastic`. Il piatto si inclina verso Plastica (`Zero + 70°`).
- 🔄 **CENTRA PIATTO (RESET)**: Riporta immediatamente il servo all'angolo di zero orizzontale memorizzato.
- ⏸️ **Sospendi AI**: Mette in pausa l'attivazione automatica lasciando attiva la visualizzazione della fotocamera.

### ⌨️ Scorciatoie Hardware Cardputer (Bluetooth BLE / Bruce Firmware)
La pagina web è permanentemente in ascolto a livello di `window` (fase di cattura eventi) per i tasti inviati dal Cardputer collegato via Bluetooth:
- **`P`** / **`p`** oppure **`]`** (`BracketRight`): attiva lo scarico **CARTA**.
- **`L`** / **`l`** oppure **`'`** (`Quote`): attiva lo scarico **PLASTICA**.
- **`R`** / **`r`**: centra il piatto sul valore di **ZERO**.
I tasti funzionano anche se il focus è su un altro elemento della pagina e disabilitano l'auto-repeat continuo per prevenire comandi doppi.
