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

"""Button class."""

from typing import Callable

from orchid.base import Component, Model, AbstractComponent, Page
from orchid.mind import AbstractAction, EnableObserver, Var, Types, \
	EnumType, EntityObserver
from orchid.field import LabelledField
from orchid.image import AbstractImage
from orchid.server import Handler
from orchid.util import Buffer, Context, Interface, Message, Out, Subject


type ClickFun = Callable[[], None]

class ButtonAction(AbstractAction):
	"""Default action built from button configuration."""

	def __init__(self, enabled: bool, on_click: ClickFun, **args):
		AbstractAction.__init__(self, **args)
		self.enabled = enabled
		self.on_click = on_click

	def is_enabled(self) -> bool:
		return self.enabled

	def perform(self, interface: Interface) -> None:
		if self.on_click is not None:
			self.on_click()


class AbstractButton(Component, EnableObserver, EntityObserver):
	"""Abstract class for buttons supporting tooltip, enabling/disablong,
	etc."""

	def __init__(self,
		model: Model,
		enabled: bool = True,
		help: str|None = None,
		action: AbstractAction|None = None
	):
		Component.__init__(self, model)
		if action is not None:
			self.action = action
		else:
			self.action = ButtonAction(
				True,
				lambda: None,
				help=help
			)
		if not enabled:
			self.disable()

	def find_next_focus(self,
		component: AbstractComponent|None = None
	) -> AbstractComponent|None:
		if self.is_enabled():
			return self
		else:
			return None

	def on_show(self) -> None:
		Component.on_show(self)
		self.action.add_enable_observer(self)
		if not self.action.is_enabled():
			self.set_attr("disabled", None)

	def on_hide(self) -> None:
		Component.on_hide(self)
		self.action.remove_enable_observer(self)

	def enable(self) -> None:
		self.remove_attr("disabled")

	def disable(self) -> None:
		self.set_attr("disabled", None)

	def is_enabled(self) -> bool:
		return self.action.is_enabled()

	def get_action(self) -> AbstractAction:
		"""Get the action of the button."""
		return self.action

	def test_enabled(self) -> None:
		if not self.action.is_enabled():
			self.set_attr("disabled", None)
		else:
			self.remove_attr("disabled")

	def set_action(self, action: AbstractAction) -> None:
		"""Change the action of the button."""
		if self.online():
			self.action.remove_enable_observer(self)
		self.action = action
		if self.online():
			self.action.add_enable_observer(self)
			self.test_enabled()



class Button(AbstractButton):
	"""Represents a simple button that can represented by a label
	or by an image. on_click function is called when the button is
	clicked."""
	MODEL = Model("button-model")

	def __init__(self,
		label: str|None = None,
		image: AbstractImage|None = None,
		on_click: ClickFun = lambda: None,
		enabled: bool = True,
		help: str|None = None,
		action: AbstractAction|None = None,
		model: Model = MODEL
	):
		"""The parameters are the following:
		* label - text displayed on the button,
		* image - displayed on the button,
		* on_click - function called when the button is clicked (no parameter).
		* enabled - enable/disable the button,
		* action - orchid.mind action to use,
		* help - plain text displayed to get help from the button (usually )"""
		if isinstance(label, AbstractAction):
			AbstractButton.__init__(self, model, action=label)
		elif action is not None:
			AbstractButton.__init__(self, model, action=action)
		else:
			if isinstance(label, AbstractImage):
				image = label
				label = None
			AbstractButton.__init__(self, model, action=ButtonAction(
				True,
				on_click,
				label=label,
				icon=image,
				help=help
			), enabled=enabled)
		if self.action.help is not None:
			self.set_attr("title", self.action.help)
		self.set_attr("onclick", f'ui_onclick("{self.get_id()}");')

	def finalize(self, page: Page) -> None:
		AbstractButton.finalize(self, page)
		if self.action.icon is not None:
			self.action.icon.finalize(page)
		assert self.parent is not None
		if self.parent.get_context() == Context.ITEMBAR:
			self.add_class("context-item")

	def on_label_change(self, new_label: str) -> None:
		self.gen_online()

	def on_icon_change(self, new_icon: AbstractImage) -> None:
		assert self.page is not None
		new_icon.finalize(self.page)
		self.gen_online()

	def on_help_change(self, new_help: str) -> None:
		if new_help is None:
			self.remove_attr("title")
		else:
			self.set_attr("title", new_help)

	def gen_online(self) -> None:
		if self.online():
			buf = Buffer()
			self.gen_content(buf)
			self.set_content(str(buf))

	def gen_content(self, out: Out) -> None:
		assert self.parent is not None
		context = self.parent.get_context()
		if self.action.icon is not None:
			out.write('<span class="icon">')
			self.action.icon.gen_in_context(out, context)
			out.write('</span>')
			if self.action.label is not None:
				out.write('<span class="inter"></span>')
		if self.action.label is not None:
			out.write(f'<span class="label">{self.action.label}</span>')

	def gen(self, out: Out) -> None:
		out.write('<button')
		self.gen_attrs(out)
		out.write('>')
		self.gen_content(out)
		out.write('</button>')
		out.write('\n')

	def click(self) -> None:
		"""Called when the button is clicked."""
		if self.action.is_enabled():
			self.action.perform(self.get_interface())

	def receive(self, msg: Message, handler: Handler):
		if msg["action"] == "click":
			self.click()
		else:
			Component.receive(self, msg, handler)

	def on_click(self) -> None:
		"""Called when a click is performed."""
		pass


