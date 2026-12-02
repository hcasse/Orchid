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

"""Module providing dialogs to Orchid."""

# https://css-tricks.com/some-hands-on-with-the-html-dialog-element/

from typing import Callable

from orchid.base import Model, Component, Plain, Page, Message as Msg, Handler
from orchid.button import Button
from orchid.text import make as make_text, Text, with_icon, definition, html
from orchid.label import Label
from orchid.group import VGroup, HGroup, Spring
from orchid.image import AssetImage, Image
from orchid.text import Text
from orchid.util import Align, Out, Interface, MessageType

type SelectFun = Callable[["Base", int], None]
type CloseFun = Callable[[], None]
type Contrib = tuple[Image, str, str]

class Base(Component):

	MODEL = Model(
		name = "orchid.dialog.Base",
		script = """
var dialog_display = null;
function dialog_show(args) {
	const dialog = window.document.getElementById(args.id);
	dialog.showModal();
	dialog_display = dialog.style.display;
	dialog.style.display = "flex";
}

function dialog_hide(args) {
	const dialog = window.document.getElementById(args.id);
	dialog.style.display = dialog_display;
	dialog.close();
}
""",
		style = """
dialog {
	justify-content: stretch;
}
.dialog-flex {
	flex-grow: 1;
}
"""
)

	def __init__(self,
		page: Page,
		main: Component|None = None,
		title: Text|Component|None = None,
		no_pad = False,
		model = MODEL
	):
		Component.__init__(self, model)
		if main is None:
			main = Label("No content!")
		self.main = main
		self.title = title
		self.no_pad = no_pad
		self.interface: Interface|None = None
		self.content: Component|None = None
		page.add_hidden(self)

	def finalize(self, page: Page) -> None:
		Component.finalize(self, page)
		self.main.finalize(page)

	def get_content(self) -> Component:
		"""Get the content of the dialog."""
		if self.content is None:
			if not self.no_pad:
				self.main.add_class("dialog-content")
			if self.title is not None:
				self.content = VGroup([
					self.make_title(self.title),
					self.main
				])
			else:
				self.content = self.main
			self.content.parent = self
			self.content.add_class("dialog-flex")
		return self.content

	def set_main(self, component: Component) -> None:
		"""Set the main component."""
		self.main = component
		self.content = None
		self.get_content()
		self.main.parent = self
		if self.online():
			page = self.get_page()
			assert page is not None
			self.main.finalize(page)
			self.set_content(self.get_content())

	def gen(self, out: Out) -> None:
		out.write('<dialog')
		self.gen_attrs(out)
		out.write('>')
		self.get_content().gen(out)
		out.write('</dialog>')

	def show(self) -> None:
		if not self.shown:
			self.shown = True
			self.call("dialog_show", {"id": self.get_id()})
			self.on_show()

	def hide(self) -> None:
		if self.shown:
			self.on_hide()
			self.call("dialog_hide", {"id": self.get_id()})
			self.shown = False

	def on_show(self) -> None:
		self.get_content().on_show()

	def on_hide(self) -> None:
		self.get_content().on_hide()

	def make_title(self, title: Component|Text) -> Component:
		"""Generate the title from a component or from a string title."""
		if not isinstance(title, Component):
			title = Label(title)
		title.add_class("dialog-title")
		return title

	def get_interface(self) -> Interface:
		if self.interface is not None:
			return self.interface
		elif self.parent is None:
			return Interface.STD
		else:
			return self.parent.get_interface()

	def set_interface(self, interface: Interface) -> None:
		"""Set the interface used by the dialog."""
		self.interface = interface


def default_answer(dialog: Component, answer: int) -> None:
	pass


class Choose(Base):
	"""Answer dialog: provides information to the user and wait
	for its answer."""

	MODEL = Model(
		"dialog-choose-model",
		parent = Base.MODEL,
		script = """
function dialog_choose(id, n) {
	ui_send({ id: id, action: "choose", n: n });
}
"""
		)

	def __init__(self,
		page: Page,
		message: Text|Component,
		buttons: list[Button] = [],
		title: Component|Text|None = None,
		on_close: SelectFun = default_answer
	):
		"""Build the dialog displaying the given message optionally with a title.
		It displays the given list of button (may be Orchid button or simple strings).
		The on_close is function is called when the dialog is close and takes as
		parameter (dialog, answer) with answer the index of the clicked answer button (starting from 0).

		If you want to provide a custom button, use the dialog on_click() function to close the dialog."""
		if buttons is None:
			buttons = ["Okay"]
		content = []

		# add message
		if not isinstance(message, Component):
			message = Label(message)
		message.add_class("dialog-text")
		content.append(message)
		self.message = message

		# prepare buttons
		buts: list[Component] = [Spring(hexpand=True)]
		n = 0
		self.buttons = []
		for but in buttons:
			if not isinstance(but, Component):
				but = Button(label = but)
			self.buttons.append(but)
			buts.append(but)
			buts.append(Spring(hexpand=True))
			n = n + 1
		self.button_bar = HGroup(buts)
		self.button_bar.add_class("dialog-buttons")
		content.append(self.button_bar)

		# initialize the parent
		self.vgroup = VGroup(content)
		Base.__init__(self, page, self.vgroup, title=title, model = self.MODEL)
		self.on_close = on_close
		self.add_class("dialog-choose")

		# capture button click
		for (n, button) in enumerate(self.buttons):
			button.set_attr('onclick', f'dialog_choose("{self.get_id()}", {n});')

	def select(self, n: int) -> None:
		"""Called when a button number n is chosen."""
		self.hide()
		self.on_close(self, n)
		self.buttons[n].click()

	def receive(self, msg: Msg, handler: Handler) -> None:
		if msg['action'] == 'choose':
			self.select(msg['n'])
		else:
			Base.receive(self, msg, handler)

	def get_button(self, i: int) -> Button:
		"""Get the ith button (typically for look customisation)."""
		return self.buttons[i]



