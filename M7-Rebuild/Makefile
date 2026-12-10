.DEFAULT_GOAL := production
.DELETE_ON_ERROR:

KICAD_CLI ?= $(shell command -v kicad-cli 2>/dev/null || echo /Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli)
PYTHON ?= python3
VENV_PYTHON ?= .venv/bin/python

BOARD := micropetal_uno_r3
PCB := $(BOARD).kicad_pcb
SCH := $(BOARD).kicad_sch
BOM_SRC := jlcpcb_bom.csv

OUT_DIR ?= production
GERBER_DIR := $(OUT_DIR)/gerbers
ARCHIVE := $(OUT_DIR)/MicroPetal_Uno_R3_gerbers.zip
BOM_OUT := $(OUT_DIR)/bom.csv
CPL_OUT := $(OUT_DIR)/cpl.csv
IPC_OUT := $(OUT_DIR)/netlist.ipc

RENDERS_DIR ?= analysis
IMAGES_DIR ?= docs/images
IMAGE_FILES := $(IMAGES_DIR)/top-populated.png $(IMAGES_DIR)/top-unpopulated.png $(IMAGES_DIR)/bottom.png
SILK_SCRIPT := .agents/skills/kicad-silkscreen-markup/scripts/silk_annotator.py
KICAD_TEMPLATE_DIR ?= $(firstword $(wildcard /Applications/KiCad/KiCad.app/Contents/SharedSupport/template /usr/share/kicad/template))
KICAD_3DMODEL_DIR ?= $(firstword $(wildcard /Applications/KiCad/KiCad.app/Contents/SharedSupport/3dmodels /usr/share/kicad/3dmodels))
RENDER_3D_VAR := $(if $(KICAD_3DMODEL_DIR),-D KICAD10_3DMODEL_DIR=$(KICAD_3DMODEL_DIR))

.PHONY: all production gerbers bom cpl ipc \
	netlist schematic pcb pcb-regen-silk sync sync-diff sync-pcb rebuild \
	erc drc silk check test images renders clean help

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
	trap 'rm -f $(OUT_DIR)/.pos_front.csv $(OUT_DIR)/.pos_back.csv' EXIT; \
	"$(KICAD_CLI)" pcb export pos \
		--format csv --units mm --side front --smd-only --exclude-dnp --use-drill-file-origin \
		-o $(OUT_DIR)/.pos_front.csv $(PCB); \
	"$(KICAD_CLI)" pcb export pos \
		--format csv --units mm --side back --smd-only --exclude-dnp --use-drill-file-origin \
		-o $(OUT_DIR)/.pos_back.csv $(PCB); \
	$(PYTHON) export_jlcpcb_cpl.py \
		--front $(OUT_DIR)/.pos_front.csv \
		--back $(OUT_DIR)/.pos_back.csv \
		--bom $(BOM_OUT) \
		--output $@

$(IPC_OUT): $(PCB)
	mkdir -p $(OUT_DIR)
	"$(KICAD_CLI)" pcb export ipcd356 -o $@ $(PCB)

netlist:
	$(VENV_PYTHON) micropetal_uno_r3.py

schematic:
	$(VENV_PYTHON) micropetal_uno_r3_sch.py

pcb:
	$(PYTHON) micropetal_uno_r3_pcb.py
	$(MAKE) images

pcb-regen-silk:
	$(PYTHON) micropetal_uno_r3_pcb.py --regenerate-silk
	$(MAKE) images

sync:
	$(PYTHON) sync_pcb_positions.py

sync-diff:
	$(PYTHON) sync_pcb_positions.py --dry-run

sync-pcb:
	$(MAKE) sync && $(MAKE) pcb

rebuild:
	$(MAKE) netlist && $(MAKE) pcb && $(MAKE) production

