# Adattatori 3D: Servo SG90 -> Lego Technic Axle

Questa cartella contiene i file CAD parametrici e i binari **STL pronti per la stampa 3D** per accoppiare meccanicamente il servo motore **TowerPro SG90** (o compatibili 9g come MG90S) con un'asta ad asse a croce **Lego Technic (Lego Axle Rod)**.

---

## 🧩 File Inclusi

| File STL | Variante | Descrizione Meccanica |
| :--- | :--- | :--- |
| **[`sg90_to_lego_direct.stl`](file:///home/valerio/source/arduino/cestino-intelligente/cad/sg90_to_lego_direct.stl)** | **Calettamento Diretto (21T)** | Si innesta direttamente sul millerighe del servo SG90. Dotato di foro centrale passante per avvitare la vite M2 di bloccaggio dell'albero (raggiungibile con cacciavite attraverso l'innesto Lego). |
| **[`sg90_to_lego_horn.stl`](file:///home/valerio/source/arduino/cestino-intelligente/cad/sg90_to_lego_horn.stl)** | **Alloggiamento Squadretta (Horn)** | Alloggia la squadretta originale bianca a croce dell'SG90. Ideale per **massima tenuta di coppia** e per evitare lo sgranamento dei micro-denti in plastica se il piatto sostiene carichi pesanti. |
| **[`sg90_to_lego_male.stl`](file:///home/valerio/source/arduino/cestino-intelligente/cad/sg90_to_lego_male.stl)** | **Perno Maschio Lego** | Millerighe SG90 da un lato e asta maschio Lego Technic sporgente dall'altro (per collegarsi a fori a croce Lego, ingranaggi o bracci). |
| **[`sg90_to_lego.scad`](file:///home/valerio/source/arduino/cestino-intelligente/cad/sg90_to_lego.scad)** | **Sorgente OpenSCAD** | Modello parametrico completo con tolleranze regolabili. |

---

## 🖨️ Parametri Consigliati per lo Slicer (Stampa FDM)

- **Orientamento di stampa**: Verticale, appoggiato sulla base cilindrica (Z rivolto verso l'alto). **Non richiede supporti**.
- **Altezza Strato (Layer Height)**: `0.12 mm` - `0.16 mm` (consigliata per definire con precisione i 21 micro-denti del millerighe e gli spigoli a croce Lego).
- **Perimetri / Pareti (Wall Loops)**: `4` o `5` perimetri (per rendere l'innesto completamente pieno e prevenire delaminazioni sotto sforzo torsionale).
- **Riempimento (Infill)**: `50%` - `100%` (Gyroid o Rettilineo).
- **Materiale consigliato**:
  - **PETG**: Ottima elasticità e resistenza alle crepe lungo le linee di livello.
  - **PLA+**: Ottima rigidità dimensionale e fedeltà dei dettagli.
  - **ABS / ASA**: Ideale per uso prolungato e resistenza all'usura meccanica.

---

## ⚙️ Regolazione Parametrica delle Tolleranze (OpenSCAD)

Se la tua stampante ha una leggera sovra/sotto-estrusione, puoi modificare al volo le tolleranze in [`sg90_to_lego.scad`](file:///home/valerio/source/arduino/cestino-intelligente/cad/sg90_to_lego.scad):

```openscad
// Tolleranza per l'innesto dell'asse Lego (aumenta se l'asse entra troppo stretto)
lego_clearance = 0.15; // default 0.15mm

// Tolleranza per il millerighe SG90
spline_clearance = 0.08; // default 0.08mm
```

### Ricompilazione Automatica degli STL:
```bash
cd cad
./build_stl.sh
```
