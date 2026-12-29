# Avvisi legali

## Licenza di questo programma

Copyright (C) 2026 cpierluigi

Questo programma è software libero: puoi ridistribuirlo e/o modificarlo secondo i termini della
**GNU Affero General Public License versione 3** (AGPL-3.0), come pubblicata dalla Free Software Foundation.
Il testo completo è nel file [`LICENSE`](LICENSE).

In breve (il testo che vale è quello della licenza):
- puoi usarlo, copiarlo, modificarlo e darlo ad altri, anche a scuola o al lavoro;
- se lo **dai ad altri** (così com'è o modificato), devi darlo con la stessa licenza, lasciare questi avvisi
  e rendere disponibile il codice sorgente completo;
- se lo **modifichi e lo fai usare ad altri via rete** (per esempio su un server della scuola), devi offrire
  a quegli utenti il codice sorgente della tua versione modificata (sezione 13 della licenza).

La licenza AGPL è obbligatoria perché il programma usa **PyMuPDF / MuPDF**, distribuite da Artifex
con licenza AGPL-3.0 (oppure con licenza commerciale di Artifex).

## Nessuna garanzia

Questo programma è distribuito nella speranza che sia utile, ma **SENZA ALCUNA GARANZIA**, nemmeno
quella implicita di COMMERCIABILITÀ o di IDONEITÀ A UNO SCOPO PARTICOLARE (sezioni 15 e 16 della licenza).
L'autore non risponde di danni, perdite di dati o violazioni derivanti dall'uso del programma.

## Dati personali (GDPR)

- Il programma lavora **solo sul tuo computer**: i documenti non vengono inviati a nessun server,
  con la sola eccezione dell'assistente di Leggi, descritta qui sotto.
  Internet serve solo per installare/aggiornare il programma, scaricare il modello e le lingue OCR,
  o quando chiedi il controllo degli aggiornamenti dalla pagina o tramite AGGIORNA.bat.
- **Avviso di una versione nuova**: una volta al giorno, mentre lo usi, il programma legge da GitHub il
  numero dell'ultima versione. GitHub riceve solo l'indirizzo internet del tuo PC, nessun dato tuo o dei
  documenti. Si spegne dalla pagina Aggiornamenti, togliendo la spunta «Avvisami».
- In Leggi, «Verifica identità» usa internet solo quando lo premi: scarica gli elenchi dei gestori
  dal sito della Commissione europea e da quello del Paese che ha rilasciato il certificato, e chiede
  al gestore se è stato revocato. Il gestore riceve il numero del certificato e l'indirizzo internet
  del tuo PC, mai il documento. Il risultato è un aiuto, non una verifica con valore legale.
- **L'assistente di Leggi** è spento finché non inserisci una tua chiave. Quando gli chiedi qualcosa, il
  testo delle pagine scelte, la domanda e i messaggi precedenti vanno al servizio che hai indicato
  (Google Gemini, OpenRouter o l'indirizzo scritto da te), che li tratta secondo le sue condizioni; con
  OpenRouter arrivano anche a chi fornisce il modello. Email, telefoni, codici fiscali, IBAN, carte e
  password riconosciuti sono sostituiti da segnaposto prima dell'invio, ma il riconoscimento può
  sbagliare e **nomi, indirizzi e il resto del testo partono così come sono**: con dati personali di altri
  verifica di poterlo fare, o anonimizza prima il documento. Dei PDF anonimizzati resta sul PC un'impronta
  (un codice da cui il documento non si ricostruisce): serve a rifiutare l'originale se lo si dà all'assistente. La chiave è conservata cifrata sul PC. Le
  risposte sono scritte da un'intelligenza artificiale e possono essere sbagliate.
- Il confronto usa le revisioni pubbliche del programma e le note di GitHub. I file locali sono
  confrontati sul PC. Se serve, il codice della versione installata viene comunicato a GitHub.
  Data e revisione dell’ultimo controllo del programma sono conservate in LOCALAPPDATA, per copia.
- **L'anonimizzazione automatica non è mai perfetta.** Il programma *aiuta* a trovare i dati personali,
  ma può non trovarne alcuni o trovarne di sbagliati. **Controlla sempre il risultato prima di
  condividere un documento.** La responsabilità del trattamento dei dati resta di chi usa il programma
  (titolare o incaricato del trattamento secondo il Regolamento UE 2016/679).
- I dati sostituiti con pseudonimi («Persona A») possono restare dati personali se una persona è
  comunque riconoscibile dal contesto.
- Le liste personali («copri sempre» / «non coprire mai») restano nel file `liste_personali.json` nella
  cartella del programma e non fanno parte di questa repository. **Attenzione:** se la cartella del programma
  sta su una cartella condivisa (NAS, server, cartella di rete), chi ha accesso a quella cartella può leggere
  anche le liste. In quel caso limita i permessi della cartella oppure non mettere nomi nelle liste.

## Componenti di terze parti

| Componente | Autore | Licenza | Come è incluso |
|---|---|---|---|
| [PyMuPDF](https://github.com/pymupdf/PyMuPDF) / MuPDF | Artifex Software | AGPL-3.0 (o commerciale) | installato con `pip` da INSTALLA.bat |
| [OpenAI Privacy Filter](https://github.com/openai/privacy-filter) (codice `opf`) | OpenAI | Apache 2.0 | copia **non modificata** nella cartella `privacy-filter/` (licenza in `privacy-filter/LICENSE`) |
| Modello OpenAI Privacy Filter | OpenAI | Apache 2.0 (come indicato dal produttore) | scaricato da Hugging Face (`openai/privacy-filter`) quando lo installi da Anonimizza, **non** incluso qui |
| [Tesseract tessdata_best](https://github.com/tesseract-ocr/tessdata_best) (`ita`, `eng`) | Google / Tesseract OCR | Apache 2.0 | file `tessdata/*.traineddata`; altre lingue si scaricano dalla pagina |
| [RapidOCR](https://github.com/RapidAI/RapidOCR) | RapidOCR Authors | Apache 2.0 | installato con `pip` |
| Modelli PP-OCRv6 di [PaddleOCR](https://github.com/PaddlePaddle/PaddleOCR) | Baidu / PaddleOCR | Apache 2.0 | dentro il pacchetto RapidOCR |
| [ONNX Runtime](https://onnxruntime.ai) | Microsoft | MIT | installato con `pip` |
| [OpenCV](https://opencv.org) (`opencv-python-headless`) | OpenCV e contributori | Apache 2.0 (pacchetto: MIT) | installato con `pip` |
| [PyTorch](https://pytorch.org) | Linux Foundation e contributori | BSD 3-Clause | installato con `pip` |
| [python-docx](https://github.com/python-openxml/python-docx) | Steve Canny e contributori | MIT | installato con `pip` |
| [cryptography](https://github.com/pyca/cryptography) | The Python Cryptographic Authority | Apache 2.0 o BSD 3-Clause | installato con `pip` |
| [asn1crypto](https://github.com/wbond/asn1crypto) | Will Bond | MIT | installato con `pip` |
| [fontTools](https://github.com/fonttools/fonttools) | Just van Rossum e contributori | MIT | installato con `pip` |
| [Pillow](https://python-pillow.org) | Jeffrey A. Clark e contributori | MIT-CMU (HPND) | installato con `pip` |
| [huggingface_hub](https://github.com/huggingface/huggingface_hub) | Hugging Face | Apache 2.0 | installato con `pip` |
| [safetensors](https://github.com/huggingface/safetensors) | Hugging Face | Apache 2.0 | installato con `pip` |
| [tiktoken](https://github.com/openai/tiktoken) | OpenAI | MIT | installato con `pip` |
| [NumPy](https://numpy.org) | NumPy Developers | BSD 3-Clause | installato con `pip` |
| [packaging](https://github.com/pypa/packaging) | PyPA | Apache 2.0 o BSD 2-Clause | installato con `pip` |
| [lxml](https://lxml.de) | lxml dev team | BSD 3-Clause | installato con `pip` (serve a python-docx) |

Le librerie installate con `pip` non sono contenute in questa repository: le scarica `INSTALLA.bat` (quelle dell’intelligenza artificiale, la pagina Anonimizza)
da PyPI (e PyTorch da download.pytorch.org), ognuna con la propria licenza. Insieme a quelle elencate
`pip` può installare altre piccole librerie di supporto, anch'esse con licenze libere.

Le licenze Apache 2.0 sono disponibili su <https://www.apache.org/licenses/LICENSE-2.0>.

## Marchi

Microsoft Word è un marchio di Microsoft
Corporation; OpenAI è un marchio di OpenAI. Sono citati solo per descrivere o confrontare le funzioni.
Questo progetto non è affiliato, approvato o sponsorizzato da nessuna di queste aziende.
