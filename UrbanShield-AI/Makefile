.PHONY: install demo quick test dashboard notebooks lint clean

install:
	pip install -r requirements-dev.txt && pip install -e .

demo:
	python -m urbanshield.pipeline --mode demo

quick:
	python -m urbanshield.pipeline --mode demo --quick --no-figures

test:
	pytest -q

dashboard:
	streamlit run dashboard/app.py

notebooks:
	python scripts/execute_notebooks.py

lint:
	ruff check src tests dashboard scripts

clean:
	rm -rf outputs/*_quick .pytest_cache **/__pycache__
