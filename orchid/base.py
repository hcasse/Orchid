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

"""Orchid base classes and definitions.

The following globals are available:
* CLOSE_TIMEOUT: time-out waiting for closing from the remote page
	when closing is issued by the server.
* CLOSE_DELAY: delay before closing when close operation is issued by the
	remote page to support reload case (closure immediatelly followed
	by a GET).
"""

import html
import importlib
import io
import os.path
import time
from time import sleep
import traceback
from typing import Callable, Any, ClassVar
import uuid

from orchid import server
from orchid.util import Buffer, Subject, Context, Out, Interface, Message, \
	Config, People, IconType, MessageType

CLOSE_TIMEOUT = 0.250
CLOSE_DELAY = 2

type SizeFun = Callable[[int, int], None]
type Handler = server.Handler
type ActionFun = Callable[[Interface], None]

class Key:
	ALT = 0x01
	CONTROL = 0x02
	META = 0x04
	SHIFT = 0x08

	ENTER = "Enter"
	TAB = "Tab"
	SPACE = " "
	ARROW_DOWN = "ArrowDown"
	ARROW_LEFT = "ArrowLeft"
	ARROW_RIGHT = "ArrowRight"
	ARROW_UP = "ArrowUp"
	END = "End"
	HOME = "Home"
	PAGE_DOWN = "PageDown"
	PAGE_UP = "PageUp"
	BACK_SPACE = "BackSpace"
	CLEAR = "Clear"
	COPY = "Copy"
	CUT = "Cut"
	DELETE = "Delete"
	INSERT = "Insert"
	PASTE = "Paste"
	REDO = "Redo"
	UNDO = "Undo"
	ESCAPE = "Escape"

	F1 = "F1"
	F2 = "F2"
	F3 = "F3"
	F4 = "F4"
	F5 = "F5"
	F6 = "F6"
	F7 = "F7"
	F8 = "F8"
	F9 = "F9"
	F10 = "F10"
	F11 = "F11"
	F12 = "F12"

	def __init__(self, key: str, action: ActionFun, mask: int = 0):
		"""Build a key combination that can trigger an action. The action
		may be a callable or mind.AbstractAction that is only called
		if it is enabled. The key is one of constant Key.XXX.

		mask must be en ORed combination of Key.ALT, Key.CONTROL, Key.META
		and Key.SHIFT."""

		self.key = key
		self.action = action
		self.mask = mask

	def trigger(self, component: "Component") -> None:
		"""Called to trigger the action associarted with the key."""
		self.action(component.get_interface())


class Model:
	"""Represents a model of component and is used to manage its
	resources. The parameters are:
	* style -- CSS code to insert in the HTML header.
	* script -- JS code to insert in the HTML header.
	* style_paths -- CSS paths to link with.
	* script_paths -- JS  paths to link with.
	* before_main -- function taking out as parameter called before main
		component generation.
	* after_main -- function taking out as parameter called before main
		component generation.

	Style and script paths are retrieved (when relative) from the `dirs` list
	passed in the configuration.
	"""
	NULL: "Model"

	def __init__(self,
		name: str|None = None,
		parent: "Model|None" = None,
		style: str = "",
		script: str = "",
		style_paths: list[str] = [],
		script_paths: list[str] = []
	):
		self.name = name
		self.parent = parent
		self.style = style
		self.script = script
		self.style_paths = style_paths
		self.script_paths = script_paths
		assert self.script_paths is not None

	def get_parent(self) -> "Model|None":
		return self.parent

	def gen_style(self, out: Out) -> None:
		"""Called to generate the style part."""
		out.write(self.style)

	def gen_script(self, out: Out) -> None:
		"""Called to generate the script part."""
		out.write(self.script)

	def get_style_paths(self) -> list[str]:
		"""Return a list of style path to embed."""
		return self.style_paths

	def get_script_paths(self) -> list[str]:
		"""Return a list of script paths to embed."""
		return self.script_paths

	def __repr__(self) -> str:
		if self.name is not None:
			return self.name
		else:
			return str(self.__class__)

Model.NULL = Model()

class Receiver:
	"""Class implemented by objects supporting messages from HTTP client."""

	def get_id(self) -> str:
		"""Get the identifier of the receiver."""
		return ""

	def receive(self, msg: Message, handler: Handler) -> None:
		"""Called to process the provided message."""
		pass


class Displayable:
	"""Defines an object that may be displayed in the UI but is not
	interactive. It may be finalized and generated."""
	NULL: ClassVar["Displayable"]

	def finalize(self, page: "Page"):
		"""Called before the generation in order to link with the page
		and possibly ask for resources."""
		pass

	def gen(self, out: Out) -> None:
		"""Called  to generate the HTML content corresponding to the
		displayable on the given output (supporting only write() method).
		The default implementation does nothing."""
		pass

Displayable.NULL = Displayable()


class AbstractImage(Displayable):
	"""Base class to represent an image (according different sources:
	file to download, standard icon, etc)."""
	NULL_IMAGE: "AbstractImage"

	def __init__(self, model: Model):
		self.model = model

	def gen(self, out: Out) -> None:
		"""Generate the code for the image."""
		pass

	def gen_in_context(self, out: Out, context: Context) -> None:
		"""Generate the image in the given context.
		Default implementation call gen()."""
		self.gen(out)

	def finalize(self, page: "Page") -> None:
		page.add_model(self.model)

AbstractImage.NULL_IMAGE = AbstractImage(Model.NULL)