erc:
	mkdir -p $(OUT_DIR)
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
	KICAD_CONFIG_HOME="$$tmpcfg" XDG_CONFIG_HOME="$$tmpcfg" XDG_DATA_HOME="$$tmpcfg/xdg_data" \
		"$(KICAD_CLI)" sch erc --severity-all --format json -o $(OUT_DIR)/erc.json $(SCH); \
	$(PYTHON) -c 'import json, sys; d = json.load(open("$(OUT_DIR)/erc.json")); vs = [v for s in d.get("sheets", []) for v in s.get("violations", [])]; errs = [v for v in vs if v.get("severity") == "error"]; lib_w = [v for v in vs if v.get("severity") != "error" and v.get("type") in ("lib_symbol_issues", "footprint_link_issues")]; other_w = [v for v in vs if v.get("severity") != "error" and v.get("type") not in ("lib_symbol_issues", "footprint_link_issues")]; print(f"ERC: errors={len(errs)}, warnings={len(other_w)} (embedded/lib notices={len(lib_w)})"); sys.exit(1 if (errs or other_w) else 0)'

drc:
	mkdir -p $(OUT_DIR)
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
	KICAD_CONFIG_HOME="$$tmpcfg" XDG_CONFIG_HOME="$$tmpcfg" XDG_DATA_HOME="$$tmpcfg/xdg_data" \
		"$(KICAD_CLI)" pcb drc --severity-all --refill-zones --schematic-parity --format json \
		-o $(OUT_DIR)/drc.json $(PCB); \
	$(PYTHON) -c 'import json, sys; d = json.load(open("$(OUT_DIR)/drc.json")); v = len(d.get("violations", [])); u = len(d.get("unconnected_items", [])); p = len(d.get("schematic_parity", [])); print(f"DRC: violations={v}, unconnected={u}, parity={p}"); sys.exit(1 if (v or u or p) else 0)'

silk:
	$(PYTHON) $(SILK_SCRIPT) --inspect $(PCB)

check: erc drc silk

test:
	$(PYTHON) -m unittest -v test_r3_tooling.py

images: $(IMAGE_FILES)

$(IMAGES_DIR)/top-populated.png: $(PCB)
	mkdir -p $(IMAGES_DIR)
	set -e; \
	tmpcfg=$$(mktemp -d); \
	trap 'rm -rf "$$tmpcfg"' EXIT; \
	sed \
		-e 's|QFN-48-1EP_6x6mm_P0\.4mm_EP4\.4x4\.4mm\.step|UQFN-48-1EP_6x6mm_P0.4mm_EP4.45x4.45mm.step|g' \
		-e 's|USB_C_Receptacle_HCTL_HC-TYPE-C-16P-01A\.step|USB_C_Receptacle_GCT_USB4105-xx-A_16P_TopMnt_Horizontal.step|g' \
		$(PCB) > "$$tmpcfg/$(PCB)"; \
	[ -f $(BOARD).kicad_pro ] && cp $(BOARD).kicad_pro "$$tmpcfg/$(BOARD).kicad_pro" || true; \
	HOME="$$tmpcfg" KICAD_CONFIG_HOME="$$tmpcfg" XDG_CONFIG_HOME="$$tmpcfg" XDG_CACHE_HOME="$$tmpcfg/cache" XDG_DATA_HOME="$$tmpcfg/data" \
		"$(KICAD_CLI)" pcb render --side top --width 1600 --height 1200 --quality high --preset follow_pcb_editor $(RENDER_3D_VAR) -o $@ "$$tmpcfg/$(PCB)"

$(IMAGES_DIR)/top-unpopulated.png: $(PCB)
	mkdir -p $(IMAGES_DIR)
	set -e; \
	tmpcfg=$$(mktemp -d); \
	trap 'rm -rf "$$tmpcfg"' EXIT; \
	mkdir -p "$$tmpcfg/no3d"; \
	cp $(PCB) "$$tmpcfg/$(PCB)"; \
	[ -f $(BOARD).kicad_pro ] && cp $(BOARD).kicad_pro "$$tmpcfg/$(BOARD).kicad_pro" || true; \
	HOME="$$tmpcfg" KICAD_CONFIG_HOME="$$tmpcfg" XDG_CONFIG_HOME="$$tmpcfg" XDG_CACHE_HOME="$$tmpcfg/cache" XDG_DATA_HOME="$$tmpcfg/data" \
		"$(KICAD_CLI)" pcb render --side top --width 1600 --height 1200 --quality high --preset follow_pcb_editor -D KICAD10_3DMODEL_DIR="$$tmpcfg/no3d" -o $@ "$$tmpcfg/$(PCB)"

