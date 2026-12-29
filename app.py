"""Plico - Editor PDF (versione del prof, fuori dal corso).

Tutto su questo PC, senza mandare nulla su internet:
  /               -> pagina iniziale: un file da trascinare, i recenti, la ricerca fra tutte le funzioni (funzioni.js)
  /anonimizza     -> anonimizzare documenti (PDF anche scansionati, Word, testo) o un testo incollato
  /comprimi       -> comprimere i PDF con la minor perdita di qualita'
  /pagine         -> unire, dividere, riordinare, ruotare, togliere pagine di PDF e foto
  /sblocca        -> copia di un PDF senza password e senza blocchi
  /pulisci        -> togliere i dati nascosti (autore, commenti, revisioni, allegati…) da PDF e Word
  /immagini       -> PDF in immagini e foto (raddrizzate) in PDF
  /leggi          -> lettore: pagine, ricerca, indice, segnalibri, recenti, stampa
  /modifica       -> modifica PDF: testo, immagini, firma, filigrana, pagine (sposta, estrai, ritaglia), Word ed Excel
  /moduli         -> prepara modulo: PDF con campi compilabili (caratteri, dimensioni, interlinea)
  /aggiornamenti  -> cercare versioni nuove e installarle (internet quando premi il pulsante, e una volta al giorno per l'avviso)

Usa OpenAI Privacy Filter (open source, Apache-2.0) + un filtro a regole.
Si avvia con AVVIA.bat. Indirizzo: http://127.0.0.1:8771
"""
import base64
import json
import os
import sys
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, quote, unquote, urlparse

QUI = Path(__file__).resolve().parent
PORTA = int(os.environ.get("ANONIMIZZATORE_PORTA", 8771))
sys.path.insert(0, str(QUI))
import documenti  # noqa: E402
import ia  # noqa: E402
import motore_ia  # noqa: E402
import lingue_ocr  # noqa: E402
import comprimi  # noqa: E402
import gruppo  # noqa: E402
import aggiornamenti  # noqa: E402
import aggiorna  # noqa: E402
import unisci  # noqa: E402
import pulisci  # noqa: E402
import sblocca  # noqa: E402
import immagini  # noqa: E402
import modifica  # noqa: E402
import leggi  # noqa: E402
import assistente  # noqa: E402
import originali  # noqa: E402
import busta  # noqa: E402
import esporta  # noqa: E402
import moduli  # noqa: E402
import bozze  # noqa: E402
import passaggio  # noqa: E402
import elenco  # noqa: E402
import schermo  # noqa: E402
import collegamento  # noqa: E402
from versione import VERSIONE  # noqa: E402
import salva_pdf  # noqa: E402

stato = {"versioni": []}

NUMERO = (f' <small title="Versione {VERSIONE}" style="font-size:.62em;font-weight:500;opacity:.75;white-space:nowrap">v{VERSIONE}</small></h1>').encode()


def _testata(percorso):
    """Quello che segue il titolo, uguale in tutte le pagine: il numero (versione.py) e il menu, con la voce della pagina aperta segnata."""
    percorso = "/pagine" if percorso == "/unisci" else percorso
    return NUMERO + (QUI / "testata.html").read_bytes().replace(f'<a href="{percorso}"'.encode(), f'<a href="{percorso}" aria-current="page"'.encode(), 1)


