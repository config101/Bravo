.DEFAULT_GOAL := production
.DELETE_ON_ERROR:

KICAD_CLI ?= $(shell command -v kicad-cli 2>/dev/null || echo /Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli)
KICAD_PYTHON ?= /Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/Current/bin/python3
PYTHON ?= python3
VENV_PYTHON ?= $(firstword $(wildcard .venv/bin/python ../M7-Rebuild/.venv/bin/python) python3)
RUFF ?= ruff
XDG_DATA_HOME ?= /tmp/xdg_data

BOARD := bravo_m6
PCB := $(BOARD).kicad_pcb
SCH := $(BOARD).kicad_sch
BOM_SRC := jlcpcb_bom.csv

OUT_DIR ?= production
GERBER_DIR := $(OUT_DIR)/gerbers
ARCHIVE := $(OUT_DIR)/Bravo_M6_gerbers.zip
BOM_OUT := $(OUT_DIR)/bom.csv
CPL_OUT := $(OUT_DIR)/cpl.csv
IPC_OUT := $(OUT_DIR)/netlist.ipc

IMAGES_DIR ?= docs/images
IMAGE_FILES := $(IMAGES_DIR)/top-populated.png $(IMAGES_DIR)/top-unpopulated.png $(IMAGES_DIR)/bottom.png
SILK_SCRIPT := panel_art/audit_m6_panel_art.py
KICAD_TEMPLATE_DIR ?= $(firstword $(wildcard /Applications/KiCad/KiCad.app/Contents/SharedSupport/template /usr/share/kicad/template))
KICAD_3DMODEL_DIR ?= $(firstword $(wildcard /Applications/KiCad/KiCad.app/Contents/SharedSupport/3dmodels /usr/share/kicad/3dmodels))
RENDER_3D_VAR := $(if $(KICAD_3DMODEL_DIR),-D KICAD10_3DMODEL_DIR=$(KICAD_3DMODEL_DIR))

.PHONY: all production gerbers bom cpl ipc \
	netlist schematic pcb rebuild \
	erc drc silk check test lint images renders clean help

all: production

production: $(ARCHIVE) $(BOM_OUT) $(CPL_OUT) $(IPC_OUT)

gerbers: $(ARCHIVE)
bom: $(BOM_OUT)
cpl: $(CPL_OUT)
ipc: $(IPC_OUT)

$(ARCHIVE): $(PCB)
	rm -rf $(GERBER_DIR) $@
	mkdir -p $(GERBER_DIR)
	"$(KICAD_CLI)" pcb export gerbers \
		-o $(GERBER_DIR)/ \
		--layers F.Cu,B.Cu,F.Paste,B.Paste,F.SilkS,B.SilkS,F.Mask,B.Mask,Edge.Cuts \
		--subtract-soldermask \
		--use-drill-file-origin \
		--check-zones \
		--precision 6 \
		$(PCB)
	"$(KICAD_CLI)" pcb export drill \
		-o $(GERBER_DIR)/ \
		--format excellon \
		--drill-origin plot \
		--excellon-zeros-format decimal \
		--excellon-units mm \
		--excellon-oval-format alternate \
		--excellon-separate-th \
		--generate-map \
		--map-format gerberx2 \
		$(PCB)
	cd $(GERBER_DIR) && zip -q -X ../$(notdir $(ARCHIVE)) *

$(BOM_OUT): $(BOM_SRC)
	mkdir -p $(OUT_DIR)
	cp $< $@

$(CPL_OUT): $(PCB) $(BOM_OUT) export_jlcpcb_cpl.py
	mkdir -p $(OUT_DIR)
	set -e; \
	trap 'rm -f $(OUT_DIR)/.pos_front.csv' EXIT; \
	"$(KICAD_CLI)" pcb export pos \
		--format csv --units mm --side front --smd-only --exclude-dnp --use-drill-file-origin \
		-o $(OUT_DIR)/.pos_front.csv $(PCB); \
	$(PYTHON) export_jlcpcb_cpl.py \
		--front $(OUT_DIR)/.pos_front.csv \
		--bom $(BOM_OUT) \
		--output $@

