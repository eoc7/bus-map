PYTHON ?= python3
VENV ?= .venv
PY := $(VENV)/bin/python
CONFIG ?= config/accessibility.json
RAW ?= data/raw
WORK ?= data/processed
OSMIUM ?= osmium
SNAPSHOT ?=
START ?=
PORT ?= 3000
BIND ?= 127.0.0.1
PIPELINE = $(PY) -m scripts.pipeline --config "$(CONFIG)" --raw "$(RAW)" --work "$(WORK)" --osmium "$(OSMIUM)"

.PHONY: setup download rebuild test validate preview

setup:
	$(PYTHON) -m venv "$(VENV)"
	$(PY) -m pip install -r requirements.txt
	"$(OSMIUM)" --version

download:
	$(PIPELINE) download

rebuild:
	$(PIPELINE) build $(if $(START),--start "$(START)") $(if $(SNAPSHOT),--snapshot "$(SNAPSHOT)")

test:
	$(PY) -m unittest discover -s tests -v

validate: test
	$(PIPELINE) validate

preview:
	$(PYTHON) -m http.server "$(PORT)" --bind "$(BIND)" --directory website
