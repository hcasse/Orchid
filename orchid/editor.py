"""Editor class."""

from typing import Callable

from orchid.base import Model, Component
from orchid.server import Handler
from orchid.util import Out, Message

type GetterFun = Callable[["Editor", str], None]

class Editor(Component):
	"""A simple text editor."""

	MODEL = Model("editor-model",
		script = """
function editor_content(args) {
	id = args.id
	n = document.getElementById(id);
	ui_post({id: id, action: "content", content: n.value})
}
""")

	def __init__(self, init: str = "", enabled: bool = True, readonly: bool = False):
		Component.__init__(self, Editor.MODEL)
		self.value = init
		self.add_class("editor")
		self.content_getters: list[GetterFun] = []
		if enabled:
			self.enable()
		else:
			self.disable()
		self.readonly = readonly
		if readonly:
			self.set_attr("readonly", "true")
		#self.set_style("align-self", "stretch")
		self.add_class("editor")

	def gen(self, out: Out) -> None:
		#out.write('<textarea oninput="editor_input(this, event)"')
		out.write('<textarea')
		self.gen_attrs(out)
		out.write(">\n")
		out.write(self.value)
		out.write('\n</textarea>')

	def enable(self) -> None:
		self.remove_attr("disabled")
		self.enabled = True

	def disable(self) -> None:
		self.set_attr("disabled", "true")
		self.enabled = False

	def expands_horizontal(self) -> bool:
		return True

	def expands_vertical(self) -> bool:
		return True

	def get_content(self, f: GetterFun):
		"""Asynchronously look up for the content of the editor.
		Function f is called once the content is obtained by
		f(editor, content)."""
		self.content_getters.append(f)
		self.call("editor_content", {"id": self.get_id()})

	def receive(self, msg: Message, handler: Handler) -> None:
		if msg["action"] == "content":
			content = msg["content"]
			for f in self.content_getters:
				f(self, content)
			self.content_getters = []
		else:
			Component.receive(self, msg, handler)