class AbstractComponent(Displayable, Subject):
	"""Base class allowing to generate HTML with attributes, classes
	style and content and an identifier that may be customized."""
	type Content = "AbstractComponent|list[AbstractComponent]|str"
	COMPONENT_ID = 1

	def __init__(self) -> None:
		Subject.__init__(self)
		self.id = f"orc{AbstractComponent.COMPONENT_ID}"
		AbstractComponent.COMPONENT_ID += 1
		self.classes: list[str] = []
		self.style: dict[str, str] = {}
		self.attrs: dict[str, str|None] = {}
		self.parent: "AbstractComponent|None" = None
		self.page: "Page|None" = None
		self.shown: bool = False
		self.keys: list[Key] = []

	def get_size(self, fun: SizeFun, id: str = "") -> None:
		"""Get size in asynchronous way. fun is called with (width, height)
		as soon as size is obtained. If id is "", get size of the component.
		Else get size from the XML lement with provided id."""
		if not id:
			id = self.get_id()
		assert self.page is not None
		self.page.get_size(fun, id)

	def key(self, key: str, action: ActionFun, mask: int = 0):
		"""Add a key to the component. action may a mind.Action or a function
		taking no argument. mask is a combination Key.XXX enumeration values.
		Returns the object itself that makes usable in component construction."""
		self.keys.append(Key(key, action, mask))
		if self.online():
			self.make_keys()
		return self

	def get_page(self) -> "Page|None":
		"""Get the page containing the component."""
		return self.page

	def online(self) -> bool:
		"""Test if the current page is online.
		Must be implemented by each extension class."""
		return self.page is not None and self.page.online()

	def get_interface(self) -> Interface:
		"""Get the interface to communicate with user."""
		if self.parent is None:
			return Interface.STD
		else:
			return self.parent.get_interface()

	def set_interface(self, interface: Interface) -> None:
		"""Define the interface for the current component. Usually go up in theme
		component hierarchy to find a context supporting it (ultimately the page)."""
		if self.parent is not None:
			self.parent.set_interface(interface)

	def send(self, msg: Message) -> None:
		"""Send a message to the UI. Returns the sent message.
		Must be implemented by each extension class."""
		pass

	def receive(self, msg: Message, handler: Handler) -> None:
		"""Called to process a message on the current component.
		Default implementation displays an error."""
		handler.log_error(f"unknown message: {msg}")

	def get_id(self) -> str:
		"""Return the identifier of the current element."""
		return self.id

	def make_attr(self, val: str) -> str:
		"""Prepare a string to be displayed as an attribute."""
		return html.escape(str(val), quote=True)

	def gen_attr(self, out: Out, att: str, val: Any = None):
		"""Generate an attribute on the given output."""
		if val is None:
			out.write(f' {att}')
		else:
			out.write(f' {att}="{html.escape(str(val), quote=True)}"')

	def gen_attrs(self, out: Out) -> None:
		"""Generate common attributes"""

		# generate keys
		if self.keys:
			self.make_keys()

		# generate attribute themselves
		out.write(f' id="{self.get_id()}"')

		# generate style
		if self.style:
			out.write(' style="')
			for (k, x) in self.style.items():
				out.write(f"{k}: {self.make_attr(x)}; ")
			out.write('"')

		# generate classes
		if self.classes:
			out.write(f' class="{" ".join(self.classes)}"')

		# generate attributes
		for (att, val) in self.attrs.items():
			if val is None:
				out.write(f" {att}")
			else:
				out.write(f" {att}=\"{self.make_attr(val)}\"")

	def make_keys(self) -> None:
		"""Generate the content of attribute to handle keys."""
		map = ",".join(f"{{mask: {k.mask}, key: '{k.key}', action: {i} }}" \
			for (i, k) in enumerate(self.keys))
		self.set_attr('onkeyup', f'ui_handle_key(this, event, [{map}]);')

	def make_msg(self, type: str, id: str|None = None, nth: int|None = None):
		"""Build a standard message."""
		if id is None:
			id = self.get_id()
		msg: Message = { "id": id, "type": type }
		if nth is not None:
			msg["nth"] = nth
		return msg

	def call(self, fun: str, args: Any = None) -> None:
		"""Send a message to call a function."""
		if args is None:
			args = {}
		self.send({"type": "call", "fun": fun, "args": args})

	def set_style(self, attr: str, val: str) -> "AbstractComponent":
		"""Send a message to set a style. Return component itself for
		chaining at compilation time."""
		self.style[attr] = val
		if self.online():
			self.send({
				"type": "set-style",
				"id": self.get_id(),
				"attr": attr,
				"val": val
			})
		return self

	def get_style(self, attr: str, default: str|None = None) -> str|None:
		"""Get a style. None if not set."""
		try:
			return self.style[attr]
		except KeyError:
			return default

	def set_attr(self, attr: str, val: str|None = None, id: str|None = None) -> "AbstractComponent":
		"""Set the value of an attribute of the current component. If on line,
		propagate the schange to the remote page. Return component itself
		for chaining at creation time."""
		if id is None:
			id = self.get_id()
			self.attrs[attr] = val
		if self.online():
			self.send({
				"type": "set-attr",
				"id": id,
				"attr": attr,
				"val": val if val is not None else ""})
		return self

	def set_attr_async(self, attr: str, val: str|None = None) -> None:
		"""Set an attribute for the current component. Do not propagate
		this modificaton to the online page.

		Useful to updte the component state according to changes from
		the remote page."""
		# TODO: maybe obsolete.
		self.attrs[attr] = val

	def get_attr(self, attr: str, default: str|None = None) -> str|None:
		"""Get the value of an attribute. Return default if the attribute is
		not defined (default to None)."""
		try:
			return self.attrs[attr]
		except KeyError:
			return default

	def remove_attr(self, attr: str, id: str|None = None) -> None:
		"""Remove an attribute of the current component. If on line, propagate
		the modification to the remote page."""
		try:
			if id is None:
				id = self.get_id()
				del self.attrs[attr]
			if self.online():
				self.send({"type": "remove-attr", "id": id, "attr": attr})
		except KeyError:
			pass

	def remove_attr_async(self, attr: str) -> None:
		"""Remove an attribute of the current component. No propagation is
		performed to the remote page."""
		# TODO: maybe obsolete
		try:
			del self.attrs[attr]
			if self.online():
				self.send({"type": "remove-attr", "id": self.get_id(), "attr": attr})
		except KeyError:
			pass

	def append_content(self, content: Content, id: str|None = None) -> None:
		"""Append content to the current element. Content may be text or
		a component (that will be generated in this case)."""
		if id is None:
			id = self.get_id()
		msg = { "type": "append", "id": self.get_id() }
		self.send(msg)
		msg['content'] = self.gen_as_text(content)

	def set_content(self, content: Content, id: str|None = None) -> None:
		"""Change the content of an element. Content may be string or component."""
		if id is None:
			id = self.get_id()
		msg = { "type": "set-content", "id": id }
		self.send(msg)
		msg['content'] = self.gen_as_text(content)

	def insert_content(self, content: Content, pos: int, id: str|None = None) -> None:
		"""Insert the given content into the current element at the
		given position. Content may be text or a component."""
		if id is None:
			id = self.get_id()
		msg = {
			"type": "insert",
			"id": id,
			"pos": pos
		}
		self.send(msg)
		msg['content'] = self.gen_as_text(content)

	def clear_content(self) -> None:
		"""Clear the content of the component."""
		self.send({ "type": "clear", "id": self.get_id()})

	def remove_content(self, pos: int, id: str|None = None) -> None:
		"""Remove a child at given index from the current component."""
		if id is None:
			id = self.get_id()
		self.send({
			"type": "remove",
			"id": id,
			"pos": pos
		})

	def gen_as_text(self, content: Content) -> str:
		"""Generate the given component as a text."""
		if isinstance(content, str):
			return content
		else:
			buf = Buffer()
			if isinstance(content, list):
				for comp in content:
					comp.gen(buf)
			else:
				content.gen(buf)
		return str(buf)

	def add_class(self, cls: str, id: str|None = None, nth: int = -1) -> "AbstractComponent":
		"""Add a class of the component. Return itself for chaining at
		creation time."""
		if id is None:
			if cls in self.classes:
				return self
			id = self.get_id()
			self.classes.append(cls)
		if self.online():
			self.send({"type": "add-class", "id": id, "nth": nth, "class": cls})
		return self

	def has_class(self, cls: str) -> bool:
		"""Test if the class is already set."""
		return cls in self.classes

	def remove_class(self, cls, id=None, nth=-1):
		"""Remove a class of the component."""
		if id is None:
			if cls not in self.classes:
				return
			id = self.get_id()
			self.classes.remove(cls)
		if self.online():
			self.send({"type": "remove-class", "id": id, "nth": nth, "class": cls})

	# deprecated?
	def set_top_class(self, cls: str) -> None:
		"""Customize the component as a top component with the given class. The
		default implementation applies the style to the page."""
		page = self.get_page()
		assert page is not None
		page.add_class(cls)

	def get_config(self, key: str, default: Any|None = None) -> Any|None:
		"""Get the global configuration or the configuration matching the key."""
		if self.parent is None:
			return default
		else:
			return self.parent.get_config(key, default)

	def __str__(self) -> str:
		try:
			return f"<component {self.get_id()}:{self.__class__}>"
		except AttributeError:
			return "<page>"

	def is_enabled(self) -> bool:
		"""Test if the component is enabled. Default implementation returns True."""
		return True

	def enable(self) -> None:
		"""Called to enable the component. Default implementation does nothing."""
		pass

	def disable(self) -> None:
		"""Called to disable the component. Default implementation does nothing."""
		pass

	def set_enabled(self, enabled: bool) -> None:
		"""Enable/disable according to the enabled parameter."""
		if enabled:
			self.enable()
		else:
			self.disable()

	def grab_focus(self, **args) -> None:
		"""Grab focus on this component."""
		self.send(self.make_msg("grab-focus", **args))

	def find_next_focus(self,
		component: "AbstractComponent|None" = None
	) -> "AbstractComponent|None":
		"""Lookup for focus following the passed component (if any) or for the
		current component. Returns the next component for focus or None
		(default implementation)."""
		return None

	def next_focus(self) -> None:
		"""Pass focus to the next componen (if any). Default implementation
		asks parent for next component."""
		if self.parent is not None:
			next = self.parent.find_next_focus(self)
			if next is not None:
				next.grab_focus()

	def get_context(self) -> Context:
		"""Get the context of the page. One of Context.XXX enumeration value."""
		return Context.NONE


