"""L'IA che si scarica da Anonimizza (motore_ia.py): un Hugging Face finto su questo computer e nessun pip vero."""
import hashlib
import json
import tempfile
import threading
import time
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from unittest import mock

import aggiornamenti
import ia
import motore_ia

GRANDE = bytes(range(256)) * 8000


class Finto(BaseHTTPRequestHandler):
    """Pubblica il modello; «taglia» fa cadere la linea a meta' del file grande, «muto» poi non risponde piu', «rovina» lo manda sbagliato."""
    file, sha, taglia, muto, rovina, chiesti = {}, "a1", 0, False, False, []

    def do_GET(self):
        c = type(self)
        if self.path.startswith("/api/"):
            voci = [{"rfilename": "original/" + n, "size": len(d), "blobId": hashlib.sha1(b"blob %d\0" % len(d) + d).hexdigest(),
                     **({"lfs": {"sha256": hashlib.sha256(d).hexdigest()}} if n.endswith("safetensors") else {})} for n, d in c.file.items()]
            corpo, codice = json.dumps({"sha": c.sha, "siblings": voci + [{"rfilename": "README.md"}]}).encode(), 200
        else:
            nome, da = self.path.rsplit("/", 1)[1], self.headers.get("Range")
            da = int(da[6:-1]) if da else 0
            c.chiesti.append((nome, da))
            if c.muto and not c.taglia and nome == "model.safetensors":
                return self.send_error(503)
            corpo, codice = c.file[nome][da:], 206 if da else 200
            if c.rovina and nome == "model.safetensors":
                corpo = b"x" * len(corpo)
        self.send_response(codice)
        self.send_header("Content-Length", str(len(corpo)))
        self.end_headers()
        if c.taglia and len(corpo) > 10000:
            c.taglia -= 1
            corpo = corpo[:len(corpo) // 2]
        self.wfile.write(corpo)

    def log_message(self, *a):
        pass


class InstallaIA(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(t.cleanup)
        self.dir = Path(t.name)
        Finto.file = {"config.json": b"{}", "dtypes.json": b"[1]", "model.safetensors": GRANDE, "viterbi_calibration.json": b"[2]"}
        Finto.sha, Finto.taglia, Finto.muto, Finto.rovina, Finto.chiesti = "a1", 0, False, False, []
        server = ThreadingHTTPServer(("127.0.0.1", 0), Finto)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        self.librerie = False
        self.pip = []
        self.caricato = mock.Mock()
        for p in (mock.patch.object(ia, "MODELLO", self.dir / "modello"), mock.patch.object(ia, "SEGNO", self.dir / "segno"), mock.patch.object(ia, "librerie", lambda: self.librerie),
                  mock.patch.object(ia, "carica", self.caricato), mock.patch.object(motore_ia, "SITO", f"http://127.0.0.1:{server.server_port}"),
                  mock.patch.object(motore_ia, "_esegui_pip", self.finto_pip), mock.patch.object(motore_ia.cartella_dati, "cartella", lambda: self.dir / "dati"),
                  mock.patch.object(motore_ia._fermo, "wait", lambda s: motore_ia._fermo.is_set()), mock.patch.dict(motore_ia._stato, motore_ia._vuoto)):
            p.start()
            self.addCleanup(p.stop)

    def finto_pip(self, *a, avanza=None):
        self.pip.append(" ".join(map(str, a)))
        self.librerie = a[0] == "install"

    def installa(self):
        motore_ia.installa()
        fine = time.time() + 15
        while motore_ia.stato()["in_corso"]:
            self.assertLess(time.time(), fine)
            time.sleep(.01)
        return motore_ia.stato()

    def test_installa_riprende_ed_elimina(self):
        s = motore_ia.stato()
        self.assertEqual((s["installata"], s["gia"], s["errore"]), (False, 0, None))
        Finto.taglia = 2                                                     # la linea cade due volte: riprende da sola
        self.assertEqual((self.installa()["installata"], self.caricato.call_count), (True, 1))
        self.assertEqual({p.name: p.read_bytes() for p in (self.dir / "modello").iterdir()}, Finto.file)
        inizi = [da for n, da in Finto.chiesti if n == "model.safetensors"]
        self.assertEqual((len(inizi), inizi[0]), (3, 0))
        self.assertLess(inizi[1], inizi[2])
        self.assertFalse((self.dir / "modello_scaricamento").exists() or ia.SEGNO.exists())
        self.assertIn("whl/cpu", self.pip[0])
        self.assertIn("privacy-filter", self.pip[1])

        (self.dir / "modello" / "mio.txt").write_text("non toccare")
        (self.dir / "dati" / "vocabolario").mkdir(parents=True)
        motore_ia.elimina()
        self.assertEqual([p.name for p in (self.dir / "modello").iterdir()], ["mio.txt"])      # solo quello che ha messo lui
        self.assertFalse((self.dir / "dati" / "vocabolario").exists())
        self.assertFalse(motore_ia.stato()["installata"])

    def test_senza_linea_poi_riprendi(self):
        Finto.taglia, Finto.muto = 1, True
        s = self.installa()
        self.assertIn("premi Riprendi", s["errore"])
        self.assertGreaterEqual(s["gia"], len(GRANDE) // 2)
        self.assertFalse((self.dir / "modello").exists())
        Finto.muto, Finto.chiesti = False, []
        self.assertTrue(self.installa()["installata"])
        self.assertEqual([n for n, _ in Finto.chiesti], ["model.safetensors", "viterbi_calibration.json"])      # il resto c'era gia'
        self.assertGreater(Finto.chiesti[0][1], 0)
        self.assertEqual(len(self.pip), 2)                                   # e il motore non si rimette
        with mock.patch.object(motore_ia, "SITO", "http://127.0.0.1:9"):
            with self.assertRaisesRegex(motore_ia.Errore, "connessione a internet"):
                motore_ia.scarica_modello(self.dir / "altro")

    def test_file_rovinato_o_modello_nuovo(self):
        Finto.rovina = True
        s = self.installa()
        self.assertIn("rovinato", s["errore"])
        self.assertFalse(s["installata"])
        Finto.rovina = False
        area = self.dir / "modello_scaricamento"
        (area / "model.safetensors.parte").write_bytes(b"pezzo vecchio")
        Finto.sha = "b2"                                                     # intanto e' uscito un modello nuovo: si riparte da capo
        self.assertTrue(self.installa()["installata"])
        self.assertEqual((self.dir / "modello" / "model.safetensors").read_bytes(), GRANDE)

    def test_annulla(self):
        arrivato = threading.Event()

        def pip_lento(*a, avanza=None):
            arrivato.set()
            while not motore_ia._fermo.is_set():
                time.sleep(.01)
            raise motore_ia.Annullato
        with mock.patch.object(motore_ia, "_esegui_pip", pip_lento):
            motore_ia.installa()
            motore_ia.installa()                                             # una alla volta
            self.assertTrue(arrivato.wait(10))
            with self.assertRaisesRegex(motore_ia.Errore, "in corso"):
                motore_ia.elimina()
            motore_ia.annulla()
            fine = time.time() + 10
            while motore_ia.stato()["in_corso"] and time.time() < fine:
                time.sleep(.01)
        s = motore_ia.stato()
        self.assertEqual((s["in_corso"], s["errore"], s["installata"]), (False, None, False))
        self.assertTrue(ia.SEGNO.exists())                                   # le librerie sono a meta': la prossima volta si rimettono per intero
        self.assertTrue(self.installa()["installata"])
        self.assertIn("--ignore-installed", self.pip[0])

    def test_poco_spazio(self):
        with mock.patch.object(motore_ia, "_libero", lambda p: 1_000_000_000), self.assertRaisesRegex(motore_ia.Errore, "servono circa 4,2 GB e ne sono liberi 1,0"):
            motore_ia.installa()
        self.assertFalse(motore_ia.stato()["in_corso"])

    def test_non_si_elimina_durante_un_analisi(self):
        with mock.patch.object(ia, "_lavori", 1), self.assertRaisesRegex(motore_ia.Errore, "analisi in corso"):
            motore_ia.elimina()
        self.assertEqual(self.pip, [])

    def test_toglie_solo_le_librerie_dell_ia(self):
        lib = lambda nome, *usa: mock.Mock(metadata={"Name": nome}, requires=list(usa))
        tutte = [lib("torch", "sympy>=1.13", "networkx", "setuptools"), lib("opf", "torch", "numpy", "tiktoken"), lib("sympy", "mpmath"), lib("mpmath"), lib("networkx"),
                 lib("tiktoken", "requests>=2", "Reg_Ex"), lib("reg-ex"), lib("requests"), lib("rapidocr", "requests", "numpy"), lib("PyMuPDF", "networkx", 'mpmath; extra == "x"'), lib("numpy"), lib("setuptools")]
        with mock.patch.object(motore_ia.md, "distributions", lambda: tutte):
            self.assertEqual(motore_ia._solo_ia(), ["mpmath", "opf", "reg-ex", "sympy", "tiktoken", "torch"])

    def test_aggiornamenti_non_la_propongono(self):
        """Chi non ha installato l'IA non la vede come una cosa rotta, ne' fra gli aggiornamenti da fare."""
        voce = lambda *a, **k: {"nome": "x", "installata": "1", "ultima": "2", "stato": "aggiornabile", "nota": ""}
        finte = {n: voce for n in ("_modello", "_privacy_filter", "_pypi", "_pymupdf", "_rapidocr")}
        with mock.patch.multiple(aggiornamenti, programma=lambda: {**voce(), "id": "programma"}, **finte):
            r = {x["id"]: x for x in aggiornamenti.controlla()}
            self.assertEqual({r[x]["stato"] for x in ("modello", "privacy-filter", "torch")}, {"facoltativa"})
            self.assertFalse(any(r[x]["proposto"] for x in ("modello", "privacy-filter", "torch")))
            self.assertTrue(r["python-docx"]["proposto"])


if __name__ == "__main__":
    unittest.main()