$(IMAGES_DIR)/bottom.png: $(PCB)
	mkdir -p $(IMAGES_DIR)
	set -e; \
	tmpcfg=$$(mktemp -d); \
	trap 'rm -rf "$$tmpcfg"' EXIT; \
	mkdir -p "$$tmpcfg/no3d"; \
	cp $(PCB) "$$tmpcfg/$(PCB)"; \
	[ -f $(BOARD).kicad_pro ] && cp $(BOARD).kicad_pro "$$tmpcfg/$(BOARD).kicad_pro" || true; \
	HOME="$$tmpcfg" KICAD_CONFIG_HOME="$$tmpcfg" XDG_CONFIG_HOME="$$tmpcfg" XDG_CACHE_HOME="$$tmpcfg/cache" XDG_DATA_HOME="$$tmpcfg/data" \
		"$(KICAD_CLI)" pcb render --side bottom --width 1600 --height 1200 --quality high --preset follow_pcb_editor -D KICAD10_3DMODEL_DIR="$$tmpcfg/no3d" -o $@ "$$tmpcfg/$(PCB)"

renders: images
	mkdir -p $(RENDERS_DIR)
	cp $(IMAGES_DIR)/top-populated.png $(RENDERS_DIR)/r3_top_populated.png
	cp $(IMAGES_DIR)/top-unpopulated.png $(RENDERS_DIR)/r3_top.png
	cp $(IMAGES_DIR)/bottom.png $(RENDERS_DIR)/r3_bottom.png
	"$(KICAD_CLI)" sch export pdf -o $(BOARD).pdf $(SCH)

clean:
	rm -rf $(OUT_DIR)

help:
	@echo "MicroPetal Uno R3 Manufacturing Targets:"
	@echo "  production (default)  Build Gerbers zip, JLCPCB BOM/CPL CSVs, and IPC-D-356 netlist in $(OUT_DIR)/"
	@echo "  gerbers               Export 9 Protel Gerbers + Excellon drills/maps and zip archive"
	@echo "  bom                   Copy verified JLCPCB BOM to $(BOM_OUT)"
	@echo "  cpl                   Export JLCPCB CPL with rotation offsets and BOM parity check"
	@echo "  ipc                   Export IPC-D-356 test netlist to $(IPC_OUT)"
	@echo "  check                 Run KiCad ERC, DRC (--schematic-parity), and silkscreen audit"
	@echo "  test                  Run Rev R3 tooling and pre-fab regression tests (test_r3_tooling.py)"
	@echo "  erc / drc / silk      Run individual verification checks"
	@echo "  images                Refresh README top/bottom board renders in $(IMAGES_DIR)/"
	@echo "  renders               Refresh $(IMAGES_DIR)/, copy PNGs to $(RENDERS_DIR)/, and export schematic PDF"
	@echo "  netlist               Regenerate SKiDL netlist, BOM, schematic, and PDF (uses .venv)"
	@echo "  schematic             Regenerate clean wired KiCad schematic (uses .venv)"
	@echo "  pcb                   Regenerate routed KiCad PCB from netlist (uses silk_layout.json) and refresh $(IMAGES_DIR)/"
	@echo "  pcb-regen-silk        Regenerate PCB, rebuild silk_layout.json procedurally, and refresh $(IMAGES_DIR)/"
	@echo "  sync                  Sync KiCad PCB footprint positions, QR box & silkscreen into Python/JSON"
	@echo "  sync-diff             Preview sync diffs without modifying files"
	@echo "  sync-pcb              Sync PCB positions/silkscreen then re-route and regenerate PCB"
	@echo "  rebuild               Run netlist -> pcb -> production end-to-end"
	@echo "  clean                 Remove $(OUT_DIR) outputs"
