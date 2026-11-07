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

## 🚨 Comandi Rapidi di Panic (Override Manuale)

Durante una presentazione live, l'ordine di smistamento non è prevedibile: il pubblico può decidere se buttare prima plastica o carta, oppure possono verificarsi condizioni di luce impreviste.

I pulsanti di **PANIC OVERRIDE** bypassano istantaneamente l'inferenza client e forzano l'azione desiderata:
- 📄 **SCARTA CARTA (PANIC)**: Invia `POST /api/panic` con `override=paper`. Il piatto si inclina a sinistra (40°).
- 🧴 **SCARTA PLASTICA (PANIC)**: Invia `POST /api/panic` con `override=plastic`. Il piatto si inclina a destra (140°).
- 🔄 **CENTRA PIATTO (RESET)**: Riporta immediatamente il servo a 90° orizzontale.
- ⏸️ **Sospendi AI**: Mette in pausa l'attivazione automatica lasciando attiva la visualizzazione della fotocamera.
