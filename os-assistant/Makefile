PYTHON ?= python3
HOST ?= 127.0.0.1
PORT ?= 8000
PROMPTFOO ?= npx promptfoo@0.121.3
PROMPTFOO_FLAGS ?= --no-cache
Q ?= task-switch-base-novice 里 SCHED_YIELD 为什么不能只写回返回值

.PHONY: setup build run ask test test-http-smoke course-wiki demo-env demo-status demo-build demo-ask demo-ask-json demo-product-replay demo-product-ask demo-product-chat demo-product-video demo-run demo-stop eval persona-review clean

setup:
	@$(PYTHON) -m pip install -r requirements.txt

build:
	@$(PYTHON) -m src.index_manager build

run:
	@$(PYTHON) -m uvicorn src.api:app --host $(HOST) --port $(PORT)

ask:
	@$(PYTHON) -m src.pipeline --question "task-switch-base-novice 里 SCHED_YIELD 为什么不能只写回返回值"

test:
	@$(PYTHON) -m unittest discover -s tests -p 'test_*.py'

test-http-smoke:
	@$(PYTHON) -m unittest discover -s tests -p 'test_student_product_api.py'

course-wiki:
	@$(PYTHON) -m src.course_wiki_builder \
		--course-name "Operating Systems" \
		--materials ../new-os-lab/lab_specs/teaching ../new-os-lab/docs \
		--lab-docs ../new-os-lab/generated \
		--lab-code ../new-os-lab/generated ../rCore-single-with-tests

demo-env:
	@bash scripts/demo_env.sh

demo-status:
	@bash scripts/demo_env.sh $(PYTHON) -m src.index_manager status

demo-build:
	@bash scripts/demo_env.sh $(PYTHON) -m src.index_manager rebuild

demo-ask:
	@bash scripts/demo_env.sh $(PYTHON) -m src.pipeline --question "$(Q)"

demo-ask-json:
	@bash scripts/demo_env.sh $(PYTHON) -m src.pipeline --question "$(Q)" --teaching-json

demo-product-replay:
	@$(PYTHON) scripts/product_demo_cli.py --replay demo_recordings/product_demo_20260530_events.json

demo-product-ask:
	@bash scripts/demo_env.sh $(PYTHON) scripts/product_demo_cli.py --question "$(Q)"

demo-product-chat:
	@bash scripts/demo_env.sh $(PYTHON) scripts/product_demo_cli.py --interactive

demo-product-video:
	@$(PYTHON) scripts/render_product_demo_video.py demo_recordings/product_demo_20260530_events.json --output demo_recordings/product_demo_20260530.mp4

demo-run:
	@HOST=$(HOST) PORT=$(PORT) PYTHON=$(PYTHON) bash scripts/demo_run.sh

demo-stop:
	@bash scripts/demo_stop.sh

eval:
	$(PYTHON) eval/model_preflight.py
	-$(PROMPTFOO) eval $(PROMPTFOO_FLAGS) -c eval/promptfooconfig.retrieval.hybrid.yaml --output eval/results/promptfoo_retrieval_hybrid.json
	-PROMPTFOO_PYTHON_WORKERS=1 $(PROMPTFOO) eval $(PROMPTFOO_FLAGS) -j 1 -c eval/promptfooconfig.generation.hybrid.yaml --output eval/results/promptfoo_generation_hybrid.json
	$(PYTHON) eval/promptfoo_report.py --input eval/results/promptfoo_retrieval_hybrid.json
	$(PYTHON) eval/promptfoo_report.py --input eval/results/promptfoo_generation_hybrid.json

persona-review:
	$(PYTHON) eval/persona_product_review.py --base-url http://$(HOST):$(PORT)

clean:
	$(PYTHON) -m src.index_manager clear