class Component(AbstractComponent, Receiver):
	"""Component to build a user-interface. A component may be displayed
	but is also interactive requiring to have a link with the page."""

	def __init__(self, model: Model):
		AbstractComponent.__init__(self)
		self.model = model
		self.weight: None|tuple[int, int] = None
		self.shown = False

	def release(self) -> None:
		"""Called to inform the component that it is no more used.
		Default implementation does nothing."""
		pass

	def get_model(self) -> Model:
		"""Get the model of the component."""
		return self.model

	def get_id(self) -> str:
		"""Get the unique identifier (string) of the component in the page."""
		return self.id

	def get_children(self) -> "list[Component]":
		return []

	def send(self, msg: Message) -> None:
		"""Send a message to the UI."""
		assert self.page is not None
		self.page.messages.append(msg)

	# !!CHECK!! check usage! Seems deprecated.
	def send_classes(self, classes: list[str], id: str|None = None) -> None:
		"""Set the classes of a component."""
		if id is None:
			id = self.id
		self.send({"type": "set-class", "id": id, "classes": " ".join(classes)})

	def expands_horizontal(self) -> bool:
		"""Return true to support horizontal expansion."""
		return False

	def expands_vertical(self) -> bool:
		"""Return true to support vertical expansion."""
		return False

	def get_weight(self) -> tuple[int, int]:
		"""Get the weight of the component. This may be used for assigning
		space in collection of component like HGroup or VGroup.

		A simple way to assign weight is to use the component attribute weight.

		Returns a pair (horizontal weight, vertical weight)."""
		if self.weight is None:
			self.weight = (0, 0)
		elif isinstance(self.weight, int):
			self.weight = (self.weight, self.weight)
		return self.weight

	def set_weight(self, weight: tuple[int, int]|int) -> "Component":
		"""Change the weight of the component. Only used at build time.
		Weight may be an integer or a pair (x weight, y weight).
		Return self and so can be chained."""
		if isinstance(weight, int):
			weight = (weight, weight)
		self.weight = weight
		return self

	def finalize(self, page: "Page") -> None:
		"""Called to let component declare additional resources when
		added to a page."""
		page.on_add(self)
		page.register_receiver(self)

	def on_show(self) -> None:
		"""Called when the component is shown. The default implementation does nothing."""
		self.shown = True

	def on_hide(self) -> None:
		"""Called when the component is hidden."""
		self.shown = False

	def show(self) -> None:
		"""Show the current item and return itself."""
		if not self.shown:
			self.on_show()
			self.remove_class("hidden")

	def hide(self) -> None:
		"""Hide the current item and return itself."""
		if self.shown:
			self.on_hide()
			self.add_class("hidden")

	def is_shown(self) -> bool:
		"""Test if the current component is shown."""
		return self.shown

	def receive(self, msg: Message, handler: Handler) -> None:
		if msg["action"] == "key":
			self.keys[msg["idx"]].trigger(self)
		else:
			AbstractComponent.receive(self, msg, handler)


