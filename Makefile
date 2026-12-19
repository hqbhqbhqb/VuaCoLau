# Lệnh chuẩn của repo (03 §3.4). README phải ghi đúng các lệnh này.
# Cần GNU make + bash (Linux, macOS, Git Bash/WSL trên Windows).

SHELL := /bin/bash
.DEFAULT_GOAL := help

ifeq ($(OS),Windows_NT)
VENV_BIN := .venv/Scripts
else
VENV_BIN := .venv/bin
endif

# Python để tạo .venv (cần >= 3.11).
PYTHON_BOOTSTRAP ?= $(shell command -v python3.11 2>/dev/null || command -v python3 2>/dev/null || command -v python 2>/dev/null)
# Python để chạy lệnh: dùng .venv nếu đã có, nếu không dùng python3 của hệ thống (CI).
PY ?= $(if $(wildcard $(VENV_BIN)/python*),$(VENV_BIN)/python,python3)
# Mặc định cho demo và giám khảo: chỉ đọc ai_cache/, không gọi mạng.
AI_MODE ?= cache

.PHONY: help install setup test test-unit oracle pipeline demo-slice run api openapi ai-ping check-cache export-prompts lint

help:
	@echo "make install                 Tạo .venv và cài gói (kèm pytest, ruff)"
	@echo "make setup ZIP=\"<file.zip>\"  Giải nén dữ liệu, kiểm md5 + số dòng, chuẩn bị data/work/"
	@echo "make test                    Toàn bộ pytest (test cần dữ liệu tự skip nếu thiếu)"
	@echo "make test-unit               pytest -m \"not data and not oracle\" (đúng phần CI chạy)"
	@echo "make oracle                  pytest -m oracle -q"
	@echo "make pipeline                Chạy 2.400 đơn: reports/run_summary.json, order_results.csv, bảng cases"
	@echo "make demo-slice              In 3 ca demo: ORD-00047, ORD-02186 (MCH-018), ORD-00373 (MCH-011)"
	@echo "make run                     Mở app Streamlit (AI_MODE=cache)"
	@echo "make api                     Chạy server FastAPI bọc mra.api (AI_MODE=cache), tài liệu ở /docs"
	@echo "make openapi                 Xuất docs/openapi.json từ server FastAPI"
	@echo "make ai-ping                 Thử khóa Claude bằng 1 request rất nhỏ (dưới 0,01 USD)"
	@echo "make check-cache             Kiểm ai_cache/ khớp hash prompt + schema"
	@echo "make export-prompts          Sinh Prompt Engineering Document từ code"

install:
	$(PYTHON_BOOTSTRAP) -m venv .venv
	$(VENV_BIN)/python -m pip install --upgrade pip
	$(VENV_BIN)/python -m pip install -e ".[dev]"

setup:
	$(PY) scripts/setup_data.py $(if $(ZIP),--zip "$(ZIP)",)

test:
	AI_MODE=off $(PY) -m pytest

test-unit:
	AI_MODE=off $(PY) -m pytest -m "not data and not oracle"

oracle:
	AI_MODE=off $(PY) -m pytest -m oracle -q

pipeline:
	AI_MODE=off $(PY) -m mra.cli run --all --report reports/run_summary.json

demo-slice:
	$(PY) -m mra.cli case ORD-00047 --merchant MCH-018
	@echo
	$(PY) -m mra.cli case ORD-02186 --merchant MCH-018
	@echo
	$(PY) -m mra.cli case ORD-00373 --merchant MCH-011

run:
	AI_MODE=$(AI_MODE) $(PY) -m streamlit run app/Home.py

api:
	AI_MODE=$(AI_MODE) $(PY) -m uvicorn mra.server:app

openapi:
	$(PY) -m mra.server > docs/openapi.json

# Gọi API thật nên tự đặt AI_MODE=live. Cần khóa: xem README, mục Khóa Claude API.
ai-ping:
	AI_MODE=live $(PY) -m mra.ai.ping

check-cache:
	AI_MODE=off $(PY) -m mra.ai.cache --check

export-prompts:
	$(PY) tools/export_prompt_doc.py

lint:
	$(PY) -m ruff check src tests app $(wildcard scripts tools)