class CheckBox(Component, LabelledField):
	"""Implements a check box representing a boolean value."""

	MODEL = Model("check-box",
		script=
"""
function check_box_on_change(id, event) {
	const comp = document.getElementById(id);
	if(comp.checked)
		ui_send({id: id, action: 'check'});
	else
		ui_send({id: id, action: 'uncheck'});
}

function check_box_set(args) {
	const comp = document.getElementById(args.id);
	comp.checked = args.checked;
}
""")

	def __init__(self,
		label: str = "",
		value: bool = False,
		enabled: bool = True,
		help: str|None = None,
		var: Var|None = None
	):
		Component.__init__(self, self.MODEL)
		if var is not None:
			self.var = var
			assert var.get_type() == Types.BOOL
		else:
			self.var = Var(value, label=label, help=help)
		self.set_value(value)
		self.set_attr("onchange",
			f"check_box_on_change('{self.get_id()}', event);")
		self.enabled = True
		self.set_enabled(enabled)
		self.updating = False
		self.add_class("checkbox")

	def take_focus(self) -> bool:
		self.grab_focus()
		return True

	def grab_focus(self, **args) -> None:
		AbstractComponent.grab_focus(self, id = f"{self.get_id()}-input")

	def on_show(self) -> None:
		Component.on_show(self)
		self.var.add_observer(self)
		self.updating = True

	def on_hide(self) -> None:
		Component.on_hide(self)
		self.var.remove_observer(self)

	def update_remote(self) -> None:
		self.call("check_box_set",
			{"id": self.get_input_id(), "checked": ~self.var})

	def record_var(self, value: bool) -> None:
		self.updating = True
		self.var.set(value)
		self.updating = False

	def set_value(self, value: bool) -> None:
		"""Change the value of the checkbox."""
		if value != ~self.var:
			self.record_var(value)
			self.update_remote()

	def get_value(self) -> bool:
		"""Get the value of the checkbox."""
		return ~self.var

	def update(self, subject: Subject) -> None:
		if not self.updating:
			self.update_remote()

	def gen_label(self, out: Out) -> None:
		if self.var.label is not None:
			out.write(f'<label for="{self.get_id()}">')
			out.write(self.var.label)
			out.write('</label>')

	def get_input_id(self) -> str:
		return f"{self.get_id()}-input"

	def gen_field(self, out: Out, with_label: bool = True) -> None:
		out.write('<div')
		Component.gen_attrs(self, out)
		out.write(f'><input type="checkbox" \
			name="{self.get_id()}" id="{self.get_input_id()}"')
		self.gen_attrs(out)
		out.write('>')
		if with_label:
			self.gen_label(out)
		out.write('</div>')

	def gen(self, out: Out) -> None:
		self.gen_field(out)

	def receive(self, msg: Message, handler: Handler) -> None:
		action = msg['action']
		if action == 'check':
			self.record_var(True)
		elif action == 'uncheck':
			self.record_var(False)
		else:
			AbstractButton.receive(self, msg, handler)

	def enable(self) -> None:
		self.remove_attr("disabled")

	def disable(self) -> None:
		self.set_attr("disabled", None)

	def is_enabled(self) -> bool:
		return self.enabled

	def set_enabled(self, enabled: bool = True) -> None:
		if self.enabled != enabled:
			self.enabled = enabled
			if enabled:
				self.enable()
			else:
				self.disable()


