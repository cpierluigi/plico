"""Il programma acceso davvero: pagine, protezioni, file scaduti e bozze."""
import json
import os
import unittest

import finti
from programma import Programma
from versione import VERSIONE

NOSTRA = {"X_Anonimizzatore": "1"}


class Server(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.p = Programma()
        cls.addClassCleanup(cls.p.spegni)

    def test_cartella_solo_dalla_pagina(self):
        self.assertEqual(self.p.chiedi("/moduli/elenco/crea", {"uscita": "cartella", "dove": "download", "righe": [["a"]]})[0], 403)
        self.assertEqual(self.p.chiedi("/moduli/elenco/apri", {})[0], 403)
        for dove in ("download", "C:/Windows"):            # una richiesta sbagliata non lascia cartelle
            r = self.p.chiedi("/moduli/elenco/crea", {"uscita": "cartella", "dove": dove, "nome": "x.pdf", "righe": []}, X_Anonimizzatore="1")
            self.assertIn("errore", json.loads(r[2]))
        self.assertEqual(os.listdir(self.p.uscita.name), [])

    def test_copie_vecchie(self):
        self.assertEqual(self.p.chiedi("/aggiornamenti/elimina_copie", {"nomi": ["test"]})[0], 403)
        self.assertIsInstance(json.loads(self.p.chiedi("/aggiornamenti/copie")[2]), list)
        self.p.chiedi("/aggiornamenti/elimina_copie", {"nomi": ["test"]}, **NOSTRA)
        self.assertTrue(os.path.exists(__file__))          # una cartella qualsiasi non si elimina

    def test_piu_pdf_insieme(self):
        import shutil
        import finti
        x = {"X_Anonimizzatore": "1"}
        self.assertEqual(self.p.chiedi("/comprimi/cartella", {"dove": "download"})[0], 403)
        self.assertEqual(self.p.chiedi("/comprimi/gruppo", finti.lettera())[0], 403)
        manda = lambda nome, dati: json.loads(self.p.chiedi("/comprimi/gruppo", dati, X_Nome=nome, X_Livello="alta", **x)[2])
        self.assertIn("errore", json.loads(self.p.chiedi("/comprimi/cartella", {"dove": "C:/Windows"}, **x)[2]))
        c = json.loads(self.p.chiedi("/comprimi/cartella", {"dove": "download"}, **x)[2])
        try:
            self.assertEqual([manda("a.pdf", finti.lettera())["nome"] for _ in range(2)], ["a.pdf", "a (2).pdf"])
            self.assertEqual(manda("..%2F..%2Ffuori.pdf", finti.lettera())["nome"], "fuori.pdf")        # mai fuori dalla cartella
            self.assertIn("già una password", manda("b.pdf", finti.protetto("abcd"))["errore"])          # niente domanda: gli altri vanno avanti
            self.assertIn("rovinato", manda("c.pdf", b"non un pdf")["errore"])
            self.assertEqual(sorted(os.listdir(c["cartella"])), ["a (2).pdf", "a.pdf", "fuori.pdf"])
        finally:
            shutil.rmtree(c["cartella"])

    def test_modello_solo_dalla_pagina(self):
        for x in ("carica", "spegni", "installa", "annulla", "elimina"):
            self.assertEqual(self.p.chiedi("/modello/" + x, {})[0], 403)
        self.assertEqual(self.p.chiedi("/modello/spegni", {}, **NOSTRA)[0], 200)
        self.assertIn("Manca il modello", json.loads(self.p.chiedi("/modello/carica", {}, **NOSTRA)[2])["errore"])
        self.assertFalse(json.loads(self.p.chiedi("/stato")[2])["in_corso"])
        dalla_pagina = json.loads(self.p.chiedi("/stato?pagina")[2])["ia"]
        self.assertEqual((dalla_pagina["installata"], dalla_pagina["in_corso"]), (False, False))
        r = json.loads(self.p.chiedi("/documenti/analizza", {"nome": "a.txt", "dati": "YQ=="})[2])
        self.assertTrue(r["senza_modello"] and r["errore"])

    def test_assistente_solo_dalla_pagina(self):
        for x in ("/assistente/impostazioni", "/assistente/salva", "/assistente/modelli", "/assistente/dimentica", "/leggi/assistente"):
            self.assertEqual(self.p.chiedi(x, {})[0], 403, x)
        self.assertEqual(json.loads(self.p.chiedi("/assistente/impostazioni", {}, **NOSTRA)[2])["scelto"], None)

    def test_avviso_solo_dalla_pagina(self):
        self.assertEqual(self.p.chiedi("/aggiornamenti/avviso")[0], 403)
        self.assertEqual(self.p.chiedi("/aggiornamenti/avviso", {"attivo": False})[0], 403)
        self.assertEqual(json.loads(self.p.chiedi("/aggiornamenti/avviso", **NOSTRA)[2]), {"attivo": True, "nuova": None})

    def test_schermo_solo_dalla_pagina(self):
        self.assertEqual(self.p.chiedi("/schermo", {"titolo": "Modifica PDF"})[0], 403)
        self.assertEqual(json.loads(self.p.chiedi("/schermo", {"titolo": "Modifica PDF"}, X_Anonimizzatore="1")[2]), {"premuto": False})

    def test_passaggio(self):
        """Il PDF che passa a un altro strumento si ritira una volta sola, e solo dalla nostra pagina."""
        self.assertEqual(self.p.chiedi("/passaggio", b"%PDF-1", X_Nome="a.pdf")[0], 403)
        codice = json.loads(self.p.chiedi("/passaggio", b"%PDF-1", X_Nome="Perch%C3%A9.pdf", **NOSTRA)[2])["codice"]
        self.assertEqual(self.p.chiedi("/passaggio/ritira", {"codice": codice})[0], 403)
        c, h, corpo = self.p.chiedi("/passaggio/ritira", {"codice": codice}, **NOSTRA)
        self.assertEqual((c, h["X-Nome-File"], corpo), (200, "Perch%C3%A9.pdf", b"%PDF-1"))
        for x in (codice, "", None, 3, ["a"]):
            self.assertEqual(self.p.chiedi("/passaggio/ritira", {"codice": x}, **NOSTRA)[0], 404, x)
        primo, *altri = [json.loads(self.p.chiedi("/passaggio", b"%PDF-1", X_Nome="a.pdf", **NOSTRA)[2])["codice"] for _ in range(41)]
        self.assertEqual([self.p.chiedi("/passaggio/ritira", {"codice": x}, **NOSTRA)[0] for x in (primo, *altri)], [404] + [200] * 40)

    def test_pagine(self):
        for x in ("/", "/anonimizza", "/inizio.js", "/funzioni.js", "/recenti.js", "/testata.js", "/testata.css", "/inizio.css", "/comprimi", "/pagine", "/pulisci", "/sblocca", "/immagini", "/moduli", "/modifica", "/leggi", "/leggi.js", "/assistente.js", "/leggi.css", "/aggiornamenti", "/passaggio.js", "/bozze.js", "/elenco.js", "/interfaccia.js", "/schermo.js", "/aspetto.js", "/password.js", "/firma.js", "/qr.js", "/timbri.js", "/compila.js", "/formule.js", "/controlla.js", "/trasforma.js", "/menu.js", "/collega.js", "/avviso.js", "/interfaccia.css"):
            codice, _, corpo = self.p.chiedi(x)
            self.assertEqual(codice, 200, x)
            self.assertGreater(len(corpo), 1000, x)
            if not x.endswith((".js", ".css")):
                self.assertEqual(corpo.count(f">v{VERSIONE}</small></h1>".encode()), 1, x)
        self.assertEqual(json.loads(self.p.chiedi("/stato")[2])["versione"], VERSIONE)

    def test_altri_siti_non_comandano(self):
        nostro = f"http://127.0.0.1:{self.p.porta}"
        for altro in ({"Origin": "https://sito.example"}, {"Origin": "null"}, {"Host": "sito.example"}, {"Sec_Fetch_Site": "cross-site"}):
            for x in ("/chiudi", "/modifica/crea"):        # niente prove su /liste: sono quelle vere
                self.assertEqual(self.p.chiedi(x, {}, **altro)[0], 403, (x, altro))
        self.assertEqual(self.p.chiedi("/liste", Host="sito.example")[0], 403)
        self.assertEqual(self.p.chiedi("/", Sec_Fetch_Site="cross-site")[0], 200)            # un link al programma si apre
        self.assertEqual(self.p.chiedi("/liste", Origin=nostro)[0], 200)                      # e il programma e' ancora acceso
        self.assertEqual(self.p.chiedi("/modifica/crea", {"id": "0" * 12, "oggetti": []}, Origin=nostro, Sec_Fetch_Site="same-origin")[0], 200)

    def test_password(self):
        import base64
        chiuso = finti.protetto("segreta")
        for x in ("/modifica/carica", "/leggi/carica", "/moduli/carica", "/unisci/carica", "/pulisci/analizza", "/pulisci/crea", "/comprimi/pdf", "/immagini/da_pdf", "/sblocca/analizza"):
            c, h, corpo = self.p.chiedi(x, chiuso, X_Nome="a.pdf", **NOSTRA)
            self.assertEqual((c, h["X-Serve-Password"]), (200, "1"), x)
            self.assertIn("password", json.loads(corpo)["errore"], x)
        c, h, corpo = self.p.chiedi("/documenti/analizza", {"nome": "a.pdf", "dati": base64.b64encode(chiuso).decode()})
        self.assertEqual(h["X-Serve-Password"], "1")
        self.assertEqual(self.p.chiedi("/sblocca", chiuso, X_Nome="a.pdf", X_Password="segreta")[0], 403)      # solo dalla nostra pagina
        self.assertIn("sbagliata", json.loads(self.p.chiedi("/sblocca", chiuso, X_Nome="a.pdf", X_Password="no", **NOSTRA)[2])["errore"])
        self.assertEqual(self.p.chiedi("/sblocca", chiuso, X_Nome="a.pdf", X_Password="segreta", **NOSTRA)[2][:5], b"%PDF-")

    def test_menu_del_programma(self):
        self.assertEqual(self.p.chiedi("/info")[0], 403)
        self.assertEqual(self.p.chiedi("/icona", b"")[0], 403)
        r = json.loads(self.p.chiedi("/info", **NOSTRA)[2])
        self.assertEqual(r["versione"], VERSIONE)
        self.assertIn(f"**Versione {VERSIONE}**", r["novita"])
        self.assertIn("ANONIMIZZA", r["guida"])
        self.assertIn("Non sono riuscito", json.loads(self.p.chiedi("/icona", b"", **NOSTRA)[2])["messaggio"])      # nelle prove il Desktop vero non si tocca

    def test_file_del_programma_non_si_leggono(self):
        for x in ("/app.py", "/bozze.py", "/liste_personali.json", "/../app.py", "/..%2Fapp.py"):
            self.assertEqual(self.p.chiedi(x)[0], 404, x)

    def test_scaduto_e_rimesso(self):
        c, h, corpo = self.p.chiedi("/modifica/crea", {"id": "0" * 12, "oggetti": []})
        self.assertEqual((c, h["X-Scaduto"]), (200, "1"))
        self.assertIn("scaduto", json.loads(corpo)["errore"])
        for strumento in ("modifica", "moduli"):
            r = json.loads(self.p.chiedi(f"/{strumento}/carica", finti.modulo(), X_Nome="a.pdf", X_Id="abcdefabcdef")[2])
            self.assertEqual(r["id"], "abcdefabcdef")
            r = json.loads(self.p.chiedi(f"/{strumento}/carica", finti.modulo(), X_Nome="a.pdf", X_Id="../../x")[2])
            self.assertRegex(r["id"], "^[0-9a-f]{12}$")
        c, h, corpo = self.p.chiedi("/moduli/crea", {"id": "0" * 12, "nome": "a.pdf", "campi": []})
        self.assertEqual(h["X-Scaduto"], "1")

    def test_leggi(self):
        chiedi = lambda cosa, d: json.loads(self.p.chiedi("/leggi/" + cosa, d, **NOSTRA)[2])
        id_ = json.loads(self.p.chiedi("/leggi/carica", finti.lettera(), X_Nome="a.pdf", **NOSTRA)[2])["id"]
        c, h, corpo = self.p.chiedi(f"/leggi/pagina?id={id_}&n=1&z=1")
        self.assertEqual((c, h["Content-Type"], corpo[:2]), (200, "image/jpeg", b"\xff\xd8"))
        self.assertEqual(self.p.chiedi(f"/leggi/pdf?id={id_}")[2][:5], b"%PDF-")
        self.assertEqual(chiedi("testo", {"id": id_, "pagina": 1})["parole"][0][0], "Seconda")
        self.assertEqual([t[0] for t in chiedi("cerca", {"id": id_, "testo": "pagina"})["trovati"]], [1, 2])
        for x in (f"n=99&id={id_}", f"n=boh&id={id_}", f"z=boh&id={id_}"):
            self.assertEqual(self.p.chiedi("/leggi/pagina?" + x)[0], 422, x)
        self.assertEqual(self.p.chiedi("/leggi/identita", {"id": id_})[0], 403)          # va su internet: la chiede solo la nostra pagina
        self.assertEqual(chiedi("identita", {"id": id_}), [])                          # niente firme, niente internet
        for x in ("/leggi/pagina?id=000000000000&n=0", "/leggi/pdf?id=../app.py", "/leggi/pdf"):
            c, h, _ = self.p.chiedi(x)
            self.assertEqual((c, h["X-Scaduto"]), (404, "1"), x)
        self.assertEqual(self.p.chiedi(f"/leggi/pdf?id={id_}", Host="sito.example")[0], 403)
        self.assertEqual(self.p.chiedi("/leggi/testo", {"id": "0" * 12, "pagina": 0}, **NOSTRA)[1]["X-Scaduto"], "1")

    def test_bozze_solo_dalla_nostra_pagina(self):
        for azione in ("salva", "apri", "pdf", "elimina", "attivo"):
            self.assertEqual(self.p.chiedi("/bozze/" + azione, {"id": "0" * 12})[0], 403)
            self.assertEqual(self.p.chiedi("/bozze/" + azione, {"id": "0" * 12}, Host="sito.example", **NOSTRA)[0], 403)
        self.assertTrue(json.loads(self.p.chiedi("/bozze?tipo=moduli")[2])["attivo"])

    def test_errori_chiari(self):
        c, _, corpo = self.p.chiedi("/comprimi/pdf", b"non sono un pdf", X_Nome="a.pdf")
        self.assertIn("errore", json.loads(corpo))
        self.assertLess(c, 500)


if __name__ == "__main__":
    unittest.main()
