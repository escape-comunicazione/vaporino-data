# vaporino-data

Orari dei vaporetti ACTV e delle linee bus e tram di terraferma e del Lido, in JSON leggeri, rigenerati ogni settimana da `tools/genera.py` (workflow "Genera dati"). Le linee bus e tram vengono dal GTFS automobilistico, senza tempo reale; i loro ID hanno il prefisso `B`.

Fonte: GTFS ACTV Navigazione. Orari in secondi dalla mezzanotte del giorno di servizio (possono superare 86400).

| File in `data/` | Contenuto |
|---|---|
| `aggiornato.txt` | data e impronta: cambia solo se cambiano i dati |
| `fermate.json` | `id`, `nome`, `lat`, `lon`, `linee` |
| `linee.json` | `id`, `nome`, `desc`, `colore`, `testo` |
| `calendario.json` | per servizio: `giorni` (lun→dom), `dal`, `al`, date aggiunte `piu`, tolte `meno` |
| `corse.json` | `percorsi`, `profili` (scarti dalla partenza) e `corse`: `[id, percorso, servizio, partenza, profilo]` |
| `tracciati.json` | encoded polyline (precisione 5), indicizzate da `percorsi[].tracciato` |

Il `trip_id` del GTFS è `prefisso` + `id`; nel tempo reale `NAV_` diventa `AUT_`.

## Punti di interesse
`data/punti.json`: musei, luoghi di culto, ponti e negozi con nome, da OpenStreetMap (© OpenStreetMap contributors, ODbL). Formato: `categorie`, `punti` = `[nome, indice_categoria, lat, lon]`. Le fermate non sono qui: quelle dei vaporetti sono in `fermate.json`. Lo rigenera lo stesso workflow mensile di `pedonale.json`; il workflow ha un parametro `forza` per rigenerare subito.

## Rete pedonale
`data/pedonale.json`: grafo dei percorsi a piedi da OpenStreetMap (© OpenStreetMap contributors, licenza ODbL). Il workflow "Rete pedonale" lo rigenera ogni mese, solo se ha più di 90 giorni.

## Licenze
- `data/pedonale.json` e `data/punti.json`: derivati da OpenStreetMap © OpenStreetMap contributors, pubblicati sotto **ODbL** (https://opendatacommons.org/licenses/odbl/1.0/). Chi lo riusa deve citare OpenStreetMap e offrire il database derivato con la stessa licenza.
- `data/` (orari, fermate, tracciati, tempo reale collegato): dati di ACTV S.p.A. La fonte non dichiara una licenza di riuso (sito ACTV: "© 2024 Actv SpA"). Una licenza esplicita è in attesa di richiesta; fino ad allora il riuso è sotto la responsabilità di chi lo fa.
