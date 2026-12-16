.PHONY: test init demo eval ui
test:
	python -m unittest discover -s tests -v
init:
	python -m data_agent.cli init
demo:
	python -m data_agent.cli ask "Why is card_curate blocked?"
eval:
	python -m data_agent.cli eval
ui:
	streamlit run app.py