class Message(Base):
	"""Display a dialog with a message. Dialog display can
	be customized with a type.

	The type is an enumeration value from MessageType.

	In addition, the callback on_close is called when the dialog is closed."""

	MESSAGES: dict[str, str] = {
		"warning": "basic/warning.svg",
		"error": "basic/error.svg",
		"info": "basic/info.svg"
	}

	def __init__(self,
		page: Page,
		message: Text|Component,
		title: Text|Component|None  = None,
		type: MessageType = MessageType.NONE,
		on_close: CloseFun = lambda: None
	):
		content: list[Component] = []
		if isinstance(message, Component):
			self.message = message
		else:
			self.message = Label(message)
		self.message.add_class("dialog-message-text")
		icon = page.get_theme().get_dialog_icon(type)
		if icon is not None:
			icon_label = Label(icon)
			icon_label.add_class("dialog-icon")
			content.append(HGroup([
				icon_label,
				self.message
			]))
		else:
			content.append(self.message)
		buttons = HGroup([
			Spring(hexpand=True),
			Button("Ok", on_click=self.close)
		])
		buttons.add_class("dialog-buttons")
		content.append(buttons)
		Base.__init__(self, page, VGroup(content), title=title)
		if type is not None:
			self.add_class(type.as_css())
		self.on_close = on_close
		self.add_class("dialog-message")

	def close(self) -> None:
		self.hide()
		self.on_close()


class About(Base):
	"""Dialog displaying information about the application."""

	def __init__(self,
		page: Page,
		comment: Text|Component|None = None,
		contribs: list[Contrib] = []
	):
		"""Build a dialog.

			comments: may be any string or displayable.
			contribs: list of contributions as triples (icon, name, URL).
		"""
		app = page.app
		all: list[Component] = []
		if comment is None:
			self.comment: Component|None = None
		elif isinstance(comment, Component):
			self.comment = comment
		else:
			self.comment = Label(comment)
		self.contribs = contribs

		# prepare the icon if any
		if app.icon is not None:
			label = Label(AssetImage(app.icon, width=96))
			label.add_class("dialog-about-icon")
			all.append(label)

		# prepare the text
		text: list[Component] = []
		title = app.name
		if app.version is not None:
			title = f"{title} V{app.version}"
		if app.description is not None:
			text.append(Plain(app.description, in_tag="p"))
		if app.authors:
			authors: list[str] = []
			for author in app.authors:
				if not author.links:
					authors.append(author.given_name)
				else:
					authors.append(f'<a href="{author.links[0][1]}"/>{author.given_name}</a>')
			authors_text = ', '.join(authors)
			text.append(Label(html(f'<b>Authors:</b> {authors_text}')))
		if app.website is not None:
			text.append(Plain(f'<a href="{app.website}">{app.website}</a>', in_tag="p"))
		if app.license is not None:
			text.append(Plain(f"<b>License:</b> {app.license}", in_tag="p"))
		if app.copyright is not None:
			text.append(Plain(f"<i>{app.copyright}</i>", in_tag="center"))
		if self.comment is not None:
			text.append(self.comment)
			self.comment.add_class("about-comment")
		if self.contribs:
			text.append(Label("Powered by:"))
			for (icon, name, url) in self.contribs:
				text.append(Label(
					with_icon(icon,
						definition(
							make_text(name),
							html(f'<a href="{url}">{url}</a>')))))

		text_comp = VGroup(text)
		text_comp.add_class("dialog-text")
		all.append(text_comp)

		# prepare buttons
		buttons = HGroup([
			Spring(hexpand=True),
			Button("Ok", on_click=self.hide)
		], align=Align.CENTER)
		buttons.add_class("dialog-buttons")
		all.append(buttons)

		# build the dialog
		Base.__init__(self, page, VGroup(all), title=title)
		self.add_class("dialog-about")