class RadioButton(Component, LabelledField):
	"""List of exclusive buttons."""

	MODEL = Model("radio-button",
		script =
"""
function radio_button_on_change(id, event) {
	ui_send({id: id, action: "choose", choice: event.target.value});
}

function radio_button_set(msg) {
	const comp = document.getElementById(msg.id);
	comp.checked = true;
}
""")

	def __init__(self,
		options: list[str],
		choice: int = 0,
		label: str|None = None,
		help: str|None = None,
		horizontal: bool = False,
		var: Var|None = None
	):
		Component.__init__(self, self.MODEL)
		if var is not None:
			assert isinstance(var.get_type(), EnumType)
			self.var = var
		else:
			t = EnumType(options)
			self.var = Var(choice, t,
				  label=label,
				  help=help)
		type = self.var.get_type()
		assert isinstance(type, EnumType)
		self.options = type.get_values()
		assert 0 <= choice < len(self.options)
		self.horizontal = horizontal
		self.updating = False

	def take_focus(self) -> bool:
		self.grab_focus()
		return True

	def get_option_id(self, n: int) -> str:
		return f"{self.get_id()}-{n}"

	def on_show(self) -> None:
		Component.on_show(self)
		self.var.add_observer(self)
		self.updating = False

	def on_hide(self) -> None:
		Component.on_hide(self)
		self.var.remove_observer(self)

	def record_var(self, n: int) -> None:
		assert 0 <= n < len(self.options)
		self.updating = True
		self.var.set(n)
		self.updating = False

	def set_choice(self, n: int) -> None:
		"""Set the current choice with n in [0, number of options-1]."""
		if ~self.var != n:
			self.var.set(n)
			self.update_remote()

	def get_choice(self) -> int:
		"""Get the current choosen option. Return is in [0, number of options-1]."""
		return ~self.var

	def update_remote(self) -> None:
		if self.online():
			self.call("radio_button_set", {"id": self.get_option_id(self.get_choice())})

	def gen_label(self, out: Out) -> None:
		if self.var.label is not None:
			out.write('<label>')
			out.write(self.var.label)
			out.write('</label>')

	def gen_field(self, out: Out, with_label: bool = True) -> None:
		out.write(f'<form onchange="radio_button_on_change(\'{self.get_id()}\', event);">')
		for i, _ in enumerate(self.options):
			if i != 0 and not self.horizontal:
				out.write('<br/>')
			id = self.get_option_id(i)
			out.write(f'<input type="radio" id="{id}" \
				name="{self.get_id()}-radio" value="{i}"')
			if i == ~self.var:
				out.write(' checked')
			out.write('>')
			out.write(f'<label for="{id}">{self.options[i]}</label>')
		out.write("</form>")

	def gen(self, out: Out) -> None:
		self.gen_field(out)

	def receive(self, msg: Message, handler: Handler) -> None:
		action = msg['action']
		if action == 'choose':
			new = int(msg['choice'])
			self.record_var(new)
			#if self.online():
			#	self.remove_attr('checked', id=self.get_option_id(old))
			#	self.set_attr('checked', id=self.get_option_id(new))
		else:
			Component.receive(self, msg, handler)

	def update(self, subject: Subject) -> None:
		if not self.updating:
			self.update_remote()


class TwoStateButton(Component):
	"""Button that have two states, two icons or one icon and none.
	It can be controlled by a Boolean variable or directly by commands
	set_state()."""

	MODEL = Model(
		"twostate-button",
		style = """
.twostate_off {
}
"""
	)
	EMPTY = "twostate_off"
	DISABLED = "disabled"

	def __init__(self,
		icon1: AbstractImage|Var,
		icon2: AbstractImage|None =None,
		readonly: bool = False,
		enabled: bool = True
	):
		"""" Build a 2-state button with icon1 state 1, icon2 state 2.
		Alternativelty, icon1  may be a Boolean Var and state 1 icon is
		taken from its entity. If icon 2 is not provided, state 2 is just
		an empty place."""

		Component.__init__(self, model = self.MODEL)
		if isinstance(icon1, Var):
			assert icon1.get_type() == Types.BOOL
			self.var = icon1
		else:
			self.var = Var(True, icon=icon1)
		self.icon2 = icon2
		self.readonly = readonly
		self.enabled = None
		self.gen_empty()
		self.set_enabled(enabled)

	def finalize(self, page):
		super().finalize(page)
		self.var.icon.finalize(page)
		if self.icon2 is not None:
			self.icon2.finalize(page)

	def on_show(self):
		Component.on_show(self)
		self.var.add_observer(self)

	def on_hide(self):
		Component.on_hide(self)
		self.var.remove_observer(self)

	def update(self, subject):
		self.gen_empty()
		buf = Buffer()
		self.gen_content(buf)
		self.set_content(str(buf))

	def enable(self):
		if not self.enabled:
			self.enabled = True
			self.remove_class(self.DISABLED)

	def disable(self):
		if self.enabled:
			self.enabled = False
			self.add_class(self.DISABLED)

	def gen_empty(self):
		"""Set or remove for the empty case."""
		if self.icon2 is None:
			if not self.var.get():
				self.add_class(self.EMPTY)
			else:
				self.remove_class(self.EMPTY)


	def gen_content(self, out):
		"""Generate the content of the button."""
		if self.var.get():
			icon = self.var.icon
		else:
			icon = self.icon2
		if icon is not None:
			icon.gen_in_context(out, self.parent.get_context())

	def gen(self, out):
		out.write('<div ')
		self.gen_attrs(out)
		out.write('>')
		self.gen_content(out)
		out.write('</div>')

