// ==============================================================================
// ADATTATORE SERVO SG90 -> LEGO TECHNIC AXLE (Parametrico per Stampa 3D)
// ==============================================================================
// Progetto Cestino Intelligente
// 
// Questo modello consente di collegare l'albero di un servo SG90 ad un asse a croce
// Lego Technic (Lego Axle).
//
// Configurazioni disponibili (variabile MODE):
//   1 = DIRECT:  Calettamento diretto sul millerighe (21T) dell'SG90 con foro M2
//   2 = HORN:    Alloggiamento per squadretta standard a croce SG90 con innesto Lego
//   3 = MALE:    Terminale con perno maschio a croce Lego Technic
// ==============================================================================

// --- Parametri di configurazione (modificabili nel Customizer di OpenSCAD) ---
MODE = 1; // [1:Direct Spline, 2:Servo Horn Pocket, 3:Male Lego Axle]

/* [Tolleranze di Stampa FDM] */
// Tolleranza aggiuntiva per asse Lego (0.10 - 0.25mm a seconda della stampante)
lego_clearance = 0.15; // [0.05:0.05:0.35]

// Tolleranza per l'innesto millerighe SG90
spline_clearance = 0.08; // [0.0:0.02:0.20]

// Livello di dettaglio per archi e cerchi ($fn)
$fn = 72;

/* [Dimensioni Lego Technic] */
lego_axle_outer = 4.80; // Diametro/larghezza esterna asse standard Lego (mm)
lego_axle_web   = 1.80; // Spessore bracci della croce (mm)
lego_socket_depth = 11.0; // Profondità innesto asse (più di 1 stud Lego)

/* [Dimensioni Servo SG90] */
sg90_spline_od = 4.85;   // Diametro esterno millerighe (denti)
sg90_spline_id = 4.15;   // Diametro interno millerighe (valle)
sg90_teeth     = 21;     // Numero denti millerighe micro 9g
sg90_socket_depth = 4.5; // Altezza innesto albero
m2_screw_hole  = 2.30;   // Foro passante per vite di serraggio M2
m2_head_dia    = 4.40;   // Diametro testa vite M2 con svaso

/* [Corpo Adattatore] */
body_diameter = 9.80;    // Diametro esterno del corpo dell'adattatore
total_height  = 18.5;    // Altezza totale adattatore


// ==============================================================================
// MODULI GEOMETRICI
// ==============================================================================

// Profilo 2D a croce dell'asse Lego Technic
module lego_cross_2d(clearance = 0) {
    w_out = lego_axle_outer + (clearance * 2);
    w_web = lego_axle_web + (clearance * 2);
    
    union() {
        square([w_out, w_web], center = true);
        square([w_web, w_out], center = true);
    }
}

// Scasso 3D a croce per accogliere l'asse Lego Technic maschio
module lego_axle_socket(depth = lego_socket_depth, clearance = lego_clearance) {
    union() {
        // Foro a croce principale
        linear_extrude(height = depth + 0.1) {
            lego_cross_2d(clearance);
        }
        
        // Smusso di imbocco a 45 gradi per facilitare l'inserimento
        translate([0, 0, depth - 0.8])
            linear_extrude(height = 1.0, scale = 1.25)
                lego_cross_2d(clearance);
    }
}

// Perno maschio a croce Lego Technic
module lego_axle_male(length = 12.0) {
    union() {
        linear_extrude(height = length) {
            lego_cross_2d(-0.05); // Leggermente sotto misura per scorrimento
        }
        // Smusso in cima
        translate([0, 0, length - 0.8])
            linear_extrude(height = 0.8, scale = 0.8)
                lego_cross_2d(-0.05);
    }
}

// Millerighe a 21 denti per albero servo SG90
module sg90_spline_socket(depth = sg90_socket_depth, clearance = spline_clearance) {
    r_outer = (sg90_spline_od + clearance * 2) / 2;
    r_inner = (sg90_spline_id + clearance * 2) / 2;
    tooth_angle = 360 / sg90_teeth;
    
    union() {
        // Cilindro di base (diametro di nocciolo)
        cylinder(r = r_inner, h = depth + 0.1);
        
        // Denti millerighe angolati
        for (i = [0 : sg90_teeth - 1]) {
            rotate([0, 0, i * tooth_angle]) {
                linear_extrude(height = depth + 0.1) {
                    polygon(points = [
                        [0, 0],
                        [r_outer * cos(tooth_angle * 0.25), r_outer * sin(tooth_angle * 0.25)],
                        [r_outer, 0],
                        [r_outer * cos(-tooth_angle * 0.25), r_outer * sin(-tooth_angle * 0.25)]
                    ]);
                }
            }
        }
        
