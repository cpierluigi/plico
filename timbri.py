"""I timbri («APPROVATO», «PAGATO 29/12/2026»…): una cornice con una o due righe in grassetto.

Per la pagina web sono immagini (tipo "immagine") con in piu' «timbro», il testo, e «timbroColore»: li' si vede il disegno di timbri.js.
Nel PDF invece ci finiscono scritte e linee vere: nitide in stampa, si cercano e l'anonimizzazione le legge.
Le misure sono in altezze di lettera, uguali a quelle di timbri.js."""
ARIA, RIGA, PIEDE, FILO, TONDO = .55, 1.2, .8, .09, .16


def e_un_timbro(c):
    return c.get("tipo") == "immagine" and isinstance(c.get("timbro"), str) and bool(c["timbro"].strip())


def metti(modifica, p, caratteri, c):
    r, colore = modifica._rettangolo(c), modifica._colore(c.get("timbroColore"))
    righe = [" ".join(t.split()) for t in c["timbro"][:300].splitlines()[:6]]
    font = caratteri.famiglia("Arial", True, False)
    dim = min(r.width / (max(font.text_length(t, 1) for t in righe) + ARIA * 2.4), r.height / (len(righe) * RIGA + ARIA))
    filo = dim * FILO
    p.draw_rect(r + (filo / 2, filo / 2, -filo / 2, -filo / 2), color=colore, width=filo, radius=min(.5, TONDO * dim / min(r.width, r.height)))
    alto = (r.y0 + r.y1) / 2 - len(righe) * RIGA * dim / 2
    modifica._scrivi(p, font, dim, colore, [((r.x0 + r.x1 - font.text_length(t, dim)) / 2, alto + (PIEDE + .14 + RIGA * i) * dim, t) for i, t in enumerate(righe)])