class ParentComponent(Component):
	"""Interface implemented by any component containing other
	components. All components are contained in a parent
	component."""

	def __init__(self, model: Model):
		Component.__init__(self, model)

	def remap_child(self, child: list[Component]):
		"""Function to call to signal that mapping properties of a child
		changed. Default implementation does nothing."""
		pass

	def show_last(self) -> None:
		"""If the current element is a container, show its last item.
		Default implementation does nothing."""
		pass

	def show_child(self, child: Component) -> None:
		"""If the current element is a container, ensure that the child is visible.
		Default implementation does nothing."""
		pass


class PageObserver:
	"""Observer of events of a page."""

	def on_open(self, page: "Page") -> None:
		"""Called when the page is opened."""
		pass

	def on_receive(self, page: "Page", msg: Message) -> None:
		"""Called when the page receive a message.
		Return True to stop propagation."""
		pass

	def on_close(self, page: "Page") -> None:
		"""Called when the page is closed."""
		pass


class Page(AbstractComponent):
	"""Implements a page ready to be displayed."""

	class SizeMan:
		"""Management of asynchronous to get sizes."""

		def __init__(self, page: "Page", id: str):
			assert isinstance(id, str)
			self.page = page
			self.id = id
			self.width = -1
			self.height = -1
			self.pending: list[SizeFun] = []

		def get_size(self, fun: SizeFun) -> None:
			if self.width >= 0:
				fun(self.width, self.height)
			elif self.pending:
				self.pending.append(fun)
			else:
				self.pending = [fun]
				self.page.send({"type": "call", "fun": "ui_size", "args": self.id})

		def solve(self, width: int, height: int) -> None:
			self.width = width
			self.height = height
			for fun in self.pending:
				fun(width, height)
			self.pending = []

	def __init__(self,
		main = None,
		parent = None,
		app = None,
		title = None,
		style = "default.css",
		theme = "basic",
		interface=Interface.STD
	) -> None:
		"""Build a new page.

		Parameters:
		* app -- current application.
		* main -- main component to be displayed.
		* parent -- (deprecated).
		* style -- path to default CSS.
		* theme -- theme to use.
		* title -- title of the page.
		"""
		AbstractComponent.__init__(self)
		self.messages: list[Message] = []
		self.is_online = False
		self.parent = parent
		self.app = app
		self.title = title
		self.session: Session|None = None
		self.main: Component|None = None
		self.base_style = style
		self.timeout_thread = None
		self.hidden: list[Component] = []
		self.interface = interface
		self.manager: server.Manager|None = None
		self.style_paths: list[str] = []
		self.focus_id = None
		#self.set_attr("onbeforeunload", "ui_close();")
		#self.set_attr("onload", 'ui_hi();')
		self.set_attr("onfocusin", "ui_on_focus(event);")
		self.set_attr("onresize", "ui_resize();")
		self.deferred_scripts: list[str] = []
		self.uuid = str(uuid.uuid4())
		self.size_map: dict[str, "Page.SizeMan"] = {}
		self.receiver_map: dict[str, Receiver] = {}

		# set up manage functions
		def set_focus(msg: Message) -> None:
			self.focus_id = msg["target"]
		def resize(msg: Message) -> None:
			self.size_map = { }
		def close(msg: Message) -> None:
			assert self.session is not None
			self.session.schedule(CLOSE_DELAY, self._delayed_close)
		self.manage_map: dict[str, Callable[[Message], None]] = {
			"close": close,
			"focus": set_focus,
			"hi": lambda msg: None,
			"resize": resize,
			"size": lambda msg: self.size_map[msg["target"]].solve(msg["width"], msg["height"])
		}

		# prepare the theme
		if isinstance(theme, str):
			m = importlib.import_module(f"orchid.themes.{theme}")
			theme = m.get()
		self.theme = theme

		# install main component
		if main is not None:
			self.set_main(main)
		else:
			self.models: dict[Model, int] = {}
			self.components: dict[str, Component] = {}
		self.add_model(theme)

	def register_receiver(self, receiver: Receiver) -> None:
		"""Register a new receiver."""
		self.receiver_map[receiver.get_id()] = receiver

	def unregister_receiver(self, receiver: Receiver) -> None:
		"""Register a new receiver."""
		del self.receiver_map[receiver.get_id()]

	def get_size(self, fun: SizeFun, id: str = "") -> None:
		"""In asynchronous way, ask for size of the component with provided ID.
		As soon as size is available, fun(width, height) is called."""
		assert isinstance(id, str)
		try:
			man = self.size_map[id]
		except KeyError:
			man = self.SizeMan(self, id)
			self.size_map[id] = man
		man.get_size(fun)

	def get_uuid(self) -> str:
		"""Get unique identifier for the page."""
		return self.uuid

	def get_focus(self) -> None|AbstractComponent:
		"""Get the element that gets the focus. None if no one has the focus."""
		if self.focus_id is None:
			return None
		try:
			return self.components[self.focus_id]
		except KeyError:
			try:
				i = self.focus_id.index('-')
				self.focus_id = self.focus_id[:i]
				return self.components[self.focus_id]
			except (ValueError, KeyError):
				return None

	def find_next_focus(self, component: AbstractComponent|None = None) -> AbstractComponent|None:
		assert self.main is not None
		return self.main.find_next_focus()

	def next_focus(self) -> None:
		"""Pass focus to next element."""
		assert self.main is not None
		current = self.get_focus()
		if current is None:
			self.main.next_focus()
		else:
			current.next_focus()

	def get_theme(self) -> "Theme":
		"""Get the current theme of the page."""
		return self.theme

	def get_interface(self) -> Interface:
		return self.interface

	def set_interface(self, interface: Interface) -> None:
		self.interface = interface

	def online(self) -> bool:
		"""Test if the current page is online.
		Must be implemented by each extension class."""
		return self.is_online

	def get_session(self) -> "Session":
		"""Get the current session."""
		print("DEBUG: get_session!")
		assert self.session is not None
		return self.session

	def get_application(self) -> "Application":
		"""Get the application containing the page."""
		assert self.session is not None
		return self.session.get_application()

	def get_config(self, key: str, default: Any = None) -> Any:
		"""Get the global configuration as passed to the run()
		server command or an item from the global configuration."""
		return self.app.get_config(key, default)

	def add_style_path(self, path: str) -> "Page":
		"""Add a style path to the generated model."""
		self.style_paths.append(path)
		return self

	def add_model(self, model: Model) -> "Page":
		"""Add a model to the page."""
		m: Model|None = model
		while m is not None:
			try:
				self.models[m] += 1
				break
			except KeyError:
				self.models[m] = 1
				if self.online():
					self.download_model(model)
				m = m.get_parent()
		return self

	def download_model(self, model: Model) -> None:
		"""Update a remote page with the model of a new added component."""
		script = Buffer()
		model.gen_script(script)
		style = Buffer()
		model.gen_style(style)
		self.send({
			"type": "model",
			"script": str(script),
			"style": str(style),
			"script_paths": model.get_script_paths(),
			"style_paths": model.get_style_paths()
		})

	def on_add(self, comp: Component) -> None:
		"""Called each time a component is added."""
		comp.page = self
		self.components[comp.get_id()] = comp
		self.add_model(comp.get_model())

	def add_hidden(self, comp: Component) -> None:
		"""Add an hidden component (typically dialog or popup)."""
		self.hidden.append(comp)
		comp.parent = self
		comp.finalize(self)
		if self.online():
			self.append_content(comp)

	def set_main(self, main: Component) -> "Page":
		"""Set the main component."""

		# clean old main
		if self.main is not None:
			self.main.release()
			self.main.parent = None

		# install new main
		self.main = main
		main.parent = self

		# finalize installation
		self.components = {}
		self.receiver_map = {}
		self.models = {}
		main.finalize(self)

		# set additional style
		main.set_style("flex", "1")
		main.set_top_class("top-content")
		return self

	def get_context(self) -> Context:
		return Context.MAIN

	def on_remove(self, comp: Component) -> None:
		"""Called each time a component is removed."""
		m = comp.get_model()
		self.models[m] -= 1
		if self.models[m] == 0:
			del self.models[m]

	def gen_style(self, out: Out) -> None:
		"""Generate the style part."""
		for m in self.models:
			m.gen_style(out)

	def gen_script(self, out: Out) -> None:
		"""Generate the script part."""
		out.write(f"var ui_page=\"{self.get_id()}\";\n")
		for m in self.models:
			m.gen_script(out)

	def gen_content(self, out: Out) -> None:
		"""Generate the content."""
		assert self.main is not None
		self.main.gen(out)
		for comp in self.hidden:
			comp.gen(out)
		self.is_online = True

	def receive_messages(self, msg: list[Message], handler: Handler) -> list[Message]:
		"""Called to receive messages and answer. The answer is a
		possibly list of back messages."""

		# manage session
		if self.session is not None:
			self.session.update()

		# manage messages
		for m in msg:
			id = m["id"]
			if id == "0":
				self.manage(m, handler)
			else:
				try:
					comp = self.receiver_map[id]
				except KeyError:
					handler.log_error(f"unknown component in {m}")
					comp = None
				if comp is not None:
					comp.receive(m, handler)

		# manage answers
		res = self.messages
		self.messages = []
		return res

	def close(self) -> None:
		"""Called to close the page."""
		self.send({"type": "quit"})
		assert self.session is not None
		self.session.schedule(CLOSE_TIMEOUT, self.close_timeout)

	def close_timeout(self) -> None:
		"""Manage timeout in case the browser does not answer the quit command."""
		sleep(CLOSE_TIMEOUT)
		print("Close timeout!")
		self.on_close()

	def on_close(self) -> None:
		"""Called when a closure message is received from the client."""
		for obs in self.filter_observers(PageObserver):
			obs.on_close(self)
		assert self.session is not None
		self.session.remove_page(self)
		# seems deprecated
		#if self.parent is not None:
		#	self.parent.on_close()

	def on_hide(self) -> None:
		if self.main is not None:
			self.main.on_hide()

	def on_show(self) -> None:
		if self.main is not None:
			self.main.on_show()

	def manage(self, msg: Message, handler: Handler) -> None:
		"""Manage window messages."""

		# observers turn
		for obs in self.filter_observers(PageObserver):
			if obs.on_receive(self, msg):
				return

		# default actions
		action = msg["action"]
		try:
			fun = self.manage_map[action]
		except KeyError:
			handler.log_error(f"unknown action: {action}")
			return
		fun(msg)

	def _delayed_close(self) -> None:
		"""Called to manage a delayed to support reload."""
		assert self.session is not None
		now = time.time()
		if now - self.session.last > CLOSE_DELAY:
			self.on_close()

	def gen_script_paths(self, out: Out) -> None:
		"""Called to generate linked scripts."""
		ss = ["orchid.js"]
		for m in self.models:
			for s in m.get_script_paths():
				if s not in ss:
					ss.append(s)
		for s in ss:
			out.write(f'<script src="{s}"></script>\n')

	def gen_style_paths(self, out: Out) -> None:
		"""Called to generate linked CSS."""
		ss = [self.base_style]
		for m in self.models:
			for s in m.get_style_paths():
				if s not in ss:
					ss.append(s)
		if self.app is not None:
			ss = ss + self.app.style_paths
		for s in ss:
			out.write(f'<link rel="stylesheet" href="{s}"/>\n')

	def open(self, page: "Page") -> None:
		"""Change page to the given page."""
		assert self.session is not None
		self.session.add_page(page)
		self.messages.append({
			"type": "call",
			"fun": "ui_open",
			"args": f"/_/{page.get_id()}"
		})

	def gen_title(self, out: Out) -> None:
		if self.title is not None:
			text = self.title
		elif self.app is not None:
			text = self.app.name
		else:
			text = "No Title"
		out.write(text)

	def send(self, msg: Message) -> None:
		"""Send a message to the UI."""
		self.messages.append(msg)

	def defer_script(self, script: str) -> None:
		"""Add a script to the end of the page."""
		self.deferred_scripts.append(script)

	def gen(self, out: Out) -> None:
		assert self.session is not None
		self.session.update()
		self.deferred_scripts = []
		for obs in self.filter_observers(PageObserver):
			obs.on_open(self)
		if self.main is not None:
			self.main.on_show()
		out.write("""
<!DOCTYPE html>
<html lang="en">
<head>
	<meta charset="utf-8"/>
	<title>""")
		self.gen_title(out)
		out.write("</title>\n")
		self.gen_style_paths(out)
		out.write("\t<style>\n")
		self.gen_style(out)
		out.write("\t</style>\n")
		self.gen_script_paths(out)
		out.write("\t<script>\n")
		self.gen_script(out)
		out.write("\t</script>\n")
		out.write("</head>\n")
		out.write('<body ')
		self.gen_attrs(out)
		out.write(">\n")
		self.gen_content(out)
		#out.write('<script>console.log("end of body!");</script>')
		out.write("<script>")
		for script in self.deferred_scripts:
			out.write(script + "\n")
		out.write(f"""
document.cookie = "orchid={self.get_uuid()}";
window.addEventListener("beforeunload", (event) =>  {{ ui_close(); }});
ui_hi();
""")

		out.write("</script>")
		out.write('</body>')
		out.write('</html>')

	def publish_text_file(self, url: str, text: str, mime: str|None = None) -> None:
		"""Publish an URL returning the given text
		(for big GET operation)."""
		self.get_application().publish_text_file(url, text, mime)

	def publish_file(self, url: str, path: str, mime: str|None = None) -> None:
		"""Publish an URL returning the content of the file
		corresponding to the path. If url is None, one is built
		and returned."""
		return self.get_application().publish_file(url, path, mime)

	def publish(self, url: str, provider: server.Provider) -> None:
		"""Publish an URL with a custom provider."""
		self.get_application().publish(url, provider)

	def set_direct_attr(self, id: str, att: str, val: str) -> None:
		"""Set the attribute of an element identified with id.
		Works only online."""
		if self.online():
			self.send({
				"type": "set-attr",
				"id": id,
				"attr": att,
				"val": val})

	def remove_direct_attr(self, id: str, att: str) -> None:
		"""Remove an attribute of an arbitrary object."""
		if self.online():
			self.send({
				"type": "remove-attr",
				"id": id,
				"attr": att
			})

	def open_url(self, url: str, target: str = "_self") -> None:
		"""Open the URL in the given target. Target may be classic target in
		HTML <a> tags."""
		if self.online():
			self.send({ "type": "open", "url": url, "target": target })


