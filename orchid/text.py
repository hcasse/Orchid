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

"""Module defining different types of text.."""

import html as htm
import re

from orchid.base import Page, Displayable
from orchid.image import Image, make as make_image, AbstractImage
from orchid.util import Out


class AbstractText(Displayable):
	"""Base class of displayable texts."""

	def __init__(self, text: str):
		self.text = text

	def gen(self, out: Out) -> None:
		out.write(self.get_text())

	def get_text(self) -> str:
		"""Get the current ready for display."""
		return htm.escape(self.text)


class RawText(AbstractText):
	"""Simple ASCII text."""

	def __init__(self, text: str):
		AbstractText.__init__(self, text)
		self.act_text: str|None = None

	def gen(self, out: Out) -> None:
		if self.act_text is None:
			self.act_text = htm.escape(self.text).replace("\n", "<br>")
		out.write(self.act_text)


class HTML(AbstractText):
	"""Displayable showing raw HTML."""

	def __init__(self, text: str):
		AbstractText.__init__(self, text)

	def gen(self, out: Out) -> None:
		out.write(self.text)


class MarkDown(AbstractText):
	"""Text supporing mark-down wiki syntax. For fast access, use function
	mark()."""

	type Subst = tuple[re.Pattern[str], str]

	MARKDOWN_RES: list[Subst] = [
		(re.compile(r'\*\*(.*)\*\*'), r'<b>\1</b>'),
		(re.compile('__(.*)__'), r'<b>\1</b>'),
		(re.compile(r'\*(.*)\*'), r'<i>\1</i>'),
		(re.compile(r'_(.*)_'), r'<i>\1</i>'),
		(re.compile(r'\n\n'), '<br>')
	]

	def __init__(self, text: str):
		AbstractText.__init__(self, text)
		self.act_text: str|None = None

	def make_text(self) -> str:
		if self.act_text is None:
			text = self.get_text()
			for (re, pat) in self.MARKDOWN_RES:
				self.act_text = re.sub(text, pat)
			self.act_text = htm.escape(text)
		return self.act_text

	def gen(self, out: Out) -> None:
		out.write(self.make_text())

CONSTRUCT_MAP: dict[str, type[AbstractText]] = {
	"markdow": MarkDown,
	"html": HTML
}


type Text = AbstractText|str


def make(text: Text) -> AbstractText:
	"""Build a text from AbstractText, from raw string or prefixed string
		(@markdown:, @html:)."""
	if isinstance(text, AbstractText):
		return text
	elif text.startswith("@"):
		comps = text.split(":")
		if len(comps) >= 2:
			try:
				return CONSTRUCT_MAP[comps[1][1:]](text)
			except KeyError:
				pass
	return RawText(text)


class Definition(Displayable):
	"""Display a term and below with smaller characters a definiton."""

	def __init__(self, term: Text, defi: Displayable|str):
		self.term = make(term)
		if isinstance(defi, Displayable):
			self.defi = defi
		else:
			self.defi = make(defi)

	def gen(self, out: Out) -> None:
		out.write('<div class="text-def">')
		out.write('<div class="term">')
		self.term.gen(out)
		out.write('</div><div class="def">')
		self.defi.gen(out)
		out.write('</div>')
		out.write('</div>')


class WithIcon(Displayable):
	"""Displayable prefixed by an icon. It may support a specific class to
	provide a custom style."""

	def __init__(self, icon: Image, text: Text|Displayable, cls = ""):
		self.icon: AbstractImage = make_image(icon)
		if isinstance(text, Displayable):
			self.text = text
		else:
			self.text = make(text)
		self.cls = cls

	def gen(self, out: Out) -> None:
		out.write(f'<div class="display-icon{self.cls}"><div class="icon">')
		self.icon.gen(out)
		out.write('</div><div class="text">')
		self.text.gen(out)
		out.write('</div></div>')

def mark(text: str) -> MarkDown:
	"""Build a text in markdown."""
	return MarkDown(text)

def html(text: str) -> HTML:
	"""Build a displayable from raw HTML."""
	return HTML(text)

def definition(term: Text, defi: Displayable) -> Definition:
	"""Build a definition display."""
	return Definition(term, defi)

def with_icon(icon: Image, text: Displayable) -> WithIcon:
	"""Build a displayable prefixed by icon."""
	return WithIcon(icon, text)
