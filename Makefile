# Reproduce the whole study:  make all      (data -> results -> figures -> paper.pdf)
# Individual stages:          make data | results | figures | paper | test | notebooks
# Restrict to the primary snapshot lag for a quick run:  make data SPD_LAGS=90

.PHONY: all data results figures paper test notebooks clean-derived

all: data results figures paper

data:       ## bronze + silber: download from Wikidata/Wikipedia, clean, build candidate pools
	uv run spd-predictor wikidata reference wikipedia links

results:    ## gold: graphs, centralities, evaluation metrics, forecast
	uv run spd-predictor scores evaluate

figures:    ## paper figures (writing/figures/*.svg)
	uv run spd-predictor figures

paper: figures   ## compile the Typst paper
	typst compile --root . writing/paper.typ writing/paper.pdf

test:
	uv run pytest -q

notebooks:  ## open the marimo notebooks (one per pipeline stage)
	uv run marimo edit notebooks

clean-derived:  ## delete silber + gold (bronze/http cache is kept, so rebuilding needs no network)
	rm -rf data/silber data/gold writing/figures