        // Smusso di imbocco sul fondo per centrare facilmente l'albero
        cylinder(r1 = r_outer + 0.5, r2 = r_inner, h = 0.8);
    }
}

// Corpo cilindrico godronato per ottima presa manuale e resistenza alla torsione
module knurled_body(diameter = body_diameter, height = total_height) {
    ribs = 12;
    union() {
        cylinder(d = diameter, h = height);
        // Costolature perimetrali
        for (i = [0 : ribs - 1]) {
            rotate([0, 0, i * (360 / ribs)])
                translate([diameter / 2, 0, height / 2])
                    cube([0.8, 1.2, height], center = true);
        }
    }
}

// ------------------------------------------------------------------------------
// MODELLO 1: ADATTATORE DIRETTO MILLERIGHE (Direct Spline to Lego Axle)
// ------------------------------------------------------------------------------
module adapter_direct() {
    difference() {
        // Corpo esterno rinforzato
        knurled_body(body_diameter, total_height);
        
        // 1. Scasso millerighe SG90 sul fondo (Z=0)
        translate([0, 0, -0.01])
            sg90_spline_socket(sg90_socket_depth, spline_clearance);
        
        // 2. Foro passante centrale per vite di bloccaggio M2 sull'albero
        translate([0, 0, -0.1])
            cylinder(d = m2_screw_hole, h = total_height + 0.2);
            
        // 3. Sede svasata per testa della vite M2 (raggiungibile dal lato Lego!)
        translate([0, 0, sg90_socket_depth])
            cylinder(d = m2_head_dia, h = 2.5);
        
        // 4. Innesto femmina a croce Lego Technic dall'alto
        translate([0, 0, total_height - lego_socket_depth + 0.01])
            lego_axle_socket(lego_socket_depth, lego_clearance);
    }
}

// ------------------------------------------------------------------------------
// MODELLO 2: ADATTATORE A SQUADRETTA SG90 (Horn Pocket to Lego Axle)
// Utilizza la squadretta bianca a croce originale inclusa nella busta dell'SG90
// Massima robustezza meccanica contro lo sgranamento dei denti.
// ------------------------------------------------------------------------------
module adapter_horn_pocket() {
    pocket_w = 7.6;
    pocket_l = 19.5;
    pocket_h = 3.2;
    flange_dia = 22.0;
    
    difference() {
        union() {
            // Flangia di supporto squadretta
            cylinder(d = flange_dia, h = 4.5);
            // Mozzo superiore per innesto Lego
            translate([0, 0, 4.5])
                cylinder(d = body_diameter + 1.0, h = lego_socket_depth + 2.0);
        }
        
        // Tasca per la squadretta standard SG90
        translate([0, 0, -0.01]) {
            // Alloggiamento corpo centrale squadretta
            cylinder(d = 8.5, h = pocket_h);
            // Alloggiamento bracci della squadretta
            cube([pocket_l, pocket_w, pocket_h * 2], center = true);
            cube([pocket_w, pocket_l, pocket_h * 2], center = true);
        }
        
        // Fori per micro-viti di fissaggio ai fori della squadretta (diametro 1.8mm su raggio 6.5mm)
        for (a = [0, 90, 180, 270]) {
            rotate([0, 0, a])
                translate([6.5, 0, -0.5])
                    cylinder(d = 1.8, h = 8);
        }
        
        // Foro vite centrale M2
        translate([0, 0, -0.1])
            cylinder(d = m2_screw_hole, h = 10);
            
        // Innesto a croce Lego Technic
        translate([0, 0, 4.5 + 2.0])
            lego_axle_socket(lego_socket_depth, lego_clearance);
    }
}

// ------------------------------------------------------------------------------
// MODELLO 3: MASCHIO LEGO AXLE (Spline to Male Axle)
// ------------------------------------------------------------------------------
module adapter_male_axle() {
    union() {
        difference() {
            cylinder(d = body_diameter, h = sg90_socket_depth + 2.5);
            translate([0, 0, -0.01])
                sg90_spline_socket(sg90_socket_depth, spline_clearance);
            translate([0, 0, -0.1])
                cylinder(d = m2_screw_hole, h = 10);
        }
        translate([0, 0, sg90_socket_depth + 2.5])
            lego_axle_male(14.0);
    }
}

// ==============================================================================
// SELETTORE MODELLO DI RENDER
// ==============================================================================
if (MODE == 1) {
    adapter_direct();
} else if (MODE == 2) {
    adapter_horn_pocket();
} else if (MODE == 3) {
    adapter_male_axle();
}