class PageProvider(server.PageProvider, Out):
	"""Provider generating an HTML page."""

	def __init__(self, page: Page):
		server.PageProvider.__init__(self, page.get_id(), page.get_uuid())
		self.page = page
		self.out: io.BufferedIOBase = io.BufferedIOBase()

	def gen(self, out: io.BufferedIOBase):
		self.out = out
		self.page.gen(self)

	def write(self, text):
		self.out.write(text.encode('utf-8'))

	def receive(self, messages: list[Message], handler: server.Handler) -> list[Message]:
		"""Called to handle messages."""
		return self.page.receive_messages(messages, handler)

	def get_session(self) -> None|server.Session:
		return self.page.get_session()


class Session(server.Session):
	"""Represent a sessuib to a specific client. It allows to
	detect when a connection is completed and its resources have to
	be released. It may be used by application page to store
	sesison information. Accessible by Page.get_session() function."""

	COUNT = 0
	FREE: list[int] = []

	def __init__(self, app: "Application", man: server.Manager):
		self.app = app
		self.man = man
		self.pages: dict[Page, server.PageProvider] = {}
		man.add_session(self)
		self.timeout_task = None

		# generate session number
		if Session.FREE:
			self.number = Session.FREE.pop()
		else:
			self.number = Session.COUNT
			Session.COUNT += 1

		# timeout management
		self.creation = time.time()
		self.last = self.creation
		self.timeout = man.config['session_timeout']
		if self.timeout:
			self.timeout_task = man.schedule(self.timeout, self.check_timeout)

	def first(self) -> Page:
		"""Get the first page of the session."""
		return self.app.first()

	def schedule(self, delay: float, fun: server.DelayFun) -> None:
		"""Schedule to call fun in delay seconds."""
		self.man.schedule(delay, fun)

	def get_number(self) -> int:
		"""Get the session number."""
		return self.number

	def get_creation_time(self) -> float:
		"""Get the creation of session (in s from the OS)."""
		return self.creation

	def get_last_access(self) -> float:
		"""Get the last access date (in s from the OS)."""
		return self.last

	def add_page(self, page: Page) -> None:
		assert page is not None
		"""Record a page to belong to the session."""
		prov = PageProvider(page)
		self.pages[page] = prov
		page.session = self
		self.man.add_page(prov)
		page.manager = self.man

	def remove_page(self, page: Page) -> None:
		"""Remove a page from the session. If there is no more page in the session, it is cleaned."""
		prov = self.pages[page]
		self.man.remove_page(prov)
		del self.pages[page]
		if not self.pages:
			self.release()

	def update(self) -> None:
		"""Called each time there is an access to a page of the session."""
		self.last = time.time()

	def check(self) -> None:
		"""Called to check if the session is expired."""
		t = time.time()
		if t - self.last > self.timeout:
			self.release()

	def release(self) -> None:
		"""Called to relase the resources of the session
		(basically pages)."""
		if self.timeout_task is not None:
			self.timeout_task.cancel()
		if self.number == Session.COUNT - 1:
			Session.COUNT -= 1
		else:
			Session.FREE.append(self.number)
		for prov in self.pages.values():
			self.man.remove_page(prov)
		self.man.remove_session(self)

	def get_application(self) -> "Application":
		"""Get the application owning the session."""
		return self.app

	def get_index(self) -> Page:
		"""Get the index page for this session."""
		page = self.first()
		assert page is not None
		self.add_page(page)
		return page

	def publish_text_file(self, url: str, text: str, mime: str|None = None) -> None:
		"""Publish an URL returning the given text
		(for big GET operation)."""
		self.app.publish_text_file(url, text, mime)

	def publish_file(self, url: str, path: str, mime: str|None = None):
		"""Publish an URL returning the content of the file
		corresponding to the path. If url is None, one is built
		and returned and display crash page."""
		return self.app.publish_file(url, path, mime)

	def publish(self, url: str, provider: server.Provider) -> None:
		"""Publish an URL with a custom provider."""
		self.app.publish(url, provider)

	def on_crash(self, page: server.PageProvider, exn) -> str:
		"""Called when the application crashes. Defaut just display the exception.
		May return None or an URL for the page displaying the error."""
		traceback.print_exc()
		return ""

	def check_timeout(self) -> None:
		"""Check for timeouted sess`ion."""
		if self.creation is not None:
			now = time.time()
			if now - self.last >= self.timeout:
				self.release()
			else:
				self.timeout_task = self.man.schedule(
						self.timeout - (now - self.last),
						self.check_timeout
					)