$(IPC_OUT): $(PCB)
	mkdir -p $(OUT_DIR)
	"$(KICAD_CLI)" pcb export ipcd356 -o $@ $(PCB)

netlist:
	$(VENV_PYTHON) $(BOARD).py

schematic:
	$(VENV_PYTHON) $(BOARD)_sch.py

pcb:
	"$(KICAD_PYTHON)" $(BOARD)_pcb.py
	$(MAKE) images

rebuild:
	$(MAKE) netlist && $(MAKE) schematic && $(MAKE) pcb && $(MAKE) production

erc:
	set -e; \
	tmpcfg=$$(mktemp -d); \
	trap 'rm -rf "$$tmpcfg"' EXIT; \
	if [ -n "$(KICAD_TEMPLATE_DIR)" ]; then \
		for sub in 10.0 kicad/10.0; do \
			mkdir -p "$$tmpcfg/$$sub"; \
			for tbl in sym-lib-table fp-lib-table; do \
				[ -f "$(KICAD_TEMPLATE_DIR)/$$tbl" ] && cp "$(KICAD_TEMPLATE_DIR)/$$tbl" "$$tmpcfg/$$sub/$$tbl"; \
			done; \
		done; \
	fi; \
	KICAD_CONFIG_HOME="$$tmpcfg" XDG_CONFIG_HOME="$$tmpcfg" XDG_DATA_HOME="$(XDG_DATA_HOME)" \
		"$(KICAD_CLI)" sch erc --severity-all --format json -o "$$tmpcfg/erc.json" $(SCH); \
	$(PYTHON) -c 'import json, sys; d = json.load(open(sys.argv[1])); vs = [v for s in d.get("sheets", []) for v in s.get("violations", [])]; errs = [v for v in vs if v.get("severity") == "error"]; warns = [v for v in vs if v.get("severity") != "error"]; print(f"ERC: errors={len(errs)}, warnings={len(warns)}"); sys.exit(1 if (errs or warns) else 0)' "$$tmpcfg/erc.json"

drc:
	set -e; \
	tmpcfg=$$(mktemp -d); \
	trap 'rm -rf "$$tmpcfg"' EXIT; \
	if [ -n "$(KICAD_TEMPLATE_DIR)" ]; then \
		for sub in 10.0 kicad/10.0; do \
			mkdir -p "$$tmpcfg/$$sub"; \
			for tbl in sym-lib-table fp-lib-table; do \
				[ -f "$(KICAD_TEMPLATE_DIR)/$$tbl" ] && cp "$(KICAD_TEMPLATE_DIR)/$$tbl" "$$tmpcfg/$$sub/$$tbl"; \
			done; \
		done; \
	fi; \
	KICAD_CONFIG_HOME="$$tmpcfg" XDG_CONFIG_HOME="$$tmpcfg" XDG_DATA_HOME="$(XDG_DATA_HOME)" \
		"$(KICAD_CLI)" pcb drc --severity-all --refill-zones --schematic-parity --format json \
		-o "$$tmpcfg/drc.json" $(PCB); \
	$(PYTHON) -c 'import json, sys; d = json.load(open(sys.argv[1])); v = len(d.get("violations", [])); u = len(d.get("unconnected_items", [])); p = len(d.get("schematic_parity", [])); print(f"DRC: violations={v}, unconnected={u}, parity={p}"); sys.exit(1 if (v or u or p) else 0)' "$$tmpcfg/drc.json"

silk:
	"$(KICAD_PYTHON)" $(SILK_SCRIPT) --pcb $(PCB)

check: erc drc silk

test:
	$(PYTHON) -m unittest -v test_m6_tooling.py

lint:
	$(RUFF) check .
	$(RUFF) format --check .
	$(RUFF) check --target-version py39 $(BOARD)_pcb.py panel_art/audit_m6_panel_art.py
	$(RUFF) format --check $(BOARD)_pcb.py panel_art/audit_m6_panel_art.py

images: $(IMAGE_FILES)

