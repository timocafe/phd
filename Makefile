TEXBIN ?= /Library/TeX/texbin
PDFLATEX ?= $(TEXBIN)/pdflatex
BIBTEX ?= $(TEXBIN)/bibtex
MAKEINDEX ?= $(TEXBIN)/makeindex
KPSEWHICH ?= $(TEXBIN)/kpsewhich
LATEXINDENT ?= $(TEXBIN)/latexindent
NOMENCL_STYLE := $(shell $(KPSEWHICH) nomencl.ist)
TEXFMT ?= /opt/homebrew/bin/tex-fmt
BUILD_DIR ?= French
MAIN_TEX = $(if $(filter .,$(BUILD_DIR)),main.tex,../main.tex)
MLX_PYTHON ?= $(HOME)/.venvs/mistral-nemo-mlx/bin/python

.PHONY: all pdf english translate format

all: pdf

pdf:
	cd $(BUILD_DIR) && $(PDFLATEX) -interaction=nonstopmode -halt-on-error $(MAIN_TEX)
	cd $(BUILD_DIR) && $(BIBTEX) main
	cd $(BUILD_DIR) && $(MAKEINDEX) main.nlo -s "$(NOMENCL_STYLE)" -o main.nls
	cd $(BUILD_DIR) && $(PDFLATEX) -interaction=nonstopmode -halt-on-error $(MAIN_TEX)
	cd $(BUILD_DIR) && $(PDFLATEX) -interaction=nonstopmode -halt-on-error $(MAIN_TEX)

translate:
	$(MLX_PYTHON) translate_thesis.py

format:
	$(TEXFMT) --wraplen 100 main.tex main_english.tex
	/usr/bin/find French English -type f -name '*.tex' -print0 | /usr/bin/xargs -0 $(TEXFMT) --wraplen 100

english:
	cd French && $(PDFLATEX) -interaction=nonstopmode -halt-on-error ../main_english.tex
	cd French && $(BIBTEX) main_english
	cd French && $(MAKEINDEX) main_english.nlo -s "$(NOMENCL_STYLE)" -o main_english.nls
	cd French && $(PDFLATEX) -interaction=nonstopmode -halt-on-error ../main_english.tex
	cd French && $(PDFLATEX) -interaction=nonstopmode -halt-on-error ../main_english.tex