type Authors = "str|list[str]|list[People]|None"

class Application:
	"""Class representing the application and specially provides the initial page."""

	def __init__(self,
		name: str,
		version = "",
		authors: Authors = None,
		license = "",
		copyright = "",
		description = "",
		website = "",
		icon = None,
		style_paths: list[str] = [],
		theme = "basic",
		first: type[Page] = Page,
		session: type[Session]|None = None
	):
		"""Build an applications. Parameters encompasses:
		* version (as a string)
		* authors (as a string or a list of People)
		* licence (as a string)
		* description (as a string)
		* website (URL)
		* icon (path to icon file)
		* style_paths (list of paths to find .css files)
		* theme (theme to use for the applications pages)
		* first (function called with application as paramter to
			build the first page, typically class of main page)
		* session (constructor of session taking application, manager as parameter)
		"""

		# parse authors
		self.authors: "list[People]" = []
		if authors is not None:
			if not isinstance(authors, list):
				authors = [authors]
		if isinstance(authors, list):
			self.authors = []
			for author in authors:
				if not isinstance(author, People):
					author = People(str(author))
				self.authors.append(author)
		if style_paths is None:
			style_paths = []

		# initialize
		self.name = name
		self.version = version
		self.license = license
		self.copyright = copyright
		self.description = description
		self.website = website
		self.icon = icon
		self.style_paths = style_paths
		self.theme = theme
		self.config: Config = {}
		self.first_class = first
		if session is None:
			self.session_cons = Session
		else:
			self.session_cons = session
		self.manager: server.Manager|None = None
		self.file_map: dict[str, str] = {}

	def __str__(self) -> str:
		return f"<app {self.name}>"

	def register(self, man: server.Manager) -> server.Provider:
		"""Register the application to the manager."""

		# session builder
		def make(man: server.Manager) -> server.Provider:
			self.manager = man
			session = self.new_session(man)
			page = session.get_index()
			page.manager = man
			prov = PageProvider(page)
			man.add_page(prov)
			assert page.session is not None
			return prov

		# declare the application
		prov = server.FunProvider(make, man)
		man.add_path(f"/app/{self.name}", prov)
		return prov

	def run(self, **args):
		"""Run the server for the application.
		Parameters are passed as is to the server."""
		man = server.Manager()
		prov = self.register(man)
		man.add_path("/", prov)
		server.run(man, **args)

	def get_theme(self) -> "Theme":
		"""Get the theme of the application."""
		return self.theme

	def configure(self, config: Config) -> None:
		"""Function called to configure the application."""
		self.config = config

	def first(self) -> Page:
		"""Get the first page."""
		return self.first_class(self)

	def new_session(self, man: server.Manager) -> Session:
		"""Called to create a new session for the application.
		Default return the base class Session. This function can be
		overloaded to customize the session object."""
		return self.session_cons(self, man)

	def get_config(self, key: str, default: Any = None) -> Any:
		"""Get the configuration of the application."""
		try:
			return self.config[key]
		except KeyError:
			return default

	def make_url(self, path):
		"""Build a unique URL for the file at the passed path."""
		path = os.path.abspath(path)
		try:
			return self.file_map[path]
		except KeyError:
			base = os.path.basename(path)
			root, ext = os.path.splitext(base)[1]
			url = f"/file/{root}-{len(self.file_map)}{ext}"
			self.file_map[path] = url
			return url

	def publish_text_file(self, url, text, mime = None) -> None:
		"""Publish an URL returning the given text
		(for big GET operation)."""
		assert self.manager is not None
		self.manager.add_text_file(url, text, mime)

	def publish_file(self, url, path, mime = None) -> None:
		"""Publish an URL returning the content of the file
		corresponding to the path. An url as None requires
		a valid URL to be built."""
		if url is None:
			url = self.make_url(path)
		assert self.manager is not None
		self.manager.add_file(url, path, mime)

	def publish(self, url, provider):
		"""Publish an URL with a custom provider."""
		self.manager.add_provider(url, provider)



