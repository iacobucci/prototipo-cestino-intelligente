# Wiring e Schema Meccanico - Servo SG90 & Arduino

Questa guida descrive il collegamento elettrico e l'assemblaggio meccanico del piatto rotante controllato da servo motore **TowerPro SG90** collegato a una scheda **Arduino** (Uno, Nano o compatibile).

---

## 📐 Assemblaggio Meccanico

Il piatto circolare è montato in bilico su un asse centrale orizzontale. La squadretta (horn) del servo motore SG90 è fissata solidale all'asse di rotazione del piatto:

```
                      [ Piatto Circolare ]
                   ───────┬──────────────┬───────
                          │     Asse     │
                          └──────┬───────┘
                                 │
                          [ Squadretta Servo ]
                                 │
                            ┌────┴───┐
                            │  SG90  │ (Fissato al telaio del cestino)
                            └────────┘
                                 │
                  ┌──────────────┴──────────────┐
                  ▼                             ▼
             LATO SINISTRO                 LATO DESTRO
             (Angolo ~40°)                (Angolo ~140°)
            [ Scomparto CARTA ]         [ Scomparto PLASTICA ]
```

- **Posizione Neutra (90°)**: Il piatto è orizzontale e trattiene il rifiuto posizionato.
- **Inclinazione Carta (40°)**: Il servo ruota in senso antiorario; il piatto si inclina verso sinistra facendo scivolare il rifiuto nel vano Carta.
- **Inclinazione Plastica (140°)**: Il servo ruota in senso orario; il piatto si inclina verso destra facendo scivolare il rifiuto nel vano Plastica.

---

## 🔌 Schema dei Collegamenti Elettrici

Il micro-servo SG90 possiede un connettore femmina a 3 pin standard:

| Cavo Servo SG90 | Funzione | Pin Arduino | Note |
| :--- | :--- | :--- | :--- |
| **Marrone** | GND (Massa) | **GND** | Massa comune con alimentatore esterno |
| **Rosso** | VCC (+5V) | **5V** | 4.8V - 6.0V DC (Vedi nota alimentazione) |
| **Arancione / Giallo** | Segnale PWM | **Pin D9** | Segnale PWM a 50Hz (1ms - 2ms) |

### Schema ASCII Cablaggio

```
   ┌──────────────────────────────────────────────┐
   │                 ARDUINO UNO                  │
   │                                              │
   │ [USB OTG al BlackBerry Key2]                │
   │                                              │
   │      [Pin D9] ─────── Arancione (Segnale) ───┼──┐
   │      [Pin 5V] ─────── Rosso    (VCC +5V) ────┼──┼──┐
   │      [Pin GND]─────── Marrone  (GND Massa) ──┼──┼──┼──┐
   └──────────────────────────────────────────────┘  │  │  │
                                                     │  │  │
                     ┌───────────────────────────────┘  │  │
                     │    ┌─────────────────────────────┘  │
                     │    │    ┌───────────────────────────┘
                     ▼    ▼    ▼
                   ┌──────────────┐
                   │  SERVO SG90  │
                   └──────────────┘
```

---

## ⚠️ Note Cruciali sull'Alimentazione del Servo

1. **Picchi di Corrente**:
   L'SG90 in fase di avvio o sotto sforzo meccanico può assorbire picchi da **400mA a 600mA**. Se alimentato direttamente dal pin 5V di Arduino tramite porta USB-OTG dello smartphone, il calo di tensione (*brownout*) potrebbe causare il reset improvviso di Arduino o la disconnessione della porta USB del BlackBerry Key2.
2. **Condensatore di Disaccoppiamento (Consigliato)**:
   Collegare un condensatore elettrolitico da **100 µF - 470 µF (10V o 16V)** in parallelo tra **VCC (+5V)** e **GND** il più vicino possibile al connettore del servo (rispettando la polarità!).
3. **Alimentazione Esterna Separata (Opzione ideale per demo)**:
   In caso di carichi pesanti sul piatto, alimentare il servo con un pacco batterie da 5V / power bank dedicato, collegando sempre il filo **GND dell'alimentatore esterno al GND di Arduino** (*massa comune*).
