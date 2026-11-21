PYLINT=pylint

export PYTHONPATH=$(PWD)

all:

check:
	$(PYLINT) orchid | less

autodoc:
	gnome-terminal -- pydoc3 -b

SOURCES = \
	orchid/dialog.py \
	orchid/doc.py

type:
	mypy $(SOURCES)
