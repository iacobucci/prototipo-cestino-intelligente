Il nostro prodotto

Proposizione di valore

Differenziare bene i rifiuti in cucina richiede tempo e attenzione. Davanti a un rifiuto ambiguo si potrebbe essere indecisi, e nel dubbio il tutto finisce spesso nell'indifferenziata. Va aggiunto un problema pratico: tenere quattro o cinque contenitori separati in cucine sempre più piccole.
ICONICO è un cestino intelligente che riduce la raccolta differenziata a un solo gesto: l'utente appoggia dentro il rifiuto, poi il dispositivo lo riconosce e lo smista nello scomparto corretto. L'obiettivo è realizzare un prodotto accessibile, con un prezzo di vendita di 89 €. Per questo si è scelta una meccanica semplice e il riconoscimento viene eseguito direttamente sul dispositivo, evitando i costi ricorrenti e i problemi di privacy legati all'elaborazione video in cloud.
Il prodotto fisico
All'esterno ICONICO sembra un normale cestino compatto ed elegante, che occupa lo spazio di un solo bidone al posto di quattro. La sua tecnologia si trova sotto il coperchio superiore.
Subito sotto l'apertura c'è un piatto semovente, che chiude i vani sottostanti e aiuta a trattenere i cattivi odori. Quando si poggia il rifiuto sul piatto una piccola telecamera interna lo cattura e la tipologia di rifiuto viene identificata. Un LED dedicato rende il riconoscimento indipendente dalla luce della stanza. Quando il materiale è stato identificato, dei servomotori inclinano il piatto e il rifiuto scivola per gravità in uno dei quattro scomparti estraibili. Il piatto torna poi in posizione orizzontale, pronto per l'oggetto successivo.
Il progetto elettronico è volutamente essenziale. Abbiamo puntato a un costo variabile di circa 35 € per unità, e una dotazione ridotta limita anche i possibili punti di guasto. A bordo si trovano:

- un microcontrollore con Wi-Fi e Bluetooth integrati;
- la telecamera rivolta verso il piatto;
- un LED per illuminazione;
- gli attuatori meccanici (servomotori e trasmissioni).

Si tratta di componenti standard, già disponibili sul mercato, per un sistema meno complesso di uno smartphone di fascia bassa.
Il riconoscimento dei rifiuti avviene interamente, ma il dispositivo ha bisogno di collegarsi almeno una volta alla rete Wi-Fi domestica per ricevere gli aggiornamenti sulle regole di raccolta. 

L'applicazione mobile e l'aggiornamento delle regole

Forniamo agli utenti un'applicazione per smartphone, pensata per essere usata in pochi passaggi anche da chi ha poca dimestichezza con la tecnologia.
Per la configurazione iniziale abbiamo scartato la connessione tramite tasto WPS del router, perché presenta vulnerabilità note. Al primo avvio l'app individua il cestino via Bluetooth e gli trasmette direttamente le credenziali della rete domestica. Dall'app l'utente seleziona il proprio comune di residenza e, se vuole, personalizza l'ordine dei quattro scomparti in base alle proprie abitudini.
La connessione abilita il servizio che l'azienda offre per mantenere il prodotto affidabile nel tempo: le regole di raccolta differenziata variano da comune a comune e potrebbero subire cambiamenti negli anni. Sui nostri server manteniamo un database che associa ogni tipologia di oggetto riconosciuto a una delle quattro classi del cestino, secondo le regole del comune dell'utente. Il dispositivo interroga il nostro database periodicamente, quindi la classificazione resta aggiornata senza alcun intervento manuale.

Il modello di intelligenza artificiale

Il componente software centrale del prodotto è il modello di visione artificiale eseguito sul microcontrollore. È anche l'elemento che ci distingue dalle alternative, quindi la sua architettura, dataset e modalità di addestramento restano riservati. Si tratta di una rete neurale convoluzionale, addestrata su un dataset proprietario di immagini di rifiuti domestici e ottimizzata per girare a bassa potenza sull'hardware del dispositivo.
Eseguire il modello in locale ha due vantaggi. Il dispositivo risponde subito e funziona anche in assenza di connessione a internet. Inoltre nessuna immagine ripresa dalla telecamera e nessuna informazione su ciò che l'utente getta lascia l'abitazione: il dispositivo si limita a scaricare le regole di classificazione.
Durante l'uso il modello valuta continuamente ciò che si trova sul piatto e produce una stima di confidenza tra lo stato di riposo (Vuoto) e le classi di rifiuto previste. Per evitare azionamenti mentre l'utente sta ancora posando l'oggetto, il firmware applica una soglia minima di confidenza dell'80%. Il servomotore corrispondente viene comandato solo quando una classe supera la soglia in modo stabile per un breve intervallo.
