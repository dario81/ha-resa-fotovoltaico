# For developers

Reports and corrections are welcome, in Italian or English. Please never attach GME prices: they are for
private use only.

## Files

| File | What it does |
|---|---|
| `calc.py` | The formulas, without Home Assistant |
| `report.py` | Months and years, without Home Assistant |
| `coordinator.py` | Reads statistics and prices, every hour |
| `gme.py` | Client of the GME API |
| `config_flow.py` | Setup, options and what the user adds over time |
| `services.py` | The `get_report` action |
| `card.py`, `frontend/` | The card. No build step and no external libraries |

## Every year

In March ARERA publishes the flat rates (CUSf) of the previous year: add them to `FLAT_RATES` in `const.py` and to
the tables in `docs/it/calcoli.md` and `docs/en/calculations.md`.

## Tests

Python 3.14 on Linux, and Node.js for the card:

```sh
sh tests/install.sh
ruff check . && ruff format --check .
pytest
node --test tests/card.test.mjs
```

The systems, prices and answers of the GME used in the tests are invented.

## Texts and pictures

The interface texts are in `strings.json`, `translations/` and, for the card, at the top of its file. Each guide
exists in Italian (`docs/it`) and English (`docs/en`): change them together. The pictures come from a test
installation with an invented house.