class Timer(Component):
	"""A timer that is able to call the trigger() function according to a time
	basis. IT may be oneshot or periodic if a periond in ms is given.
	It may also be started at application start-time if started is True."""
	MODEL = Model("timer")

	def __init__(self,
		page: Page,
		trigger: Callable[[], None],
		period: float = 0.,
		started: bool = False
	):
		Component.__init__(self, self.MODEL)
		self.trigger = trigger
		self.period = period
		self.started = started
		page.add_hidden(self)

	def gen(self, out: Out) -> None:
		if self.started and self.period != 0:
			out.write(f'<script>ui_timer_start({{id: "{self.get_id}", \
						time: {self.period}, periodic: true}});</script>')

	def start(self, time: float|None = None) -> None:
		"""Start the timer to trigger at given time or after period.
		Argument time is in ms. If not given, the period time applies."""
		if time is not None:
			periodic = False
		else:
			time = self.period
			periodic = True
		self.started = True
		self.call("ui_timer_start", {
			"id": self.get_id(),
			"time": time,
			"periodic": periodic
		})

	def stop(self) -> None:
		"""Stop the timer."""
		self.call("ui_timer_stop", {"id": self.get_id()})
		self.started = False

	def receive(self, msg: Message, handler: server.Handler) -> None:
		if msg["action"] == "trigger":
			if self.period == 0:
				self.started = False
			self.trigger()
		else:
			Component.receive(self, msg, handler)


