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

"""Label component."""

from orchid.base import Component, Model, Displayable, Timer, Page
from orchid.image import Image, make as make_image
from orchid.text import Text, make as make_text
from orchid.util import ProxyInterface, STANDARD_INTERFACE, Buffer, Out, Interface

class Label(Component):
	"""Component displaying the given content that may be plain or an instance of Displayable."""
	MODEL = Model("label-model")

	@staticmethod
	def make(content: Displayable|Text|Image) -> Displayable:
		if isinstance(content, Displayable):
			return content
		elif isinstance(content, str):
			return make_text(content)
		else:
			return make_image(content)

	def __init__(self, content: Displayable|Text|Image):
		Component.__init__(self, self.MODEL)
		self.content = self.make(content)
		self.add_class("label")

	def finalize(self, page: Page) -> None:
		Component.finalize(self, page)

	def gen(self, out: Out) -> None:
		out.write('<div')
		self.gen_attrs(out)
		out.write('>')
		self.gen_content(out)
		out.write('</div>\n')

	def gen_content(self, out: Out) -> None:
		self.content.gen(out)

	def set_text(self, text: Text) -> None:
		self.content = make_text(text)
		if self.online():
			page = self.get_page()
			assert page is not None
			self.content.finalize(page)
			buf = Buffer()
			self.gen_content(buf)
			self.set_content(str(buf))

	def set_image(self, image: Image) -> None:
		self.content = make_image(image)
		if self.online():
			page = self.get_page()
			assert page is not None
			self.content.finalize(page)
			buf = Buffer()
			self.gen_content(buf)
			self.set_content(str(buf))


class Banner(Component):
	"""Display an HTML text that occupies the whole avaiable width,
	like a banner."""

	MODEL = Model("banner-model")

	def __init__(self, text: Text):
		Component.__init__(self, self.MODEL)
		self.add_class("banner")
		self.text = make_text(text)

	def expands_horizontal(self) -> bool:
		return True

	def gen(self, out: Out) -> None:
		out.write('<div')
		self.gen_attrs(out)
		out.write('>')
		self.text.gen(out)
		out.write('</div>\n')


class MessageLabel(Label):
	"""This label is dedicated to display user messages. It provides an Interface
	implementation that can also display errors from a list of predicates.

	If time is non-zero, the info messages are displayed during the provided time
	in ms.
	"""

	class MyInterface(ProxyInterface):

		def __init__(self,
			label: "MessageLabel",
			interface: Interface = Interface.STD
		):
			ProxyInterface.__init__(self, interface)
			self.label = label

		def show_error(self, message: Text):
			self.label.show_error(message)

		def show_warning(self, message: Text):
			self.label.show_warning(message)

		def show_info(self, message: Text):
			self.label.show_info(message)

	def __init__(self,
		preds = [],
		content: Text = "",
		interface = STANDARD_INTERFACE,
		time = 0
	):
		Label.__init__(self, content)
		self.add_class("message-label")
		self.last_cls: str|None = None
		self.preds = preds
		self.time = time
		self.timer: None|Timer = None
		self.interface = interface
		self.proxy: "MessageLabel.MyInterface|None" = None

	def as_interface(self) -> Interface:
		"""Use the label to display message from the interface."""
		if self.proxy is None:
			self.proxy = self.MyInterface(self.interface)
		return self.proxy

	def finalize(self, page: Page) -> None:
		Label.finalize(self, page)
		if self.time:
			self.timer = Timer(page, self.clear_message)
			if self.content:
				self.timer.start(self.time)

	def on_show(self) -> None:
		Label.on_show(self)
		for pred in self.preds:
			pred.add_error_observer(self)

	def on_hide(self) -> None:
		Label.on_hide(self)
		for pred in self.preds:
			pred.remove_error_observer(self)

	def clear_class(self) -> None:
		if self.last_cls is not None:
			self.remove_class(self.last_cls)

	def replace_class(self, cls: str) -> None:
		self.clear_class()
		self.add_class(cls)
		self.last_cls = cls

	def clear_message(self) -> None:
		if self.content:
			self.clear_class()
			self.last_cls = None
			self.set_text("")

	def set_message(self, style: str, message: Text):
		if self.timer is not None:
			self.timer.stop()
		self.set_text(message)
		self.replace_class(style)
		if self.timer is not None and style == "info-text":
			self.timer.start(self.time)

	def show_error(self, message: Text):
		self.set_message("error-text", message)

	def show_warning(self, message: Text):
		self.set_message("warn-text", message)

	def show_info(self, message: Text):
		self.set_message("info-text", message)
