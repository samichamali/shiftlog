# ShiftLog

ShiftLog is a desktop app created to help employees track their working hours. It is built on top of worktime, a small reusable python library I created to do all the time calculations, and most importantly, check German rules for working hours (ArbZG).

## Run

```bash
cd app
python run.py               # start the app
python seed_demo.py         # load sample information (optional)
```

How to install the library rather than loading it from the folder: `pip install ./library`.
Set`SHIFTLOG_HOME` to store the data elsewhere than `~/.shiftlog`.

## Tests

```bash
# library
cd library && python -m unittest discover -s tests -t tests
# app (needs the library in the directory)
cd app && PYTHONPATH=../library:. python -m unittest discover -s tests
```

On Windows PowerShell: `$env:PYTHONPATH="../library;."` before the app tests.

## Project structure

```
shiftlog/
├── library/                 
│   ├── worktime/
│   │   ├── models.py    
│   │   ├── breaks.py    
│   │   ├── rounding.py  
│   │   ├── rules.py     
│   │   ├── factory.py   
│   │   ├── calculator.py
│   │   ├── exporters.py 
│   │   ├── csv_io.py    
│   │   └── cli.py       
│   ├── tests/  examples/  pyproject.toml  README.md
├── app/
│   ├── shiftlog/
│   │   ├── events.py    
│   │   ├── repository.py
│   │   ├── settings.py  
│   │   ├── services.py  
│   │   ├── presenter.py 
│   │   ├── tk_view.py   
│   │   └── main.py      
│   ├── tests/  run.py  seed_demo.py
└── .github/workflows/ci.yml
```
