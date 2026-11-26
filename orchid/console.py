"""Component providing a console with scrolling text."""

from orchid.base import Component, Model
from orchid.util import Out

class Console(Component):
	"""A console to display message for the user."""

	MODEL = Model("console-model",
		script = """
function console_clear(args) {
	var n = document.getElementById(args.id);
	n.value = "";
}

function console_append(args) {
	var n = document.getElementById(args.id);
	n.value = n.value + args.line + "\\n";
	n.scrollTop = (n.scrollTop + 100000);
}
""")

	def __init__(self, init: str = "", max: int|None = None):
		Component.__init__(self, Console.MODEL)
		self.init = init
		self.max = max
		self.add_class("console")

	def gen(self, out: Out) -> None:
		out.write('<div')
		self.gen_attrs(out)
		out.write(">\n")
		out.write(self.init)
		out.write('\n</div>\n')

	def expands_horizontal(self) -> bool:
		return True

	def expands_vertical(self) -> bool:
		return True

	def append(self, line: str) -> None:
		"""Append the given line to the console. The line may use any text
		formatting HTML tag."""
		self.append_content(f"<p>{line}</p>")
		self.show_last()

	def show_last(self) -> None:
		if self.online():
			self.send({
				"type": "show-last",
				"id": self.get_id(),
				"dir": 1
			})

	def clear(self) -> None:
		"""Clear the content of the console."""
		self.clear_content()
