#
#	This file is part of Orchid.
#
#    Orchid is free software: you can redistribute it and/or modify
#	it under the terms of the GNU Lesser General Public License as
#	published by the Free Software Foundation, either version 3 of the
#	License, or (at your option) any later version.
#
#	Orchid is distributed in the hope that it will be useful, but
#	WITHOUT ANY WARRANTY; without even the implied warranty of
#	MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE. See the
#	GNU Lesser General Public License for more details.
#
#	You should have received a copy of the GNU Lesser General Public
#	License along with Orchid. If not, see <https://www.gnu.org/licenses/>.
#

"""Module proposing a pane to display and navigate in the documentation
of an application."""

import orchid as orc
from orchid.base import Model, Component
from orchid.label import Label
from orchid import group
from orchid import models
from orchid import listview
from orchid.util import Out

type Doc = tuple[str, str]

class Body(Component):
	"""Display for the documentation."""

	MODEL = Model("doc-body-model")

	def __init__(self):
		Component.__init__(self, self.MODEL)
		self.add_class("docs-body")
		self.content = ""

	def display(self, url: str) -> None:
		"""Display the URL in the component."""
		pass

	def expands_horizontal(self) -> bool:
		return True

	def expands_vertical(self) -> bool:
		return True

	def gen(self, out: Out) -> None:
		out.write('<div ')
		self.gen_attrs(out)
		out.write('>')
		out.write(self.content)
		out.write('</div>')


class Pane(group.Row, models.ListObserver):
	"""Display a document made of a collection of HTML documents."""

	MODEL = Model("doc-model", parent=group.Row.MODEL)

	def __init__(self, docs: list[Doc]):
		"""Build a documentation. docs is a list of pairs (title, URL)."""
		self.titles = listview.ListView([doc[0] for doc in docs])
		self.titles.set_weight(1)
		self.title = Label(docs[0][0])
		self.title.add_class("docs-title")
		self.body = Body()
		self.body.set_weight(4)
		group.Row.__init__(self,
			[self.titles, group.Column([self.title, self.body]).set_weight(4)],
			model=self.MODEL)
		self.docs = docs

	def on_show(self) -> None:
		group.Row.on_show(self)
		self.titles.get_selection().add_observer(self)

	def on_hide(self) -> None:
		self.titles.get_selection().remove_observer(self)
		group.Row.on_hide(self)

	def gen(self, out: Out) -> None:
		self.body.content = self.gen_doc(0)
		group.Row.gen(self, out)

	def gen_doc(self, index: int) -> str:
		"""Generate documentation content as a string."""
		(_, url) = self.docs[index]
		return f'<iframe src="{url}" width="100%" height="100%" style="border: none;"></iframe>'

	def on_append(self, x: int) -> None:
		self.title.set_text(self.docs[x][0])
		self.body.set_content(self.gen_doc(x))
