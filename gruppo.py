"""Comprimere e proteggere, un PDF o tanti insieme. Con tanti, le copie vanno in una cartella nuova.

La pagina manda i file uno alla volta: se uno non va, gli altri si fanno lo stesso e lei dice quale e perche'.
"""
import elenco

_cartella = None


def nuova(dove):
    global _cartella
    _cartella = elenco.ultima_cartella = elenco._cartella_nuova(dove, "PDF pronti")
    return {"cartella": str(_cartella), "nome": _cartella.name}


def prepara(dati, livello, password=""):
    """(PDF, informazioni). livello = quelli di comprimi.py, oppure «nessuno» per mettere solo la password."""
    import comprimi
    import fogli
    import salva_pdf
    if livello != "nessuno":
        dati, info = comprimi.comprimi(dati, livello)
    elif not password:
        raise ValueError("Scegli quanto comprimere, oppure scrivi una password.")
    else:
        with salva_pdf.apri(dati) as d:
            info = {"prima": len(dati), "dopo": len(dati), "pagine": len(d), "immagini": 0, "secondi": 0, "livello": livello, "note": [], "originale": True}
    if password:
        dati = fogli.proteggi(dati, {"password": password, "stampa": True, "copia": True, "modifica": True})
        info["dopo"] = len(dati)
    return dati, {**info, "protetto": bool(password)}


def uno(nome, dati, livello, password=""):
    """Un file del gruppo: la copia va nella cartella."""
    import modifica
    import salva_pdf
    if not _cartella or not _cartella.is_dir():
        raise ValueError("La cartella non c'è più: ricomincia.")
    with modifica._blocco_pdf:                                # il motore PDF fa un lavoro alla volta
        try:
            salva_pdf.apri(dati, nome).close()
            dati, info = prepara(dati, livello, password)
        except salva_pdf.ServePassword:                       # non fermo tutti gli altri per chiederla
            raise ValueError(f"«{nome}» ha già una password: toglila prima con «Sblocca».") from None
    # lo stesso nome due volte, da cartelle diverse: il secondo diventa «nome (2).pdf»
    nuovo = elenco._nome_file(nome.rsplit(".", 1)[0], {p.stem.lower() for p in _cartella.iterdir()})
    try:
        with open(_cartella / nuovo, "xb") as f:
            f.write(dati)
    except OSError as e:
        raise ValueError("Non riesco a scrivere i PDF: controlla lo spazio sul disco o scegli un altro posto.") from e
    return {**info, "nome": nuovo}
