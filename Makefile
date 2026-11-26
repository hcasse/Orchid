PYLINT=pylint

export PYTHONPATH=$(PWD)

all:

check:
	$(PYLINT) orchid | less

autodoc:
	gnome-terminal -- pydoc3 -b

SOURCES = \
	orchid/base.py \
	orchid/dialog.py \
	orchid/doc.py \
	orchid/server.py

type:
	mypy $(SOURCES)
