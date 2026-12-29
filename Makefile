.PHONY: demo test clean

demo:
	PYTHONPATH=src python -m riskdatahub.cli run --exposures 100000 --counterparties 20000 --seed 239

test:
	PYTHONPATH=src python -m unittest discover -s tests -v

clean:
	rm -f outputs/*.csv outputs/*.json data/synthetic/counterparties.csv data/synthetic/exposures.csv
