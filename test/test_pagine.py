"""Le pagine nel browser vero: modifiche, salvataggio automatico, programma riavviato, scheda chiusa."""
import base64
import io
import json
import tempfile
import time
import unittest
import zipfile
from pathlib import Path

import browser
import finti
from programma import Programma


@unittest.skipUnless(browser.trova(), "Chrome o Edge non trovati")
class Pagine(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.p = Programma()
        cls.addClassCleanup(cls.p.spegni)
        cls.b = browser.Browser()
        cls.addClassCleanup(cls.b.chiudi)
        t = tempfile.TemporaryDirectory(prefix="anonimizzatore_test_", ignore_cleanup_errors=True)
        cls.addClassCleanup(t.cleanup)
        cls.dir = Path(t.name)
        for nome, dati in (("lettera.pdf", finti.lettera()), ("modulo.pdf", finti.modulo()), ("compilabile.pdf", finti.compilabile()), ("controllare.pdf", finti.da_controllare()), ("chiuso.pdf", finti.protetto("Perché€1")), ("bloccato.pdf", finti.protetto()), ("firma.png", finti.firma()), ("attestato.pdf", finti.attestato()), ("alunni.xlsx", finti.alunni()), ("disegni.pdf", finti.disegni()), ("avviso.pdf", finti.paragrafi()), ("verbale.pdf", finti.verbale()),
                            ("scansione.pdf", finti.scansione(["Il signor Zanzibarri scrive a", "Perché così è più facile"])[0])):
            (cls.dir / nome).write_bytes(dati)

    def setUp(self):
        self.schede = []

    def tearDown(self):
        errori = [e for s in self.schede for e in s.errori]
        for s in self.schede:
            try:
                s.chiudi()
            except OSError:
                pass
        time.sleep(.5)                                    # una scheda che si chiude puo' finire l'ultima copia
        for b in self.bozze():
            self.p.chiedi("/bozze/elimina", {"id": b["id"]}, X_Anonimizzatore="1")
        self.assertEqual(errori, [], "errori JavaScript nella pagina")

    def apri(self, pagina):
        s = self.b.scheda(self.p.url + pagina)
        self.schede.append(s)
        return s

    def bozze(self):
        return json.loads(self.p.chiedi("/bozze")[2])["bozze"]

    def cambia_riga(self, s, vecchio, nuovo):
        """Come una persona: clic sulla scritta, si riscrive, Invio."""
        for _ in range(40):                               # appena aperto, il foglio si sta ancora sistemando
            x, y = s.js(f"""(()=>{{for(const [n,p] of doc.pagine.entries())for(const r of p.righe)if(r.testo.includes({json.dumps(vecchio)})){{
                const b=document.querySelector('.pagina[data-n="'+n+'"]').getBoundingClientRect();return [b.x+(r.rect[0]+20)*scala,b.y+(r.rect[1]+r.rect[3])/2*scala]}}}})()""")
            s.punto(x, y)
            if s.js("document.activeElement.classList.contains('penna')"):
                break
            time.sleep(.2)
        s.js("document.activeElement.select()")
        s.scrivi(nuovo)

    def test_p7m_in_leggi(self):
        """Un PDF firmato si legge, si vede chi ha firmato e si salva com'era prima; un XML firmato si salva soltanto; il programma riavviato non perde niente."""
        pdf = (self.dir / "lettera.pdf").read_bytes()
        (self.dir / "contratto.pdf.p7m").write_bytes(finti.p7m(pdf))
        (self.dir / "fattura.xml.p7m").write_bytes(finti.p7m(b"<fattura/>"))
        s = self.apri("/leggi")
        s.file("#file", self.dir / "contratto.pdf.p7m")
        s.aspetta("document.querySelector('#firme').dataset.tono&&document.querySelector('.foglio img')")
        self.assertEqual(s.js("document.querySelector('#nomeFile').textContent"), "contratto.pdf.p7m")
        self.assertIn("Maria Prova", s.js("document.querySelector('#notizia').textContent"))
        s.clic("#senzaFirma")
        self.assertEqual(s.scaricato("contratto.pdf"), pdf)
        self.p.spegni()
        self.p.accendi()
        s.clic("#mostraPannello")
        s.js("document.querySelector('#comoda').click()")                     # la prima richiesta dopo il riavvio rimanda busta e PDF
        s.aspetta("document.querySelector('#dlgComoda').open")
        s.js("document.querySelector('#dlgComoda').close()")
        s.file("#file", self.dir / "fattura.xml.p7m")
        s.aspetta("document.querySelector('#dlgFirme').open")
        self.assertIn("non c’è un PDF", s.js("document.querySelector('#contenutoBusta').textContent"))
        self.assertIn("Maria Prova", s.js("document.querySelector('.elencoFirme').textContent"))
        s.clic("#salvaContenuto")
        self.assertEqual(s.scaricato("fattura.xml"), b"<fattura/>")

    def test_p7m_negli_altri_strumenti(self):
        """Scelto o trascinato, il .p7m arriva alla pagina come il documento che contiene; se e' rovinato lo dice."""
        (self.dir / "contratto.pdf.p7m").write_bytes(finti.p7m())
        (self.dir / "rotto.p7m").write_bytes(b"niente")
        s = self.apri("/modifica")
        s.file("#file", self.dir / "contratto.pdf.p7m")
        s.aspetta("doc&&doc.nome==='contratto.pdf'")
        s = self.apri("/pagine")
        self.assertIn(".p7m", s.js("document.querySelector('#file').accept"))
        s.js("window.alert=t=>window.detto=t")
        s.file("#file", [self.dir / "lettera.pdf", self.dir / "contratto.pdf.p7m", self.dir / "rotto.p7m"])
        s.aspetta("document.body.textContent.includes('contratto.pdf')&&document.body.textContent.includes('lettera.pdf')")
        self.assertIn("rotto.p7m", s.js("detto"))
        s = self.apri("/moduli")
        dati = base64.b64encode((self.dir / "contratto.pdf.p7m").read_bytes()).decode()
        s.js("""(b=>{const t=new DataTransfer();t.items.add(new File([Uint8Array.from(atob(b),c=>c.charCodeAt(0))],"contratto.pdf.p7m"));
             document.querySelector("#zona").dispatchEvent(new DragEvent("drop",{bubbles:true,cancelable:true,dataTransfer:t}))})("%s")""" % dati)
        s.aspetta("document.querySelector('#zona').getClientRects().length===0||document.body.textContent.includes('contratto.pdf')")

    def test_verifica_identita(self):
        """Il pulsante chiede l'identita' solo se premuto, mostra la risposta e, se manca internet, si puo' riprovare (le risposte sono inventate)."""
        (self.dir / "firmato.pdf").write_bytes(finti.firmato(finti.firmato(), finti.certificato("Luca Finto")))
        s = self.apri("/leggi")
        s.js("""(()=>{window.chieste=0;window.risposta=[{esito:"senza_internet",gestore:"",perche:["Non riesco."]},{esito:"senza_internet",gestore:"",perche:["Non riesco."]}];const vera=fetch;
             window.fetch=(u,o)=>String(u).endsWith("/leggi/identita")?(chieste++,Promise.resolve(new Response(JSON.stringify(risposta),{headers:{"Content-Type":"application/json"}}))):vera(u,o)})()""")
        s.file("#file", self.dir / "firmato.pdf")
        s.aspetta("document.querySelector('#firme').dataset.tono")
        s.js("document.querySelector('#firme').click()")
        self.assertEqual(s.js("[chieste,document.querySelector('#verificaIdentita').hidden]"), [0, False])
        s.js("document.querySelector('#verificaIdentita').click()")
        s.aspetta("document.querySelector('.elencoFirme').innerText.includes('Identità non verificata')")
        self.assertFalse(s.js("document.querySelector('#verificaIdentita').hidden"))
        s.js("""risposta=[{esito:"confermata",gestore:"<b>Gestore</b>",perche:["Tutto bene."]},{esito:"revocata",gestore:"Gestore",perche:["Revocato."]}];document.querySelector('#verificaIdentita').click()""")
        s.aspetta("document.querySelector('.elencoFirme').innerText.includes('Identità confermata')")
        self.assertEqual(s.js("[chieste,document.querySelector('#verificaIdentita').hidden,document.querySelector('#firme').dataset.tono,[...document.querySelectorAll('.elencoFirme section')].map(x=>x.dataset.tono).join()]"),
                         [2, True, "male", "attento,male"])
        self.assertIn("<b>Gestore</b>", s.js("document.querySelector('.elencoFirme').innerText"))

    def test_assistente(self):
        """Dalla chiave alla risposta, con un servizio finto; e il documento non parte se non si preme niente."""
        from test_motore import ServizioFinto
        servizio = ServizioFinto()
        self.addCleanup(servizio.chiudi)
        s = self.apri("/leggi")
        (self.dir / "circolare.pdf").write_bytes(finti.pdf([(72, 100, "Gentile cliente, il preventivo scade domani.")], [(72, 100, "Seconda")], [(72, 100, "Terza")]))     # un PDF suo: Leggi ricorda a che pagina si era
        s.file("#file", self.dir / "circolare.pdf")
        s.aspetta("document.querySelector('.foglio img')")
        self.assertEqual(s.js("[...document.querySelectorAll('#firme,#senzaFirma')].map(b=>b.offsetWidth)"), [0, 0])     # PDF senza firma
        s.js("document.querySelector('#apriAssistente').click()")
        s.aspetta("!document.querySelector('#collegaAssistente').hidden")
        s.js("document.querySelector('#collegaAssistente button').click()")
        s.aspetta("document.querySelector('#menuLogo').open&&document.querySelector('#servizioAssistente')?.value==='gemini'&&document.querySelector('#modelloAssistente').options.length")
        servizio.risposta = {"data": [{"id": "finto-a"}, {"id": "finto-b"}]}
        s.js(f"""(()=>{{const q=x=>document.querySelector(x),a=q('#servizioAssistente');a.value='altro';a.onchange({{target:a}});
            q('#indirizzoAssistente').value={json.dumps(servizio.url)};q('#chiaveAssistente').value='chiave-inventata';q('#salvaAssistente').click()}})()""")
        s.aspetta("document.querySelector('#esitoAssistente').textContent.includes('2 modelli')")
        self.assertEqual(s.js("document.querySelector('#chiaveAssistente').value"), "")
        s.js("(()=>{const m=document.querySelector('#modelloAssistente');m.value='finto-b';m.onchange({target:m})})()")
        s.aspetta("document.querySelector('#esitoAssistente').textContent==='Modello scelto: finto-b.'")
        s.js("(()=>{const m=document.querySelector('#modelloAssistente');m.selectedIndex=m.options.length-1;m.onchange({target:m})})()")
        self.assertFalse(s.js("document.querySelector('#campoNome').hidden"))
        s.js("(()=>{const n=document.querySelector('#nomeModello');n.value='scritto-a-mano';n.onchange()})()")
        s.aspetta("document.querySelector('#esitoAssistente').textContent==='Modello scelto: scritto-a-mano.'")
        servizio.codice, servizio.risposta = 403, {"error": {"message": "The Gemini API free tier is not available for this project."}}
        s.js("(()=>{const a=document.querySelector('#servizioAssistente');a.onchange({target:a})})()")          # elenco rifiutato: si cambia lo stesso
        s.aspetta("document.querySelector('#esitoAssistente').dataset.tono==='male'")
        self.assertEqual(s.js("[...document.querySelector('#modelloAssistente').options].map(o=>o.value)"), ["scritto-a-mano", "auto", "?altro"])
        s.js("(()=>{const m=document.querySelector('#modelloAssistente');m.selectedIndex=2;m.onchange({target:m});const n=document.querySelector('#nomeModello');n.value='finto-b';n.onchange()})()")
        s.aspetta("document.querySelector('#esitoAssistente').textContent==='Modello scelto: finto-b.'")
        servizio.codice = 200
        s.js("document.querySelector('#iniziaAssistente').click()")
        self.assertFalse(s.js("document.querySelector('#menuLogo').open"))
        s.aspetta("!document.querySelector('#parlaAssistente').hidden")
        self.assertTrue(all(c[0] == "/v1/models" for c in servizio.chiesti))
        servizio.dice("## Lettera\n- **Preventivo** in scadenza [pag. 1, 3]\n- <img src=x onerror=alert(1)> [qui](https://cattivo.example)")
        s.js("document.querySelector('[data-compito=riassunto]').click()")
        s.aspetta("document.querySelector('.sua:not(.attesa) .sotto')")
        self.assertEqual(servizio.chiesti[-1][2]["model"], "finto-b")
        self.assertIn("il preventivo scade domani", servizio.chiesti[-1][2]["messages"][1]["content"])
        self.assertEqual(s.js("[document.querySelectorAll('.sua li').length,document.querySelector('.sua b').textContent,document.querySelectorAll('.sua :is(img,a)').length]"), [2, "Preventivo", 0])
        s.js("document.querySelector('.sua [data-pagina=\"3\"]').click()")
        s.aspetta("leggiPDF.stato().attuale===2")
        servizio.dice("Domani.")
        s.js("(()=>{const q=x=>document.querySelector(x);q('#aPagina').value=1;q('#domandaAssistente').value='Quando scade?';q('#moduloDomanda').requestSubmit()})()")
        s.aspetta("document.querySelectorAll('.sua .sotto').length===2")
        self.assertEqual([m["role"] for m in servizio.chiesti[-1][2]["messages"]], ["system", "user", "user", "assistant", "user"])
        self.assertNotIn("pagina 2", servizio.chiesti[-1][2]["messages"][1]["content"])
        servizio.codice, servizio.risposta = 429, {"error": {"message": "piano"}}
        s.js("(()=>{const q=x=>document.querySelector(x);q('#domandaAssistente').value='E poi?';q('#moduloDomanda').requestSubmit()})()")
        s.aspetta("document.querySelector('.sua.male')")
        self.assertEqual(s.js("document.querySelector('#domandaAssistente').value"), "E poi?")      # la domanda non si perde
        s.file("#file", self.dir / "verbale.pdf")                                                     # altro PDF: conversazione nuova
        s.aspetta("leggiPDF.stato().doc.nome==='verbale.pdf'&&!document.querySelector('.sua')")
        s.js("confirm=()=>true;document.querySelector('#ruotaAssistente').click()")
        s.aspetta("document.querySelector('#menuLogo').open&&document.querySelector('#servizioAssistente')?.value==='altro'")
        s.js("document.querySelector('#dimenticaAssistente').click()")
        s.aspetta("document.querySelector('#esitoAssistente').textContent==='Chiave cancellata.'&&!document.querySelector('#collegaAssistente').hidden")

    def test_avviso_versione_nuova(self):
        s = self.apri("/comprimi")
        time.sleep(.5)
        self.assertFalse(s.js("!!document.querySelector('#avvisoVersione')"))
        s.js("window.vera=fetch;fetch=(u,o)=>String(u).endsWith('/avviso')?Promise.resolve(new Response('{\"attivo\":true,\"nuova\":\"9.9\"}')):vera(u,o)")
        s.js("(()=>{const x=document.createElement('script');x.src='/avviso.js';document.body.append(x)})()")
        s.aspetta("document.querySelector('#avvisoVersione')")
        self.assertIn("9.9", s.js("document.querySelector('#avvisoVersione b').textContent"))
        self.assertEqual(s.js("[document.querySelector('#logo').classList.contains('nuovo'),document.querySelector('#menuLogo nav a small').textContent,document.querySelector('#menuLogo nav a').hash]"), [True, "9.9", "#controlla"])
        s.clic("#avvisoVersione button")                                       # «Più tardi»: per un giorno resta solo il segno
        self.assertFalse(s.js("!!document.querySelector('#avvisoVersione')"))
        s.js("(()=>{const x=document.createElement('script');document.querySelector('#menuLogo nav a').href='/aggiornamenti';x.src='/avviso.js?2';document.body.append(x)})()")
        s.aspetta("document.querySelectorAll('#menuLogo nav a small').length===2")
        self.assertFalse(s.js("!!document.querySelector('#avvisoVersione')"))
        s = self.apri("/aggiornamenti")
        s.aspetta("document.querySelector('#avvisami').checked")
        s.clic("#avvisami")
        for _ in range(50):
            if not json.loads(self.p.chiedi("/aggiornamenti/avviso", X_Anonimizzatore="1")[2])["attivo"]:
                break
            time.sleep(.1)
        else:
            self.fail("la scelta non si salva")
        self.p.chiedi("/aggiornamenti/avviso", {"attivo": True}, X_Anonimizzatore="1")

    def test_caratteri_e_colori_originali(self):
        (self.dir / "raro.pdf").write_bytes(finti.carattere_raro())
        s = self.apri("/modifica")
        s.file("#file", self.dir / "raro.pdf")
        s.aspetta("doc")
        self.assertNotIn("manca", s.js("$('esito').innerText"))              # aprendo non allarma: lo dice la scritta, quando la cambi
        self.assertIn("google.com/search", s.js("document.querySelector('#aspettoDoc a').href"))
        self.cambia_riga(s, "Attestato", "Zeta Quinta")
        self.assertEqual(s.js("$('t_font').value"), "originale")
        self.assertIn("#00857C", s.js("$('t_origine').innerText"))
        self.assertIn("Inventato non è su questo PC", s.js("$('t_origine').innerText"))
        s.js("$('t_colore').value='#ff0000';$('t_colore').dispatchEvent(new Event('input'));$('t_colore').dispatchEvent(new Event('change'))")
        self.assertEqual(s.js("oggetti[0].colore"), "#ff0000")
        s.js("document.querySelector('#t_colore_tinte button').click()")                    # si torna al colore originale
        self.assertEqual(s.js("oggetti[0].colore"), "#00857c")
        s.js("$('t_font').value=originale(oggetti[0]).font;$('t_font').onchange()")      # vuole proprio il sostituto
        self.assertEqual(s.js("[$('t_font').value===originale(oggetti[0]).font,oggetti[0].fontScelto]"), [True, True])
        s.js("$('t_font').value='originale';$('t_font').onchange()")
        self.assertEqual(s.js("[$('t_font').value,oggetti[0].fontScelto??null]"), ["originale", None])
        s.js("$('crea').onclick()")
        s.aspetta("$('esito').innerText.includes('manca il carattere «Inventato»')")

    def test_tutte_le_pagine_si_aprono(self):
        for x in ("/", "/anonimizza", "/comprimi", "/pagine", "/pulisci", "/sblocca", "/immagini", "/moduli", "/modifica", "/leggi", "/aggiornamenti"):
            s = self.apri(x)
            self.assertGreater(s.js("document.body.innerText.length"), 100, x)
            self.assertTrue(s.js("document.documentElement.scrollWidth<=innerWidth+1"), x)

    def test_menu_sempre_uguale(self):
        posti = {}
        for x in ("/", "/anonimizza", "/comprimi", "/pagine", "/pulisci", "/sblocca", "/immagini", "/moduli", "/modifica", "/leggi", "/aggiornamenti"):
            s = self.apri(x)
            for w in (1920, 1400, 1280):
                s.fai("Emulation.setDeviceMetricsOverride", width=w, height=2500, deviceScaleFactor=1, mobile=False)      # alta: senza barra di scorrimento
                time.sleep(.2)
                posti.setdefault(w, []).append(s.js("[document.querySelector('header').offsetHeight,...[...document.querySelectorAll('header nav a,header>button')].map(a=>Math.round(a.getBoundingClientRect().x))].join(' ')"))
        for w, p in posti.items():
            self.assertEqual(len(set(p)), 1, f"{w}: {p}")

    def test_chiave_uguale_in_tutte_le_pagine(self):
        """Ogni pagina ha i suoi stili: il modulo della chiave non deve prenderne nessuno."""
        visti = {}
        for x in ("/", "/anonimizza", "/comprimi", "/pagine", "/pulisci", "/sblocca", "/immagini", "/moduli", "/modifica", "/leggi", "/aggiornamenti"):
            s = self.apri(x)
            s.fai("Emulation.setDeviceMetricsOverride", width=1280, height=900, deviceScaleFactor=1, mobile=False)
            s.aspetta("window.menuPlico&&menuPlico.voci.assistente")
            s.js("menuPlico.apri('assistente')")
            s.aspetta("document.querySelector('#servizioAssistente')?.value&&document.querySelector('#modelloAssistente').options.length")
            s.js("document.querySelector('#menuLogo').getAnimations().forEach(a=>a.finish())")
            visti[x] = s.js("""JSON.stringify([...document.querySelectorAll('#impostaAssistente *:not(option,b)')].filter(e=>e.offsetWidth).map(e=>{const r=e.getBoundingClientRect(),c=getComputedStyle(e);
                return [e.id||e.className||e.tagName,Math.round(r.x),Math.round(r.y),Math.round(r.width),Math.round(r.height),c.color,c.backgroundColor,c.boxShadow]}))""")
        giusto = json.loads(visti["/leggi"])
        for x, v in visti.items():
            self.assertEqual([(a, b) for a, b in zip(giusto, json.loads(v)) if a != b], [], x)

    def test_menu_del_logo(self):
        s = self.apri("/comprimi")
        s.clic("#logo")
        s.aspetta("document.querySelector('#menuLogo').open&&document.querySelector('#menuLogo .ml_testa')")
        s.clic("#menuLogo [data-voce=novita]")
        s.aspetta("document.querySelector('#menuLogo h3 small')")
        s.clic("#menuLogo [data-voce=guida]")
        s.aspetta("document.querySelectorAll('#menuLogo details').length>10")
        s.clic("#menuLogo [data-torna]")
        self.assertFalse(s.js("document.querySelector('#menuLogo').open"))
        s.clic("#logo")
        s.clic("#menuLogo nav a")
        s.aspetta("location.pathname==='/aggiornamenti'&&document.querySelector('#controlla')")

    def test_stato_del_modello_solo_in_anonimizza(self):
        s = self.apri("/anonimizza")
        self.assertTrue(s.js("!!document.querySelector('main .segni #stato')&&!document.querySelector('header #stato')"))
        s.aspetta("document.body.dataset.modello==='manca'")                  # nelle prove l'IA non c'e': si propone, non e' un guasto
        self.assertEqual(s.js("$('carica-modello').textContent"), "Installa")
        self.assertTrue(s.js("$('errore-modello').hidden&&document.querySelector('.fattiIA').offsetHeight>0"))

    def test_installa_l_ia_da_anonimizza(self):
        """Pagina vera e programma finto: si installa, si annulla, si riprende, parte il documento che aspettava; poi si elimina."""
        s = self.apri("/anonimizza")
        s.aspetta("document.body.dataset.modello==='manca'")
        s.js("""window.V={installata:false,in_corso:false,passo:0,fatto:0,totale:0,velocita:0,errore:null,gia:0,libero:9e10,serve:3.7e9}; window.finto={ia:V}; window.chiesti=[]; window.vera=fetch; window.no=null;
          window.fetch=(u,o)=>{const r=x=>Promise.resolve(new Response(JSON.stringify(x)));
            if(u==='/stato?pagina')return r(finto);
            if(u.startsWith('/modello/')){chiesti.push(u.slice(9));if(no)return r({errore:no});
              finto={ia:u.endsWith('installa')?{...V,in_corso:true,passo:1}:u.endsWith('annulla')?{...V,gia:1.2e9,serve:1.6e9}:V};return r({errore:null})}
            if(u==='/documenti/analizza')return r({errore:'basta così'});
            return vera(u,o)};0""")
        s.js("$('incolla').value='Ciao Anna';$('vai-testo').click()")          # il documento aspetta, senza far partire 3 GB da solo
        s.aspetta("$('avanzamento').textContent.includes('premi Installa')")
        self.assertEqual(s.js("chiesti.length"), 0)
        s.js("no='Sul disco non c’è abbastanza spazio';0")
        s.clic("#carica-modello")
        s.aspetta("!$('errore-ia').hidden&&$('errore-ia').textContent.includes('spazio')&&!$('carica-modello').disabled")
        s.js("no=null;0")
        s.clic("#carica-modello")
        s.aspetta("document.body.dataset.modello==='installa'&&$('carica-modello').textContent==='Annulla'&&!$('carica-modello').disabled")
        self.assertTrue(s.js("$('errore-ia').hidden&&$('barra-ia').classList.contains('incerta')&&$('elimina-ia').hidden"))
        s.js("finto={ia:{...V,in_corso:true,passo:2,fatto:1.4e9,totale:2.8e9,velocita:1e7}};0")
        s.aspetta("$('cento-ia').textContent==='50%'")
        self.assertEqual(s.js("[$('conti-ia').textContent,$('barra-ia').getAttribute('aria-valuenow'),document.querySelector('.passiIA .ora').textContent].join()"), "1,4 di 2,8 GB · circa 2 minuti,50,Modello")
        s.clic("#carica-modello")
        s.aspetta("document.body.dataset.modello==='manca'&&$('carica-modello').textContent==='Riprendi'&&!$('carica-modello').disabled&&!$('elimina-ia').hidden")
        self.assertEqual(s.js("$('ia-rete').textContent"), "Ancora 1,6 GB")
        s.clic("#carica-modello")
        s.aspetta("document.body.dataset.modello==='installa'")
        s.js("finto={in_corso:true,ia:{...V,installata:true}};0")
        s.aspetta("document.body.dataset.modello==='attesa'")
        s.js("finto={caricato:true,ia:{...V,installata:true}};0")
        s.aspetta("$('msg-analisi').textContent.includes('basta così')")
        s.js("finto={ia:{...V,installata:true}};controllaStato();scrollTo(0,0)")
        s.aspetta("document.body.dataset.modello==='fermo'&&!$('elimina-ia').hidden")
        s.clic("#elimina-ia")
        s.clic("#dlg-elimina-ia [value='']")
        self.assertEqual(s.js("chiesti.join()"), "installa,installa,annulla,installa")
        s.clic("#elimina-ia")
        s.clic("#dlg-elimina-ia [value=si]")
        s.aspetta("document.body.dataset.modello==='manca'&&$('carica-modello').textContent==='Installa'")
        self.assertEqual(s.js("chiesti.at(-1)"), "elimina")

    def test_modello_a_richiesta(self):
        """Pagina vera e programma finto: spento, si carica, è pronto (se è solo provato, dopo un aggiornamento, resta spento); un documento scelto prima aspetta e parte da solo."""
        s = self.apri("/anonimizza")
        s.aspetta("document.body.dataset.modello==='manca'")
        s.js("""window.finto={pronto:true}; window.chiesti=[]; window.vera=fetch;
          window.fetch=(u,o)=>{const r=x=>Promise.resolve(new Response(JSON.stringify(x)));
            if(u==='/stato?pagina')return r(finto);
            if(u==='/modello/spegni'){finto={};return r({})}
            if(u==='/modello/carica'){chiesti.push(o.headers['X-Anonimizzatore']);finto={in_corso:true};return r({})}
            if(u==='/documenti/analizza'){chiesti.push(JSON.parse(o.body).nome);return finto.perso?(finto={},r({senza_modello:true,errore:'x'})):r({errore:'basta così'})}
            return vera(u,o)};controllaStato();0""")
        s.aspetta("document.body.dataset.modello==='fermo'")
        self.assertTrue(s.js("$('modello').offsetHeight>0&&$('carica-modello').textContent==='Carica'&&$('errore-modello').hidden"))
        self.assertEqual(s.js("chiesti.length"), 0)                            # aprire la pagina non carica niente
        s.js("$('incolla').value='Ciao Anna';$('vai-testo').click()")
        s.aspetta("document.body.dataset.modello==='attesa'&&$('carica-modello').offsetHeight===0")
        self.assertEqual(s.js("getComputedStyle(document.querySelector('.giro')).animationName"), "gira")
        self.assertIn("comincio da solo", s.js("$('avanzamento').textContent"))
        s.js("finto={caricato:true};0")
        s.aspetta("$('msg-analisi').textContent.includes('basta così')")
        s.aspetta("$('modello').hidden")                                       # dopo la spunta il pannello si chiude
        self.assertEqual(s.js("chiesti.join()"), "1,testo_incollato.txt")
        s.js("$('spegni-modello').click()")
        s.aspetta("document.body.dataset.modello==='fermo'&&$('modello').offsetHeight>0&&$('spegni-modello').hidden")
        s.js("finto={caricato:true};controllaStato()")
        s.aspetta("document.body.dataset.modello==='pronto'&&!$('spegni-modello').hidden")
        s.js("finto={perso:true,caricato:true};$('vai-testo').click()")                      # spento nel frattempo: si ricarica e si riprende
        s.aspetta("document.body.dataset.modello==='attesa'&&!$('modello').hidden")
        s.js("finto={caricato:true};0")
        s.aspetta("$('msg-analisi').textContent.includes('basta così')")
        self.assertEqual(s.js("chiesti.join()"), "1,testo_incollato.txt,testo_incollato.txt,1,testo_incollato.txt")

    def test_modifica_dall_inizio_alla_fine(self):
        s = self.apri("/modifica")
        s.file("#file", self.dir / "lettera.pdf")
        s.aspetta("doc&&doc.pagine.length===3")
        self.cambia_riga(s, "Importo totale", "Importo totale 777 euro")
        s.aspetta("document.querySelector('#copiaAuto').textContent.startsWith('Copia automatica')")
        self.assertEqual(len(self.bozze()), 1)

        # mentre e' aperto qui, un'altra scheda non lo propone
        altra = self.apri("/modifica")
        altra.js("new Promise(r=>setTimeout(r,700))")
        self.assertEqual(altra.js("document.querySelectorAll('#bozze .bozza').length"), 0)

        # la scheda si chiude di colpo e il programma si riavvia: il lavoro si riprende
        s.chiudi()
        self.schede.remove(s)
        self.p.spegni()
        self.p.accendi()
        s = self.apri("/modifica")
        s.aspetta("document.querySelector('#bozze .riprendi')")
        s.clic("#bozze .riprendi")
        s.aspetta("doc&&oggetti.length")
        self.assertEqual(s.js("oggetti[0].testo"), "Importo totale 777 euro")
        s.js("bozzeProva.giro()")
        s.clic("#crea")
        t = finti.testo(s.scaricato("lettera_modificato.pdf"))
        self.assertIn("777 euro", t)
        self.assertNotIn("250 euro", t)
        s.js("bozzeProva.giro()")
        self.assertEqual(self.bozze(), [])                # salvato: la copia sparisce

        # Annulla riporta al PDF di partenza
        s.clic("#annulla")
        self.assertEqual(s.js("modifiche().length"), 0)

    def test_menu_esporta(self):
        s = self.apri("/modifica")
        s.file("#file", self.dir / "lettera.pdf")
        s.aspetta("doc&&doc.pagine.length===3")
        s.js("window.usciti=[];scarica=(b,n)=>usciti.push([n,b.size>1000])")
        apre = "(()=>{const f=()=>JSON.stringify(menuE.getBoundingClientRect());btnE.click();const a=f();return new Promise(k=>setTimeout(()=>{const z=f();menuE.hidePopover();k(a===z&&menuE!==null)},150))})()"
        self.assertTrue(s.js(apre))                                       # il menu nasce al suo posto, senza saltare
        for formato, nome in (("pptx", "lettera.pptx"), ("web", "lettera.html"), ("pdfa", "lettera_PDFA.pdf")):
            s.clic("#btnEsporta")
            s.clic(f"#menuEsporta [data-formato={formato}]")
            s.aspetta(f"usciti.some(x=>x[0]==='{nome}'&&x[1])&&!salvataggio")
        s.clic("#btnEsporta")
        s.clic("#menuEsporta [data-formato=immagini]")
        s.js("$('fo_quali').value='questa'")
        s.clic("#dlgFoto [type=submit]")
        s.aspetta("usciti.some(x=>x[0]==='lettera_pagina_1.jpg'&&x[1])")

    def test_pdf_nuovo(self):
        s = self.apri("/modifica")
        s.clic("#nuovoBianco")
        s.js("$('nu_formato').value='a5';$('nu_verso').value='si';$('nu_pagine').value='2';$('nu_nome').value='Volantino'")
        s.clic("#nu_crea")
        s.aspetta("doc&&doc.pagine.length===2")
        self.assertEqual(s.js("[doc.nome,Math.round(doc.pagine[0].w),Math.round(doc.pagine[0].h),daSalvare()]"), ["Volantino.pdf", 595, 420, False])
        self.assertEqual(s.js("creaPDF().then(r=>r.nome)"), "Volantino.pdf")
        for nome, tipo in (("uno.png", "PNG"), ("due.jpg", "JPEG")):
            (self.dir / nome).write_bytes(finti.foto(formato=tipo))
        s.clic("#nuovo-pdf")
        s.js("$('nu_da').value='immagini';$('nu_da').onchange()")
        self.assertTrue(s.js("$('nu_crea').disabled"))
        s.file("#fileNuovo", [self.dir / "uno.png", self.dir / "due.jpg"])
        s.aspetta("!$('nu_crea').disabled")
        s.clic("#nu_crea")
        s.aspetta("doc.nome==='Documento.pdf'&&doc.nuovo")
        self.assertEqual(s.js("[doc.pagine.length,daSalvare()]"), [2, True])          # le immagini non sono ancora salvate da nessuna parte
        s.js("filigrana={tipo:'testo',testo:'BOZZA',angolo:45,opacita:25,grandezza:70,colore:'#cc0000',pagine:'tutte'}")
        self.assertEqual(s.js("creaPDF().then(r=>r.nome)"), "Documento.pdf")

    def test_lettura_comoda_e_confronto(self):
        s = self.apri("/modifica")
        s.file("#file", self.dir / "lettera.pdf")
        s.aspetta("doc&&doc.pagine.length===3")
        s.clic("#btnAltro")
        s.clic("#btnConfronta")
        self.assertIn("Non hai ancora cambiato", s.js("$('esito').innerText"))
        self.cambia_riga(s, "Importo totale", "Importo totale 777 euro")
        s.clic("#btnAltro")
        s.clic("#btnLettura")
        s.aspetta("$('dlgLettura').open&&$('le_testo').innerText.includes('777 euro')")
        prima = s.js("getComputedStyle($('le_testo')).fontSize")
        s.clic("#le_piu")
        self.assertGreater(s.js("parseFloat(getComputedStyle($('le_testo')).fontSize)"), float(prima[:-2]))
        s.js("$('le_carta').value='scura';$('le_carta').onchange({target:$('le_carta')})")
        self.assertEqual(s.js("getComputedStyle($('le_testo')).backgroundColor"), "rgb(22, 25, 31)")
        s.clic("#dlgLettura [data-esci]")
        s.clic("#btnAltro")
        s.clic("#btnConfronta")
        s.aspetta("$('co_nuova').naturalWidth>500&&$('co_vecchia').naturalWidth>500")
        self.assertEqual(s.js("$('co_dove').textContent"), "Pagina 1 · cambiata 1 di 1")
        s.clic("#dlgConfronta [data-esci]")
        s.js("paginaBianca(0)")                                          # una pagina nuova non ha un prima
        s.aspetta("doc.pagine.length===4&&ordine.length===4")
        s.js("$('btnConfronta').onclick()")
        s.aspetta("$('co_dove').textContent.endsWith('di 2')&&/Trascina|nuova/.test($('co_nota').textContent)")
        s.js("$('co_prima').onclick()")
        s.aspetta("$('co_nota').textContent.includes('Trascina')")
        s.clic("#co_dopo")
        s.aspetta("$('co_nota').textContent.includes('nuova')")

    def test_comprimi_piu_pdf(self):
        s = self.apri("/comprimi")
        s.js("$('password').value='abcd'")
        (self.dir / "rotto.pdf").write_bytes(b"non un pdf")
        s.file("#file", [self.dir / x for x in ("lettera.pdf", "chiuso.pdf", "rotto.pdf", "modulo.pdf")])
        s.aspetta("document.querySelector('#apriCartella')")
        self.assertIn("2 PDF pronti su 4", s.js("$('msg').innerText"))
        self.assertEqual(s.js("document.querySelectorAll('#elenco .no').length"), 2)
        self.assertFalse(s.js("!!document.querySelector('#dlgPassword')"))
        s.js("document.querySelector('[value=nessuno]').click()")
        s.file("#file", self.dir / "lettera.pdf")
        import pymupdf
        with pymupdf.open(stream=s.scaricato("lettera_protetto.pdf"), filetype="pdf") as d:
            self.assertTrue(d.needs_pass and d.authenticate("abcd"))

    def test_programma_riavviato_con_la_scheda_aperta(self):
        s = self.apri("/modifica")
        s.file("#file", self.dir / "lettera.pdf")
        s.aspetta("doc")
        self.cambia_riga(s, "Importo totale", "Importo totale 555 euro")
        self.p.spegni()
        self.p.accendi()
        s.clic("#crea")
        self.assertIn("555 euro", finti.testo(s.scaricato("lettera_modificato.pdf")))

    def trascina(self, s, punti):
        for i, (x, y) in enumerate(punti):
            s.fai("Input.dispatchMouseEvent", type="mouseMoved" if i else "mousePressed", x=x, y=y, button="left", buttons=1, clickCount=1)
        s.fai("Input.dispatchMouseEvent", type="mouseReleased", x=x, y=y, button="left", clickCount=1)

    def tasto(self, s, nome, codice, ctrl=False):
        for t in ("keyDown", "keyUp"):
            s.fai("Input.dispatchKeyEvent", type=t, key=nome, code=nome, windowsVirtualKeyCode=codice, modifiers=2 if ctrl else 0)

    def test_selezione_universale(self):
        s = self.apri("/modifica")
        s.file("#file", self.dir / "disegni.pdf")
        s.aspetta("doc&&disegni.get(doc.id+':0')")
        scelti = lambda: s.js("[...gruppo.values()].map(o=>o.k+o.i).sort()")

        def qui(x, y):
            a, b, z = s.js("(r=>[r.x,r.y,scala])(elPagina(0).getBoundingClientRect())")
            return a + x * z, b + y * z
        for _ in range(40):                                       # appena aperto, il foglio si sta ancora sistemando
            s.punto(*qui(80, 100))
            if scelti() == ["disd2"]:
                break
            time.sleep(.2)
        self.assertEqual(scelti(), ["disd2"])                       # la linea, anche se sta dentro un riquadro
        s.punto(*qui(350, 280))
        self.assertEqual(scelti(), [])                              # lo sfondo non si prende per sbaglio
        self.trascina(s, [qui(20, 20), qui(100, 100), qui(210, 160)])
        self.assertEqual(scelti(), ["disd1", "disd2", "disd3", "riga0"])           # verso destra: solo quello tutto dentro
        self.trascina(s, [qui(390, 160), qui(300, 120), qui(185, 90)])
        self.assertEqual(scelti(), ["disd1", "disd2", "disd4", "riga0"])           # verso sinistra: anche quello toccato
        s.punto(*qui(350, 280))
        s.punto(*qui(80, 100))
        self.tasto(s, "Delete", 46)
        self.assertEqual(s.js("oggetti.map(o=>o.codici)"), [["d2"]])
        s.clic("#annulla")
        self.assertEqual(s.js("modifiche().length"), 0)
        s.clic("#ripristina")
        s.clic("[data-modo=seleziona]")
        for punto, atteso in (((290, 180), "disg0"), ((340, 240), "disa"), ((350, 280), "disd0")):       # girata, annotazione, sfondo
            s.punto(*qui(*punto))
            self.assertTrue(len(scelti()) == 1 and scelti()[0].startswith(atteso), scelti())
        self.tasto(s, "Delete", 46)
        self.tasto(s, "a", 65, True)
        self.assertEqual(len(scelti()), 10)
        self.tasto(s, "Escape", 27)
        self.tasto(s, "Escape", 27)
        self.assertEqual(s.js("[modo,gruppo.size]"), [None, 0])
        s.clic("#crea")
        import pymupdf
        with pymupdf.open(stream=s.scaricato("disegni_modificato.pdf"), filetype="pdf") as d:
            k = d[0].get_pixmap(dpi=72)
            self.assertEqual(k.pixel(390, 290), (255, 255, 255))       # niente sfondo
            self.assertGreater(min(k.pixel(80, 100)), 220)             # niente linea rossa: si vede il riquadro celeste

    def test_quello_sotto_scende(self):
        """Un paragrafo si allunga: scendono paragrafo, riquadro, link, scritta girata e campo; il numero di pagina no. Annulla rimette tutto."""
        import pymupdf
        s = self.apri("/modifica")
        s.file("#file", self.dir / "verbale.pdf")
        s.aspetta("doc&&disegni.get(doc.id+':0')&&document.querySelectorAll('.zona.paragrafo').length===2")
        aggiunta = " Si decide anche di aggiornare il sito e di invitare le famiglie alla presentazione del progetto finale, con una lettera."
        s.js(f"(c=>{{scegli(c.uid);sostituisci(c,c.testo.length,c.testo.length,{aggiunta!r});componi(c);fatto()}})(prendi(0,'paragrafo',0))")
        giu = s.js("oggetti.find(c=>c.tipo==='paragrafo').alta-doc.pagine[0].paragrafi[0].indici.length*trova(scelto).passo")
        self.assertGreater(giu, 10)
        s.clic("#crea")
        with pymupdf.open(stream=s.scaricato("verbale_modificato.pdf"), filetype="pdf") as d, pymupdf.open(stream=finti.verbale(), filetype="pdf") as a:
            for testo, atteso in (("La commissione", giu), ("Riquadro con testo", giu), ("Visita il sito", giu), ("Girata", giu), ("Pagina 1", 0)):
                self.assertAlmostEqual(d[0].search_for(testo)[0].y0 - a[0].search_for(testo)[0].y0, atteso, delta=.2, msg=testo)
            self.assertAlmostEqual(d[0].get_links()[0]["from"].y0, 288 + giu, delta=.2)
            self.assertAlmostEqual(next(d[0].widgets()).rect.y0, 330 + giu, delta=.2)
        s.clic("#annulla")
        self.assertEqual(s.js("[modifiche().length,Object.keys(mossiDi(0)).length]"), [0, 0])
        s.js("cambiaLink(0,doc.pagine[0].link[0].x)")
        s.js("$('k_url').value='www.esempio.it';$('k_url').dispatchEvent(new Event('input'))")
        self.assertEqual(s.js("modifiche().map(c=>[c.tipo,c.nuovo])"), [["link", True]])
        s.clic("#p_originale")
        self.assertEqual(s.js("modifiche().length"), 0)

    def test_dentro_una_tabella_non_scende(self):
        """In una cella il testo che si allunga non spinge le altre righe: se esce dal riquadro, lo dice."""
        import pymupdf
        testo = "Il consiglio inventato si riunisce alle ore nove per discutere il calendario delle prove."
        with pymupdf.open() as d:
            p = d.new_page()
            for i in range(3):
                p.draw_line((50, 80 + 60 * i), (530, 80 + 60 * i))
            for x in (50, 290, 530):
                p.draw_line((x, 80), (x, 200))
            for i in range(4):
                p.insert_textbox((55 + 240 * (i % 2), 85 + 60 * (i // 2), 280 + 240 * (i % 2), 138 + 60 * (i // 2)), testo, fontsize=10)
            (self.dir / "griglia.pdf").write_bytes(d.tobytes())
        s = self.apri("/modifica")
        s.file("#file", self.dir / "griglia.pdf")
        s.aspetta("doc&&disegni.get(doc.id+':0')&&document.querySelectorAll('.zona.paragrafo').length===4")
        s.js("(c=>{scegli(c.uid);sostituisci(c,c.testo.length,c.testo.length,' '+c.testo+' '+c.testo);componi(c);fatto()})(prendi(0,'paragrafo',0))")
        self.assertEqual(s.js("Object.keys(mossiDi(0)).length"), 0)
        self.assertIn("più lungo del suo riquadro", s.js("$('esito').innerText"))

    def test_paragrafo(self):
        """Si scrive in mezzo a un paragrafo: va a capo da solo, il grassetto resta dov'era e se ne mette altro."""
        s = self.apri("/modifica")
        s.file("#file", self.dir / "avviso.pdf")
        s.aspetta("doc&&document.querySelectorAll('.zona.paragrafo').length===4")
        for _ in range(40):                                       # appena aperto, il foglio si sta ancora sistemando
            s.clic(".zona.paragrafo")
            if s.js("!!document.querySelector('div.penna')"):
                break
            time.sleep(.2)
        self.assertEqual(s.js("modifiche().length"), 0)             # solo aperto: non e' una modifica
        s.js("penna_metti(document.querySelector('div.penna'),[18,18])")
        s.scrivi("tutti sono avvisati: qui ")
        s.js("penna_metti(document.querySelector('div.penna'),[0,15])")
        s.aspetta("segnoPar[1]===15")
        s.clic("#t_grassetto")
        self.assertEqual(s.js("[trova(scelto).testo.slice(0,48),trova(scelto).tratti.length,trova(scelto).tratti[0][0],document.activeElement.className]"),
                         ["Con la presente situtti sono avvisati: qui  comu", 4, 15, "penna"])
        self.tasto(s, "Escape", 27)
        s.aspetta("!scrivendo")
        prima = s.js("trova(scelto).righe.length")
        x, y = s.js("(q=>[q.x+q.width/2,q.y+q.height/2])(document.querySelector('.maniglia').getBoundingClientRect())")
        self.trascina(s, [(x, y), (x - 100, y), (x - 180, y)])      # piu' stretto: piu' righe
        self.assertGreater(s.js("trova(scelto).righe.length"), prima)
        s.js("scegli(null)")
        # trova e sostituisci
        self.tasto(s, "h", 72, True)
        s.js("$('ce_testo').focus()")
        s.scrivi("INFORMATICA")
        s.aspetta("trovati.length===2")
        s.js("$('ce_nuovo').focus()")
        s.scrivi("cucina")
        s.clic("#ce_tutti")
        s.aspetta("$('ce_conta').innerText==='Nessuno'")
        s.clic("#crea")
        t = " ".join(finti.testo(s.scaricato("avviso_modificato.pdf")).split())
        self.assertEqual((t.count("corso di cucina"), t.count("informatica")), (2, 0))
        self.assertIn("la frequenza è obbligatoria per tutti", t)
        for _ in range(12):
            s.js("$('annulla').onclick()")
        self.assertEqual(s.js("modifiche().length"), 0)

    def test_pagine_nuove_e_forme(self):
        s = self.apri("/modifica")
        s.file("#file", self.dir / "avviso.pdf")
        s.aspetta("doc&&document.querySelectorAll('.zona.paragrafo').length===4")
        s.js("$('zoom').value='pagina';misura()")
        time.sleep(.5)

        def qui(x, y):
            a, b, z = s.js("(r=>[r.x,r.y,scala])(elPagina(paginaOra()).getBoundingClientRect())")
            return a + x * z, b + y * z

        def voce(bottone, nome):
            s.clic(bottone)
            self.voce(s, nome)
        s.clic("#btnAltro")
        s.clic("#menuAltro [data-modo=freccia]")
        self.trascina(s, [qui(300, 520), qui(350, 540), qui(420, 560)])
        self.assertEqual(s.js("[trova(scelto).tipo,trova(scelto).punta]"), ["linea", 1])
        voce("#btnSegna", "Sottolinea")
        self.trascina(s, [qui(100, 60), qui(150, 80), qui(230, 95)])
        self.assertEqual(s.js("oggetti.filter(c=>c.tipo==='segna').length"), 1)
        self.tasto(s, "Escape", 27)
        s.clic("#btnAltro")
        s.clic("[data-modo=link]")
        self.trascina(s, [qui(72, 380), qui(100, 390), qui(300, 420)])
        s.scrivi("www.esempio.it")
        s.js("scegli(null)")
        self.assertEqual(s.js("modifiche().length"), 3)
        s.js("giraPagine([0],90)")
        s.aspetta("!salvataggio&&ordine[0]===1")
        self.assertEqual(s.js("[doc.pagine[1].w,modifiche().length]"), [842, 0])        # le modifiche sono gia' nella pagina girata
        s.js("$('annulla').onclick()")
        self.assertEqual(s.js("[ordine,modifiche().length]"), [[0], 3])
        s.js("$('ripristina').onclick();paginaBianca(1)")
        s.aspetta("!salvataggio&&ordine.length===2")
        s.js("dopoQuale=ordine.at(-1)")
        s.file("#fileAggiungi", self.dir / "lettera.pdf")
        s.aspetta("!salvataggio&&ordine.length>2")
        s.clic("#btnAltro")
        s.clic("#btnProteggi")
        s.js("$('pr_una').value=$('pr_due').value='Prova123'")
        s.clic("#dlgProteggi [type=submit]")
        import pymupdf
        with pymupdf.open(stream=s.scaricato("avviso_protetto.pdf"), filetype="pdf") as d:
            self.assertTrue(d.needs_pass and d.authenticate("Prova123"))
            self.assertEqual(len(d), s.js("ordine.length"))
            self.assertEqual((round(d[0].rect.width), d[0].get_links()[0]["uri"], d[1].get_text()), (842, "https://www.esempio.it", ""))
            self.assertIn("Gentile", d[2].get_text())

    def test_gruppo_spostato(self):
        s = self.apri("/modifica")
        s.file("#file", self.dir / "disegni.pdf")
        s.aspetta("doc&&disegni.get(doc.id+':0')")
        time.sleep(.5)

        def qui(x, y):
            a, b, z = s.js("(r=>[r.x,r.y,scala])(elPagina(0).getBoundingClientRect())")
            return a + x * z, b + y * z
        self.trascina(s, [qui(20, 20), qui(100, 100), qui(210, 160)])
        self.trascina(s, [qui(125, 75), qui(140, 90), qui(165, 115)])
        self.assertEqual(s.js("oggetti.find(c=>c.tipo==='disegni').mossi"), {"d1": [40, 40], "d2": [40, 40], "d3": [40, 40]})
        self.tasto(s, "ArrowRight", 39)
        s.clic("[data-allinea=s]")
        self.assertEqual(len(s.js("[...new Set([...gruppo.values()].map(o=>o.r[0].toFixed(1)))]")), 1)
        s.clic("#crea")
        import pymupdf
        with pymupdf.open(stream=s.scaricato("disegni_modificato.pdf"), filetype="pdf") as d:
            k = d[0].get_pixmap(dpi=72)
            self.assertGreater(k.pixel(60, 60)[0], 250)              # da qui il riquadro celeste se n'e' andato
            self.assertEqual(k.pixel(230, 180)[2], 255)              # ed e' arrivato qui

    def test_gruppo_spostato_dal_vuoto(self):
        """Il gruppo si afferra anche dal bianco fra un oggetto e l'altro: non deve ricominciare la selezione."""
        s = self.apri("/modifica")
        s.file("#file", self.dir / "disegni.pdf")
        s.aspetta("doc&&disegni.get(doc.id+':0')")

        def qui(x, y):
            a, b, z = s.js("(r=>[r.x,r.y,scala])(elPagina(0).getBoundingClientRect())")
            return a + x * z, b + y * z
        for modo in ("null", "'seleziona'"):
            s.js(f"impostaModo({modo});prendiGruppo(tutti(0).filter(o=>['d3','d8'].includes(o.i)));0")
            self.assertEqual(s.js("gruppo.size"), 2)
            prima = s.js("[...gruppo.values()].map(o=>o.r)")
            x, y = 215, 165                                         # dentro il riquadro, lontano da tutti e due
            s.fai("Input.dispatchMouseEvent", type="mouseMoved", x=qui(x, y)[0], y=qui(x, y)[1])
            time.sleep(.3)
            self.assertEqual(s.js("getComputedStyle(elPagina(0)).cursor"), "move")
            self.trascina(s, [qui(x, y), qui(x + 5, y + 5), qui(x + 10, y + 20)])
            dopo = s.js("[...gruppo.values()].map(o=>o.r)")
            self.assertEqual([[round(b - a) for a, b in zip(p, d)] for p, d in zip(prima, dopo)], [[10, 20, 10, 20]] * 2)
        self.trascina(s, [qui(x, y)])                               # un clic fermo sceglie solo quello che c'e' sotto: lo sfondo
        self.assertEqual(s.js("[...gruppo.values()].map(o=>o.i)"), ["d0"])

    def test_spostato_tiene_le_sue_righe(self):
        """Le scritte centrate sono larghe quanto la riga piu' lunga: se il browser misura un filo di piu' non devono andare a capo."""
        import pymupdf
        with pymupdf.open() as d:
            p = d.new_page(width=400, height=300)
            for y, t in ((60, "senza"), (74.4, "loop con"), (150, "che"), (164.4, "realizzano la")):
                p.insert_text((120 - pymupdf.get_text_length(t, "helv", 12) / 2, y), t, fontsize=12, fontname="helv")
            (self.dir / "centrate.pdf").write_bytes(d.tobytes())
        s = self.apri("/modifica")
        s.file("#file", self.dir / "centrate.pdf")
        s.aspetta("doc&&disegni.has(doc.id+':0')")
        self.assertEqual(s.js("doc.pagine[0].paragrafi.map(p=>[p.quante,p.allinea])"), [[2, 1], [2, 1]])
        # il browser misura l'1,5 per cento in piu', come succede con certi caratteri
        s.js("(()=>{const v=largo;largo=(...a)=>v(...a)*1.015;impostaModo('seleziona');prendiGruppo(tutti(0));spostaGruppo(100,50)})()")
        self.assertEqual(s.js("oggetti.map(c=>c.righe.map(r=>r.p.map(q=>q[0]).join('')))"), [["senza", "loop con"], ["che", "realizzano la"]])
        s.clic("#crea")
        testo = finti.testo(s.scaricato("centrate_modificato.pdf"))
        self.assertIn("loop con", testo)
        self.assertIn("realizzano la", testo)

    def test_trasforma_e_riprendi(self):
        """Ingrandire, ruotare, duplicare, mettere davanti e sostituire; salvato e riaperto, quello che si e' aggiunto si cambia ancora."""
        import pymupdf
        s = self.apri("/modifica")
        s.file("#file", self.dir / "disegni.pdf")
        s.aspetta("doc&&disegni.get(doc.id+':0')")
        time.sleep(.5)

        def qui(x, y):
            a, b, z = s.js("(r=>[r.x,r.y,scala])(elPagina(0).getBoundingClientRect())")
            return a + x * z, b + y * z
        centro = lambda sel: s.js(f"(r=>[r.x+r.width/2,r.y+r.height/2])(document.querySelector('{sel}').getBoundingClientRect())")
        # il riquadro celeste (50,50,200,150): con la maniglia raddoppia
        s.js("prendiGruppo([tutti(0).find(o=>o.i==='d1')])")
        r = s.js("cassaGruppo()")
        self.trascina(s, [centro(".telaio .maniglia"), qui(r[2] - 20, r[3] - 10), qui(r[0] + (r[2] - r[0]) * 1.5, r[1] + (r[3] - r[1]) * 1.5)])
        m = s.js("oggetti.find(c=>c.tipo==='disegni').mossi.d1")
        self.assertTrue(abs(m[0] - 1.5) < .06 and m[0] == m[3] and not m[1], m)
        self.assertLess(max(abs(a - b) for a, b in zip(s.js("cassaGruppo()").__getitem__(slice(0, 2)), r[:2])), 1)
        # un quarto di giro, una copia, davanti a tutto
        s.clic("#gr_misura [data-gira]")
        s.clic("#gr_appunti [data-duplica]")
        self.assertEqual(s.js("[...gruppo.values()].map(o=>o.i)"), ["d1.1"])
        s.clic("#gr_piano [data-piano='1']")
        self.assertEqual(s.js("oggetti.find(c=>c.tipo==='disegni').mossi['d1.1'][6]"), 1)
        s.js("elimina()")
        self.assertEqual(s.js("[Object.keys(oggetti.find(c=>c.tipo==='disegni').mossi),oggetti.find(c=>c.tipo==='disegni').codici]"), [["d1"], []])
        s.js("$('annulla').onclick();$('annulla').onclick();$('annulla').onclick();$('annulla').onclick()")
        # un testo aggiunto: girato con il cerchietto, poi in fondo
        s.js("""(()=>{const c={uid:prossimo++,tipo:'testo',pagina:0,rect:[220,200,340,220],testo:'Aggiunta mia',font:'helv',dim:14,colore:'#ff0000',grassetto:false,corsivo:false,allinea:0,interlinea:1.2,opacita:100,ripeti:''};
            componi(c);oggetti.push(c);scegli(c.uid);fatto(c)})()""")
        x, y = centro(".ogg.scelto .gira")
        cx, cy = s.js("(r=>[r.x+r.width/2,r.y+r.height/2])(document.querySelector('.ogg.scelto').getBoundingClientRect())")
        raggio = cy - y
        self.trascina(s, [(x, y), (x + raggio / 2, y + 5), (cx + raggio, cy)])
        self.assertAlmostEqual(s.js("trova(scelto).giro"), 90, delta=4)
        dopo = s.js("(r=>[r.x+r.width/2,r.y+r.height/2])(document.querySelector('.ogg.scelto').getBoundingClientRect())")
        self.assertTrue(abs(dopo[0] - cx) < 12 and abs(dopo[1] - cy) < 12, (dopo, cx, cy))      # gira intorno al suo centro
        s.js("$('o_giro').value=90;$('o_giro').onchange()")
        s.clic("#g_piano [data-piano='-1']")
        self.assertTrue(s.js("trova(scelto).dietro"))
        s.clic("#g_piano [data-piano='1']")
        s.clic("#crea")
        dati = s.scaricato("disegni_modificato.pdf")
        with pymupdf.open(stream=dati, filetype="pdf") as d:
            self.assertEqual([tuple(round(v) for v in l["dir"]) for b in d[0].get_text("dict")["blocks"] for l in b.get("lines", []) if "Aggiunta" in l["spans"][0]["text"]], [(0, 1)])
        (self.dir / "ripreso.pdf").write_bytes(dati)
        s = self.apri("/modifica")
        s.file("#file", self.dir / "ripreso.pdf")
        s.aspetta("doc&&disegni.get(doc.id+':0')")
        self.assertEqual(s.js("[oggetti.map(c=>[c.tipo,c.testo,c.giro]),daSalvare()]"), [[["testo", "Aggiunta mia", 90]], False])
        s.js("scegli(oggetti[0].uid);cambia(c=>c.testo='Cambiata dopo')")
        s.clic("#crea")
        with pymupdf.open(stream=s.scaricato("ripreso_modificato.pdf"), filetype="pdf") as d:
            t = d[0].get_text()
            self.assertTrue("Cambiata dopo" in t and "Aggiunta mia" not in t, t)

    def test_riprende_anche_dalla_copia_automatica(self):
        """Un PDF con cose aggiunte la volta scorsa, cambiato e non salvato: ripreso il lavoro, foto e annulla tornano giusti."""
        import base64
        import modifica
        import pymupdf

        def foto(colore):
            k = pymupdf.Pixmap(pymupdf.csRGB, pymupdf.IRect(0, 0, 20, 20), False)
            k.set_rect(k.irect, colore)
            return "data:image/png;base64," + base64.b64encode(k.tobytes("png")).decode()
        uno = lambda x, i: {"tipo": "immagine", "pagina": 0, "rect": [x, 100, x + 50, 150], "immagine": i, "opacita": 100, "dietro": False, "ripeti": ""}
        pulito = modifica.carica("x.pdf", (self.dir / "disegni.pdf").read_bytes())["id"]
        (self.dir / "aggiunte.pdf").write_bytes(modifica.crea(pulito, {"immagini": {"i1": foto((255, 0, 0)), "i2": foto((0, 0, 255))}, "oggetti": [uno(50, "i1"), uno(150, "i2")]})[0])
        s = self.apri("/modifica")
        s.js("numeroImmagine=7")
        s.file("#file", self.dir / "aggiunte.pdf")
        s.aspetta("oggetti.length===2")
        colori = "oggetti.map(c=>{const i=immagini[c.immagine];return [c.rect[0],i.src]})"
        prima = s.js(colori)
        self.assertNotEqual(prima[0][1], prima[1][1])
        s.js("scegli(oggetti[0].uid);elimina()")
        s.js("bozzeProva.giro()")
        s.chiudi()
        self.schede.remove(s)
        s = self.apri("/modifica")
        s.aspetta("document.querySelector('#bozze .riprendi')")
        s.clic("#bozze .riprendi")
        s.aspetta("oggetti.length===1")
        self.assertEqual(s.js(colori), prima[1:])
        s.js("$('annulla').onclick()")
        self.assertEqual(s.js(colori), prima)
        s.clic("#crea")                                       # niente di cambiato rispetto a prima: le foto ci sono ancora
        with pymupdf.open(stream=s.scaricato("aggiunte_modificato.pdf"), filetype="pdf") as d:
            k = d[0].get_pixmap(dpi=72)
            self.assertEqual([k.pixel(*q) for q in ((60, 110), (160, 110))], [(255, 0, 0), (0, 0, 255)])

    def test_immagine_sostituita_e_spazi_uguali(self):
        import pymupdf
        d = pymupdf.open()
        p = d.new_page(width=400, height=400)
        k = pymupdf.Pixmap(pymupdf.csRGB, pymupdf.IRect(0, 0, 40, 20), False)
        k.set_rect(k.irect, (255, 0, 0))
        p.insert_image(pymupdf.Rect(100, 100, 180, 140), pixmap=k)
        for x in (20, 60, 200):
            p.draw_rect(pymupdf.Rect(x, 300, x + 20, 320), color=None, fill=(0, 0, 1))
        k.set_rect(k.irect, (0, 255, 0))
        (self.dir / "rossa.pdf").write_bytes(d.tobytes())
        (self.dir / "verde.png").write_bytes(k.tobytes("png"))
        s = self.apri("/modifica")
        s.file("#file", self.dir / "rossa.pdf")
        s.aspetta("doc&&disegni.get(doc.id+':0')")
        s.js("scegli(prendi(0,'figura',0).uid);duplica()")
        self.assertEqual(s.js("oggetti.map(c=>[c.tipo,!!c.copia])"), [["figura", True]])
        s.js("elimina();scegli(prendi(0,'figura',0).uid);ruota(90);destinazione='sostituisci'")
        s.file("#fileImmagine", self.dir / "verde.png")
        s.aspetta("oggetti.some(c=>c.tipo==='immagine')")
        self.assertEqual(s.js("oggetti.filter(c=>c.tipo==='immagine').map(c=>[c.giro,c.rect.map(Math.round)])"), [[90, [100, 100, 180, 140]]])
        s.js("prendiGruppo(tutti(0).filter(o=>o.k==='dis'));distribuisci(0)")
        self.assertEqual(s.js("[...gruppo.values()].map(o=>o.r[0])"), [20, 110, 200])
        s.clic("#crea")
        with pymupdf.open(stream=s.scaricato("rossa_modificato.pdf"), filetype="pdf") as d:
            k = d[0].get_pixmap(dpi=72)
            self.assertEqual([k.pixel(*q) for q in ((140, 85), (105, 120), (120, 310), (70, 310))], [(0, 255, 0), (255, 255, 255), (0, 0, 255), (255, 255, 255)])

    def test_scansione_ricercabile(self):
        s = self.apri("/modifica")
        s.file("#file", self.dir / "scansione.pdf")
        s.aspetta("doc&&!$('btnLeggi').hidden")
        self.tasto(s, "f", 70, True)
        s.scrivi("zanzibarri")
        s.aspetta("$('ce_conta').innerText==='Nessuno'&&$('ce_nota').innerText.includes('scansione')")
        s.clic("#ce_nota button")
        s.aspetta("$('ce_conta').innerText==='1 di 1'", 60)
        s.aspetta("document.querySelectorAll('.lente .luce').length===2")              # le due righe lette sono in risalto
        x0, y0, x1, y1 = s.js("""(async()=>{const v=await paroleDi(0),b=elPagina(0).getBoundingClientRect(),m=w=>[b.x+(w[1]+w[3])/2*scala,b.y+(w[2]+w[4])/2*scala];
            return [...m(v.find(w=>w[0]==='signor')),...m(v.find(w=>w[0]==='Zanzibarri'))]})()""")
        self.trascina(s, [(x0, y0), ((x0 + x1) / 2, y0), (x1, y1)])
        s.aspetta("document.querySelectorAll('.azioni button').length===3")
        self.assertEqual(s.js("testoLente()"), "signor Zanzibarri")
        self.assertEqual(s.js("[$('btnLeggi').hidden,daSalvare(),document.querySelectorAll('.segni .ora').length]"), [True, True, 1])
        s.js("bozzeProva.giro()")
        self.assertEqual(len(self.bozze()), 1)
        s.clic("#crea")
        self.assertIn("Zanzibarri", finti.testo(s.scaricato("scansione_ricercabile.pdf")))
        self.assertFalse(s.js("daSalvare()"))

    def test_cerca_nei_pdf_normali(self):
        s = self.apri("/modifica")
        s.file("#file", self.dir / "lettera.pdf")
        s.aspetta("doc")
        s.clic("#btnCerca")
        s.scrivi("PAGINA")
        s.aspetta("$('ce_conta').innerText.startsWith('1 di ')")
        n = s.js("trovati.length")
        self.assertGreater(n, 1)
        self.tasto(s, "Enter", 13)
        self.assertEqual(s.js("$('ce_conta').innerText"), f"2 di {n}")
        self.tasto(s, "Escape", 27)
        self.assertEqual(s.js("[$('cerca').hidden,trovati.length]"), [True, 0])

    def password(self, s, testo="Perché€1"):
        s.aspetta("document.querySelector('#dlgPassword')?.open")
        s.scrivi(testo)
        s.clic("#pw_si")

    def test_leggi(self):
        s = self.apri("/leggi")
        s.file("#file", self.dir / "lettera.pdf")
        s.aspetta("document.querySelector('.foglio[data-n=\"0\"] img')&&document.querySelector('.parole span')")
        # le parole stanno proprio sopra l'immagine, larghe quanto quelle stampate
        larga, vera = s.js("(()=>{const w=document.querySelector('.parole span'),t=w.textContent;w.textContent=t.trim();const a=w.getBoundingClientRect().width/leggiPDF.stato().scala;w.textContent=t;return [a,t.trim()]})()")
        self.assertEqual(vera, "Gentile")
        import pymupdf
        with pymupdf.open(self.dir / "lettera.pdf") as d:
            q = d[0].get_text("words")[0]
        self.assertAlmostEqual(larga, q[2] - q[0], delta=1.5)
        copiato = """(()=>{const p=document.querySelector('.parole');getSelection().selectAllChildren(p);const d=new DataTransfer();
            document.dispatchEvent(new ClipboardEvent('copy',{clipboardData:d,bubbles:true,cancelable:true}));getSelection().removeAllRanges();return d.getData('text/plain')})()"""
        self.assertEqual(s.js(copiato), "Gentile cliente, il preventivo scade domani.\nImporto totale 250 euro")
        s.clic("#cerca")
        s.scrivi("DOCUMENTO")
        s.aspetta("leggiPDF.stato().trovati===2&&!leggiPDF.stato().cercando")
        self.assertEqual(s.js("document.querySelector('#quanti').textContent"), "1 di 2")
        s.clic("#trovaDopo")
        s.aspetta("leggiPDF.stato().attuale===2&&document.querySelector('.foglio[data-n=\"2\"] .luci .questo')")
        for giro in (90, 180, 270, 0):                                        # girata: riquadro e pagina restano insieme
            s.js("document.querySelector('#gira').click()")
            self.assertEqual(s.js("leggiPDF.stato().giro"), giro)
            self.assertTrue(s.js("(()=>{const f=document.querySelector('.foglio[data-n=\"2\"]').getBoundingClientRect(),d=document.querySelector('.foglio[data-n=\"2\"] .dentro').getBoundingClientRect();return Math.abs(f.x-d.x)<1.5&&Math.abs(f.y-d.y)<1.5&&Math.abs(f.width-d.width)<1.5&&Math.abs(f.height-d.height)<1.5})()"), giro)
        s.js("const d=document.querySelector('#disposizione');d.value='libro';d.onchange({target:d})")
        self.assertEqual(s.js("[...document.querySelectorAll('.fila')].map(f=>f.children.length).join()"), "2,2")
        s.js("document.querySelector('#carta').value='scura';document.querySelector('#carta').onchange({target:document.querySelector('#carta')});document.querySelector('#piu').click()")
        self.assertEqual(s.js("[document.querySelector('#lettore').dataset.carta,typeof leggiPDF.stato().zoom].join()"), "scura,number")

    def test_leggi_recenti_e_ripresa(self):
        s = self.apri("/leggi")
        s.js("confirm=()=>true;document.querySelector('#svuota').onclick()")
        s.file("#file", self.dir / "lettera.pdf")
        s.aspetta("document.querySelector('.foglio img')")
        s.js("document.querySelector('#ingrandimento').value='1';document.querySelector('#ingrandimento').onchange({target:document.querySelector('#ingrandimento')})")
        s.clic("#dopo")
        s.aspetta("leggiPDF.stato().attuale===1")
        s.clic("#segna")
        time.sleep(1)
        self.p.spegni()                                                       # programma riavviato a scheda aperta
        self.p.accendi()
        s.js("document.querySelector('#piu').click()")
        s.aspetta("document.querySelector('.foglio[data-n=\"2\"] img')")
        time.sleep(1)
        altra = self.apri("/leggi")
        altra.aspetta("document.querySelector('#recenti ul').innerText.includes('Pagina 2 di 3')")
        self.assertIn("1 segnalibro", altra.js("document.querySelector('#recenti ul').innerText"))
        altra.file("#file", self.dir / "lettera.pdf")
        altra.aspetta("leggiPDF.stato().attuale===1&&leggiPDF.stato().doc.segnalibri.join()==='1'")
        self.assertEqual(altra.js("leggiPDF.stato().zoom"), 1.25)
        terza = self.apri("/leggi")
        terza.aspetta("!document.querySelector('#recenti').hidden")
        terza.js("confirm=()=>true;document.querySelector('#svuota').onclick()")
        terza.aspetta("document.querySelector('#recenti').hidden")

    def test_leggi_password_e_scansioni(self):
        s = self.apri("/leggi")
        s.file("#file", self.dir / "chiuso.pdf")
        self.password(s, "Perché€1")
        s.aspetta("document.querySelector('.foglio img')")
        self.assertEqual(s.js("leggiPDF.stato().doc.pagine.length"), 3)
        s.file("#file", self.dir / "scansione.pdf")
        s.aspetta("document.querySelector('#notizia [data-fai]').textContent==='Leggi le scansioni'&&!document.querySelector('#notizia').hidden")
        s.clic("#notizia [data-fai]")
        s.aspetta("document.querySelector('#notizia').innerText.includes('Fatto:')", 90)
        s.clic("#cerca")
        s.scrivi("zanzibarri")
        s.aspetta("leggiPDF.stato().trovati===1")
        s.aspetta("document.querySelector('.parole').textContent.includes('Zanzibarri')")
        s.clic("#notizia [data-fai]")
        import pymupdf
        with pymupdf.open(stream=s.scaricato("scansione_ricercabile.pdf"), filetype="pdf") as d:
            self.assertIn("Zanzibarri", d[0].get_text())

    def test_sblocca(self):
        import pymupdf
        s = self.apri("/sblocca")
        s.file("#file", self.dir / "bloccato.pdf")                    # si apre da solo: nessuna domanda
        s.aspetta("document.querySelector('[data-scarica]')")
        self.assertFalse(s.js("!!document.querySelector('#dlgPassword')"))
        s.clic("[data-scarica]")
        with pymupdf.open(stream=s.scaricato("bloccato_senza_password.pdf"), filetype="pdf") as d:
            self.assertEqual((d.metadata["encryption"], len(d)), (None, 3))
        s.file("#file", self.dir / "chiuso.pdf")
        self.password(s, "sbagliata")
        s.aspetta("$('pw_errore').textContent.includes('sbagliata')")
        s.js("$('pw_campo').select()")
        self.password(s)
        s.aspetta("document.querySelectorAll('[data-scarica]').length===2")
        s.file("#file", self.dir / "chiuso.pdf")                      # la stessa password non si chiede due volte
        s.aspetta("document.querySelectorAll('[data-scarica]').length===3")
        self.assertFalse(s.js("$('dlgPassword').open"))

    def test_password_annullata_e_anonimizza(self):
        s = self.apri("/modifica")
        s.file("#file", self.dir / "chiuso.pdf")
        s.aspetta("document.querySelector('#dlgPassword')?.open")
        s.clic("#pw_no")
        s.aspetta("document.querySelector('#esito .errore')?.textContent.includes('password')")
        s.js("""fetch('/documenti/analizza',{method:'POST',headers:{'Content-Type':'application/json'},
            body:JSON.stringify({nome:'chiuso.pdf',dati:'%s'})}).then(r=>r.json()).then(r=>window.risposta=r);0""" % base64.b64encode((self.dir / "chiuso.pdf").read_bytes()).decode())
        self.password(s)
        self.assertNotIn("password", json.dumps(s.aspetta("window.risposta")))       # Anonimizza manda il file dentro un JSON

    def test_penna_firma_a_mano_e_testo(self):
        import pymupdf
        s = self.apri("/modifica")
        s.file("#file", self.dir / "chiuso.pdf")
        self.password(s)
        s.aspetta("typeof doc!=='undefined'&&doc&&document.querySelector('.pagina img')")
        s.clic("#btnAltro")
        s.clic("[data-modo=penna]")
        x, y = s.js("(r=>[r.x,r.y])(document.querySelector('.pagina').getBoundingClientRect())")
        self.trascina(s, [(x + 100 + i * 5, y + 260 + i % 7 * 4) for i in range(40)])
        s.aspetta("oggetti.length===1&&oggetti[0].tipo==='tratto'")
        self.trascina(s, [(x + 100 + i * 5, y + 330) for i in range(20)])      # la penna resta in mano
        s.aspetta("oggetti.length===2")
        s.clic("#btnFirma")
        s.clic("#disegnaFirma")
        fx, fy = s.js("(r=>[r.x,r.y])(document.querySelector('#aMano canvas').getBoundingClientRect())")
        self.trascina(s, [(fx + 60 + i * 5, fy + 60 + i % 9 * 6) for i in range(50)])
        s.clic("#am_usa")
        s.aspetta("!$('dlgFirma').open&&modo==='firma'")
        s.punto(x + 250, y + 430)
        s.aspetta("oggetti.length===3")
        s.js("creaPDF().then(r=>r.blob.arrayBuffer()).then(b=>window.fatto=btoa(String.fromCharCode(...new Uint8Array(b))))")
        with pymupdf.open(stream=base64.b64decode(s.aspetta("window.fatto")), filetype="pdf") as d:
            self.assertFalse(d.needs_pass or d.metadata["encryption"])
            self.assertEqual(len(d[0].get_drawings()), 2)
            self.assertEqual(len(d[0].get_images()), 1)
            scala, attesi = s.js("[scala,oggetti[0].rect]")
            self.assertLess(max(abs(a - b) for a, b in zip(d[0].get_drawings()[0]["rect"], attesi)), 4)
        r = s.js("creaPDF('txt').then(r=>r.blob.text())")
        self.assertIn("Importo totale 250 euro", r)
        self.assertIn("Terza pagina", r)

    def test_codice_del_colore(self):
        """Si clicca una scritta e si legge il suo colore, anche com'e' fatto per la stampa; scrivendo un codice lo si cambia."""
        (self.dir / "tipografia.pdf").write_bytes(finti.da_tipografia())
        s = self.apri("/modifica")
        s.file("#file", self.dir / "tipografia.pdf")
        s.aspetta("typeof doc!=='undefined'&&doc&&document.querySelector('.pagina img')")
        self.cambia_riga(s, "tinta piatta", "Scritta cambiata")
        s.aspetta("$('t_rgb').textContent.includes('PANTONE 185 C')")
        self.assertRegex(s.js("$('t_codice').value"), "^#[0-9A-F]{6}$")
        self.assertRegex(s.js("$('t_rgb').textContent"), r"^RGB \d+, \d+, \d+ · nel PDF: tinta piatta «PANTONE 185 C» 100%$")
        prima = s.js("oggetti[0].colore")
        for scritto, vale in (("0a7", "#00aa77"), ("non un colore", "#00aa77"), (prima, prima)):
            s.js(f"$('t_codice').value={json.dumps(scritto)};$('t_codice').dispatchEvent(new Event('change'))")
            self.assertEqual(s.js("[oggetti[0].colore,$('t_codice').value]"), [vale, vale.upper()])
            self.assertEqual(s.js("$('t_rgb').textContent.includes('PANTONE')"), vale == prima)

    def test_qr_code(self):
        """Le impronte sono di codici letti davvero da un altro programma, e le stesse dell'app Android."""
        import pymupdf
        s = self.apri("/modifica")
        s.file("#file", self.dir / "lettera.pdf")
        s.aspetta("typeof doc!=='undefined'&&doc&&document.querySelector('.pagina img')")
        impronte = s.js("""(vario=>[4,40,300,663].map(n=>{const q=qr(vario.slice(0,n));let r='',h=0;
            q.neri.forEach((v,i)=>{if(i&&i%q.lato===0)r+='\\n';r+=v?'#':'.'});for(const c of r)h=h*31+c.charCodeAt()|0;return [q.lato,h]}))
            (Array.from({length:700},(_,i)=>'ABCDEFGHijklmnop0123456789 .,:;/-@'[i*7%34]).join(''))""")
        self.assertEqual(impronte, [[21, 312807584], [29, -1754495137], [69, -326701720], [97, -1293518978]])
        self.assertEqual(s.js("[qr(''),qr('x'.repeat(667)),qr('è'.repeat(334)),qr('x'.repeat(666)).lato]"), [None, None, None, 97])
        self.assertEqual(s.js("['www.esempio.it','a@esempio.it','+39 06 1234','due parole.it','javascript:alert(1)','12'].map(qrTesti.link)"),
                         ["https://www.esempio.it", "mailto:a@esempio.it", "tel:+39061234", "", "", ""])
        self.assertEqual(s.js("[qrTesti.wifi('Casa;mia','a:b '),qrTesti.wifi('Bar',''),qrTesti.wifi('','x'),qrTesti.contatto('Rossi; Mario','','a@b.it','')]"),
                         ["WIFI:T:WPA;S:Casa\\;mia;P:a\\:b ;;", "WIFI:T:nopass;S:Bar;;", "", "BEGIN:VCARD\nVERSION:3.0\nN:;Rossi\\; Mario;;;\nFN:Rossi\\; Mario\nEMAIL:a@b.it\nEND:VCARD"])
        s.clic("#btnAltro")
        s.clic("#btnQr")
        self.assertTrue(s.js("$('dlgQr').open&&$('qr_metti').disabled&&$('qr_tela').hidden"))
        s.clic("[data-qr=wifi]")
        s.js("for(const [i,v] of [['qr_rete','Casa'],['qr_password','segreta']]){$(i).value=v;$(i).dispatchEvent(new Event('input',{bubbles:true}))}")
        s.clic("#qr_metti")
        s.aspetta("oggetti.length===1&&oggetti[0].tipo==='immagine'&&!$('dlgQr').open")
        s.aspetta("$('qr_password').value===''")
        s.js("creaPDF().then(r=>r.blob.arrayBuffer()).then(b=>window.fatto=btoa(Array.from(new Uint8Array(b),c=>String.fromCharCode(c)).join('')))")
        with pymupdf.open(stream=base64.b64decode(s.aspetta("window.fatto")), filetype="pdf") as d:
            im = d[0].get_images()
            self.assertEqual(len(im), 1)
            self.assertNotEqual(im[0][8], "DCTDecode")                          # nitido: niente compressione delle foto
            r = d[0].get_image_rects(im[0][0])[0]
            self.assertAlmostEqual(r.width, r.height, delta=.5)

    def test_compilazione_guidata(self):
        """Un campo alla volta con la tastiera, dal foglio col mouse, il controllo degli obbligatori e il PDF salvato."""
        import pymupdf
        s = self.apri("/leggi")
        s.file("#file", self.dir / "compilabile.pdf")
        s.aspetta("!document.querySelector('#notizia').hidden&&document.querySelector('#notizia [data-fai]').textContent==='Compila'")
        s.clic("#notizia [data-fai]")
        s.aspetta("document.activeElement.id==='cp_valore'")
        self.assertEqual(s.js("[document.querySelector('#cp_nome').textContent,!!document.querySelector('.obbligo')]"), ["Nome e cognome", True])
        s.scrivi("Mario Zanzibarri")
        self.tasto(s, "Enter", 13)
        self.assertEqual(s.js("[document.querySelector('#cp_nome').textContent,document.activeElement.type]"), ["Data di nascita", "date"])
        s.js("(e=>{e.value='2010-02-03';e.dispatchEvent(new Event('input',{bubbles:true}))})(document.querySelector('#cp_valore'))")
        self.tasto(s, "Enter", 13)
        s.scrivi("dodici")
        self.assertTrue(s.js("document.querySelector('#cp_nota').classList.contains('male')"))
        s.clic("#cp_svuota")
        s.scrivi("1.250,50")
        s.clic("#cp_dopo")
        s.scrivi("100")
        s.aspetta("compilaPDF.stato().qui===3&&leggiPDF.stato().doc.versione>0")
        s.clic("#cp_fine")
        self.assertEqual(s.js("[...document.querySelectorAll('[data-vai]')].map(b=>b.firstChild.textContent)"), ["Accetto"])
        s.clic("[data-vai]")
        s.aspetta("document.querySelector('.foglio[data-n=\"1\"] .campiModulo .questo')")
        s.js("document.querySelector('.foglio[data-n=\"1\"] .campiModulo .questo').click()")            # sul foglio, come col mouse
        self.assertTrue(s.js("document.querySelector('#corpoCompila input').checked"))
        s.clic("#cp_fine" if s.js("!document.querySelector('#cp_fine').hidden") else "#cp_dopo")
        self.assertEqual(s.js("document.querySelector('.esitoCompila').textContent"), "I campi obbligatori ci sono tutti.")
        s.js("window.uscito=null;const vecchia=URL.createObjectURL;URL.createObjectURL=f=>{window.uscito=f;return vecchia.call(URL,f)}")
        s.clic("#cp_salva")
        s.aspetta("window.uscito&&document.querySelector('#cp_nota').textContent.includes('Download')")
        self.assertEqual(s.js("window.uscito.name"), "compilabile_compilato.pdf")
        dati = base64.b64decode(s.js("window.uscito.arrayBuffer().then(b=>btoa(Array.from(new Uint8Array(b),c=>String.fromCharCode(c)).join('')))"))
        with pymupdf.open(stream=dati, filetype="pdf") as d:
            v = {w.field_name: w.field_value for p in d for w in p.widgets()}
        self.assertEqual([v[k] for k in ("f1_01", "nascita", "a", "b", "tot")], ["Mario Zanzibarri", "03/02/2010", "1250.5", "100", "1350.5"])
        self.assertFalse(s.js("compilaPDF.daSalvare()"))
        self.tasto(s, "Escape", 27)
        self.assertTrue(s.js("document.querySelector('#compila').hidden&&!document.querySelector('.campiModulo button')"))

    def test_formule_e_numeri_ammessi(self):
        """La stessa formula nella pagina, in Python e nello script che finisce nel PDF."""
        import formule
        import moduli
        from decimal import Decimal
        s = self.apri("/moduli")
        casi = [("A × B : 4", [10, 6]), ("-A + 2,5 × (B − 1)", [3, 5]), ("A × (1 + 22%)", [200]), ("A : B", [1, 0]), ("A - B - C", [10, 3, 2]), ("a/b/2", [12, 3])]
        for f, v in casi:
            atteso = formule.calcola(formule.leggi(f, len(v)), [Decimal(x) for x in v])
            atteso = "" if atteso is None else f"{atteso.normalize():f}".replace(".", ",")
            nomi = [f"campo{i}" for i in range(len(v))]
            script = moduli._js_formula(f, nomi, [1] * len(v), list(range(len(v))))
            valori = json.dumps({n: str(x) for n, x in zip(nomi, v)})
            self.assertEqual(s.js(f"(()=>{{const V={valori},event={{value:''}};(function(event){{{script}}}).call({{getField:n=>({{valueAsString:V[n]}})}},event);return event.value}})()"), atteso, f)
            self.assertEqual(s.js(f"(r=>isFinite(r)?String(Math.round(r*1e8)/1e8).replace('.',','):'')(formulePDF.calcola(formulePDF.leggi({json.dumps(f)},{len(v)}),{v}))"), atteso, f)
        s.file("#file", self.dir / "modulo.pdf")
        s.aspetta("doc&&campi.length===3")
        s.js("campi.forEach((c,i)=>Object.assign(c,{nome:['prezzo','quanti','totale'][i],formato:'numero'}));scelti=new Set([campi[2].uid]);aggiorna()")
        s.js("(e=>{e.value='formula';e.onchange()})($('p_calcolo'));usaNelCalcolo(campi.slice(0,2),false);modoCalcolo(null);aggiorna()")
        self.assertIn("A = prezzo · B = quanti", s.js("$('elenco_fonti').textContent"))
        s.clic("#p_formula")
        s.scrivi("A × ")
        self.assertIn("finisce a metà", s.js("$('nota_formula').textContent"))
        s.scrivi("B × (1 + 22%)")
        self.tasto(s, "Tab", 9)
        self.assertEqual(s.js("[campi[2].calcolo.formula,calcola(campi[2],c=>c===campi[0]?'10':'2')]"), ["A × B × (1 + 22%)", "24,4"])
        s.js("scelti=new Set([campi[0].uid]);aggiorna()")
        for q, v in (("#p_minimo", "1"), ("#p_massimo", "1.000")):
            s.clic(q)
            s.scrivi(v)
            self.tasto(s, "Tab", 9)
        self.assertEqual(s.js("[campi[0].minimo,campi[0].massimo,valoreValido(campi[0],'1.001'),valoreValido(campi[0],'999,5')]"), ["1", "1.000", False, True])
        s.js("eliminaScelti()")                                                          # tolto un campo, la formula lo dice
        self.assertEqual(s.js("[campi[1].calcolo.formula,campi[1].calcolo.fonti.length]"), ["? × A × (1 + 22%)", 1])

    def test_controlla_il_pdf(self):
        import pymupdf
        s = self.apri("/leggi")
        s.file("#file", self.dir / "controllare.pdf")
        s.aspetta("document.querySelector('.foglio img')")
        s.js("controllaPDF.apri()")
        s.aspetta("document.querySelector('#corpoControlla .esitoCompila')")
        self.assertEqual(s.js("document.querySelector('#corpoControlla .esitoCompila').textContent"), "3 cose da sistemare, 3 da guardare")
        s.js("[...document.querySelectorAll('.vociControllo .vaiPunto')].find(b=>b.textContent.includes('grigia')).click()")
        s.aspetta("document.querySelector('.foglio .segnoControllo')")
        for campo, testo in (("#ct_titolo", "Avviso"), ("[data-gruppo=figure]", "Un rettangolo verde")):
            s.clic(campo)
            s.scrivi(testo)
        s.js("(e=>{e.value='it-IT';e.dispatchEvent(new Event('input',{bubbles:true}))})(document.querySelector('#ct_lingua'))")
        s.js("window.uscito=null;const vecchia=URL.createObjectURL;URL.createObjectURL=f=>{window.uscito=f;return vecchia.call(URL,f)}")
        s.clic("#ct_salva")
        s.aspetta("window.uscito&&document.querySelector('#ct_nota').textContent.includes('Download')")
        self.assertEqual(s.js("window.uscito.name"), "controllare_accessibile.pdf")
        dati = base64.b64decode(s.js("window.uscito.arrayBuffer().then(b=>btoa(Array.from(new Uint8Array(b),c=>String.fromCharCode(c)).join('')))"))
        with pymupdf.open(stream=dati, filetype="pdf") as d:
            self.assertEqual(d.metadata["title"], "Avviso")
        s.clic("#ct_tipografia")
        s.aspetta("document.querySelector('#corpoControlla').textContent.includes('sgranata')")
        self.assertTrue(s.js("document.querySelector('#piedeControlla').hidden"))
        self.tasto(s, "Escape", 27)
        self.assertTrue(s.js("document.querySelector('#controlla').hidden&&!document.querySelector('.segnoControllo')"))

    def test_timbro(self):
        """Si sceglie o si scrive, si mette, si cambia; nel PDF e' testo vero e riaprendolo si puo' ancora cambiare."""
        import pymupdf
        s = self.apri("/modifica")
        s.js("localStorage.removeItem('timbri');localStorage.removeItem('timbro_colore')")
        s.file("#file", self.dir / "lettera.pdf")
        s.aspetta("typeof doc!=='undefined'&&doc&&document.querySelector('.pagina img')")
        s.clic("#btnAltro")
        s.clic("#btnTimbro")
        self.assertTrue(s.js("$('dlgTimbro').open&&$('tm_metti').disabled&&$('tm_gruppo_miei').hidden"))
        s.clic("[data-timbro=PAGATO]")
        s.clic("#tm_data")
        s.clic("#tm_metti")
        s.aspetta("oggetti.length===1&&!$('dlgTimbro').open")
        self.assertRegex(s.js("oggetti[0].timbro"), r"^PAGATO\n\d\d/\d\d/\d{4}$")
        self.assertEqual(s.js("[$('p_titolo').textContent.split(' ')[0],$('i_sfondo').parentElement.hidden,oggetti[0].timbroColore]"), ["Timbro", True, "#c62828"])
        largo = s.js("oggetti[0].rect[2]-oggetti[0].rect[0]")
        s.clic("#i_cambia")
        s.js("$('tm_testo').value='Ricevuto dalla segreteria';$('tm_testo').dispatchEvent(new Event('input',{bubbles:true}))")
        s.clic("[data-tinta='#1a4fa0']")
        s.clic("#tm_metti")
        s.aspetta("oggetti[0].timbro==='Ricevuto dalla segreteria'")
        self.assertGreater(s.js("oggetti[0].rect[2]-oggetti[0].rect[0]"), largo * 1.5)
        self.assertEqual(s.js("localStorage.getItem('timbri')"), None)          # cambiandone uno non se ne tiene un altro
        s.js("nuovoTimbro()")
        s.js("$('tm_testo').value='  Classe   3A ';$('tm_testo').dispatchEvent(new Event('input',{bubbles:true}))")
        s.clic("#tm_metti")
        s.aspetta("oggetti.length===2")
        s.js("nuovoTimbro()")
        self.assertEqual(s.js("[...document.querySelectorAll('#tm_miei [data-timbro]')].map(b=>b.dataset.timbro)"), ["Classe 3A"])
        s.clic("#tm_miei .via")
        self.assertTrue(s.js("$('tm_gruppo_miei').hidden"))
        s.clic("#tm_no")
        s.js("creaPDF().then(r=>r.blob.arrayBuffer()).then(b=>window.fatto=btoa(Array.from(new Uint8Array(b),c=>String.fromCharCode(c)).join('')))")
        dati = base64.b64decode(s.aspetta("window.fatto"))
        with pymupdf.open(stream=dati, filetype="pdf") as d:
            self.assertEqual(d[0].get_images(), [])
            r = s.js("oggetti[0].rect")
            trovato = d[0].search_for("Ricevuto dalla segreteria")[0]
            self.assertTrue(r[0] < trovato.x0 and trovato.x1 < r[2] and r[1] < trovato.y1 and trovato.y0 < r[3])
        (self.dir / "timbrato.pdf").write_bytes(dati)
        s = self.apri("/modifica")
        s.file("#file", self.dir / "timbrato.pdf")
        s.aspetta("typeof doc!=='undefined'&&doc&&oggetti.length===2&&document.querySelectorAll('.ogg.immagine img').length===2")
        self.assertEqual(s.js("oggetti.map(c=>[c.timbro,c.timbroColore])"), [["Ricevuto dalla segreteria", "#1a4fa0"], ["Classe 3A", "#1a4fa0"]])
        self.assertFalse(s.js("daSalvare()"))

    def test_firma_ripresa(self):
        s = self.apri("/modifica")
        s.file("#file", self.dir / "lettera.pdf")
        s.aspetta("doc")
        s.clic("#btnFirma")
        s.file("#fileFirma", self.dir / "firma.png")
        s.aspetta("modo==='firma'")
        x, y = s.js("(r=>[r.x+r.width/2,r.y+300])(document.querySelector('.pagina').getBoundingClientRect())")
        s.punto(x, y)
        s.aspetta("oggetti.some(c=>c.firma)")
        s.js("bozzeProva.giro()")
        s.chiudi()
        self.schede.remove(s)
        s = self.apri("/modifica")
        s.aspetta("document.querySelector('#bozze .riprendi')")
        s.clic("#bozze .riprendi")
        s.aspetta("doc&&oggetti.some(c=>c.firma)")
        self.assertEqual(s.js("elencoFirme.length"), 1)
        self.assertTrue(s.js("(i=>!immagini[i+'s']&&!immagini[i])('i'+numeroImmagine)"))      # la prossima immagine non copre la firma
        s.clic("#crea")
        import pymupdf
        with pymupdf.open(stream=s.scaricato("lettera_modificato.pdf"), filetype="pdf") as d:
            self.assertEqual(len(d[0].get_images()), 1)

    def test_elimina_e_spegni(self):
        s = self.apri("/modifica")
        s.file("#file", self.dir / "lettera.pdf")
        s.aspetta("doc")
        self.cambia_riga(s, "Importo totale", "Altro testo")
        s.js("bozzeProva.giro()")
        self.assertEqual(len(self.bozze()), 1)
        s.chiudi()
        self.schede.remove(s)
        s = self.apri("/modifica")
        s.aspetta("document.querySelector('#bozze .bozza')")
        s.risposta = False
        s.clic("#bozze .bozza button:last-child")         # alla domanda rispondo no
        self.assertEqual(len(self.bozze()), 1)
        s.risposta = True
        s.clic("#bozze .bozza button:last-child")
        s.aspetta("!document.querySelector('#bozze .bozza')")
        self.assertEqual(self.bozze(), [])
        s.clic("#autosalva input")
        s.aspetta("fetch('/bozze').then(r=>r.json()).then(r=>!r.attivo)")
        s.clic("#autosalva input")
        s.aspetta("fetch('/bozze').then(r=>r.json()).then(r=>r.attivo)")

    def destro(self, s, x, y):
        s.aspetta("!menuD||!menuD.matches(':popover-open')")
        for t in ("mousePressed", "mouseReleased"):
            s.fai("Input.dispatchMouseEvent", type=t, x=x, y=y, button="right", clickCount=1)
        s.aspetta("menuD.matches(':popover-open')")

    def voce(self, s, *nomi):
        """Una voce del menu aperto; per i sottomenu si danno i due nomi."""
        for nome in nomi:
            s.aspetta(f"[...menuD.querySelectorAll('button:enabled')].some(b=>b.children[1].textContent==={nome!r})")
            s.js(f"[...menuD.querySelectorAll('button')].findLast(b=>b.children[1].textContent==={nome!r}).click()")

    def incolla_da_fuori(self, s, testo="", immagine=False):
        """Come Ctrl+V con negli appunti qualcosa copiato da un altro programma."""
        s.js(f"""(async()=>{{const d=new DataTransfer;if({json.dumps(testo)})d.setData('text/plain',{json.dumps(testo)});
            if({json.dumps(immagine)}){{const c=new OffscreenCanvas(40,20);c.getContext('2d').fillRect(0,0,40,20);d.items.add(new File([await c.convertToBlob()],'image.png',{{type:'image/png'}}))}}
            document.body.dispatchEvent(new ClipboardEvent('paste',{{clipboardData:d,bubbles:true,cancelable:true}}))}})()""")

    def test_taglia_copia_incolla(self):
        """Un gruppo passa da una pagina all'altra: copiato, tagliato, annullato, ripreso dopo un riavvio, salvato."""
        import pymupdf
        s = self.apri("/modifica")
        s.file("#file", self.dir / "disegni.pdf")
        s.aspetta("doc&&disegni.get(doc.id+':1')")
        s.js("prendiGruppo(tutti(0).filter(o=>['d1','d2','d3'].includes(o.i)));0")
        self.tasto(s, "c", 67, True)
        s.aspetta("appunti&&!$('btnIncolla').disabled")
        self.assertEqual(s.js("modifiche().length"), 0)                                   # copiare non cambia niente
        s.js("scegli(null);incolla({n:1})")
        s.aspetta("oggetti.some(c=>c.tipo==='pezzo')")
        self.assertEqual(s.js("(c=>[c.pagina,c.da,c.codici.length,c.rect.map(Math.floor)])(oggetti.find(c=>c.tipo==='pezzo'))"), [1, 0, 3, [49, 49, 200, 150]])
        s.aspetta("elPagina(1).querySelector('.ogg img')")
        s.js("$('annulla').onclick()")
        self.assertEqual(s.js("modifiche().length"), 0)
        s.js("$('ripristina').onclick();0")
        self.assertEqual(s.js("modifiche().length"), 1)
        s.js("prendiGruppo(tutti(0).filter(o=>o.k==='figura'&&o.i===1));0")                            # un'immagine del PDF, tagliata
        self.tasto(s, "x", 88, True)
        s.aspetta("tutti(0).every(o=>o.k!=='figura'||o.i!==1)")
        s.js("incolla({n:1,x:20,y:200})")
        s.aspetta("modifiche().some(c=>c.pagina===1&&Math.abs(c.rect[1]-200)<2)")
        s.js("bozzeProva.giro()")
        s.aspetta("document.querySelector('#copiaAuto').textContent.startsWith('Copia automatica')")
        s.chiudi()
        self.schede.remove(s)
        s = self.apri("/modifica")
        s.aspetta("document.querySelector('#bozze .riprendi')")
        s.clic("#bozze .riprendi")
        s.aspetta("doc&&oggetti.filter(c=>c.pagina===1).length===2")
        s.clic("#crea")
        with pymupdf.open(stream=s.scaricato("disegni_modificato.pdf"), filetype="pdf") as d:
            a, b = d[0].get_pixmap(dpi=72), d[1].get_pixmap(dpi=72)
            self.assertEqual(b.pixel(60, 60), a.pixel(60, 60))
            self.assertEqual(b.pixel(60, 60)[2], 255)                                     # il riquadro celeste c'e' in tutte e due
            self.assertGreater(a.pixel(310, 60)[0], 250)                                  # l'immagine tagliata non e' piu' a pagina 1
            self.assertLess(b.pixel(30, 210)[0], 200)

    def test_taglia_e_copia_mentre_si_scrive(self):
        """Col mouse, senza tastiera: le parole scelte, dal tasto destro e dai pulsanti in alto."""
        s = self.apri("/modifica")
        s.fai("Browser.grantPermissions", permissions=["clipboardReadWrite", "clipboardSanitizedWrite"])
        s.file("#file", self.dir / "avviso.pdf")
        s.aspetta("doc&&doc.pagine.length")

        def premi(nome, bottone="menuD"):
            s.punto(*s.js(f"(b=>(r=>[r.x+r.width/2,r.y+r.height/2])(b.getBoundingClientRect()))({f'[...menuD.querySelectorAll(`button`)].find(b=>b.children[1].textContent==={nome!r})' if bottone == 'menuD' else f'$({bottone!r})'})"))

        def scelte(da, a):                                                                  # sulle lettere da-a, il punto dove cliccare
            return s.js(f"(()=>{{const t=area.querySelector('.penna');if(t.value!==undefined){{t.focus();t.setSelectionRange({da},{a});const r=t.getBoundingClientRect();return [r.x+12,r.y+r.height/2]}}"
                        f"penna_metti(t,[{da},{a}]);const r=getSelection().getRangeAt(0).getClientRects()[0];return [r.x+r.width/2,r.y+r.height/2]}})()")
        testo = "area.querySelector('.penna')?.value??area.querySelector('.penna')?.textContent"
        appunti = "navigator.clipboard.readText()"
        for tipo in ("paragrafo", "riga", "testo"):
            s.js("finisciScrittura();0")
            s.js("scrivi({n:0,tipo:'paragrafo'}&&prendi(0,'paragrafo',0));0" if tipo == "paragrafo" else "scrivi(prendi(0,'riga',doc.pagine[0].righe.length-1));0" if tipo == "riga"
                 else "incollaTesto('Uno due tre',{n:0,x:60,y:300});scrivi(trova(scelto));0")
            prima = s.js(testo)
            self.destro(s, *scelte(0, 3))
            premi("Copia")
            s.aspetta("!menuD.matches(':popover-open')")
            self.assertEqual((s.js(appunti), s.js(testo), s.js("!!scrivendo")), (prima[:3], prima, True), tipo)
            self.destro(s, *scelte(0, 3))
            premi("Taglia")
            s.aspetta(f"({testo}).length==={len(prima) - 3}")
            self.assertEqual((s.js(appunti), s.js(testo)), (prima[:3], prima[3:]), tipo)
            premi("", "btnIncolla")                                                          # dove si e' tagliato
            s.aspetta(f"({testo})==={json.dumps(prima)}")
            scelte(1, 3)
            premi("", "btnCopia")
            s.aspetta(f"{appunti}.then(t=>t==={json.dumps(prima[1:3])})")
            premi("", "btnTaglia")
            s.aspetta(f"({testo})==={json.dumps(prima[0] + prima[3:])}")
            self.assertEqual(s.js("trova(scrivendo).testo.length"), len(prima) - 2)
            self.destro(s, *scelte(0, 2))
            self.tasto(s, "Escape", 27)                                                      # chiuso il menu si continua a scrivere
            s.aspetta("document.activeElement.classList.contains('penna')")
        self.assertFalse(s.js("!!appunti"))

    def test_incolla_da_altri_programmi(self):
        s = self.apri("/modifica")
        s.file("#file", self.dir / "avviso.pdf")
        s.aspetta("doc&&doc.pagine.length")
        self.incolla_da_fuori(s, "Prima riga\r\nSeconda riga\r\n", True)                 # Word manda anche la fotografia del testo
        s.aspetta("oggetti.length===1")
        self.assertEqual(s.js("[oggetti[0].tipo,oggetti[0].testo]"), ["testo", "Prima riga\nSeconda riga"])
        self.incolla_da_fuori(s, "", True)
        s.aspetta("oggetti.length===2")
        self.assertEqual(s.js("oggetti[1].tipo"), "immagine")
        s.js("scegli(oggetti[0].uid);copia()")                                            # quello che si scrive verso Word e' testo
        self.assertEqual(s.js("[appunti.testo,comeHTML(appunti.scritte).includes('Seconda riga')]"), ["Prima riga\nSeconda riga", True])
        s.js("scegli(oggetti[1].uid);copia()")
        self.assertEqual(s.js("ritratto(appunti).then(b=>[b.type,b.size>50])"), ["image/png", True])

    def test_menu_del_tasto_destro(self):
        s = self.apri("/modifica")
        s.file("#file", self.dir / "disegni.pdf")
        s.aspetta("doc&&disegni.get(doc.id+':1')")

        def qui(x, y):
            a, b, z = s.js("(r=>[r.x,r.y,scala])(elPagina(0).getBoundingClientRect())")
            return a + x * z, b + y * z
        self.destro(s, *qui(125, 75))                                                      # sul cerchio
        self.voce(s, "Copia")
        s.aspetta("appunti")
        self.destro(s, *qui(20, 280))                                                      # nel vuoto
        self.voce(s, "Incolla")
        s.aspetta("gruppo.size||scelto")
        self.assertEqual(s.js("modifiche().length"), 1)
        self.destro(s, *qui(20, 180))
        self.assertTrue(s.js("[...menuD.querySelectorAll('button')].every(b=>b.querySelector('svg').innerHTML)"))
        for t, c in (("End", 35), ("Home", 36), ("ArrowDown", 40), ("Escape", 27)):
            self.tasto(s, t, c)
        self.assertFalse(s.js("menuD.matches(':popover-open')"))
        self.destro(s, *qui(20, 180))
        self.voce(s, "Pagina", "Duplica")
        s.aspetta("!salvataggio&&ordine.length===3")
        self.assertEqual(s.js("[ordine[1]>1,doc.pagine[ordine[1]].w]"), [True, 400])
        s.js("copiaPagine([ordine[0]],true);incollaPagine(ordine[2])")
        self.assertEqual(s.js("ordine.indexOf(0)"), 2)

    def test_campi_copiati_in_un_altra_pagina(self):
        import pymupdf
        with pymupdf.open(self.dir / "modulo.pdf") as d:
            d.new_page(width=d[0].rect.width, height=d[0].rect.height)
            d.save(self.dir / "modulo2.pdf")
        s = self.apri("/moduli")
        s.file("#file", self.dir / "modulo2.pdf")
        s.aspetta("doc&&campi.length===3")
        s.js("scelti=new Set([campi[0].uid]);aggiorna()")
        self.tasto(s, "c", 67, True)
        s.js("incollaCampi({n:1,x:50,y:60})")
        self.assertEqual(s.js("(c=>[c.pagina,c.rect[0],c.rect[1],c.nome!==campi[0].nome])(campi.find(c=>scelti.has(c.uid)))"), [1, 50, 60, True])
        self.tasto(s, "x", 88, True)
        self.assertEqual(s.js("campi.length"), 3)
        self.tasto(s, "v", 86, True)
        self.assertEqual(s.js("campi.length"), 4)
        self.destro(s, *s.js("(r=>[r.x+r.width/2,r.y+r.height/2])(document.querySelector('.campo').getBoundingClientRect())"))
        self.voce(s, "Copia")
        s.clic("#crea")
        with pymupdf.open(stream=s.scaricato("modulo2_compilabile.pdf"), filetype="pdf") as d:
            self.assertEqual(sum(len(list(p.widgets())) for p in d), 4)

    def test_menu_del_lettore(self):
        s = self.apri("/leggi")
        s.file("#file", self.dir / "lettera.pdf")
        s.aspetta("document.querySelector('.parole span')")
        s.js("document.querySelector('#notizia').hidden||document.querySelector('#notizia [data-fai]').click()")      # un'altra prova l'ha gia' letto: «Torna all'inizio»
        s.aspetta("(d=>d>0&&d<20)(document.querySelector('.foglio').getBoundingClientRect().y-scorri.getBoundingClientRect().y)")      # il bordo alto si vede
        x, y = s.js("(r=>[r.x+60,r.y+60])(document.querySelector('.foglio').getBoundingClientRect())")
        self.destro(s, x, y)
        self.voce(s, "Segnalibro")
        self.assertIn(0, s.js("leggiPDF.stato().doc.segnalibri"))
        self.destro(s, x, y)
        self.voce(s, "Vista", "Carta seppia")
        self.assertEqual(s.js("localStorage.getItem('leggi_carta')"), "seppia")
        s.js("localStorage.removeItem('leggi_carta')")
        self.destro(s, x, y)
        self.voce(s, "Scegli tutto")
        self.assertIn("Gentile", s.js("getSelection().toString()"))

    def test_moduli_dall_inizio_alla_fine(self):
        import pymupdf
        s = self.apri("/moduli")
        s.file("#file", self.dir / "modulo.pdf")
        s.aspetta("doc&&campi.length===3")
        s.js("salvaStato();campi[0].nome='cognome_prova';campi.splice(2,1);$('blocca-calcoli').checked=true;aggiorna()")
        s.aspetta("document.querySelector('#copiaAuto').textContent.startsWith('Copia automatica')")
        s.chiudi()
        self.schede.remove(s)
        self.p.spegni()
        self.p.accendi()
        s = self.apri("/moduli")
        s.aspetta("document.querySelector('#bozze .riprendi')")
        s.clic("#bozze .riprendi")
        s.aspetta("doc&&campi.length===2")
        self.assertTrue(s.js("$('blocca-calcoli').checked"))
        s.clic("#crea")
        with pymupdf.open(stream=s.scaricato("modulo_compilabile.pdf"), filetype="pdf") as d:
            nomi = [w.field_name for w in d[0].widgets()]
        self.assertEqual(len(nomi), 2)
        self.assertIn("cognome_prova", nomi)
        s.js("bozzeProva.giro()")
        self.assertEqual(self.bozze(), [])

    def test_pagina_iniziale_ricerca(self):
        """Parole di tutti i giorni, accenti ed errori di battitura portano alla funzione giusta."""
        s = self.apri("/")
        s.aspetta("document.querySelectorAll('.gruppi [data-funzione]').length>40")
        for testo, giusta in {"timbro": "timbro", "password": "password", "word": "word", "unire": "unisci", "fima": "firma", "voglio firmare un pdf": "firma", "excel": "excel", "qrcode": "qr", "rimpicciolire": "comprimi",
                              "passwrod": "password", "metadati": "pulisci", "ocr": "ocr", "accessibilità": "controlla", "togliere la password": "sblocca", "dividere": "dividi", "p7m": "firme", "stampare": "stampa",
                              "girare": "ruota", "foto": "dafoto", "nomi": "anonimizza", "aggiornare": "aggiornamenti", "numerare": "numeri", "riassunto": "assistente"}.items():
            trovate = s.js(f"funzioniPlico.trova({json.dumps(testo)}).map(f=>f.id)")
            self.assertIn(giusta, trovate[:3], (testo, trovate))
        self.assertEqual(s.js("[funzioniPlico.trova('xyzqw'),funzioniPlico.trova('  '),new Set(funzioniPlico.tutte.map(f=>f.id)).size-funzioniPlico.tutte.length]"), [[], [], 0])
        s.clic("#cerca")
        s.scrivi("timbro")
        s.aspetta("document.querySelector('#risposte [aria-selected=true]')")
        self.assertEqual(s.js("[document.querySelector('#cerca').getAttribute('aria-expanded'),document.querySelector('#cerca').getAttribute('aria-activedescendant')]"), ["true", "r0"])
        s.fai("Input.dispatchKeyEvent", type="keyDown", key="Enter", code="Enter", windowsVirtualKeyCode=13, text="\r")
        s.aspetta("location.pathname==='/modifica'&&document.querySelector('#consiglio')?.innerText.includes('Apri un PDF')")
        s.file("#file", self.dir / "lettera.pdf")                              # aperto il PDF, si arriva da soli al comando
        s.aspetta("document.querySelector('#dlgTimbro').open&&!document.querySelector('#consiglio')")

    def test_funzioni_portano_al_comando(self):
        """Ogni voce dell'elenco indica un comando che c'e' davvero nella pagina a cui porta."""
        s = self.apri("/")
        tutte = s.js("funzioniPlico.tutte.map(f=>[f.id,f.dove,['menu','premi','mostra'].map(k=>f[k]).filter(x=>typeof x==='string')])")
        for dove in sorted({d for _, d, _ in tutte if d}):
            s = self.apri(dove)
            for id_, _, quali in [f for f in tutte if f[1] == dove]:
                for q in quali:
                    self.assertTrue(s.js(f"!!document.querySelector({json.dumps(q)})"), (id_, q))

    def test_pagina_iniziale_file(self):
        """Un PDF scelto qui va allo strumento, torna con il pulsante della casa e resta fra i recenti; piu' file insieme si uniscono."""
        s = self.apri("/")
        s.aspetta("!document.querySelector('#idee').hidden")
        s.file("#file", self.dir / "lettera.pdf")
        s.aspetta("document.querySelectorAll('.azioni button').length===9&&document.querySelector('#ultimi>ul').innerText.includes('lettera.pdf')")
        s.clic(".azioni .prima")
        s.aspetta("location.pathname==='/leggi'&&document.querySelector('.foglio img')")
        s.js("leggiPDF.salta(1)")
        s.clic("header .casa")
        s.aspetta("location.pathname==='/'&&!document.querySelector('#scelto').hidden&&document.querySelector('#ultimi>ul').innerText.includes('Pagina 2 di 3')")
        s.clic('header nav a[href="/moduli"]')                                # anche il menu porta con se' il file
        s.aspetta("location.pathname==='/moduli'&&typeof doc!=='undefined'&&doc&&doc.pagine.length===3")
        s = self.apri("/")
        (self.dir / "foto_iniziale.png").write_bytes(finti.foto())
        s.file("#file", [self.dir / "lettera.pdf", self.dir / "foto_iniziale.png"])
        s.aspetta("document.querySelectorAll('.azioni button').length===1")
        s.clic(".azioni .prima")
        s.aspetta("location.pathname==='/pagine'&&typeof pagine!=='undefined'&&pagine.length===4")
        s = self.apri("/")
        s.file("#file", self.dir / "lettera.pdf")
        s.aspetta("document.querySelector('.azioni button')")
        s.js("document.querySelector('[data-funzione=comprimi]').click()")
        s.aspetta("location.pathname==='/comprimi'&&document.querySelector('#riceviPDF')?.innerText.includes('lettera.pdf')")
        s.clic("#riceviPDF button")
        s.scaricato("lettera_compresso.pdf")

    def test_pagina_iniziale_svuota(self):
        """La × toglie un file solo; «Svuota» cancella i recenti e, se lo si chiede, anche i lavori da finire."""
        m = self.apri("/modifica")
        m.file("#file", self.dir / "lettera.pdf")
        m.aspetta("doc&&doc.pagine.length===3")
        self.cambia_riga(m, "Gentile cliente", "Riga da finire")
        m.js("bozzeProva.giro()")
        self.assertEqual(len(self.bozze()), 1)
        s = self.apri("/")
        s.js("memoria.svuota()")
        for nome, segnalibri in (("a.pdf", []), ("b.pdf", [{"n": 1}]), ("c.pdf", [])):
            s.js(f"memoria.metti({{impronta:'{nome}',nome:'{nome}',pagina:1,pagine:3,quando:Date.now(),segnalibri:{json.dumps(segnalibri)}}})")
        nomi = "[...document.querySelectorAll('#ultimi>ul b')].map(b=>b.textContent).sort().join()"
        s.fai("Page.reload")
        s.aspetta(nomi + "==='a.pdf,b.pdf,c.pdf'")                            # il lavoro aperto nell'altra scheda non si propone
        m.fai("Page.navigate", url="about:blank")
        s.fai("Page.reload")
        s.aspetta(nomi + "==='a.pdf,b.pdf,c.pdf,lettera.pdf'")
        s.clic("#ultimi [aria-label*=' a.pdf']")
        s.aspetta(nomi + "==='b.pdf,c.pdf,lettera.pdf'")
        s.clic("#ultimi [aria-label*=' b.pdf']")                               # ha un segnalibro: si chiede
        s.aspetta("document.querySelector('#dlgTogli').open")
        s.clic("#dlgTogli [value=no]")
        s.aspetta("!document.querySelector('#dlgTogli').open")
        self.assertEqual(s.js("memoria.tutti().then(t=>t.length)"), 2)
        s.clic("#svuota")
        s.aspetta("document.querySelector('#dlgTogli').open")
        self.assertEqual(s.js("[...document.querySelectorAll('#dlgTogli input')].map(c=>[c.value,c.checked])"), [["recenti", True], ["bozze", False]])
        s.clic("#dlgTogli .si")
        s.aspetta(nomi + "==='lettera.pdf'")
        self.assertEqual(len(self.bozze()), 1)
        s.clic("#ultimi .via")
        s.aspetta("document.querySelector('#dlgTogli').open")
        s.clic("#dlgTogli .si")
        s.aspetta("document.querySelector('#ultimi').classList.contains('vuoto')")
        self.assertEqual(self.bozze(), [])

    def test_pannello_strumenti(self):
        s = self.apri("/sblocca")
        self.assertEqual(s.js("[...document.querySelectorAll('header [aria-current=page]')].map(a=>a.pathname)"), ["/sblocca"])
        s.js("document.querySelector('#apriStrumenti').focus()")
        for tasto in ("ArrowDown", "ArrowDown"):
            s.fai("Input.dispatchKeyEvent", type="keyDown", key=tasto, code=tasto)
        self.assertEqual(s.js("[document.activeElement.pathname,document.querySelector('#apriStrumenti').getAttribute('aria-expanded')]"), ["/pulisci", "true"])
        s.fai("Input.dispatchKeyEvent", type="keyDown", key="Escape", code="Escape", windowsVirtualKeyCode=27)
        s.aspetta("!document.querySelector('#pannelloStrumenti:popover-open')")
        s.clic("#apriStrumenti")
        s.clic('#pannelloStrumenti a[href="/immagini"]')
        s.aspetta("location.pathname==='/immagini'&&document.readyState==='complete'")

    def test_passaggio_fra_strumenti(self):
        """Con modifiche in corso si sceglie; si resta nella stessa scheda, le modifiche passano e il lavoro di prima si puo' riprendere."""
        s = self.apri("/modifica")
        s.file("#file", self.dir / "lettera.pdf")
        s.aspetta("doc&&doc.pagine.length===3")
        self.cambia_riga(s, "Gentile cliente", "Riga passata")
        prima = self.b.quante()
        s.clic('header nav a[href="/moduli"]')
        s.aspetta("document.querySelector('#passaPDF').open")
        s.clic("#passaPDF .principale")
        s.aspetta("location.pathname==='/moduli'&&typeof doc!=='undefined'&&doc&&doc.pagine.length===3")
        self.assertEqual(self.b.quante(), prima)
        self.assertEqual(s.js("[location.hash,doc.nome,document.body.classList.contains('editor')]"), ["", "lettera.pdf", True])
        self.assertEqual([b["tipo"] for b in self.bozze()], ["modifica"])
        s.js("$('crea').click()")
        self.assertIn("Riga passata", finti.testo(s.scaricato("lettera_compilabile.pdf")))

    def test_passaggio_diretto(self):
        """Da Leggi, o da un PDF non toccato, si va subito: niente domande e niente schede in piu'."""
        s = self.apri("/leggi")
        s.file("#file", self.dir / "lettera.pdf")
        s.aspetta("document.querySelector('.foglio img')")
        prima = self.b.quante()
        s.clic("#vaiModifica")
        s.aspetta("location.pathname==='/modifica'&&typeof doc!=='undefined'&&doc&&doc.pagine.length===3")
        for x in ("/leggi", "/pagine"):
            s.aspetta("typeof doc==='undefined'||doc")
            s.clic(f'header nav a[href="{x}"]')
            s.aspetta(f"location.pathname==='{x}'&&(document.querySelector('.foglio img')||typeof pagine!=='undefined'&&pagine.length===3)")
        self.assertEqual(self.b.quante(), prima)
        # Pagine non ha la copia automatica: si chiede, e in una nuova scheda il lavoro resta
        s.clic("#apriStrumenti")
        s.clic('header nav a[href="/comprimi"]')
        s.aspetta("document.querySelector('#passaPDF').open")
        s.js("[...document.querySelectorAll('#passaPDF button')].find(b=>b.textContent.includes('nuova scheda')).click()")
        m = self.b.aperta_da_sola("/comprimi")
        self.schede.append(m)
        m.aspetta("document.querySelector('#riceviPDF')")
        self.assertEqual(s.js("[location.pathname,pagine.length,!!document.querySelector('#passaPDF[open]')]"), ["/pagine", 3, False])
        s.fai("Page.bringToFront")
        s.aspetta("!document.querySelector('#passaPDF')")

    def test_tutto_schermo_di_riserva(self):
        """Senza F11: la scelta di un file chiude il tutto schermo, la pagina lo rimette al primo clic, Esc rinuncia."""
        s = self.apri("/modifica")
        s.fai("Page.bringToFront")                        # il browser lo concede solo alla scheda davanti
        aspetto = "document.documentElement.classList.contains('schermo')"
        for esc in (False, True):
            for _ in range(5):                            # la testata si sta ancora sistemando
                s.clic("header [data-schermo]")
                time.sleep(1.5)
                if s.js("!!document.fullscreenElement"):
                    break
            s.js("$('file').dispatchEvent(new MouseEvent('click',{bubbles:true,cancelable:true}));document.fullscreenElement&&document.exitFullscreen().catch(()=>1).then(()=>1)")
            s.aspetta("!document.fullscreenElement")
            self.assertTrue(s.js(aspetto))
            if esc:
                s.js("document.body.dispatchEvent(new KeyboardEvent('keydown',{key:'Escape',bubbles:true}))")
                self.assertFalse(s.js(aspetto))
            s.punto(8, 400)
            time.sleep(1)
            self.assertEqual(s.js("!!document.fullscreenElement"), not esc)
            s.js("document.fullscreenElement&&document.exitFullscreen().then(()=>1)")
            s.aspetta("!" + aspetto)

    def test_pannello_e_barra(self):
        """La barra non deve avere lo scorrimento se ci sta, e il pannello si chiude e si riapre."""
        for pagina, f in (("/modifica", "lettera.pdf"), ("/moduli", "modulo.pdf")):
            s = self.apri(pagina)
            s.file("#file", self.dir / f)
            s.aspetta("doc&&!$('pannello').hidden")
            s.aspetta("$('barra').offsetHeight-$('barra').clientHeight<6")
            s.js("$('proprieta-toggle').click()")
            s.aspetta("$('pannello').offsetWidth===0")
            s.js("$('proprieta-toggle').click()")
            s.aspetta("$('pannello').offsetWidth>0")

    def test_attestati_da_excel(self):
        s = self.apri("/moduli")
        s.file("#file", self.dir / "attestato.pdf")
        s.aspetta("doc")
        for _ in range(40):                               # appena aperto, la barra si sta ancora sistemando
            s.clic("#btnElenco")
            if s.js("$('dlgElenco').open"):
                break
            time.sleep(.2)
        s.file("#e_file", self.dir / "alunni.xlsx")
        s.aspetta("document.querySelectorAll('#dlgElenco tbody tr').length===4")          # titolo della classe saltato
        s.clic("#e_mancano button")                        # + Cognome e Nome: mette il campo sul foglio
        s.aspetta("campi.length===1&&!$('dlgElenco').open")
        s.js("salvaStato();Object.assign(campi[0],{font:'times',dim:28,colore:'#1a3a8a'});aggiorna()")
        self.assertEqual(s.js("[$('crea').innerText.trim(),$('btnElenco').querySelector('.conto').textContent]"), ["Crea 3 PDF", "3"])
        s.clic("#creaAltro")                               # la freccetta: solo il modulo vuoto
        s.aspetta("$('menuCrea').matches(':popover-open')")
        s.clic("#e_vuoto")
        self.assertEqual(finti.testo(s.scaricato("attestato_compilabile.pdf")).count("Rossi"), 0)
        s.js("window.tolti=campi;campi=[];aggiorna()")       # senza campi legati torna il pulsante normale
        self.assertEqual(s.js("[$('crea').innerText.trim(),$('creaAltro').hidden]"), ["Crea PDF", True])
        s.js("campi=tolti;aggiorna()")
        s.clic("#crea")
        s.aspetta("$('dlgElenco').open")
        self.assertEqual(s.js("$('e_crea').textContent"), "Crea 3 PDF")                     # la riga filtrata in Excel resta fuori
        self.assertIn("es. Maria Rossi", s.js("$('e_campi').innerText"))
        s.clic("#e_prova")
        s.aspetta("$('pdfProva').open")
        s.js("$('pdfProva').close()")
        s.clic("#e_crea")                                  # di partenza: PDF sciolti in una cartella nuova
        s.aspetta("$('e_apri')")
        cartella = Path(self.p.uscita.name) / "attestato compilati"
        self.assertEqual(sorted(x.name for x in cartella.iterdir()), sorted(["attestato Rossi Maria.pdf", "attestato Șerban Łukasz.pdf", "attestato D’Amico Zoë.pdf"]))
        self.assertIn("Łukasz Șerban", finti.testo((cartella / "attestato Șerban Łukasz.pdf").read_bytes()))
        s.clic("#e_crea")                                  # la seconda volta non sovrascrive
        s.aspetta("$('e_apri')?.title.endsWith('(2)')")
        s.js("document.querySelector('[name=e_uscita][value=zip]').click()")
        s.clic("#e_crea")
        with zipfile.ZipFile(io.BytesIO(s.scaricato("attestato_compilati.zip"))) as z:
            self.assertEqual(z.namelist(), ["attestato Rossi Maria.pdf", "attestato Șerban Łukasz.pdf", "attestato D’Amico Zoë.pdf"])
            self.assertIn("Łukasz Șerban", finti.testo(z.read(z.namelist()[1])))


if __name__ == "__main__":
    unittest.main()