class Plain(Component):
	"""A component displaying plain HTML. The HTML can be embedded
	in a parent tag if needed (supporting class and attribute setting)."""
	MODEL = Model("plain")

	def __init__(self, text: str, in_tag: str|None = None) -> None:
		Component.__init__(self, self.MODEL)
		self.text = text.replace("\n", "<br>")
		self.in_tag = in_tag

	def gen(self, out: Out) -> None:
		if self.in_tag is not None:
			out.write(f"<{self.in_tag}")
			self.gen_attrs(out)
			out.write(">")
		out.write(self.text)
		if self.in_tag is not None:
			out.write(f"</{self.in_tag}>")


class Theme(Model):
	"""A theme represented a set of assorted resource to display the UI."""

	def __init__(self,
		name: str|None = None,
		parent: "Theme|None" = None,
		style: str = "",
		script: str = "",
		style_paths: list[str] = [],
		script_paths: list[str] = []
	):
		Model.__init__(self, name, parent, style, script, style_paths, script_paths)

	def get_name(self) -> str|None:
		"""Get the name of the theme."""
		return self.name

	def get_icon(self, type: IconType, color: str|None = None) -> AbstractImage:
		"""Get an icon by type. Possibly with a color if the icon is monochrom."""
		return AbstractImage.NULL_IMAGE

	def get_dialog_icon(self, type: MessageType, size: int = 32) -> AbstractImage:
		"""Get the icon for a dialog. type must be one of MessageType
		enumeration value. May return None if the type is not supported."""
		return AbstractImage.NULL_IMAGE

