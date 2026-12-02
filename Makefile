PYLINT=pylint

export PYTHONPATH=$(PWD)

all:

check:
	$(PYLINT) orchid | less

autodoc:
	gnome-terminal -- pydoc3 -b

SOURCES = \
	orchid/base.py \
	orchid/button.py \
	orchid/console.py \
	orchid/control.py \
	orchid/dialog.py \
	orchid/doc.py \
	orchid/editor.py \
	orchid/field.py \
	orchid/mind.py \
	orchid/server.py

type:
	mypy $(SOURCES)