$(IMAGES_DIR)/top-populated.png: $(PCB)
	mkdir -p $(IMAGES_DIR)
	set -e; \
	tmpcfg=$$(mktemp -d); \
	trap 'rm -rf "$$tmpcfg"' EXIT; \
	mkdir -p "$$tmpcfg/cache"; \
	HOME="$$tmpcfg" KICAD_CONFIG_HOME="$$tmpcfg" XDG_CONFIG_HOME="$$tmpcfg" XDG_CACHE_HOME="$$tmpcfg/cache" XDG_DATA_HOME="$(XDG_DATA_HOME)" \
		"$(KICAD_CLI)" pcb render --side top --width 1600 --height 1200 --quality high --preset follow_pcb_editor $(RENDER_3D_VAR) -o $@ $(PCB)

$(IMAGES_DIR)/top-unpopulated.png: $(PCB)
	mkdir -p $(IMAGES_DIR)
	set -e; \
	tmpcfg=$$(mktemp -d); \
	trap 'rm -rf "$$tmpcfg"' EXIT; \
	mkdir -p "$$tmpcfg/no3d" "$$tmpcfg/cache"; \
	HOME="$$tmpcfg" KICAD_CONFIG_HOME="$$tmpcfg" XDG_CONFIG_HOME="$$tmpcfg" XDG_CACHE_HOME="$$tmpcfg/cache" XDG_DATA_HOME="$(XDG_DATA_HOME)" \
		"$(KICAD_CLI)" pcb render --side top --width 1600 --height 1200 --quality high --preset follow_pcb_editor -D KICAD10_3DMODEL_DIR="$$tmpcfg/no3d" -o $@ $(PCB)

$(IMAGES_DIR)/bottom.png: $(PCB)
	mkdir -p $(IMAGES_DIR)
	set -e; \
	tmpcfg=$$(mktemp -d); \
	trap 'rm -rf "$$tmpcfg"' EXIT; \
	mkdir -p "$$tmpcfg/no3d" "$$tmpcfg/cache"; \
	HOME="$$tmpcfg" KICAD_CONFIG_HOME="$$tmpcfg" XDG_CONFIG_HOME="$$tmpcfg" XDG_CACHE_HOME="$$tmpcfg/cache" XDG_DATA_HOME="$(XDG_DATA_HOME)" \
		"$(KICAD_CLI)" pcb render --side bottom --width 1600 --height 1200 --quality high --preset follow_pcb_editor -D KICAD10_3DMODEL_DIR="$$tmpcfg/no3d" -o $@ $(PCB)

renders: images
	XDG_DATA_HOME="$(XDG_DATA_HOME)" "$(KICAD_CLI)" sch export pdf -o $(BOARD).pdf $(SCH)

clean:
	rm -rf $(OUT_DIR)

help:
	@echo "Bravo M6 Manufacturing Targets:"
	@echo "  production (default)  Build Gerbers zip, JLCPCB BOM/CPL CSVs, and IPC-D-356 netlist in $(OUT_DIR)/"
	@echo "  gerbers               Export 9 Protel Gerbers + Excellon drills/maps and zip archive"
	@echo "  bom                   Copy verified JLCPCB BOM to $(BOM_OUT)"
	@echo "  cpl                   Export strict F.Cu-only JLCPCB CPL with BOM parity check"
	@echo "  ipc                   Export IPC-D-356 test netlist to $(IPC_OUT)"
	@echo "  check                 Run KiCad ERC, DRC (--schematic-parity), and silkscreen audit"
	@echo "  test                  Run Bravo M6 tooling and pre-fab regression tests (test_m6_tooling.py)"
	@echo "  lint                  Run ruff check and ruff format --check (py39 on bravo_m6_pcb.py)"
	@echo "  erc / drc / silk      Run individual verification checks"
	@echo "  images                Refresh top/bottom 3D board renders in $(IMAGES_DIR)/"
	@echo "  renders               Refresh $(IMAGES_DIR)/ and export schematic PDF ($(BOARD).pdf)"
	@echo "  netlist               Regenerate SKiDL netlist and BOM"
	@echo "  schematic             Regenerate clean wired KiCad schematic and PDF"
	@echo "  pcb                   Regenerate routed KiCad PCB from netlist and refresh $(IMAGES_DIR)/"
	@echo "  rebuild               Run netlist -> schematic -> pcb -> production end-to-end"
	@echo "  clean                 Remove $(OUT_DIR) outputs"
