.PHONY: demo test serve grafico assets check

demo:
	./bin/ara457 demo

test:
	PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s tests -v

serve:
	./bin/ara457 serve

grafico:
	./bin/ara457 grafico

assets:
	python3 tools/make_assets.py

check: test
	./bin/ara457 grafico /tmp/ara457-grafico.svg
	diff assets/grafico.svg /tmp/ara457-grafico.svg
