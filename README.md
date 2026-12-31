# vaporino-data

Orari dei vaporetti ACTV in JSON leggeri, rigenerati ogni giorno da `tools/genera.py` (workflow "Genera dati").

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

## Rete pedonale
`data/pedonale.json`: grafo dei percorsi a piedi da OpenStreetMap (© OpenStreetMap contributors, licenza ODbL). Il workflow "Rete pedonale" lo rigenera ogni mese, solo se ha più di 90 giorni.
