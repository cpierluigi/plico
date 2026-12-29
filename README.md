# Plico - Editor PDF

Programma per Windows, in italiano, che lavora **tutto sul tuo computer** (nessun documento va su internet;
fa eccezione l'assistente di Leggi, solo se lo colleghi tu a un servizio e solo quando gli chiedi qualcosa):

- 🏠 **Pagina iniziale**: trascini un file e scegli che cosa farne, ritrovi i recenti, oppure scrivi «timbro», «password», «word»… e arrivi dritto alla funzione.
- 🕵️ **Anonimizza** PDF (anche scansionati), Word e testi: trova nomi, indirizzi, email, telefoni, codici fiscali,
  IBAN… con un modello di intelligenza artificiale open source ([OpenAI Privacy Filter](https://github.com/openai/privacy-filter))
  e un filtro a regole; tu controlli l'elenco e scegli pseudonimi, segnaposto o riquadri neri.
  L’intelligenza artificiale (circa 3 GB da scaricare) si installa e si elimina da questa pagina, solo se ti serve.
  Il modello (circa 3 GB di memoria) si carica solo quando serve, e si spegne da solo quando chiudi la pagina.
- 🗜️ **Comprimi** PDF, anche tanti insieme (immagini in JPEG 2000), e mettici una password.
- 📑 **Pagine**: unisci, dividi, riordina, ruota, togli pagine di PDF e foto.
- 🧹 **Dati nascosti**: togli autore, commenti, revisioni, allegati e script da PDF e Word.
- 🖼️ **Immagini**: foto raddrizzate in PDF, PDF in immagini.
- 🔓 **Sblocca**: salva una copia del PDF senza password e senza blocchi su stampa, copia e modifica. Se il PDF chiede una password per aprirsi, devi conoscerla: il programma non la cerca.
- 📖 **Leggi**: un lettore di PDF con ricerca, indice, miniature, segnalibri, testo da copiare, controllo delle firme digitali (l’identità di chi firma si verifica su richiesta, con gli elenchi ufficiali europei), file firmati .p7m da leggere e da salvare senza la firma, compilazione guidata dei moduli, controllo di accessibilità e per la tipografia, stampa, schermo intero e carta seppia o scura; i file recenti ripartono dalla pagina a cui eri arrivato. Legge anche il testo delle pagine fotografate.
- ✏️ **Modifica**: riscrive i paragrafi di un PDF andando a capo da solo e facendo scendere quello che c'è sotto, trova e sostituisce le parole, sposta, ingrandisce, ruota, duplica, allinea, mette davanti o dietro ed elimina qualsiasi oggetto (linee, disegni, immagini, sfondi) con un clic o un riquadro, cerca nel documento, legge le scansioni e mette in risalto il testo, da copiare e cercare, aggiungi testo, logo, firma, disegni a penna, filigrana e numeri di pagina; riordina, aggiungi, gira, estrai e ritaglia le pagine; metti, cambia o togli i link, aggiungi frecce, note e una password; esporta in Word, Excel, PowerPoint, PDF/A, immagini, pagina web o testo; oppure parti da una pagina bianca o da immagini. Con la lettura comoda leggi il testo grande quanto vuoi, e con il confronto vedi ogni pagina prima e dopo.
- 📝 **Moduli**: trasforma un PDF in un modulo compilabile, con formati, calcoli automatici (anche con formule scritte da te), numeri ammessi e firme.
- 🎓 **Da elenco**: un Excel o un CSV e un PDF, e ottieni un documento compilato per ogni riga (attestati, autorizzazioni).
- 🧳 **Versione portatile**: `python crea_portatile.py` prepara una cartella con Python, librerie e modello già dentro, da copiare su una chiavetta e aprire con AVVIA.bat senza installare nulla.
- 💾 **Salvataggio automatico** in Modifica e Moduli: il lavoro non salvato si riprende, da una copia cifrata che resta sul PC.
- 🔄 **Aggiornamenti** del programma, delle librerie e del modello, con un pulsante; un avviso ti dice quando c'è una versione nuova (una volta al giorno chiede a GitHub solo il numero, e si può spegnere).

## Installazione veloce (consigliata)

**Con un doppio clic:** scarica [`SCARICA_E_INSTALLA.bat`](https://raw.githubusercontent.com/cpierluigi/plico/main/strumenti/SCARICA_E_INSTALLA.bat)
(tasto destro → «Salva link con nome») e aprilo. Per toglierlo, nella cartella `strumenti` del programma c'è **`DISINSTALLA.bat`**.

**Oppure con un comando:** apri **PowerShell** (tasto Start, scrivi «PowerShell», Invio), incolla questo comando e premi Invio:

```powershell
irm https://raw.githubusercontent.com/cpierluigi/plico/main/installa.ps1 | iex
```

Il programma va nella cartella `Plico` del tuo utente, compare l'icona **Plico - Editor PDF** (il procione) sul Desktop e nel menu Start
e parte da solo. La prima volta installa Python (se manca) e le librerie: serve internet, pochi minuti. L’intelligenza artificiale di Anonimizza si aggiunge dopo, dalla sua pagina.

**Per aggiornare** clicca il logo in alto, apri *Aggiornamenti* e premi «Aggiorna tutto». Se hai una versione vecchia, senza quel pulsante, rilancia lo stesso comando: i file del programma vengono sostituiti (quelli vecchi restano in
una cartella `_vecchio_<data>`), mentre le tue liste personali, il modello e le lingue OCR restano.

**Per disinstallare** (toglie il programma, le tue liste, l'ambiente Python, il modello e le icone sul Desktop e nel menu Start;
chiede conferma prima di cancellare):

```powershell
irm https://raw.githubusercontent.com/cpierluigi/plico/main/disinstalla.ps1 | iex
```

Python resta installato: se non ti serve più, toglilo da Impostazioni → App. I documenti creati con il programma
(nella cartella Download) non vengono toccati.

## Installazione a mano

1. Serve Windows 10/11. `INSTALLA.bat` usa il Python che c'è già (dalla 3.10, anche quello del Microsoft Store) e, se manca, installa
   la 3.14. Per la 3.15 controlla da solo se PyTorch e il lettore delle scansioni sono usciti: finché mancano affianca la 3.14.
2. Scarica questa repository (pulsante verde **Code → Download ZIP**) ed estraila in una cartella.
3. Doppio clic su **`AVVIA.bat`**: la prima volta parte da solo `INSTALLA.bat`, che installa le librerie
   (serve internet una volta sola). L’intelligenza artificiale di Anonimizza (circa 3 GB) si installa dalla sua pagina.
4. Si apre il browser su `http://127.0.0.1:8771`. Da qui in poi basta l'icona **Plico - Editor PDF** (il procione) sul Desktop o nel menu Start.

Le istruzioni complete sono in [`LEGGIMI.txt`](LEGGIMI.txt).

## ⚠️ Importante

L'anonimizzazione automatica **non è mai perfetta**: controlla sempre il risultato prima di condividere un documento.
Il programma è fornito **senza alcuna garanzia**. Leggi [`AVVISI_LEGALI.md`](AVVISI_LEGALI.md).

## Licenza

[GNU Affero General Public License v3.0](LICENSE) — vedi [`AVVISI_LEGALI.md`](AVVISI_LEGALI.md) per i componenti di terze parti.

## Per chi modifica il programma

`test\PROVA_TUTTO.bat` prova in circa un minuto il motore, il server e le pagine (con Chrome o Edge) usando documenti inventati.
Per provarlo anche con circa 700 PDF veri di fonti pubbliche, da tenere fuori dal progetto:

```
python test\pdf_veri_scarica.py CARTELLA
python test\pdf_veri.py CARTELLA
```

Restano segnalati pochi file rovinati apposta e tre enormi, troppo lenti. Nessuna di queste prove tocca il modello di intelligenza artificiale e l'OCR. Il numero di versione è in `versione.py`.