class Gestore(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _invia(self, codice, corpo, tipo="application/json; charset=utf-8", extra=None):
        dati = corpo.encode("utf-8") if isinstance(corpo, str) else corpo
        if codice == 403 and self.command == "POST" and not getattr(self, "_letto", False):
            self._leggi(0)                       # rifiutata senza leggerla: Windows chiuderebbe la connessione prima della risposta
        self.send_response(codice)
        self.send_header("Content-Type", tipo)
        self.send_header("Content-Length", str(len(dati)))
        self.send_header("Cache-Control", "no-store")
        for k, v in (extra or {}).items():
            self.send_header(k, v)
        try:
            self.end_headers()
            self.wfile.write(dati)
        except ConnectionError:
            # La scheda è stata chiusa o ha annullato una richiesta in corso.
            self.close_connection = True

    def _json(self, codice, oggetto):
        self._invia(codice, json.dumps(oggetto, ensure_ascii=False))

    def _leggi(self, massimo):
        n = int(self.headers.get("Content-Length", 0))
        if n > massimo:
            # leggo e butto via il resto: cosi' il browser riceve il messaggio d'errore invece di «connessione interrotta»
            resto = n
            while resto > 0 and n <= 2 * 1024 ** 3:
                pezzo = self.rfile.read(min(resto, 1024 * 1024))
                if not pezzo:
                    break
                resto -= len(pezzo)
            return None
        self._letto = True
        return self.rfile.read(n)

    def _leggi_json(self, massimo):
        dati = self._leggi(massimo)
        if dati is None:
            raise ValueError("Troppi dati in una volta sola: togli qualche voce dalla lista e riprova.")
        try:
            return json.loads(dati.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            raise ValueError("Richiesta non valida: ricarica la pagina e riprova.")

    def parse_request(self):
        """Prima di tutto: le richieste mandate da un altro sito aperto nel browser non passano, qualunque cosa chiedano
        (spegnere il programma, cambiare le liste...). Il browser scrive sempre da dove vengono, la pagina non puo' mentire."""
        if not super().parse_request():
            return False
        porta = self.server.server_port
        nostri = (f"127.0.0.1:{porta}", f"localhost:{porta}")
        origine = self.headers.get("Origin")
        # i link da un'altra pagina web al programma restano possibili: si apre la pagina e basta
        if self.headers.get("Host", nostri[0]) in nostri and (origine is None or origine in [f"http://{x}" for x in nostri]) \
                and (self.command == "GET" or self.headers.get("Sec-Fetch-Site") in (None, "same-origin", "none")):
            return True
        self.close_connection = True
        self._json(403, {"errore": "Richiesta non valida."})
        return False

    def do_GET(self):
        url = urlparse(self.path)
        pagine = {"/": "inizio.html", "/anonimizza": "anonimizza.html", "/comprimi": "comprimi.html", "/aggiornamenti": "aggiornamenti.html",
                  "/pagine": "unisci.html", "/unisci": "unisci.html", "/pulisci": "pulisci.html", "/sblocca": "sblocca.html", "/immagini": "immagini.html",
                  "/modifica": "modifica.html", "/leggi": "leggi.html", "/moduli": "moduli.html"}
        if url.path in ("/favicon.ico", "/logo.png"):
            return self._invia(200, (QUI / "logo.png").read_bytes(), "image/png")
        if url.path in ("/passaggio.js", "/bozze.js", "/elenco.js", "/interfaccia.js", "/schermo.js", "/aspetto.js", "/password.js", "/p7m.js", "/firma.js", "/qr.js", "/timbri.js", "/compila.js", "/formule.js", "/controlla.js", "/trasforma.js", "/appunti.js", "/tasto_destro.js", "/menu_modifica.js", "/menu.js", "/testata.js", "/funzioni.js", "/recenti.js", "/inizio.js", "/collega.js", "/avviso.js", "/leggi.js", "/assistente.js", "/interfaccia.css", "/testata.css", "/inizio.css", "/leggi.css"):
            try:
                return self._invia(200, (QUI / url.path[1:]).read_bytes(),
                                   ("text/css" if url.path.endswith(".css") else "text/javascript") + "; charset=utf-8")
            except FileNotFoundError:
                return self._invia(404, "{}")
        if url.path in ("/leggi/pagina", "/leggi/pdf"):
            return self._leggi_pagina(url)
        if url.path in pagine:
            try:
                self._invia(200, (QUI / pagine[url.path]).read_bytes().replace(b"</h1>", _testata(url.path), 1), "text/html; charset=utf-8")
            except OSError:
                self._invia(500, f"<meta charset='utf-8'><p>Manca il file {pagine[url.path]}: il programma è incompleto. "
                                 "Rilancia SCARICA_E_INSTALLA.bat: liste e modello restano.</p>", "text/html; charset=utf-8")
        elif url.path == "/aggiornamenti/controlla":
            try:
                stato["versioni"] = aggiornamenti.controlla()
                self._json(200, stato["versioni"])
            except Exception as e:
                self._json(200, {"errore": f"{type(e).__name__}: {e}"})
        elif url.path == "/aggiornamenti/avviso":    # una volta al giorno va su internet: solo per la nostra pagina
            self._json(200, aggiornamenti.avviso()) if self._dalla_pagina() else self._json(403, {"errore": "Richiesta non valida."})
        elif url.path == "/aggiornamenti/copie":
            self._json(200, aggiorna.copie_vecchie())
        elif url.path == "/aggiornamenti/stato":
            self._json(200, aggiorna.leggi_stato())
        elif url.path == "/stato":
            if url.query == "pagina":            # Anonimizza e' aperta: il modello non si spegne
                ia.pagina_aperta()
            altro = {"ia": motore_ia.stato()} if url.query == "pagina" else {}
            self._json(200, {**ia.stato(), **altro, "pid": os.getpid(), "versione": VERSIONE})
        elif url.path == "/documenti/stato":
            self._json(200, documenti.stato(parse_qs(url.query).get("id", [""])[0]))
        elif url.path == "/documenti/controllo":
            self._json(200, documenti.controllo(parse_qs(url.query).get("id", [""])[0]))
        elif url.path == "/liste":
            self._json(200, documenti.carica_liste())
        elif url.path == "/bozze":
            self._json(200, bozze.elenco(parse_qs(url.query).get("tipo", [None])[0]))
        elif url.path == "/info":
            if not self._dalla_pagina():
                return self._json(403, {"errore": "Richiesta non valida."})
            testi = {}
            for voce, f in (("novita", "NOVITA.md"), ("guida", "LEGGIMI.txt")):
                try:
                    testi[voce] = (QUI / f).read_text(encoding="utf-8-sig")
                except OSError:
                    testi[voce] = ""
            self._json(200, {"versione": VERSIONE, "cartella": str(QUI), **testi})
        elif url.path == "/lingue":
            self._json(200, lingue_ocr.elenco())
        else:
            self._invia(404, "{}")

    def do_POST(self):
        try:
            if self.path == "/documenti/analizza":
                return self._analizza_documento()
            if self.path == "/documenti/crea":
                return self._crea_documento()
            if self.path == "/documenti/anteprima":
                r = self._leggi_json(5 * 1024 * 1024)
                return self._json(200, documenti.anteprima(r["id"], r["elementi"], r.get("opzioni")))
            if self.path == "/liste":
                r = self._leggi_json(20 * 1024 * 1024)
                if r is None:
                    raise ValueError("Liste troppo grandi: non salvate (quelle salvate sono rimaste come prima).")
                return self._json(200, documenti.salva_liste(r))
            if self.path == "/lingue/scegli":
                return self._json(200, lingue_ocr.scegli((self._leggi_json(64 * 1024) or {}).get("lingue")))
            if self.path == "/lingue/scarica":
                return self._json(200, lingue_ocr.scarica((self._leggi_json(64 * 1024) or {}).get("codice", "")))
            if self.path == "/comprimi/pdf":
                return self._comprimi()
            if self.path == "/comprimi/cartella":                # piu' PDF insieme: una cartella nuova, poi un file alla volta
                r = self._leggi_json(1000) or {}
                return self._json(200, gruppo.nuova(r.get("dove"))) if self._dalla_pagina() else self._json(403, {"errore": "Richiesta non valida."})
            if self.path == "/comprimi/gruppo":
                dati = self._leggi_o_errore()
                if not self._dalla_pagina():
                    return self._json(403, {"errore": "Richiesta non valida."})
                return self._json(200, gruppo.uno(self._nome(), dati, self.headers.get("X-Livello", "alta"), unquote(self.headers.get("X-Password", ""))))
            if self.path == "/aggiornamenti/elimina_copie":
                nomi = (self._leggi_json(64 * 1024) or {}).get("nomi") or []
                if not self._dalla_pagina():
                    return self._json(403, {"errore": "Richiesta non valida."})
                return self._json(200, aggiorna.elimina_copie(nomi))
            if self.path == "/aggiornamenti/avviso":
                if not self._dalla_pagina():
                    return self._json(403, {"errore": "Richiesta non valida."})
                return self._json(200, aggiornamenti.scegli_avviso((self._leggi_json(1000) or {}).get("attivo") is True))
            if self.path == "/aggiornamenti/avvia":
                return self._aggiorna()
            if self.path == "/chiudi":
                self._json(200, {"ok": True})
                # spengo dopo aver risposto (shutdown aspetta la fine di serve_forever: va in un altro thread)
                threading.Thread(target=stato["server"].shutdown, daemon=True).start()
                return
            if self.path == "/passaggio":                        # il PDF aperto passa a un altro strumento
                dati = self._leggi_o_errore()
                return self._json(200, passaggio.lascia(self._nome(), dati)) if self._dalla_pagina() else self._json(403, {"errore": "Richiesta non valida."})
            if self.path == "/passaggio/ritira":
                codice = (self._leggi_json(1000) or {}).get("codice")
                if not self._dalla_pagina():
                    return self._json(403, {"errore": "Richiesta non valida."})
                r = passaggio.ritira(codice)
                return self._file(r[1], r[0], "application/pdf", {}) if r else self._json(404, {"errore": "La copia non c’è più."})
            if self.path == "/unisci/carica":
                return self._json(200, unisci.carica(self._nome(), self._leggi_o_errore()))
            if self.path == "/unisci/crea":
                r = self._leggi_json(10 * 1024 * 1024) or {}
                base = (r.get("nome") or "documento.pdf").strip().rsplit(".", 1)[0] or "documento"
                if r.get("dividi"):
                    dati, info = unisci.dividi(r.get("sequenza") or [], base)
                    return self._file(dati, base + "_pagine.zip", "application/zip", info)
                dati, info = unisci.crea(r.get("sequenza") or [])
                return self._file(dati, base + ".pdf", "application/pdf", info)
            if self.path == "/pulisci/analizza":
                return self._json(200, pulisci.analizza(self._nome(), self._leggi_o_errore()))
            if self.path == "/pulisci/crea":
                nome = self._nome()
                dati, nuovo_nome, rimasti = pulisci.pulisci(nome, self._leggi_o_errore(),
                                                            self.headers.get("X-Svuota-Campi") == "1")
                mime = "application/pdf" if nome.lower().endswith(".pdf") else \
                    "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
                return self._file(dati, nuovo_nome, mime, rimasti)
            if self.path == "/icona":
                if not self._dalla_pagina():
                    return self._json(403, {"errore": "Richiesta non valida."})
                fatto = collegamento.crea(forza=True)
                return self._json(200, {"messaggio": "Fatto: l’icona è sul Desktop e nel menu Start." if len(fatto) == 2 else
                                        "Icona creata solo in parte: guarda sul Desktop e nel menu Start." if fatto else "Non sono riuscito a creare l’icona."})
            if self.path in ("/modello/carica", "/modello/spegni", "/modello/installa", "/modello/annulla", "/modello/elimina"):
                self._leggi(1024)
                if not self._dalla_pagina():
                    return self._json(403, {"errore": "Richiesta non valida."})
                if self.path == "/modello/annulla":
                    motore_ia.annulla()
                    return self._json(200, {"errore": None})
                if self.path in ("/modello/installa", "/modello/elimina"):
                    if aggiorna.in_corso():
                        return self._json(200, {"errore": "C’è un aggiornamento in corso: riprova quando ha finito."})
                    try:
                        motore_ia.installa() if self.path == "/modello/installa" else motore_ia.elimina()
                    except motore_ia.Errore as e:
                        return self._json(200, {"errore": str(e)})
                    return self._json(200, {"errore": None})
                if self.path == "/modello/carica":
                    ia.carica()
                elif not ia.spegni():
                    return self._json(200, {"errore": "C’è un’analisi in corso: spegni l’IA quando ha finito."})
                return self._json(200, {"errore": ia.stato()["errore"]})
            if self.path == "/p7m":              # il documento che sta dentro la busta firmata
                id_, nome, dati = busta.carica(self._nome(), self._leggi_o_errore())
                return self._file(dati, nome, "application/octet-stream", {"id": id_, "pdf": b"%PDF-" in dati[:1024]})
            if self.path == "/sblocca/analizza":
                return self._json(200, sblocca.analizza(self._nome(), self._leggi_o_errore()))
            if self.path == "/sblocca":
                dati = self._leggi_o_errore()
                if not self._dalla_pagina():
                    return self._json(403, {"errore": "Richiesta non valida."})
                return self._file(sblocca.togli(self._nome(), dati, unquote(self.headers.get("X-Password", ""))), self._nome(), "application/pdf", {})
            if self.path == "/immagini/da_pdf":
                dati, nome, mime, info = immagini.da_pdf(self._nome(), self._leggi_o_errore(),
                                                         self.headers.get("X-Qualita", "buona"), self.headers.get("X-Formato", "jpg"))
                return self._file(dati, nome, mime, info)
            if self.path == "/immagini/a_pdf":
                r = self._leggi_json(400 * 1024 * 1024)
                if r is None:
                    raise ValueError("Troppe foto insieme: dividile in due PDF.")
                foto = [base64.b64decode(x) for x in r.get("immagini") or []]
                dati, info = immagini.a_pdf(foto, r.get("pagina", "a4"))
                base = (r.get("nome") or "foto.pdf").strip().rsplit(".", 1)[0] or "foto"
                return self._file(dati, base + ".pdf", "application/pdf", info)
            if self.path.startswith("/bozze/"):
                return self._bozze()
            if self.path == "/modifica/nuovo":
                r = self._leggi_json(400 * 1024 * 1024)
                if r is None:
                    raise ValueError("Troppe immagini insieme: dividile in due PDF.")
                if "immagini" in r:
                    dati, info = immagini.a_pdf([base64.b64decode(x) for x in r["immagini"] or []], r.get("pagina", "a4"))
                else:
                    dati, info = immagini.bianco(r.get("formato", "a4"), bool(r.get("orizzontale")), r.get("pagine", 1))
                return self._file(dati, "nuovo.pdf", "application/pdf", info)
            if self.path.startswith("/assistente/"):
                r = self._leggi_json(100_000) or {}
                if not self._dalla_pagina():
                    return self._json(403, {"errore": "Richiesta non valida."})
                cosa = self.path.rsplit("/", 1)[1]
                if cosa == "impostazioni":
                    return self._json(200, assistente.impostazioni())
                if cosa == "salva":
                    return self._json(200, assistente.salva(r))
                if cosa == "dimentica":
                    return self._json(200, assistente.dimentica(r.get("servizio")))
                if cosa == "modelli":
                    return self._json(200, assistente.modelli(r.get("servizio")))
                return self._invia(404, "{}")
            if self.path.startswith("/leggi/"):
                return self._lettore()
            if self.path == "/modifica/carica":
                return self._json(200, modifica.carica(self._nome(), self._leggi_o_errore(), self._id_richiesto()))
            if self.path in ("/modifica/sfondo", "/modifica/figura"):
                r = self._leggi_json(2 * 1024 * 1024) or {}
                if self.path.endswith("figura"):
                    return self._json(200, modifica.figura(r.get("id", ""), r.get("pagina", 0), r.get("indice", 0)))
                return self._json(200, modifica.sfondo(r.get("id", ""), r.get("pagina", 0), r.get("righe") or [], r.get("figure") or [],
                                                       r.get("zoom") or 1.8, r.get("codici") or [], r.get("mossi") or None))
            if self.path in ("/modifica/pezzo", "/modifica/ritratto"):
                r = self._leggi_json(80 * 1024 * 1024)
                if r is None:
                    raise ValueError("È troppo grande da copiare tutto insieme.")
                if self.path.endswith("pezzo"):
                    return self._json(200, modifica.pezzo(r.get("id", ""), r))
                return self._file(modifica.ritratto(r.get("id", ""), r), "copia.png", "image/png", {})
            if self.path == "/modifica/colore":
                r = self._leggi_json(1000) or {}
                return self._json(200, modifica.colore(r.get("id", ""), r.get("pagina", 0), r.get("indice", -1)))
            if self.path in ("/modifica/oggetti", "/modifica/leggi"):
                r = self._leggi_json(1000) or {}
                fai = modifica.oggetti_pagina if self.path.endswith("oggetti") else modifica.leggi_scansione
                return self._json(200, fai(r.get("id", ""), r.get("pagina", 0)))
            if self.path == "/modifica/aggiungi":
                return self._json(200, modifica.pagine_nuove("altro_pdf", self.headers.get("X-Id", ""), self._nome(), self._leggi_o_errore()))
            if self.path in ("/modifica/bianca", "/modifica/ruota", "/modifica/attuale"):
                r = self._leggi_json(80 * 1024 * 1024)
                if r is None:
                    raise ValueError("Troppe immagini in una volta sola: salva il PDF, riaprilo e poi gira le pagine.")
                if self.path.endswith("attuale"):
                    return self._file(modifica.attuale(r.get("id", "")), "documento.pdf", "application/pdf", {})
                if self.path.endswith("ruota"):
                    return self._json(200, modifica.pagine_nuove("ruota", r.get("id", ""), r))
                return self._json(200, modifica.pagine_nuove("bianca", r.get("id", ""), r.get("pagina", 0)))
            if self.path == "/modifica/cerca":
                r = self._leggi_json(80 * 1024 * 1024)
                if r is None:
                    raise ValueError("Troppe immagini in una volta sola: salva il PDF, riaprilo e poi cerca.")
                return self._json(200, modifica.cerca(r.get("id", ""), r))
            if self.path == "/modifica/parole":
                r = self._leggi_json(80 * 1024 * 1024)
                if r is None:
                    raise ValueError("Troppe immagini in una volta sola: salva il PDF, riaprilo e riprova.")
                return self._json(200, modifica.parole(r.get("id", ""), r))
            if self.path == "/modifica/ricercabile":
                r = self._leggi_json(80 * 1024 * 1024)
                if r is None:
                    raise ValueError("Il documento è troppo lungo: dividilo prima con «Pagine».")
                dati, info = modifica.rendi_ricercabile(r.get("id", ""), r.get("letto"))
                return self._file(dati, str(r.get("nome") or "documento.pdf"), "application/pdf", info)
            if self.path == "/modifica/confronta":
                r = self._leggi_json(80 * 1024 * 1024)
                if r is None:
                    raise ValueError("Troppe immagini in una volta sola: salva il PDF, poi riaprilo.")
                return self._json(200, modifica.confronta(r.get("id", ""), r))
            if self.path == "/modifica/crea":
                r = self._leggi_json(80 * 1024 * 1024)
                if r is None:
                    raise ValueError("Troppe immagini in una volta sola: salva, poi riapri il PDF e aggiungi le altre.")
                dati, info = modifica.crea(r.get("id", ""), r)
                base = (r.get("nome") or "documento.pdf").strip().rsplit(".", 1)[0] or "documento"
                return self._file(dati, base + ("_protetto.pdf" if r.get("protezione") else ".pdf" if r.get("nuovo") else "_modificato.pdf"), "application/pdf", info)
            if self.path == "/modifica/estrai":
                r = self._leggi_json(80 * 1024 * 1024)
                if r is None:
                    raise ValueError("Troppe immagini in una volta sola: salva il PDF, poi riaprilo ed estrai le pagine.")
                dati, info, nome, mime = modifica.estrai(r.get("id", ""), r)
                return self._file(dati, nome, mime, info)
            if self.path == "/modifica/esporta":
                r = self._leggi_json(80 * 1024 * 1024)
                if r is None:
                    raise ValueError("Troppe immagini in una volta sola: salva il PDF, poi riaprilo ed esportalo.")
                dati, info, est, mime = esporta.da_modifica(r.get("id", ""), r)
                base = (r.get("nome") or "documento.pdf").strip().rsplit(".", 1)[0] or "documento"
                return self._file(dati, base + est, mime, info)
            if self.path == "/moduli/carica":
                return self._json(200, moduli.carica(self._nome(), self._leggi_o_errore(), self._id_richiesto()))
            if self.path == "/schermo":
                r = self._leggi_json(10_000) or {}
                if not self._dalla_pagina():
                    return self._json(403, {"errore": "Richiesta non valida."})
                return self._json(200, {"premuto": schermo.premi(str(r.get("titolo") or ""))})
            if self.path == "/moduli/elenco/leggi":
                dati = self._leggi(30 * 1024 * 1024)
                if dati is None:
                    raise ValueError("L'elenco è troppo grande (massimo 30 MB).")
                return self._json(200, {**elenco.leggi(self._nome(), dati), "caratteri": modifica.famiglie()})
            if self.path == "/moduli/elenco/crea":
                r = self._leggi_json(60 * 1024 * 1024)
                if r is None:
                    raise ValueError("Troppi dati in una volta sola: dividi l'elenco.")
                if r.get("uscita") == "cartella" and not self._dalla_pagina():       # scrive sul disco
                    return self._json(403, {"errore": "Richiesta non valida."})
                dati, info, nome, mime = elenco.crea(r.get("id", ""), r)
                return self._json(200, info) if dati is None else self._file(dati, nome, mime, info)
            if self.path == "/moduli/elenco/apri":
                self._leggi_json(1000)
                if not self._dalla_pagina():
                    return self._json(403, {"errore": "Richiesta non valida."})
                elenco.apri_cartella()
                return self._json(200, {})
            if self.path == "/moduli/crea":
                r = self._leggi_json(20 * 1024 * 1024)
                if r is None:
                    raise ValueError("Troppi campi in una volta sola.")
                dati, info = moduli.crea(r.get("id", ""), r.get("campi") or [], r.get("firme") or {},
                                         blocca_calcoli=r.get("bloccaCalcoli") is True)
                base = (r.get("nome") or "modulo.pdf").strip().rsplit(".", 1)[0] or "modulo"
                return self._file(dati, base + "_compilabile.pdf", "application/pdf", info)
        except salva_pdf.Scaduto as e:
            return self._invia(200, json.dumps({"errore": str(e)}, ensure_ascii=False), extra={"X-Scaduto": "1"})
        except salva_pdf.ServePassword as e:
            return self._invia(200, json.dumps({"errore": str(e)}, ensure_ascii=False), extra={"X-Serve-Password": "1"})
        except ValueError as e:          # errori spiegati in italiano (file sbagliato, pagine non valide…)
            return self._json(200, {"errore": str(e)})
        except Exception as e:          # errore imprevisto: messaggio in italiano, dettaglio tecnico nel registro
            import traceback
            traceback.print_exc()
            return self._json(200, {"errore": "Non sono riuscito a completare l'operazione: il file potrebbe essere "
                                               f"rovinato o di un tipo non previsto. (Dettaglio tecnico: {type(e).__name__})"})
        self._invia(404, "{}")

    def _dalla_pagina(self):
        """Solo dalla nostra pagina: un altro sito aperto nel browser non puo' mandare questa intestazione."""
        porta = self.server.server_port
        return self.headers.get("X-Anonimizzatore") == "1" and self.headers.get("Host") in (f"127.0.0.1:{porta}", f"localhost:{porta}")

    def _leggi_pagina(self, url):
        """Un'immagine o il PDF intero per la stampa: li chiede il browser da solo, il codice del file fa da permesso."""
        q = {k: v[0] for k, v in parse_qs(url.query).items()}
        try:
            if url.path.endswith("pdf"):
                return self._invia(200, leggi.pdf(q.get("id")), "application/pdf", {"X-Content-Type-Options": "nosniff"})
            return self._invia(200, leggi.immagine(q.get("id"), int(q.get("n", 0)), float(q.get("z", 1))), "image/jpeg")
        except salva_pdf.Scaduto as e:
            self._invia(404, json.dumps({"errore": str(e)}, ensure_ascii=False), extra={"X-Scaduto": "1"})
        except Exception as e:                   # pagina rovinata: la pagina web lo scrive al suo posto
            self._invia(422, json.dumps({"errore": f"Pagina non leggibile ({type(e).__name__})."}, ensure_ascii=False))

    def _lettore(self):
        if self.path == "/leggi/carica":
            dati = self._leggi_o_errore()
            return self._json(200, leggi.carica(self._nome(), dati, self._id_richiesto(), self.headers.get("X-Busta")))
        r = self._leggi_json(80 * 1024 * 1024)
        id_, cosa = r.get("id"), self.path.rsplit("/", 1)[1]
        if cosa == "testo":
            return self._json(200, leggi.testo(id_, r.get("pagina", 0)))
        if cosa == "solo_firme":
            return self._json(200, leggi.solo_firme(r.get("busta")))
        if cosa == "firme":
            return self._json(200, leggi.firme_digitali(id_))
        if cosa == "identita":                   # va su internet: solo se lo chiede la nostra pagina
            return self._json(200, leggi.identita_firme(id_)) if self._dalla_pagina() else self._json(403, {"errore": "Richiesta non valida."})
        if cosa == "assistente":                 # va su internet col testo delle pagine: solo se lo chiede la nostra pagina
            if not self._dalla_pagina():
                return self._json(403, {"errore": "Richiesta non valida."})
            return self._json(200, assistente.chiedi(id_, r.get("compito"), r.get("domanda"), r.get("storia"), r.get("da"), r.get("a")))
        if cosa == "cerca":
            return self._json(200, leggi.cerca(id_, r.get("testo"), r.get("da")))
        if cosa == "scansioni":
            return self._json(200, leggi.scansioni(id_, r.get("da")))
        if cosa == "riconosci":
            return self._json(200, leggi.riconosci(id_, r.get("pagina", 0)))
        if cosa == "ricercabile":
            dati, info = leggi.rendi_ricercabile(id_, r.get("letto"))
            return self._file(dati, "documento.pdf", "application/pdf", info)
        if cosa == "comoda":
            return self._json(200, {"html": leggi.comoda(id_)})
        if cosa == "modulo":
            return self._json(200, leggi.modulo(id_))
        if cosa == "rispondi":
            return self._json(200, leggi.rispondi(id_, r.get("valori")))
        if cosa == "controlla":
            return self._json(200, leggi.controlli(id_, r.get("cosa")))
        if cosa == "corretto":
            return self._file(leggi.corretto(id_, r), "documento.pdf", "application/pdf", {})
        if cosa == "compilato":
            return self._file(leggi.compilato(id_, bool(r.get("blocca"))), "modulo.pdf", "application/pdf", {})
        self._invia(404, "{}")

    def _id_richiesto(self):
        id_ = self.headers.get("X-Id")
        return id_ if bozze.id_valido(id_) else None

    def _bozze(self):
        r = self._leggi_json(120 * 1024 * 1024)
        if not self._dalla_pagina():
            return self._json(403, {"errore": "Richiesta non valida."})
        if self.path == "/bozze/salva":
            return self._json(200, bozze.salva(r))
        if self.path == "/bozze/apri":
            return self._json(200, bozze.apri(r.get("id")))
        if self.path == "/bozze/pdf":
            return self._invia(200, bozze.pdf(r.get("id")), "application/pdf")
        if self.path == "/bozze/elimina":
            return self._json(200, bozze.elimina(r.get("id")))
        if self.path == "/bozze/attivo":
            return self._json(200, bozze.accendi(r.get("attivo") is True))
        self._invia(404, "{}")

    def _aggiorna(self):
        richiesta = self._leggi_json(64 * 1024) or {}
        if not self._dalla_pagina():
            return self._json(403, {"errore": "Richiesta non valida."})
        scelti = richiesta.get("cosa") or []
        # la versione da installare e' quella trovata dal controllo, non un dato che arriva da fuori
        buoni = [r for r in stato["versioni"] if r.get("possibile") and ("programma" if r.get("programma") else r["id"]) in scelti]
        if not buoni:
            raise ValueError("Niente da aggiornare: premi di nuovo «Controlla adesso».")
        if aggiorna.in_corso():
            raise ValueError("C'è già un aggiornamento in corso.")
        if motore_ia.stato()["in_corso"]:
            raise ValueError("Sto installando l'IA di Anonimizza: aggiorna quando ha finito.")
        aggiorna.avvia_in_sottofondo(next((r["sha"] for r in buoni if r.get("programma")), None),
                                     [r["id"] for r in buoni if not r.get("programma")])
        self._json(200, {"ok": True})

    def _analizza_documento(self):
        if int(self.headers.get("Content-Length", 0)) > 60 * 1024 * 1024:
            self._leggi(0)                       # butto via i dati, poi rispondo
            return self._json(413, {"errore": "File troppo grande (massimo 40 MB)."})
        richiesta = self._leggi_json(60 * 1024 * 1024)
        dati = base64.b64decode(richiesta["dati"])
        if richiesta["nome"].lower().endswith(".pdf"):
            salva_pdf.apri(dati).close()         # se serve, la password si chiede subito
        if not ia.prenota():
            return self._json(200, {"senza_modello": True, "errore": ia.stato()["errore"] or "Il modello non è caricato: caricalo da Anonimizza e riprova."})
        try:
            lavoro = documenti.avvia_analisi(richiesta["nome"], dati, ia)
        except BaseException:
            ia.libera()                          # se parte, la libera l'analisi quando ha finito
            raise
        self._json(200, {"id": lavoro})

    def _crea_documento(self):
        richiesta = self._leggi_json(5 * 1024 * 1024)
        # il file vero si ricontrolla anche con l'OCR (pixel delle pagine scansionate); l'anteprima no, per velocita'
        opzioni = {**(richiesta.get("opzioni") or {}), "controllo_ocr": True}
        dati, nome, tipo, non_trovati, _ = documenti.crea(richiesta["id"], richiesta["elementi"], opzioni)
        if tipo == "application/pdf":            # prima di consegnare la copia: da adesso l'assistente rifiuta l'originale
            originali.ricorda(documenti.lavori[richiesta["id"]]["dati"], dati)
        self._invia(200, dati, tipo, {
            "Content-Disposition": f"attachment; filename*=UTF-8''{quote(nome)}",
            "X-Nome-File": quote(nome),
            "X-Non-Trovati": quote(json.dumps(non_trovati[:50], ensure_ascii=False)),
        })

    def _nome(self):
        return unquote(self.headers.get("X-Nome", "documento.pdf"))

    def _leggi_o_errore(self):
        dati = self._leggi(300 * 1024 * 1024)
        if dati is None:
            raise ValueError("File troppo grande (massimo 300 MB).")
        return dati

    def _file(self, dati, nome, mime, info):
        self._invia(200, dati, mime, {
            "Content-Disposition": f"attachment; filename*=UTF-8''{quote(nome)}",
            "X-Nome-File": quote(nome),
            "X-Info": quote(json.dumps(info, ensure_ascii=False)),
        })

    def _comprimi(self):
        dati = self._leggi(300 * 1024 * 1024)
        if dati is None:
            return self._json(413, {"errore": "File troppo grande (massimo 300 MB)."})
        nome = unquote(self.headers.get("X-Nome", "documento.pdf"))
        pdf, info = gruppo.prepara(dati, self.headers.get("X-Livello", "alta"), unquote(self.headers.get("X-Password", "")))
        nuovo_nome = nome.rsplit(".", 1)[0] + ("" if info["originale"] else "_compresso") + ("_protetto" if info["protetto"] else "") + ".pdf"
        self._invia(200, pdf, "application/pdf", {
            "Content-Disposition": f"attachment; filename*=UTF-8''{quote(nuovo_nome)}",
            "X-Nome-File": quote(nuovo_nome),
            "X-Info": quote(json.dumps(info, ensure_ascii=False)),
        })


class Server(ThreadingHTTPServer):
    """Su Windows il server standard puo' aprire DUE volte la stessa porta (SO_REUSEADDR):
    cosi' un secondo avvio partirebbe in doppio. Qui la porta e' esclusiva."""
    request_queue_size = 64  # raffiche di connessioni dalle miniature e dalle schede aperte
    allow_reuse_address = False
    daemon_threads = True

    def server_bind(self):
        import socket
        if hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
            self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        super().server_bind()


def _registro_se_senza_finestra():
    """Avviato senza finestra (pythonw): i messaggi e gli errori vanno in un file di registro."""
    if sys.stdout is not None and sys.stderr is not None:
        # con la finestra: un carattere che la finestra non sa scrivere non deve mai bloccare il programma
        for flusso in (sys.stdout, sys.stderr):
            try:
                flusso.reconfigure(errors="replace")
            except Exception:
                pass
        return
    import cartella_dati
    cartella = cartella_dati.cartella()
    cartella.mkdir(parents=True, exist_ok=True)
    reg = cartella / "registro.txt"
    if reg.exists() and reg.stat().st_size > 1_000_000:      # non lo lascio crescere all'infinito
        reg.replace(cartella / "registro_vecchio.txt")
    f = open(reg, "a", encoding="utf-8", buffering=1)
    import time
    f.write(f"\n=== avvio {time.strftime('%d/%m/%Y %H:%M:%S')} ===\n")
    sys.stdout = sys.stderr = f


def _bat_spostati(qui=QUI):
    """Dalla 1.12 questi file stanno in «strumenti»: dopo un aggiornamento toglie le copie rimaste fuori."""
    if (qui / "motore_ia.py").is_file():         # dalla 1.26 il modello lo scarica lui
        try:
            (qui / "scarica_modello.py").unlink(missing_ok=True)
        except OSError:
            pass
    for nome in ("AVVIA_CON_FINESTRA", "AGGIORNA", "CREA_ZIP", "DISINSTALLA", "SCARICA_E_INSTALLA"):
        if (qui / "strumenti" / f"{nome}.bat").is_file():
            try:
                (qui / f"{nome}.bat").unlink(missing_ok=True)
            except OSError:
                pass                                                # in uso: si riprova la prossima volta


def main():
    _registro_se_senza_finestra()
    _bat_spostati()
    url = f"http://127.0.0.1:{PORTA}"
    try:
        server = Server(("127.0.0.1", PORTA), Gestore)
    except OSError:
        # e' gia' acceso (doppio clic su AVVIA una seconda volta): apro solo il browser
        print("Il programma è già acceso: apro il browser.")
        if os.environ.get("ANONIMIZZATORE_NO_BROWSER") != "1":
            webbrowser.open(url)
        return
    stato["server"] = server
    if os.environ.get("ANONIMIZZATORE_NO_BROWSER") == "1":       # riaperto da un aggiornamento
        ia.carica(prova=True)                    # aggiorna.py aspetta di sapere se il modello funziona, se no rimette i file di prima
    threading.Thread(target=collegamento.crea, daemon=True).start()
    print(f"\n  Plico - Editor PDF {VERSIONE}: {url}\n"
          f"  Per chiudere: pulsante «Chiudi il programma» nella pagina.\n")
    if os.environ.get("ANONIMIZZATORE_NO_BROWSER") != "1":
        webbrowser.open(url)
    server.serve_forever()
    motore_ia.annulla()                          # il modello a meta' riprende la prossima volta
    ia.spegni(anche_al_lavoro=True)
    print("Programma chiuso.")


if __name__ == "__main__":
    main()
